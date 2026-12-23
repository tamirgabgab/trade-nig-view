r"""The free screener's fields and its filter logic (LP9, ADR 0161).

**Fields**, each a series over a symbol's daily bars up to its last closed one, so the value at a
bar uses only that bar and the ones before it (with :math:`C, O, H, L, V` the close, open, high,
low and volume):

* ``price``: :math:`C_t`; ``age_days``: the days from the bar's close to the run;
* ``change_pct``: :math:`100\,(C_t / C_{t-1} - 1)`; ``gap_pct``: :math:`100\,(O_t / C_{t-1} - 1)`;
* ``volume``: :math:`V_t`; ``volume_ratio``: ``rvol`` with 20 bars, :math:`V_t` over the mean of
  the 20 bars **before** :math:`t` (NaN for a symbol without volume);
* ``from_high_52w_pct``: :math:`100\,(R_t - 1)` with :math:`R_t` ``high_52w`` on the highs, the
  close over the highest high of the last 252 bars (the current one included);
  ``from_low_52w_pct``: :math:`100\,(C_t / \min_{0 \le k < 252} L_{t-k} - 1)`;
* ``atr_pct``: :math:`100\,\mathrm{ATR}_{14,t} / C_t` (``atr``, its defaults);
* ``volatility_percentile``: ``hv_percentile``'s rank; ``regime``: ``regime``'s label
  (:math:`-1` reversion, :math:`0` random, :math:`1` trend), as B5's screener;
* ``sector``: the index of the symbol's sector (``app.api.sectors.placed``), the same on every bar.

**Filters.** A row is a ``Condition`` of ``app.analysis.conditions`` (the fields are one more
outputs entry, and so are the expressions, keyed ``=<text>``: ``app.analysis.expr_eval.Values``),
read at the last closed bar :math:`t`; a row that is one true/false expression is that
expression :math:`= 1`. A row is *undecided* when a value it reads
is NaN: at :math:`t`, at :math:`t - 1` for a cross, ``ago`` bars back. Each group joins its rows by
three-valued (Kleene) logic:

* ``and``: false when a row is false, true when all are true, else undecided;
* ``or``: true when a row is true, false when all are false, else undecided;
* ``xor``: the parity of its rows (an odd number true), undecided when any row is;
* ``at_least`` and ``score`` (LK7): the true rows' weights (1 each for ``at_least``) add up to the
  threshold, undecided while the undecided rows could still change that (``expr_eval.reaches``).

A row with ``until`` is a Schmitt trigger (``expr_eval.schmitt``): it takes the verdict of the last
bar outside the band, undecided when none of the last ``BARS_SINCE`` bars was.

A symbol passes when every group is true, fails when a group is false, and is otherwise left out,
with the first undecided row's reason: a NaN is never read as false.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np

from app.analysis.conditions import Condition, Operand, evaluate, operand_series
from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import (
    BARS_SINCE,
    PREFIX,
    Compiled,
    compile_expression,
    reaches,
    schmitt,
)
from app.indicators import core
from app.indicators.registry import IndicatorSpec
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import (
    FieldId,
    FilterGroup,
    FilterRow,
    Gate,
    Logic,
    ScreenFilters,
    ScreenIndicator,
    ScreenOperand,
    ValueKind,
)

Series = Callable[[str, Mapping[str, object]], Mapping[str, FloatArray]]
DAY = 86_400.0


@dataclass(frozen=True, slots=True)
class FieldDef:
    id: FieldId
    label: str
    kind: ValueKind
    description: str
    #: Daily bars the first value needs (the reason "too young" counts against it).
    bars: int


FIELDS: dict[FieldId, FieldDef] = {
    f.id: f
    for f in (
        FieldDef("price", "Price", "price", "The last closed daily bar's close", 1),
        FieldDef("age_days", "Age (days)", "days", "Days from the bar's close to the run", 1),
        FieldDef("change_pct", "Change %", "pct", "The close against the previous close", 2),
        FieldDef("gap_pct", "Gap %", "pct", "The open against the previous close", 2),
        FieldDef("volume", "Volume", "volume", "The bar's volume", 1),
        FieldDef(
            "volume_ratio", "Volume ÷ 20-day mean", "ratio", "Over the 20 bars before (rvol)", 21
        ),
        FieldDef(
            "from_high_52w_pct",
            "From 52w high %",
            "pct",
            "The close against the highest high of 252 bars",
            252,
        ),
        FieldDef(
            "from_low_52w_pct",
            "From 52w low %",
            "pct",
            "The close against the lowest low of 252 bars",
            252,
        ),
        FieldDef("atr_pct", "ATR %", "pct", "ATR 14 over the close", 14),
        FieldDef(
            "volatility_percentile",
            "Volatility pct.",
            "count",
            "% of the past year's volatility below today's (hv_percentile)",
            274,
        ),
        FieldDef("regime", "Regime", "label", "Trend, random or reversion (regime, 252 bars)", 253),
        FieldDef("sector", "Sector", "label", "The universe's sector of the symbol", 1),
    )
}
REGIMES = ("reversion", "random", "trend")  # for -1, 0, 1
YEAR_BARS = 252


def _pct(a: FloatArray, b: FloatArray) -> FloatArray:
    out = core.nan_like(a)
    np.divide(a, b, out=out, where=b > 0)
    return 100 * (out - 1)


def _previous(x: FloatArray) -> FloatArray:
    return np.concatenate(([np.nan], x[:-1]))


class Fields(Mapping[str, FloatArray]):
    """The fields of one symbol's bars, each computed when first read."""

    def __init__(
        self,
        frame: BarFrame,
        series: Series,
        close_times: FloatArray,
        now: float,
        sector: int,
        has_volume: bool,
    ) -> None:
        self._frame = frame
        self._series = series
        self._close_times = close_times
        self._now = now
        self._sector = sector
        self._has_volume = has_volume
        self._cache: dict[str, FloatArray] = {}

    def __getitem__(self, key: str) -> FloatArray:
        if key not in self._cache:
            self._cache[key] = self._compute(key)
        return self._cache[key]

    def __iter__(self) -> Iterator[str]:
        return iter(FIELDS)

    def __len__(self) -> int:
        return len(FIELDS)

    def _compute(self, key: str) -> FloatArray:  # noqa: PLR0911, PLR0912 - one branch a field
        f = self._frame
        close = core.as_float(f.close)
        none = np.full(len(f), np.nan)
        match key:
            case "price":
                return close
            case "age_days":
                return (self._now - self._close_times) / DAY
            case "change_pct":
                return _pct(close, _previous(close))
            case "gap_pct":
                return _pct(core.as_float(f.open), _previous(close))
            case "volume":
                return core.as_float(f.volume) if self._has_volume else none
            case "volume_ratio":
                if not self._has_volume:
                    return none
                return self._series("rvol", {"length": 20})["rvol"]
            case "from_high_52w_pct":
                ratio = self._series("high_52w", {"length": YEAR_BARS, "basis": "high"})["ratio"]
                return 100 * (ratio - 1)
            case "from_low_52w_pct":
                return _pct(close, core.lowest(core.as_float(f.low), YEAR_BARS))
            case "atr_pct":
                atr = self._series("atr", {})["atr"]
                out = core.nan_like(close)
                np.divide(100 * atr, close, out=out, where=close > 0)
                return out
            case "volatility_percentile":
                return self._series("hv_percentile", {})["rank"]
            case "regime":
                return self._series("regime", {})["regime"]
            case "sector":
                return np.full(len(f), float(self._sector))
            case _:
                raise KeyError(key)


def indicator_label(spec: IndicatorSpec, ind: ScreenIndicator, params: dict[str, Any]) -> str:
    """``EMA 20 (1W)``: its short name, its first numeric parameter and any other that is not its
    default, its interval."""
    numeric = [p for p in spec.params if p.type in ("int", "float")]
    shown = [p for k, p in enumerate(numeric) if k == 0 or params[p.name] != p.default]
    interval = "" if ind.interval is None else f" ({ind.interval})"
    return " ".join([spec.short_name, *(f"{params[p.name]:g}" for p in shown)]) + interval


def operand(side: ScreenOperand, fields_at: int) -> Operand:
    """``side`` as the rule engine's operand; the fields and the expressions are outputs entry
    ``fields_at``."""
    if side.field is not None:
        return Operand(indicator=fields_at, output=side.field, ago=side.ago)
    if side.expr is not None:
        return Operand(indicator=fields_at, output=PREFIX + side.expr)
    if side.indicator is not None:
        return Operand(indicator=side.indicator, output=side.output, ago=side.ago)
    return Operand(value=side.value, values=side.values)


def check_age(filters: ScreenFilters, hold_bars: int = 1) -> None:
    """Refuse (ValueError) a rule that would read a bar's age on past bars: ``age_days`` is counted
    to the run, so an older bar is always older than it was when it closed (LK16, ADR 0246)."""
    for group in filters.groups:
        for row in group.rows:
            if (hold_bars > 1 or row.until is not None) and any(
                side.field == "age_days" for side in row.sides
            ):
                raise ValueError(
                    "Age (days) is counted to now, so it cannot be read on past bars: use it "
                    "without `until`, in a rule held for 1 bar"
                )


TRUE = Operand(value=1.0)


def condition(row: FilterRow, fields_at: int) -> Condition:
    """``row`` as the rule engine's condition (a true/false expression alone: it ``= 1``)."""
    if row.op is None or row.right is None:
        return Condition(left=operand(row.left, fields_at), op="eq", right=TRUE)
    return Condition(
        left=operand(row.left, fields_at), op=row.op, right=operand(row.right, fields_at)
    )


def latched(
    row: FilterRow, fields_at: int, frame: BarFrame, outputs: Sequence[Mapping[str, FloatArray]]
) -> FloatArray:
    """A row with ``until`` on every bar: 1, 0 or NaN (undecided)."""
    assert row.right is not None  # noqa: S101 - the row's validator
    assert row.right.value is not None  # noqa: S101
    assert row.until is not None  # noqa: S101 - asked of such a row
    x = core.as_float(operand_series(operand(row.left, fields_at), frame, outputs))
    with np.errstate(invalid="ignore"):
        return schmitt(x, row.right.value, row.until, BARS_SINCE)


@lru_cache(maxsize=512)
def _compiled(text: str, interval: Interval) -> Compiled:
    """A compiled expression is immutable: a check of many symbols compiles each text once."""
    return compile_expression(text, interval)


def expressions(filters: ScreenFilters, interval: Interval) -> dict[str, Compiled]:
    """Every expression the rows read, compiled for ``interval``'s bars; a row that is one
    expression alone must be true/false. An ``ExpressionError`` names the row and the column."""
    out: dict[str, Compiled] = {}
    for g, group in enumerate(filters.groups):
        for k, row in enumerate(group.rows):
            for side in row.sides:
                if side.expr is None:
                    continue
                where = f"group {g + 1}, row {k + 1}: "
                try:
                    compiled = _compiled(side.expr, interval)
                except ExpressionError as e:
                    raise ExpressionError(e.column, where + e.message) from None
                if row.right is None and compiled.kind != "bool":
                    raise ExpressionError(
                        1, where + "a number is not true or false: compare it (e.g. > 0)"
                    )
                out[side.expr] = compiled
    return out


def _finite(
    o: Operand, frame: BarFrame, outputs: Sequence[Mapping[str, FloatArray]], at: int
) -> tuple[bool, bool]:
    """Whether ``o`` has a value at ``at`` and at ``at - 1``."""
    if o.values is not None:
        return True, True
    s = operand_series(o, frame, outputs)
    return bool(np.isfinite(s[at])), at >= 1 and bool(np.isfinite(s[at - 1]))


@dataclass(frozen=True, slots=True)
class Verdict:
    passed: bool | None  # None: undecided
    #: What left it undecided (of its first undecided group): an operand with no value, or a row
    #: with ``until`` that has a value but no state (inside its band as far back as it looks).
    missing: ScreenOperand | FilterRow | None = None


def _row(
    row: Condition,
    sides: tuple[ScreenOperand, ScreenOperand],
    frame: BarFrame,
    outputs: Sequence[Mapping[str, FloatArray]],
    at: int,
) -> tuple[bool | None, ScreenOperand | None]:
    cross = row.op in ("crosses_above", "crosses_below")
    for o, side in zip((row.left, row.right), sides, strict=True):
        now, before = _finite(o, frame, outputs, at)
        if not now or (cross and not before):
            return None, side
    return bool(evaluate([row], frame, outputs)[at]), None


def gated(gate: Gate, values: Sequence[bool | None], op: str = ">=") -> bool | None:
    """The rows' verdicts of one bar through a gate (None: undecided); ``op``: an expression's
    own comparison with its threshold (LK8)."""
    rows = [np.array([np.nan if v is None else float(v)]) for v in values]
    verdict = reaches(op, rows, gate.weights, gate.threshold)[0]
    return None if np.isnan(verdict) else bool(verdict)


def _join(op: Logic | Gate, values: list[bool | None]) -> bool | None:
    if isinstance(op, Gate):
        return gated(op, values)
    if op == "xor":
        if any(v is None for v in values):
            return None
        return sum(1 for v in values if v) % 2 == 1
    if op == "and":
        return False if False in values else (True if all(values) else None)
    return True if True in values else (False if all(v is False for v in values) else None)


def judge(
    groups: Sequence[FilterGroup],
    frame: BarFrame,
    outputs: Sequence[Mapping[str, FloatArray]],
) -> Verdict:
    """Every group on the last bar of ``frame`` (module docstring); the fields are the last
    entry of ``outputs``."""
    at = len(frame) - 1
    fields_at = len(outputs) - 1
    missing: ScreenOperand | FilterRow | None = None  # of the first undecided group
    joined: list[bool | None] = []
    for group in groups:
        values: list[bool | None] = []
        first: ScreenOperand | FilterRow | None = None
        for r in group.rows:
            if r.until is not None:
                v = latched(r, fields_at, frame, outputs)[at]
                has_value = _finite(operand(r.left, fields_at), frame, outputs, at)[0]
                value = None if np.isnan(v) else bool(v)
                side = None if value is not None else r if has_value else r.left
            else:
                value, side = _row(
                    condition(r, fields_at), (r.left, r.right or r.left), frame, outputs, at
                )
            values.append(value)
            first = first or side
        joined.append(_join(group.join, values))
        if joined[-1] is None and missing is None:
            missing = first
    if False in joined:
        return Verdict(False)
    if all(joined):
        return Verdict(True)
    return Verdict(None, missing)
