r"""Watchers (NT2, ADR 0165): LP9's groups judged on every bar, and the firing's state machine.

**Verdicts.** A watcher's rule is LP9's ``ScreenFilters`` (``app.analysis.screen``): rows joined
by AND, OR or XOR in each group, every group required, in three-valued logic. :func:`verdicts`
gives the verdict of every bar at once, :math:`v_t \in \{1, 0, -1\}` (true, false, undecided: a
value a row reads is NaN at :math:`t`, at :math:`t - 1` for a cross, or ``ago`` bars back), the
same as ``screen.judge`` on the bars up to :math:`t` (a test, on every bar). Bar :math:`t` reads
bars :math:`\le t` only.

**The firing** (:func:`step`), per symbol, over the closed bars not checked yet, in order:

* ``met`` is the last *decided* verdict; an undecided bar changes nothing (it neither fires nor
  counts as false).
* An **edge** is a true bar after a decided false one (``met`` false): the rule *becomes* true.
* ``rearm`` (the default): an edge fires when the symbol is ``armed``; a firing disarms it, and
  :math:`N` false bars in a row (Settings, 3) arm it again (a true bar restarts the count).
  ``every``: each edge fires.
* ``cooldown`` :math:`K`: no firing on the :math:`K` bars after one (their edges are swallowed).

A new or resumed watcher replays its tail with firing off: it takes the state history gives it,
and history never fires.

**The tail.** A check reads the newest :func:`tail_bars` bars, not the whole history: twenty times
the rule's longest look-back (each indicator's warm-up plus its ``ago``, a field's bars), at least
500 and at most 5000. For a finite window (an SMA) the value on the last bar is exact; a recursive
one (an EMA, Wilder's ATR) has forgotten its seed to well under :math:`10^{-9}` of it after twenty
lengths. :data:`UNBOUNDED` lists the indicators whose value on the last bar depends on the whole
history however long the tail (a running sum, an anchor), refused by watchers; a test checks every
registry indicator against its full-history value on its defaults.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, Field

from app.analysis.conditions import Condition, evaluate, operand_series
from app.analysis.expr_eval import Compiled
from app.analysis.screen import FIELDS, REGIMES, condition, indicator_label, operand
from app.display import Kind, fmt
from app.indicators.registry import IndicatorSpec
from app.models.bars import BarFrame, FloatArray
from app.models.screens import (
    FilterGroup,
    FilterRow,
    GroupOp,
    ScreenFilters,
    ScreenOperand,
    ValueKind,
)

Int8Array = npt.NDArray[np.int8]
TRUE, FALSE, UNDECIDED = 1, 0, -1
MIN_TAIL, MAX_TAIL, TAIL_LENGTHS = 500, 5000, 20

#: Indicators whose last value reads the whole history (OBV's and A/D's running sums,
#: an anchored VWAP's start before the tail): no tail gives the chart's value, so a watcher
#: refuses them.
UNBOUNDED: frozenset[str] = frozenset({"obv", "accdist", "avwap"})

WatchTrigger = Literal["rearm", "every"]


class WatchState(BaseModel):
    """One symbol's state in a watcher (stored with the alert)."""

    model_config = ConfigDict(extra="forbid")

    checked: int = Field(description="The last closed bar checked (UTC epoch seconds)")
    met: bool = Field(default=False, description="The last decided verdict")
    armed: bool = True
    false_run: int = Field(default=0, ge=0, description="Decided false bars in a row")
    cool: int = Field(default=0, ge=0, description="Bars left in the cooldown")
    short: WatchState | None = Field(
        default=None,
        description="A strategy watcher on both sides (NT3): the short entry's own state",
        exclude_if=lambda v: v is None,
    )


def tail_bars(lookback: int) -> int:
    """The bars a check reads for a rule whose longest look-back is ``lookback`` bars."""
    return min(MAX_TAIL, max(MIN_TAIL, TAIL_LENGTHS * max(lookback, 1)))


def _decided(c: Condition, frame: BarFrame, outputs: Sequence[Mapping[str, FloatArray]]):  # noqa: ANN202
    """Where every value ``c`` reads is there (both bars of a cross)."""
    ok = np.ones(len(frame), dtype=np.bool_)
    cross = c.op in ("crosses_above", "crosses_below")
    for o in (c.left, c.right):
        if o.values is not None:
            continue
        finite = np.isfinite(operand_series(o, frame, outputs))
        ok &= finite
        if cross:
            ok &= np.concatenate(([False], finite[:-1]))
    return ok


def _join(op: GroupOp, rows: list[Int8Array]) -> Int8Array:
    stack = np.stack(rows)
    undecided = (stack == UNDECIDED).any(axis=0)
    if op == "xor":
        out = ((stack == TRUE).sum(axis=0) % 2).astype(np.int8)
        out[undecided] = UNDECIDED
        return out
    if op == "and":
        out = np.full(stack.shape[1], UNDECIDED, dtype=np.int8)
        out[(stack == TRUE).all(axis=0)] = TRUE
        out[(stack == FALSE).any(axis=0)] = FALSE
        return out
    out = np.full(stack.shape[1], UNDECIDED, dtype=np.int8)
    out[(stack == FALSE).all(axis=0)] = FALSE
    out[(stack == TRUE).any(axis=0)] = TRUE
    return out


def verdicts(
    groups: Sequence[FilterGroup],
    frame: BarFrame,
    outputs: Sequence[Mapping[str, FloatArray]],
    rows_out: list[Int8Array] | None = None,
) -> Int8Array:
    """Every bar's verdict (module docstring); the fields are the last entry of ``outputs``.
    ``rows_out`` collects each row's own verdicts, in order (NT6's board)."""
    fields_at = len(outputs) - 1
    joined: list[Int8Array] = []
    for group in groups:
        rows: list[Int8Array] = []
        for r in group.rows:
            c = condition(r, fields_at)
            row = evaluate([c], frame, outputs).astype(np.int8)
            row[~_decided(c, frame, outputs)] = UNDECIDED
            rows.append(row)
        if rows_out is not None:
            rows_out += rows
        joined.append(_join(group.op, rows))
    if not joined:
        return np.ones(len(frame), dtype=np.int8)
    return _join("and", joined)


def step(
    v: Sequence[int] | Int8Array,
    state: WatchState,
    *,
    trigger: WatchTrigger,
    rearm_bars: int,
    cooldown: int,
    fire: bool = True,
) -> tuple[WatchState, list[int]]:
    """Run the state machine over the verdicts ``v`` (module docstring); the indices that fire
    (none with ``fire`` off: the state is still taken)."""
    met, armed, run, cool = state.met, state.armed, state.false_run, state.cool
    fired: list[int] = []
    for k, x in enumerate(int(y) for y in v):
        if x == UNDECIDED:
            cool = max(0, cool - 1)
            continue
        edge = x == TRUE and not met
        met = x == TRUE
        run = 0 if met else run + 1
        if not armed and run >= rearm_bars:
            armed = True
        if edge and cool == 0 and (armed or trigger == "every"):
            if fire:
                fired.append(k)
            armed, cool = False, cooldown + 1
        cool = max(0, cool - 1)
    new = state.model_copy(update={"met": met, "armed": armed, "false_run": run, "cool": cool})
    return new, fired


# ---------------------------------------------------------------------------- the message

#: The longest expression a firing's message quotes whole (NT3): a longer one is cut with "…".
SHOWN_TEXT = 80
OP_WORDS = {
    "lt": "<", "gt": ">", "crosses_above": "crossed above", "crosses_below": "crossed below",
    "eq": "=", "in": "in",
}  # fmt: skip
FIELD_KINDS: dict[ValueKind, Kind] = {
    "price": "price", "pct": "percent", "ratio": "ratio", "count": "count", "volume": "volume",
    "days": "number", "label": "number",
}  # fmt: skip


def operand_kind(
    o: ScreenOperand, specs: Sequence[IndicatorSpec], exprs: Mapping[str, Compiled]
) -> Kind:
    """How a side's value is written: a field's kind, an overlay's (or a price expression's)
    price, else a number (a constant: ``number``, its row's other side decides)."""
    if o.field is not None:
        return FIELD_KINDS[FIELDS[o.field].kind]
    if o.indicator is not None:
        return "price" if specs[o.indicator].overlay else "number"
    if o.expr is not None and o.expr in exprs and exprs[o.expr].price:
        return "price"
    return "number"


def operand_label(
    o: ScreenOperand,
    filters: ScreenFilters,
    specs: Sequence[IndicatorSpec],
    params: Sequence[Mapping[str, Any]],
) -> str:
    """A field's or an indicator output's name (``SMA 20``, ``MACD Signal 3 bars ago``); an
    expression's text, a constant's value as written."""
    if o.expr is not None:
        return o.expr
    if o.value is not None:
        return fmt(o.value, "number")
    if o.values is not None:
        return "{" + ", ".join(fmt(v, "number") for v in o.values) + "}"
    if o.field is not None:
        label = FIELDS[o.field].label
    else:
        assert o.indicator is not None  # noqa: S101 - one kind per operand
        spec = specs[o.indicator]
        label = indicator_label(spec, filters.indicators[o.indicator], dict(params[o.indicator]))
        if len(spec.outputs) > 1:
            label += " " + next(x.label for x in spec.outputs if x.name == o.output)
    if o.ago:
        label += f" {fmt(o.ago, 'count')} bars ago"
    return label


def value_text(
    v: float, field: str | None, k: Kind, *, decimals: int | None, sectors: Sequence[str]
) -> str:
    """A value as written for ``field`` (the side it is of, or its row's other side): a regime's
    or a sector's name (``—`` undecided), else ``fmt`` with a price in the symbol's tick."""
    if field == "regime" and np.isfinite(v):
        return REGIMES[int(np.sign(v)) + 1]
    if field == "sector" and 0 <= v < len(sectors):  # NaN compares false
        return sectors[int(v)]
    if field in ("regime", "sector"):
        return "—"  # undecided on this bar
    return fmt(v, k, decimals=decimals if k == "price" else None)


def describe(
    filters: ScreenFilters,
    specs: Sequence[IndicatorSpec],
    params: Sequence[Mapping[str, Any]],
    frame: BarFrame,
    outputs: Sequence[Mapping[str, FloatArray]],
    at: int,
    *,
    decimals: int | None,
    sectors: Sequence[str],
    expressions: Mapping[str, Compiled] | None = None,
) -> str:
    """The rule's values at bar ``at``: ``SMA 20 231.40 > SMA 50 228.10 AND ...``, groups
    apart by ``;``; a price (an overlay's value, the price field, an expression of prices) in the
    symbol's tick; an expression by its text, a true/false one ``true``, ``false`` or ``—``."""
    fields_at = len(outputs) - 1
    exprs = expressions or {}

    def kind(o: ScreenOperand) -> Kind:
        return operand_kind(o, specs, exprs)

    def number(v: float, field: str | None, k: Kind) -> str:
        return value_text(v, field, k, decimals=decimals, sectors=sectors)

    def side(o: ScreenOperand, other: ScreenOperand) -> str:
        if o.values is not None:
            return "{" + ", ".join(number(v, other.field, kind(other)) for v in o.values) + "}"
        if o.value is not None:
            return number(o.value, other.field, kind(other))
        if o.expr is not None:
            text = o.expr if len(o.expr) <= SHOWN_TEXT else f"{o.expr[: SHOWN_TEXT - 1]}…"
            value = float(operand_series(operand(o, fields_at), frame, outputs)[at])
            if o.expr in exprs and exprs[o.expr].kind == "bool":
                word = "—" if not np.isfinite(value) else ("true" if value else "false")
                return f"{text} {word}"
            return f"{text} {number(value, None, kind(o))}"
        label = operand_label(o, filters, specs, params)
        value = float(operand_series(operand(o, fields_at), frame, outputs)[at])
        return f"{label} {number(value, o.field, kind(o))}"

    def row(r: FilterRow) -> str:
        if r.op is None or r.right is None:
            return side(r.left, r.left)
        return f"{side(r.left, r.right)} {OP_WORDS[r.op]} {side(r.right, r.left)}"

    groups = [f" {g.op.upper()} ".join(row(r) for r in g.rows) for g in filters.groups]
    return "; ".join(groups)
