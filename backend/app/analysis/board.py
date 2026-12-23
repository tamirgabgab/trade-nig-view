r"""The live board's distances (NT6, ADR 0169; LK8, ADR 0219): what each watcher row still needs
to fire, and how far it is.

No indicator of the rule is computed again: every value of a form's row is read from the arrays
the watcher's check (``app.data.alerts``) already computed for its verdicts, at the last closed
bar :math:`t`; an expression's sides are compiled on the same bars and read the same cached
indicators.

**A row** compares a left side :math:`a` with a right side :math:`b` (the threshold, as written).
Its *gap* :math:`g` is how far :math:`a` still has to move for the row to hold, positive while it
does not, :math:`\le 0` once it does (then :math:`-g` is the margin):

* ``a < b`` (``lt``; an expression's ``<`` and ``<=``): :math:`g = a - b`;
* ``a > b`` (``gt``; ``>`` and ``>=``): :math:`g = b - a`;
* ``a crosses above b``: true only on the bar it crosses. Below (:math:`a_t \le b_t`) the gap is
  :math:`g = b - a`, as ``gt``; crossed on :math:`t`, it holds; above without crossing on
  :math:`t` it must cross back first, and has no distance. ``crosses below`` mirrors it;
* ``eq``, ``in`` (a label: a sector, a regime) and a true/false expression that is not a
  comparison: no distance, only whether the row holds.

The gap is shown in the row's own units, and

* in **sigma**, :math:`d_\sigma = g / \sigma_t`, the gap's typical one-bar moves
  (``app.analysis.missing``: the root mean square of its last 60 changes), which compares rows of
  different units; none for a clock, a counter, a label or an age, whose steps are not a spread;
* in **ATR**, :math:`d_{ATR} = g / \mathrm{ATR}_{14,t}`, only when both sides are prices (an
  overlay, the price field, a price expression; a constant takes its other side's kind), with the
  registry's ``atr`` on the same bars;
* in **percent** of the threshold, :math:`d_\% = 100\,g / |b|` (none when :math:`b = 0`).

A side that is NaN at :math:`t` (at :math:`t-1` for a cross) leaves the row *undecided*: neither
held nor missed, and no distance.

A row with ``until`` (LK7), and ``schmitt(x, on, off)``, is measured against the threshold it now
waits for: its number while it does not hold, ``until`` once it does (the margin before it lets
go).

**An expression** that is an ``and``, ``or``, ``not``, ``at_least`` or a ``score`` against a
number is opened into its parts, each with its own value and distance, under the row (``depth``).
A sequence stays one condition and tells how far along it is (``note``): ``then`` the steps done
and the bars left for the next (or, with a range, the bars it can come in; a step whose ``while``
broke is not done), ``held`` the true bars so far, ``within`` the bars it still lasts.

**The watcher** needs every group, and each group its rows joined as LP9 and LK7 do. What it still
needs (``needed`` conditions, and ``deciding``, the farthest of them, whose distance is the
watcher's) is ``app.analysis.missing``'s :func:`~app.analysis.missing.need` on the whole tree.
Beside it, **N of M**: the form's rows that hold among all of them.

**The state** of a symbol in a watcher (:func:`state_of`, from NT2's ``WatchState``): ``fired``
when its last check fired (its newest edge), else ``cooling`` while an edge on the next bar
would still be swallowed by its cooldown (``cool > 0`` bars left), else ``met`` or ``not met``
(the last decided verdict). While a re-arming watcher is disarmed it "re-arms after
:math:`N - r` more false bars" (:math:`N` the watcher's re-arm bars, :math:`r` the false bars
in a row so far). ``no data`` before a check read its bars.

**Closest to firing** sorts by ``needed``, then by the distance in sigma (none after any number);
rows without data go last.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from functools import lru_cache
from typing import Literal, NamedTuple

import numpy as np
from pydantic import BaseModel, Field

from app.analysis.conditions import operand_series
from app.analysis.expr import Binary, Call, Name, Node, Num, Then, parse, text_of
from app.analysis.expr_eval import Compiled, compile_node
from app.analysis.missing import (
    UNKNOWN,
    Branch,
    Join,
    every,
    need,
    split,
    stepped,
    stepped_output,
    typical_move,
)
from app.analysis.screen import FIELDS, gated, operand
from app.analysis.watch import (
    Int8Array,
    RuleInputs,
    WatchState,
    gate_text,
    operand_kind,
    operand_label,
    until_text,
    value_text,
)
from app.display import Kind, fmt, plural
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import (
    FilterGroup,
    FilterRow,
    Gate,
    ScreenFilters,
    ScreenOperand,
)

Direction = Literal["below", "above"]
State = Literal["met", "not_met", "fired", "cooling", "no_data", "paused"]
#: An expression's comparisons read as a direction (``==`` and ``!=`` have none).
EXPR_OPS: dict[str, Direction] = {"<": "below", "<=": "below", ">": "above", ">=": "above"}
ROW_OPS: dict[str, Direction] = {"lt": "below", "gt": "above"}
CROSSES: dict[str, Direction] = {"crosses_above": "above", "crosses_below": "below"}


class BoardCondition(BaseModel):
    """One row of a watcher's rule at the last closed bar, or a part of a row's expression."""

    group: int = Field(description="The row's group (0-based)")
    depth: int = Field(default=0, description="0: a row; more: a part of the expression above it")
    label: str = Field(description="The condition as written, without its values")
    left: float | None = Field(default=None, description="The left side's value (NaN: none)")
    right: float | None = Field(default=None, description="The right side's value (the threshold)")
    kind: Kind = Field(default="number", description="How the values are written")
    met: bool | None = Field(description="Holds (true), misses (false) or undecided (null)")
    gap: float | None = Field(
        default=None, description="How far it is from holding, in its own units (<= 0: it holds)"
    )
    sigma: float | None = Field(
        default=None, description="The gap in its own typical one-bar moves (60 bars)"
    )
    pct: float | None = Field(default=None, description="The gap in % of the threshold")
    atr: float | None = Field(default=None, description="The gap in ATR 14 (prices only)")
    note: str | None = Field(
        default=None, description="Why it has no distance, or how far along a sequence is"
    )
    value_text: str | None = Field(
        default=None, description="The left side's value as a name (a sector, a regime)"
    )


class BoardGroup(BaseModel):
    """How a group joins its rows, and where it stands."""

    label: str = Field(description="`all of`, `any of`, `at least 2 of 3`, `score of at least 2`")
    met: bool | None
    score: float | None = Field(
        default=None, description="at_least: the rows that hold; score: their weights' sum"
    )
    kind: Kind = Field(default="count", description="How the score is written")


class BoardRule(BaseModel):
    """A watcher's rule on one symbol at the last closed bar."""

    conditions: list[BoardCondition] = Field(default_factory=list[BoardCondition])
    groups: list[BoardGroup] = Field(default_factory=list[BoardGroup])
    met: int | None = Field(default=None, description="Rows that hold (N of M)")
    total: int | None = Field(default=None, description="Rows (M)")
    needed: int | None = Field(
        default=None,
        description="The fewest conditions that still have to turn (0: the rule holds; null: "
        "none are read, or it can never hold)",
    )
    deciding: int | None = Field(
        default=None,
        description="The farthest of those needed: the condition that blocks the firing",
    )


class Distance(NamedTuple):
    gap: float | None = None
    sigma: float | None = None
    pct: float | None = None
    atr: float | None = None
    note: str | None = None


def gap(direction: Direction, a: float, b: float) -> float:
    """How far ``a`` still has to move to be ``direction`` of ``b`` (module docstring)."""
    return a - b if direction == "below" else b - a


def _number(x: float) -> float | None:
    return float(x) if np.isfinite(x) else None


def measure(
    direction: Direction,
    a: float,
    b: float,
    *,
    held: bool | None,
    move: float | None,
    atr: float | None,
    cross: bool = False,
) -> Distance:
    """One row's distance (module docstring); ``move``: its typical move, None when it has none;
    ``atr``: None when not both sides are prices."""
    if held is None or not (np.isfinite(a) and np.isfinite(b)):
        return Distance()
    g = gap(direction, a, b)
    if cross and not held and g < 0:
        return Distance(note="must cross back first")
    return Distance(
        g,
        None if move is None else g / move,
        100 * g / abs(b) if b != 0 else None,
        g / atr if atr is not None and np.isfinite(atr) and atr > 0 else None,
    )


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


class Series(NamedTuple):
    """A condition on every bar of the frame (LK9's lanes; the board reads the last)."""

    truths: FloatArray  # 1, 0 or NaN (undecided)
    left: FloatArray | None  # the sides' values (None: a constant, a name or a gate)
    right: FloatArray | None


def row_sides(
    r: FilterRow,
    filters: ScreenFilters,
    inputs: RuleInputs,
    *,
    decimals: int | None,
    sectors: Sequence[str],
) -> tuple[tuple[str, Kind], tuple[str, Kind]]:
    """The two sides of a form's row ``left op right`` as written, and the kind of each one's
    values: a constant is of its other side's (a price in the symbol's tick, a sector's name)."""
    assert r.right is not None  # noqa: S101 - a row with an ``op``
    left = operand_kind(r.left, inputs.specs, inputs.exprs)
    right = operand_kind(r.right, inputs.specs, inputs.exprs)
    if r.right.value is not None:
        right = left
    if r.left.value is not None:
        left = right

    def side(o: ScreenOperand, field: str | None, k: Kind) -> str:
        if o.value is None and o.values is None:
            return operand_label(o, filters, inputs.specs, inputs.params)
        texts = [
            value_text(v, field, k, decimals=decimals, sectors=sectors)
            for v in o.values or [o.value or 0.0]
        ]
        return texts[0] if o.values is None else "{" + ", ".join(texts) + "}"

    return (side(r.left, r.right.field, left), left), (side(r.right, r.left.field, right), right)


@lru_cache(maxsize=512)
def compiled_part(
    node: Node, interval: Interval, remembered: tuple[tuple[str, bool], ...] = ()
) -> Compiled:
    """An expression's part, compiled once (its indicators are read off the check's cache).
    ``remembered``: what a state machine's condition may read (LK14)."""
    return compile_node(node, interval, dict(remembered))


def read_rule(
    filters: ScreenFilters,
    inputs: RuleInputs,
    frame: BarFrame,
    interval: Interval,
    held: Sequence[Int8Array],
    *,
    atr: Callable[[], float | None],
    decimals: int | None = None,
    sectors: Sequence[str] = (),
    keep: Callable[[Series], None] | None = None,
    remembered: Mapping[str, bool] | None = None,
) -> BoardRule:
    """The rule at the last bar of ``frame``, its bars of ``interval`` (an expression's parts are
    compiled for it). ``held``: each row's verdicts as the check judged them; ``atr()``: ATR 14 at
    the bar, read only when a row needs it. A constant is written as its other side's value (a
    sector's name, a price in the ``decimals`` tick). ``keep`` is given each condition's series,
    in the conditions' order. ``remembered``: a state machine's names (LK14)."""
    if not filters.groups:
        return BoardRule()
    names = tuple((remembered or {}).items())
    reader = _Reader(filters, inputs, frame, interval, atr, decimals, sectors, keep, names)
    verdicts = iter(held)
    groups: list[BoardGroup] = []
    branches: list[Branch] = []
    met = total = 0
    for g, group in enumerate(filters.groups):
        rows = [reader.row(g, r, next(verdicts), group.op == "score") for r in group.rows]
        join, label = group_join(group)
        verdict = _verdict(join, rows)
        groups.append(BoardGroup(
            label=label, met=verdict,
            score=_total(rows, group.weights) if group.op in ("at_least", "score") else None,
            kind="number" if group.op == "score" else "count",
        ))  # fmt: skip
        branches.append(Branch(verdict, None, join=join, parts=tuple(rows)))
        met += sum(1 for r in rows if r.met)
        total += len(rows)
    both = every(len(branches))
    needs = need(Branch(_verdict(both, branches), None, join=both, parts=tuple(branches)))
    at = None if needs is None else needs.at
    if at is not None and at in reader.crossed:  # it blocks by holding, on this bar only
        note = Distance(note="clears on the next bar")
        reader.out[at] = reader.out[at].model_copy(update=note._asdict())
    return BoardRule(
        conditions=reader.out,
        groups=groups,
        met=met,
        total=total,
        needed=0 if needs is None else None if math.isinf(needs.turns) else int(needs.turns),
        deciding=None if needs is None else needs.at,
    )


def group_join(group: FilterGroup) -> tuple[Join, str]:
    if isinstance(group.join, Gate):
        return Join(">=", group.join), gate_text(group)
    if group.op == "or":
        return Join(">=", Gate(1, group.weights)), "any of"
    if group.op == "xor":
        return Join("xor", Gate(1, group.weights)), "an odd number of"
    return every(len(group.rows)), "all of"


def _total(parts: Sequence[Branch], weights: Sequence[float]) -> float | None:
    """The weights of those that hold (None: one is undecided, so the sum is not known)."""
    if any(p.met is None for p in parts):
        return None
    return float(sum(w for p, w in zip(parts, weights, strict=True) if p.met))


def _verdict(join: Join, parts: Sequence[Branch]) -> bool | None:
    held = [p.met for p in parts]
    if join.op == "xor":
        return None if None in held else held.count(True) % 2 == 1
    return gated(join.gate, held, join.op)


class _Reader:
    """Reads a rule's rows into the board's flat list, each expression's parts after it."""

    def __init__(
        self,
        filters: ScreenFilters,
        inputs: RuleInputs,
        frame: BarFrame,
        interval: Interval,
        atr: Callable[[], float | None],
        decimals: int | None,
        sectors: Sequence[str],
        keep: Callable[[Series], None] | None,
        remembered: tuple[tuple[str, bool], ...],
    ) -> None:
        self.remembered = remembered
        self.filters, self.frame, self.interval = filters, frame, interval
        self.inputs, self.outputs, self.ctx = inputs, inputs.outputs, inputs.ctx
        self.atr, self.decimals, self.sectors = atr, decimals, sectors
        self.keep = keep
        self.out: list[BoardCondition] = []
        self.crossed: set[int] = set()

    def read(self, node: Node) -> tuple[FloatArray, bool]:
        """A part of an expression on every bar, and whether its values are prices."""
        compiled = compiled_part(node, self.interval, self.remembered)
        return compiled(self.ctx), compiled.price

    def add(self, c: BoardCondition, *, crossed: bool = False) -> Branch:
        """A leaf; one that ``crossed`` on this bar stops holding on the next by itself."""
        at = len(self.out)
        self.out.append(c)
        if crossed:
            self.crossed.add(at)
        far = UNKNOWN if c.sigma is None or crossed else abs(c.sigma)
        return Branch(c.met, at, far)

    def distance(
        self,
        direction: Direction,
        a: FloatArray,
        b: FloatArray,
        met: bool | None,
        *,
        prices: bool,
        steps: bool,
        cross: bool = False,
    ) -> Distance:
        x, y = float(a[-1]), float(b[-1])
        move = None if steps else typical_move(a - b, max(abs(x), abs(y)))
        atr = self.atr() if prices else None
        return measure(direction, x, y, held=met, move=move, atr=atr, cross=cross)

    # ------------------------------------------------------------------------- a form's row

    def row(self, g: int, r: FilterRow, held: Int8Array, weighted: bool) -> Branch:
        weight = f" [{fmt(1 if r.weight is None else r.weight, 'number')}]" if weighted else ""
        if r.op is None or r.right is None:  # one true/false expression
            text = r.left.expr or ""
            return self.expression(g, 0, parse(text), text + weight)
        met = None if held[-1] < 0 else bool(held[-1])
        truths = np.where(held < 0, np.nan, held)

        def series(o: ScreenOperand) -> FloatArray:
            return operand_series(operand(o, len(self.outputs) - 1), self.frame, self.outputs)

        (left_text, left_kind), (right_text, right_kind) = row_sides(
            r, self.filters, self.inputs, decimals=self.decimals, sectors=self.sectors
        )
        kind: Kind = left_kind if left_kind == right_kind else "number"
        label = f"{left_text} {ROW_WORDS[r.op]} {right_text}"
        a = series(r.left)
        if r.right.values is not None or r.op == "eq":
            named = r.left.field in ("regime", "sector")
            if self.keep is not None:
                self.keep(Series(truths, None if named else a, None))
            shown = self.written(float(a[-1]), r.left.field, kind) if named else None
            return self.add(BoardCondition(group=g, label=label + weight, left=_number(a[-1]),
                                           kind=kind, met=met, value_text=shown))  # fmt: skip
        b = series(r.right)
        if self.keep is not None:
            left = None if r.left.value is not None else a
            self.keep(Series(truths, left, None if r.right.value is not None else b))
        if r.until is not None:
            label += until_text(r, lambda v: self.written(v, r.left.field, kind))
            b = np.full(len(a), r.until) if met else b
        cross = r.op in CROSSES
        d = self.distance(
            CROSSES[r.op] if cross else ROW_OPS[r.op], a, b, met,
            prices=left_kind == "price" and right_kind == "price",
            steps=self.steps(r.left, r.right), cross=cross,
        )  # fmt: skip
        return self.add(
            BoardCondition(group=g, label=label + weight, left=_number(a[-1]),
                           right=_number(b[-1]), kind=kind, met=met, **d._asdict()),
            crossed=cross and met is True,
        )  # fmt: skip

    def written(self, v: float, field: str | None, k: Kind) -> str:
        return value_text(v, field, k, decimals=self.decimals, sectors=self.sectors)

    def steps(self, *sides: ScreenOperand) -> bool:
        """A flag or a clock is on a side, or neither side moves on every bar: a number, or an
        indicator on a longer interval."""

        def flag(o: ScreenOperand) -> bool:
            if o.field is not None:
                return FIELDS[o.field].kind in ("label", "days")
            if o.indicator is not None and o.output is not None:
                return stepped_output(self.filters.indicators[o.indicator].id, o.output)
            return o.expr is not None and stepped(parse(o.expr))

        def still(o: ScreenOperand) -> bool:
            of = None if o.indicator is None else self.filters.indicators[o.indicator]
            return o.value is not None or (of is not None and of.interval is not None)

        return any(flag(o) for o in sides) or all(still(o) for o in sides)

    # ------------------------------------------------------------------------ an expression

    def expression(self, g: int, depth: int, node: Node, label: str) -> Branch:
        """``node`` and, when it is a gate, its parts under it."""
        found = split(node)
        if found is None:
            return self.leaf(g, depth, node, label)
        join, nodes = found
        scored = isinstance(node, Binary)
        weights = join.gate.weights
        at, head = len(self.out), BoardCondition(group=g, depth=depth, label=label, met=None)
        self.out.append(head)
        if self.keep is not None:
            total = self.read(node.b if isinstance(node.a, Num) else node.a)[0] if scored else None
            self.keep(Series(self.read(node)[0], total, None))
        parts: list[Branch] = []
        for part, w in zip(nodes, weights, strict=True):
            inner = _gate_label(part) or text_of(part)
            inner += f" [{fmt(w, 'number')}]" if scored else ""
            parts.append(self.expression(g, depth + 1, part, inner))
        head.met = _verdict(join, parts)
        if scored or isinstance(node, Call):  # a sum against its number
            head.left = _total(parts, weights)
            head.right, head.kind = join.gate.threshold, "number" if scored else "count"
        return Branch(head.met, at, join=join, parts=tuple(parts))

    def leaf(self, g: int, depth: int, node: Node, label: str) -> Branch:
        truths = self.read(node)[0]
        met = None if np.isnan(truths[-1]) else bool(truths[-1] == 1)
        cross = False
        match node:
            case Binary(op=op, a=left, b=right) if op in EXPR_OPS:
                direction = EXPR_OPS[op]
            case Call(name="cross_above" | "cross_below" as name, args=(left, right)):
                direction, cross = CROSSES[name.replace("cross", "crosses")], True
            case Call(name="schmitt", args=(left, Num() as on, Num() as off, *_)):
                direction = "below" if on.value < off.value else "above"
                right = off if met else on
            case _:
                if self.keep is not None:
                    self.keep(Series(truths, None, None))
                note = _progress(node, met, lambda n: self.read(n)[0])
                edge = isinstance(node, Call) and node.name in ("rose", "fell")
                return self.add(
                    BoardCondition(group=g, depth=depth, label=label, met=met, note=note),
                    crossed=edge and met is True,
                )
        (a, a_price), (b, b_price) = self.read(left), self.read(right)
        if self.keep is not None:
            own = None if isinstance(left, Num) else a
            self.keep(Series(truths, own, None if isinstance(right, Num) else b))
        prices = (a_price or isinstance(left, Num)) and (b_price or isinstance(right, Num))
        prices = prices and (a_price or b_price)
        d = self.distance(
            direction, a, b, met,
            prices=prices, steps=stepped(left) or stepped(right), cross=cross,
        )  # fmt: skip
        kind: Kind = "price" if prices else "number"
        if all(isinstance(x, Num) or (isinstance(x, Name) and x.name == "volume")
               for x in (left, right)):  # fmt: skip
            kind = "volume"
        return self.add(
            BoardCondition(group=g, depth=depth, label=label, left=_number(a[-1]),
                           right=_number(b[-1]), kind=kind, met=met,
                           **d._asdict()),
            crossed=cross and met is True,
        )  # fmt: skip


def _gate_label(node: Node) -> str | None:
    """A gate's own words, its parts being listed under it (None: not a gate)."""
    found = split(node)
    if found is None:
        return None
    join, parts = found
    k = join.gate.threshold
    if isinstance(node, Binary):
        return f"score {join.op} {fmt(k, 'number')}"
    if isinstance(node, Call):
        return f"at least {fmt(k, 'count')} of {fmt(len(parts), 'count')}"
    if join.op == "<":
        return "not"
    return "any of" if k == 1 else "all of"


def _bars_ago(truths: FloatArray) -> float:
    """Bars since the last true one (infinite: none)."""
    seen = np.flatnonzero(truths == 1)
    return len(truths) - 1 - int(seen[-1]) if len(seen) else math.inf


def _progress(node: Node, met: bool | None, series: Callable[[Node], FloatArray]) -> str | None:
    """How far along a sequence is (module docstring); None: nothing to tell."""
    match node:
        case Then() if met is False:
            done, soonest, left = _steps_done(node, series)
            text = f"{fmt(done, 'count')} of {plural(_step_count(node), 'step')}"
            if soonest > 1:
                span = "" if soonest == left else f"{fmt(soonest, 'count')} to "
                return f"{text}, the next in {span}{plural(left, 'bar')}"
            return f"{text}, {plural(left, 'bar')} left" if left else text
        case Call(name="held", args=(c, Num(value=n))) if met is False:
            broken = _bars_ago(1.0 - (series(c) == 1))
            run = 0 if math.isinf(broken) else int(broken)
            return f"{fmt(run, 'count')} of {plural(int(n), 'bar')}"
        case Call(name="within", args=(c, Num(value=n))) if met is not None:
            if not met:
                return f"not in the last {plural(int(n), 'bar')}"
            return f"lasts {plural(int(n - 1 - _bars_ago(series(c))), 'more bar')}"
        case _:
            return None


def _step_count(node: Node) -> int:
    return 1 + _step_count(node.a) if isinstance(node, Then) else 1


def _steps_done(node: Node, series: Callable[[Node], FloatArray]) -> tuple[int, int, int]:
    """The steps of a sequence that stand, and the first and the last bar after this one on which
    the next can come (0: none stands): with the steps before it done ``j < n`` bars ago, from
    ``least - j`` to ``n - j`` bars on, the guard having held since. Done more than once, it is
    the first stretch of bars without a gap."""
    if not isinstance(node, Then) or not isinstance(node.n, Num):
        return 0, 0, 0
    n, least = int(node.n.value), int(node.least.value) if isinstance(node.least, Num) else 1
    ago = np.flatnonzero(series(node.a)[::-1][:n] == 1)  # the nearest first
    if node.guard is not None:
        ago = ago[ago < _bars_ago(1.0 - (series(node.guard) == 1))]
    if len(ago):
        gaps = np.flatnonzero(np.diff(ago) > n - least + 1)
        nearest = ago[gaps[-1] + 1] if len(gaps) else ago[0]
        return _step_count(node.a), max(least - int(ago[-1]), 1), n - int(nearest)
    return _steps_done(node.a, series)


ROW_WORDS = {
    "lt": "<", "gt": ">", "crosses_above": "crosses above", "crosses_below": "crosses below",
    "eq": "=", "in": "in",
}  # fmt: skip
