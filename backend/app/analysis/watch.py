r"""Watchers (NT2, ADR 0165): LP9's groups judged on every bar, and the firing's state machine.

**Verdicts.** A watcher's rule is LP9's ``ScreenFilters`` (``app.analysis.screen``): rows joined
by AND, OR, XOR, "at least k" or a weighted score (LK7) in each group, every group required, in
three-valued logic. :func:`verdicts`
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
* **Held for** :math:`k` bars (LK7, :func:`step`'s ``hold``): ``met`` is then "the rule was true on
  each of the last :math:`k` bars" (``expr_eval.held``), so an edge is the :math:`k`-th true bar in
  a row. The re-arm still counts the bars where the *rule* is false: one false bar inside a long
  state starts the :math:`k` again but does not arm a symbol that needs three;
* ``cooldown`` :math:`K`: no firing on the :math:`K` bars after one (their edges are swallowed).

A new or resumed watcher replays its tail with firing off: it takes the state history gives it,
and history never fires.

**An edge that does not fire** is *swallowed* (LK9): by the cooldown, or by a symbol that is not
armed. :func:`step` tells which on request (:class:`Swallowed`), and :func:`fell_short` names the
true runs that ended before "Held for".

**The tail.** A check reads the newest :func:`tail_bars` bars, not the whole history: twenty times
the rule's longest look-back (each indicator's warm-up plus its ``ago``, a field's bars), at least
500 and at most 5000. For a finite window (an SMA) the value on the last bar is exact; a recursive
one (an EMA, Wilder's ATR) has forgotten its seed to well under :math:`10^{-9}` of it after twenty
lengths. :data:`UNBOUNDED` lists the indicators whose value on the last bar depends on the whole
history however long the tail (a running sum, an anchor), refused by watchers; a test checks every
registry indicator against its full-history value on its defaults.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any, Literal, NamedTuple

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, Field

from app.analysis.conditions import Condition, evaluate, operand_series
from app.analysis.expr_eval import FLAGS, Compiled, Context, Values, reaches
from app.analysis.expr_eval import held as held_for
from app.analysis.screen import (
    FIELDS,
    REGIMES,
    Fields,
    condition,
    expressions,
    indicator_label,
    latched,
    operand,
)
from app.data.trading_calendar import calendar_for
from app.display import Kind, fmt
from app.indicators import expr
from app.indicators.catalog import get_spec
from app.indicators.registry import IndicatorSpec, ParamValue, resolve_params
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import (
    FilterGroup,
    FilterRow,
    Gate,
    Logic,
    ScreenFilters,
    ScreenOperand,
    ValueKind,
)
from app.models.symbols import SymbolInfo

Int8Array = npt.NDArray[np.int8]
TRUE, FALSE, UNDECIDED = 1, 0, -1
MIN_TAIL, MAX_TAIL, TAIL_LENGTHS = 500, 5000, 20
#: Scaled by the bars a year, measured on the bars read (``hv.bars_per_year``): on intraday bars a
#: check reads :data:`MAX_TAIL` of them for one, as an indicator alert does (ADR 0246, 0252).
YEARLY = frozenset({"hv", "rolling_sharpe"})

#: Indicators whose last value reads the whole history (OBV's and A/D's running sums,
#: an anchored VWAP's start before the tail): no tail gives the chart's value, so a watcher
#: refuses them.
UNBOUNDED: frozenset[str] = frozenset({"obv", "accdist", "avwap"})

WatchTrigger = Literal["rearm", "every"]


class Entered(BaseModel):
    """A state that a state machine entered (LK14), to go on from."""

    model_config = ConfigDict(extra="forbid")

    state: str
    at: int = Field(description="The bar it was entered on (UTC epoch seconds)")
    close: float = Field(description="That bar's close as it was read: a later adjustment shows")
    kept: dict[str, float | None] = Field(description="Its remembered values (null: undecided)")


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
    since: int | None = Field(
        default=None,
        description="A state machine's (LK14): the last bar at whose close it was in Idle, as far "
        "as the bars read go (null: none, or no machine)",
        exclude_if=lambda v: v is None,
    )
    entered: Entered | None = Field(
        default=None,
        description="A state machine's (LK14) that was not in Idle since: a state it entered half "
        "the bars of a check ago (null: it was, its state is not known, or no machine)",
        exclude_if=lambda v: v is None,
    )


class Swallowed(NamedTuple):
    """An edge that did not fire (module docstring)."""

    at: int
    cool: int  # the cooldown's bars left at it, itself included (0: it was not armed)
    false_run: int  # the false bars in a row before it


class RuleInputs(NamedTuple):
    """What a rule reads on a symbol's bars, each series computed once."""

    specs: list[IndicatorSpec]
    params: list[dict[str, ParamValue]]
    outputs: Sequence[Mapping[str, FloatArray]]  # its indicators', then the fields and expressions
    exprs: dict[str, Compiled]
    ctx: Context


#: An indicator on the bars, on its own longer interval when one is given.
Source = Callable[[str, Interval | None, Mapping[str, object]], Mapping[str, FloatArray]]


def rule_params(
    filters: ScreenFilters,
) -> tuple[list[IndicatorSpec], list[dict[str, ParamValue]]]:
    """The rule's indicators and the parameters of each, their defaults filled in."""
    specs = [get_spec(ind.id) for ind in filters.indicators]
    return specs, [
        dict(resolve_params(spec, ind.params))
        for spec, ind in zip(specs, filters.indicators, strict=True)
    ]


def rule_inputs(
    filters: ScreenFilters,
    frame: BarFrame,
    interval: Interval,
    info: SymbolInfo,
    source: Source,
    closes: npt.NDArray[np.int64],
    now: float,
    sector: int,
) -> RuleInputs:
    """``filters``' indicators, fields and expressions on ``frame`` (``closes``: when its bars
    close): the daily fields on daily bars, the price alone on any other."""

    def own(spec_id: str, params: Mapping[str, object]) -> Mapping[str, FloatArray]:
        return source(spec_id, None, params)

    specs, params = rule_params(filters)
    with np.errstate(all="ignore"):
        outputs = [
            source(ind.id, ind.interval, p)
            for ind, p in zip(filters.indicators, params, strict=True)
        ]
        base: Mapping[str, FloatArray] = (
            Fields(frame, own, closes.astype(np.float64), now, sector, info.has_volume)
            if interval == Interval.D1
            else {"price": frame.close.astype(np.float64)}
        )
    exprs = expressions(filters, interval)
    ctx = Context(frame, own, calendar_for(info))
    return RuleInputs(specs, params, [*outputs, Values(base, exprs, ctx)], exprs, ctx)


def tail_bars(lookback: int) -> int:
    """The bars a check reads for a rule whose longest look-back is ``lookback`` bars."""
    return min(MAX_TAIL, max(MIN_TAIL, TAIL_LENGTHS * max(lookback, 1)))


def computed(spec_id: str, params: Mapping[str, ParamValue]) -> tuple[str, ...]:
    """The indicators that one computes: itself, or those of the Expression indicator's formula."""
    text = params.get("expression")
    return (spec_id,) if text is None else expr.compiled(str(text)).indicators


def yearly(interval: Interval, read: Collection[str]) -> int:
    """The look-back whose tail is the longest there is, where one of the indicators ``read`` is
    :data:`YEARLY` (0: none is, or a year of ``interval``'s bars is in any tail)."""
    return MAX_TAIL // TAIL_LENGTHS if interval.is_intraday and YEARLY & {*read} else 0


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


def truths_of(v: Int8Array) -> FloatArray:
    """A verdict array as the expressions' truths (NaN: undecided)."""
    return np.where(v == UNDECIDED, np.nan, v)


def _verdicts_of(truths: FloatArray) -> Int8Array:
    return np.nan_to_num(truths, nan=UNDECIDED).astype(np.int8)


def _join(op: Logic | Gate, rows: list[Int8Array]) -> Int8Array:
    if isinstance(op, Gate):
        return _verdicts_of(reaches(">=", [truths_of(r) for r in rows], op.weights, op.threshold))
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
    groups_out: list[Int8Array] | None = None,
) -> Int8Array:
    """Every bar's verdict (module docstring); the fields are the last entry of ``outputs``.
    ``rows_out`` collects each row's own verdicts, in order (NT6's board), ``groups_out`` each
    group's (LK9's lanes)."""
    fields_at = len(outputs) - 1
    joined: list[Int8Array] = []
    for group in groups:
        rows: list[Int8Array] = []
        for r in group.rows:
            if r.until is not None:
                rows.append(_verdicts_of(latched(r, fields_at, frame, outputs)))
                continue
            c = condition(r, fields_at)
            row = evaluate([c], frame, outputs).astype(np.int8)
            row[~_decided(c, frame, outputs)] = UNDECIDED
            rows.append(row)
        if rows_out is not None:
            rows_out += rows
        joined.append(_join(group.join, rows))
    if groups_out is not None:
        groups_out += joined
    if not joined:
        return np.ones(len(frame), dtype=np.int8)
    return _join("and", joined)


def holding(v: Int8Array, bars: int) -> Int8Array:
    """Whether the rule's verdicts ``v`` were true on each of the last ``bars`` bars."""
    return v if bars == 1 else _verdicts_of(held_for(truths_of(v), bars))


def bars_short(v: Int8Array, bars: int) -> int | None:
    """The true bars a rule that is true now still needs to have held for ``bars`` (None: it is
    not true now, or it has)."""
    broken = np.flatnonzero(v != TRUE)
    run = len(v) - 1 - int(broken[-1]) if len(broken) else len(v)
    return bars - run if 0 < run < bars else None


def fell_short(v: Int8Array, bars: int) -> list[tuple[int, int]]:
    """The true runs of ``v`` that ended before ``bars``: (the first bar after it, its bars). Told
    on the bar that ended it, not on its first: bar ``t`` reads bars up to ``t`` only. A run that
    began while the rule still held (an undecided bar cut it) is no new edge: not told."""
    edges = np.diff(np.concatenate(([0], v == TRUE, [0])).astype(np.int8))
    runs = zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1), strict=True)
    h = holding(v, bars)
    decided = np.maximum.accumulate(np.where(h == UNDECIDED, -1, np.arange(len(h))))
    met = (decided >= 0) & (h[decided] == TRUE)  # as :func:`step` keeps it
    return [
        (int(end), int(end - at))
        for at, end in runs
        if end - at < bars and end < len(v) and not (at > 0 and met[at - 1])
    ]


def step(
    v: Sequence[int] | Int8Array,
    state: WatchState,
    *,
    hold: Sequence[int] | Int8Array | None = None,
    trigger: WatchTrigger,
    rearm_bars: int,
    cooldown: int,
    fire: bool = True,
    swallowed: list[Swallowed] | None = None,
) -> tuple[WatchState, list[int]]:
    """Run the state machine over the verdicts ``v`` (module docstring); the indices that fire
    (none with ``fire`` off: the state is still taken). ``hold``: :func:`holding` of the same bars
    (None: the rule fires on its first true bar, ``hold`` = ``v``). ``swallowed`` collects the
    edges that did not fire (LK9)."""
    met, armed, run, cool = state.met, state.armed, state.false_run, state.cool
    before = run  # the newest false bars in a row, kept through the true ones after them
    fired: list[int] = []
    for k, (x, h) in enumerate(zip(v, v if hold is None else hold, strict=True)):
        if x == UNDECIDED:
            cool = max(0, cool - 1)
            continue
        edge = h == TRUE and not met
        if h != UNDECIDED:  # an undecided bar inside the held ones: not known to have held yet
            met = bool(h == TRUE)
        run = 0 if x == TRUE else run + 1
        before = run or before
        if not armed and run >= rearm_bars:
            armed = True
        if edge and cool == 0 and (armed or trigger == "every"):
            if fire:
                fired.append(k)
            armed, cool = False, cooldown + 1
        elif edge and swallowed is not None:
            swallowed.append(Swallowed(k, cool, before))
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
        spec = specs[o.indicator]
        price = spec.overlay and f"{spec.id}.{o.output}" not in FLAGS
        return "price" if price else "number"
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


def until_text(r: FilterRow, number: Callable[[float], str]) -> str:
    """`` until > 35.00``: where a Schmitt trigger's row (LK7) stops holding."""
    if r.until is None:
        return ""
    return f" until {'>' if r.op == 'lt' else '<'} {number(r.until)}"


def gate_text(g: FilterGroup) -> str:
    """``at least 2 of 3``, ``score of at least 2.50`` (LK7)."""
    if g.op == "at_least":
        return f"at least {fmt(g.k, 'count')} of {fmt(len(g.rows), 'count')}"
    return f"score of at least {fmt(g.threshold, 'number')}"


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
        text = f"{side(r.left, r.right)} {OP_WORDS[r.op]} {side(r.right, r.left)}"
        return text + until_text(r, lambda v: number(v, r.left.field, kind(r.left)))

    def group(g: FilterGroup) -> str:
        rows = [row(r) for r in g.rows]
        if not isinstance(g.join, Gate):
            return f" {g.join.upper()} ".join(rows)
        if g.op == "score":
            rows = [f"{r} [{fmt(w, 'number')}]" for r, w in zip(rows, g.weights, strict=True)]
        return f"{gate_text(g)}: {', '.join(rows)}"

    return "; ".join(group(g) for g in filters.groups)
