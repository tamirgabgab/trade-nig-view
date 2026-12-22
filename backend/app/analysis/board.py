r"""The live board's distances (NT6, ADR 0169): how far each watcher row is from firing.

Nothing here computes an indicator: every value is read from the arrays the watcher's check
(``app.data.alerts``) already computed for its verdicts, at the last closed bar :math:`t`.

**A row** compares a left side :math:`a` with a right side :math:`b` (the threshold, as written).
Its *gap* :math:`g` is how far :math:`a` still has to move for the row to hold, positive while it
does not, :math:`\le 0` once it does (then :math:`-g` is the margin):

* ``a < b`` (``lt``; an expression's ``<`` and ``<=``): :math:`g = a - b`;
* ``a > b`` (``gt``; ``>`` and ``>=``): :math:`g = b - a`;
* ``a crosses above b``: true only on the bar it crosses. Below (:math:`a_t \le b_t`) the gap is
  :math:`g = b - a`, as ``gt``; crossed on :math:`t`, it holds; above without crossing on
  :math:`t` it must cross back first, and has no distance. ``crosses below`` mirrors it;
* ``eq``, ``in`` (a label: a sector, a regime) and a true/false expression that is not one
  comparison: no distance, only whether the row holds.

The gap is shown two ways:

* **percent** of the threshold, :math:`d_\% = 100\,g / |b|` (none when :math:`b = 0`);
* **ATR**, :math:`d_{ATR} = g / \mathrm{ATR}_{14,t}`, only when both sides are prices (an
  overlay, the price field, a price expression; a constant takes its other side's kind), with the
  registry's ``atr`` on the same bars.

A side that is NaN at :math:`t` (at :math:`t-1` for a cross) leaves the row *undecided*: neither
held nor missed, and no distance.

**A group** joins its rows as LP9 does (Kleene logic), and its distance is

* ``and``: the *farthest* missed row's :math:`d_\%` (all of its missed rows must close);
* ``or``: the *nearest* missed row's :math:`d_\%` (one is enough);
* ``xor``: none (a parity has no direction);
* ``at_least`` and ``score`` (LK7): none yet, only whether the group holds.

A row with ``until`` (LK7) is measured against the threshold it now waits for: its number while it
does not hold, ``until`` once it does (the margin before it lets go).

**The watcher** needs every group: its distance is its farthest missed group's. When a missed
row or group that decides has no distance, the distance is unknown (none), never a guess.
Beside it, **N of M**: the rows that hold among all rows.

**The state** of a symbol in a watcher (:func:`state_of`, from NT2's ``WatchState``): ``fired``
when its last check fired (its newest edge), else ``cooling`` while an edge on the next bar
would still be swallowed by its cooldown (``cool > 0`` bars left), else ``met`` or ``not met``
(the last decided verdict). While a re-arming watcher is disarmed it "re-arms after
:math:`N - r` more false bars" (:math:`N` the watcher's re-arm bars, :math:`r` the false bars
in a row so far). ``no data`` before a check read its bars.

**Closest to firing** sorts by the rows still missing (:math:`M - N`), then by the distance
(none after any number); rows without data go last.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, Field

from app.analysis.conditions import operand_series
from app.analysis.expr import Binary, Node, Num, parse, text_of
from app.analysis.expr_eval import Compiled, compile_expression, reaches
from app.analysis.screen import operand
from app.analysis.watch import WatchState, operand_kind, operand_label, until_text, value_text
from app.display import Kind
from app.indicators.registry import IndicatorSpec
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import FilterRow, Gate, Logic, ScreenFilters, ScreenOperand

Direction = Literal["below", "above"]
State = Literal["met", "not_met", "fired", "cooling", "no_data", "paused"]
#: An expression's comparisons read as a direction (``==`` and ``!=`` have none).
EXPR_OPS: dict[str, Direction] = {"<": "below", "<=": "below", ">": "above", ">=": "above"}
ROW_OPS: dict[str, Direction] = {"lt": "below", "gt": "above"}
CROSSES: dict[str, Direction] = {"crosses_above": "above", "crosses_below": "below"}


class BoardCondition(BaseModel):
    """One row of a watcher's rule at the last closed bar."""

    group: int = Field(description="The row's group (0-based)")
    label: str = Field(description="The row as written, without its values")
    left: float | None = Field(default=None, description="The left side's value (NaN: none)")
    right: float | None = Field(default=None, description="The right side's value (the threshold)")
    kind: Kind = Field(default="number", description="How the values are written")
    met: bool | None = Field(description="Holds (true), misses (false) or undecided (null)")
    pct: float | None = Field(default=None, description="The gap in % of the threshold")
    atr: float | None = Field(default=None, description="The gap in ATR 14 (prices only)")
    note: str | None = None
    value_text: str | None = Field(
        default=None, description="The left side's value as a name (a sector, a regime)"
    )


@dataclass(frozen=True, slots=True)
class Summary:
    met: int
    total: int
    pct: float | None
    atr: float | None
    deciding: int | None  # the condition whose distance is the watcher's


def gap(direction: Direction, a: float, b: float) -> float:
    """How far ``a`` still has to move to be ``direction`` of ``b`` (module docstring)."""
    return a - b if direction == "below" else b - a


def _number(x: float) -> float | None:
    return float(x) if np.isfinite(x) else None


def measure(
    direction: Direction | None,
    a: float,
    b: float,
    *,
    held: bool | None,
    atr: float | None,
    cross: bool = False,
) -> tuple[float | None, float | None, str | None]:
    """(:math:`d_\\%`, :math:`d_{ATR}`, a note) of one row; ``atr`` None when not both prices."""
    if direction is None or held is None or not (np.isfinite(a) and np.isfinite(b)):
        return None, None, None
    g = gap(direction, a, b)
    if cross and not held and g < 0:
        return None, None, "must cross back first"
    pct = 100 * g / abs(b) if b != 0 else None
    in_atr = g / atr if atr is not None and np.isfinite(atr) and atr > 0 else None
    return pct, in_atr, None


def _join(
    op: Logic | Gate, rows: Sequence[tuple[bool | None, float | None]]
) -> tuple[bool | None, float | None, int | None]:
    """A group's (holds, distance, the deciding row's index) from its rows' (holds, d%)."""
    held = [m for m, _ in rows]
    if isinstance(op, Gate):
        each = [np.array([np.nan if m is None else float(m)]) for m in held]
        verdict = float(reaches(">=", each, op.weights, op.threshold)[0])
        return None if np.isnan(verdict) else bool(verdict), None, None
    if op == "and":
        met = False if False in held else (None if None in held else True)
    elif op == "or":
        met = True if True in held else (None if None in held else False)
    else:
        met = None if None in held else bool(sum(1 for m in held if m) % 2)
    if met is not False or op == "xor":
        return met, None, None
    missed = [(i, d) for i, (m, d) in enumerate(rows) if m is False]
    if op == "and" and any(d is None for _, d in missed):
        return met, None, None  # a row that must close has no distance: unknown
    known = [(i, d) for i, d in missed if d is not None]
    if not known:
        return met, None, None
    i, d = (max if op == "and" else min)(known, key=lambda x: x[1])
    return met, d, i


def summarize(ops: Sequence[Logic | Gate], conditions: Sequence[BoardCondition]) -> Summary:
    """N of M, and the watcher's distance with its deciding condition (module docstring)."""
    groups: list[tuple[bool | None, float | None, int | None]] = []
    for g, op in enumerate(ops):
        index = [k for k, c in enumerate(conditions) if c.group == g]
        met, d, i = _join(op, [(conditions[k].met, conditions[k].pct) for k in index])
        groups.append((met, d, None if i is None else index[i]))
    count = sum(1 for c in conditions if c.met)
    _, pct, deciding = _join("and", [(m, d) for m, d, _ in groups])
    if deciding is not None:
        deciding = groups[deciding][2]
    atr = None if deciding is None else conditions[deciding].atr
    return Summary(count, len(conditions), pct, atr, deciding)


def state_of(
    s: WatchState | None, *, fired: bool, trigger: str, rearm_bars: int
) -> tuple[State, int | None]:
    """(the state, the false bars still needed to re-arm) of one symbol (module docstring)."""
    if s is None:
        return "no_data", None
    rearm = rearm_bars - s.false_run if trigger == "rearm" and not s.armed else None
    if fired:
        return "fired", rearm
    if s.cool > 0:
        return "cooling", rearm
    return ("met" if s.met else "not_met"), rearm


@lru_cache(maxsize=512)
def _comparison(text: str) -> Binary | None:
    """The top comparison of a true/false expression, if that is all it is."""
    node: Node = parse(text)
    return node if isinstance(node, Binary) and node.op in EXPR_OPS else None


@lru_cache(maxsize=512)
def side_expression(text: str, interval: Interval) -> Compiled:
    """A comparison's side, compiled once (its indicators are read off the check's cache)."""
    return compile_expression(text, interval)


def conditions(
    filters: ScreenFilters,
    specs: Sequence[IndicatorSpec],
    params: Sequence[Mapping[str, Any]],
    frame: BarFrame,
    outputs: Sequence[Mapping[str, FloatArray]],
    held: Sequence[int],
    *,
    exprs: Mapping[str, Compiled],
    side: Callable[[str], tuple[float, bool]],
    atr: Callable[[], float | None],
    decimals: int | None = None,
    sectors: Sequence[str] = (),
) -> list[BoardCondition]:
    """Each row at the last bar of ``frame`` (the fields last in ``outputs``). ``held``: each
    row's verdict there (1, 0, -1) as the check judged it; ``side(text)``: an expression's value
    at the bar and whether it is a price (for a comparison's two sides, read off the check's own
    cached indicators); ``atr()``: ATR 14 at the bar, read only when a row needs it. A constant
    is written as its other side's value (a sector's name, a price in the ``decimals`` tick)."""
    at = len(frame) - 1
    fields_at = len(outputs) - 1
    out: list[BoardCondition] = []
    rows = [(g, r) for g, group in enumerate(filters.groups) for r in group.rows]
    for (g, r), verdict in zip(rows, held, strict=True):
        met = None if verdict < 0 else bool(verdict)
        out.append(_row(g, r, met, filters, specs, params, frame, outputs, at, fields_at, exprs,
                        side, atr, decimals, sectors))  # fmt: skip
    return out


def _row(
    g: int,
    r: FilterRow,
    met: bool | None,
    filters: ScreenFilters,
    specs: Sequence[IndicatorSpec],
    params: Sequence[Mapping[str, Any]],
    frame: BarFrame,
    outputs: Sequence[Mapping[str, FloatArray]],
    at: int,
    fields_at: int,
    exprs: Mapping[str, Compiled],
    side: Callable[[str], tuple[float, bool]],
    atr: Callable[[], float | None],
    decimals: int | None,
    sectors: Sequence[str],
) -> BoardCondition:
    def value(o: ScreenOperand) -> float:
        return float(operand_series(operand(o, fields_at), frame, outputs)[at])

    def written(v: float, field: str | None, k: Kind) -> str:
        return value_text(v, field, k, decimals=decimals, sectors=sectors)

    def label_of(o: ScreenOperand, other: ScreenOperand, k: Kind) -> str:
        if o.values is not None:
            return "{" + ", ".join(written(v, other.field, k) for v in o.values) + "}"
        if o.value is not None:
            return written(o.value, other.field, k)
        return operand_label(o, filters, specs, params)

    if r.op is None or r.right is None:  # one true/false expression
        text = r.left.expr or ""
        found = _comparison(text)
        if found is None:
            return BoardCondition(group=g, label=text, met=met)
        a, a_price = side(text_of(found.a))
        b, b_price = side(text_of(found.b))
        a_price = a_price or (_constant(found.a) and b_price)
        b_price = b_price or (_constant(found.b) and a_price)
        prices = a_price and b_price
        pct, in_atr, note = measure(
            EXPR_OPS[found.op], a, b, held=met, atr=atr() if prices else None
        )
        return BoardCondition(
            group=g, label=text, left=_number(a), right=_number(b),
            kind="price" if prices else "number", met=met, pct=pct, atr=in_atr, note=note,
        )  # fmt: skip
    left_kind = operand_kind(r.left, specs, exprs)
    right_kind = operand_kind(r.right, specs, exprs)
    if r.right.value is not None:
        right_kind = left_kind
    if r.left.value is not None:
        left_kind = right_kind
    kind: Kind = left_kind if left_kind == right_kind else "number"
    label = (
        f"{label_of(r.left, r.right, left_kind)} {_WORDS[r.op]} "
        f"{label_of(r.right, r.left, right_kind)}"
    )
    if r.right.values is not None or r.op == "eq":
        a = value(r.left)
        named = r.left.field in ("regime", "sector")
        shown = written(a, r.left.field, kind) if named else None
        return BoardCondition(group=g, label=label, left=_number(a), kind=kind, met=met,
                              value_text=shown)  # fmt: skip
    a, b = value(r.left), value(r.right)
    if r.until is not None:
        label += until_text(r, lambda v: written(v, r.left.field, kind))
        b = r.until if met else b
    direction = ROW_OPS.get(r.op) or CROSSES[r.op]
    prices = left_kind == "price" and right_kind == "price"
    pct, in_atr, note = measure(
        direction, a, b, held=met, atr=atr() if prices else None, cross=r.op in CROSSES
    )
    return BoardCondition(
        group=g, label=label, left=_number(a), right=_number(b), kind=kind, met=met,
        pct=pct, atr=in_atr, note=note,
    )  # fmt: skip


def _constant(node: Node) -> bool:
    return isinstance(node, Num)


_WORDS = {
    "lt": "<", "gt": ">", "crosses_above": "crosses above", "crosses_below": "crosses below",
    "eq": "=", "in": "in",
}  # fmt: skip
