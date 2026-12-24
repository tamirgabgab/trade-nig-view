r"""The phase plane (LK10, ADR 0227): two numbers a rule reads against each other, and the region of
the plane where the rule is true.

**An axis is a quantity** (:class:`Quantity`): a number a condition of the rule compares.

* ``rsi(14) < 40``: the quantity is ``rsi(14)``, and 40 is a line across its axis
  (``adx(14)`` and ``adx(14).adx``, ``Price`` and ``close``: a number with the same value on every
  bar is one quantity, however it is written);
* ``close > sma(200)``: both sides move, so the quantity is the gap between them and the line is
  0, which is right on every bar. A price or a volume is a gap in percent of the right side,
  :math:`100\,(a / b - 1)` (when :math:`b > 0` on all the bars shown), any other
  :math:`a - b`. Both have the sign of :math:`a - b`, so the comparison is the same.

A rule that compares one quantity only gets its change over :data:`CHANGE_BARS` bars as the
second one (the plane of a state and its own speed, as in control).

**The region** answers: the bars before the last one being what they were, and every other
condition being as it is on the last bar, for which values :math:`(x, y)` of the two quantities on
the last bar would the rule be true? It is the rule itself read on a grid: a condition that
compares an axis (:func:`placed`) is compiled by the expression language on bars that hold the
grid's values, the others keep their verdict of the last bar, and the gates join them as the check
does (``expr_eval.reaches``). So the last bar's own point is in the region exactly when the rule is
true on it.

* The lines (40, 0) are lines of the grid, so an edge is exact. A condition that joins the axes in
  another way (``adx(14) > rsi(14)``) is drawn on :data:`STEPS` steps an axis.
* A number beside an axis that is not one itself (``sma(200)`` when the axis is ``close``) stands
  at its value on the last bar, and is told (``fixed``).
* A **cross** is true only on the bar it happens: it is ``a > b`` when the bar before was on the
  other side, else it cannot be true on this bar and stays as it is.
* So is ``rose(c)``: it is ``c`` when ``c`` was false on the bar before (``fell(c)``: ``not c``
  when it was true).
* A **Schmitt trigger** (``schmitt``, a row's ``until``) is true past the one threshold and false
  past the other; between them it is what it was before, undecided when that is not known.
* What looks back in another way (``then``, ``within``, ``held``) stays as it is.

**What is held** is listed with its verdict, and *blocks* when the region is empty and the other
verdict of this condition alone would open it.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from itertools import count
from typing import NamedTuple

import numpy as np

from app.analysis.board import compiled_part, group_join, read_rule
from app.analysis.conditions import operand_series
from app.analysis.expr import (
    Binary,
    Call,
    ExpressionError,
    Name,
    Node,
    Num,
    Unary,
    parse,
    text_of,
)
from app.analysis.expr_eval import (
    BARS_SINCE,
    ELEMENTWISE,
    MIRROR,
    Compiled,
    Context,
    compile_node,
    lag,
    reaches,
    schmitt,
)
from app.analysis.missing import OPPOSITE, Join, every, split
from app.analysis.screen import operand
from app.analysis.watch import Int8Array, RuleInputs, operand_kind, operand_label, verdicts
from app.display import Kind
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import FilterRow, Gate, ScreenFilters, ScreenOperand

#: The bars of a quantity's own change, the second axis of a rule that compares one.
CHANGE_BARS = 5
#: The grid's steps an axis, where an edge is not a line across one.
STEPS = 160
#: Room around the points and the lines, a share of their span.
PAD = 0.06
#: The functions of numbers on one bar (the language's others look back or read a condition).
ON_ONE_BAR = frozenset({*ELEMENTWISE, "min", "max", "clip"})
#: The grid's values, as the language reads them.
ACROSS, UP = Name("open", 0), Name("high", 0)
ROW_OPS = {"lt": "<", "gt": ">", "crosses_below": "<", "crosses_above": ">"}
#: What a number that reads nothing is worked out on.
ONE_BAR = Context(BarFrame.from_columns([0], [0.0], [0.0], [0.0], [0.0]), lambda _id, _raw: {})


class Quantity(NamedTuple):
    """A number a rule compares, on the bars shown."""

    key: str  # its canonical text: the same number is one quantity in every condition
    label: str
    kind: Kind
    values: FloatArray


class Leaf(NamedTuple):
    """A condition of the rule on the last bar."""

    label: str
    met: float  # 1, 0 or NaN (undecided)
    #: What it compares there, as written and as a gap against 0 (none: it is held as it is).
    forms: tuple[Binary, ...] = ()
    off: Binary | None = None  # false only here: where neither holds it is undecided


#: The rule: a condition's place in the list, or its parts and how they join.
Tree = int | tuple[Join, tuple["Tree", ...]]
#: A number's value on the last bar, and how it is written.
Now = Callable[[Node], tuple[float, Kind]]


class Rule(NamedTuple):
    tree: Tree | None  # none: two numbers alone
    leaves: list[Leaf]
    quantities: list[Quantity]
    met: FloatArray  # its verdict on the bars shown: 1, 0 or NaN
    now: Now


class Rect(NamedTuple):
    x0: float
    x1: float
    y0: float
    y1: float


class Axis(NamedTuple):
    lo: float
    hi: float
    lines: list[float]  # the thresholds across it


class Region(NamedTuple):
    """Where the rule is true (module docstring)."""

    x: Axis
    y: Axis
    rects: list[Rect]
    held: list[tuple[Leaf, bool]]  # the conditions held as they are, and whether each blocks
    fixed: dict[str, tuple[float, Kind]]  # the other numbers of the conditions on the axes


class Reader:
    """Numbers and conditions on a symbol's bars, up to the last one of ``window``."""

    def __init__(self, ctx: Context, interval: Interval, window: slice) -> None:
        self.ctx, self.interval, self.window = ctx, interval, window
        self.at = window.stop - 1
        self.leaves: list[Leaf] = []
        self.quantities: dict[str, Quantity] = {}
        self.whole: dict[str, FloatArray] = {}  # their values on every bar
        self.forms: dict[str, tuple[FloatArray, Kind]] = {}  # a form's operands, by their label
        self.seen: dict[bytes, Node] = {}  # the first way each series of values was written

    # ---------------------------------------------------------------------------- the numbers

    def series(self, node: Node) -> tuple[FloatArray, Kind]:
        """A number on every bar, and how it is written."""
        if isinstance(node, Name) and node.name in self.forms:
            return self.forms[node.name]
        compiled = compiled_part(node, self.interval)
        volume = isinstance(node, Name) and node.name == "volume"
        return compiled(self.ctx), "price" if compiled.price else "volume" if volume else "number"

    def now(self, node: Node) -> tuple[float, Kind]:
        values, kind = self.series(node)
        return float(values[self.at]), kind

    def settled(self, node: Node) -> Node:
        """``node`` with each number in it as it was first written (module docstring): the same
        numbers have the same text. One with no value yet is known by its own text alone."""
        if parts := parts_of(node):
            return rebuilt(node, [self.settled(p) for p in parts])
        if isinstance(node, Num):
            return node
        values, _ = self.series(node)
        if not np.isfinite(values).any():
            return node
        return self.seen.setdefault(
            np.where(np.isnan(values), np.nan, values + 0.0).tobytes(), node
        )

    def add(self, key: str, label: str, kind: Kind, values: FloatArray) -> Quantity:
        self.whole[key] = values
        got = Quantity(key, label, kind, values[self.window].copy())
        return self.quantities.setdefault(key, got)

    def number(self, node: Node) -> Quantity:
        values, kind = self.series(node)
        text = text_of(self.settled(node))
        return self.add(text, text, kind, values)

    def with_change(self) -> list[Quantity]:
        """The quantities; one alone with its own change (module docstring)."""
        found = list(self.quantities.values())
        if len(found) == 1:
            (one,) = found
            n = CHANGE_BARS
            whole = self.whole[one.key]
            label = f"{one.label}: {n}-bar change"
            change = whole - lag(whole, n)
            found.append(self.add(f"change({one.key}, {n})", label, one.kind, change))
        return found

    # ------------------------------------------------------------------------- the conditions

    def row(self, r: FilterRow, label: str, held: Int8Array, operand_of: _Operand) -> Tree:
        if r.op is None or r.right is None:  # one true/false expression
            return self.expression(parse(r.left.expr or ""), label)
        met = np.nan if held[self.at] < 0 else float(held[self.at])
        a, b = operand_of(r.left), operand_of(r.right)
        if r.op not in ROW_OPS or a is None or b is None:
            return self.leaf(label, met)
        if r.until is not None and isinstance(b, Num):
            return self.latched(label, met, a, b.value, r.until, BARS_SINCE)
        return self.compared(label, met, ROW_OPS[r.op], a, b, cross=r.op.startswith("crosses"))

    def expression(self, node: Node, label: str) -> Tree:
        found = split(node)
        if found is not None:
            join, parts = found
            return join, tuple(self.expression(p, text_of(p)) for p in parts)
        met = float(compiled_part(node, self.interval)(self.ctx)[self.at])
        match node:
            case Binary(op=op, a=a, b=b) if op in OPPOSITE:
                return self.compared(label, met, op, a, b)
            case Call(name="cross_above" | "cross_below" as name, args=(a, b)):
                op = ">" if name == "cross_above" else "<"
                return self.compared(label, met, op, a, b, cross=True)
            case Call(name="rose" | "fell" as name, args=(c,)):
                return self.edge(label, met, c, up=name == "rose")
            case Call(name="schmitt", args=(a, Num(value=on), Num(value=off), *more)):
                n = more[0].value if more and isinstance(more[0], Num) else BARS_SINCE
                return self.latched(label, met, a, on, off, int(n))
            case _:
                return self.leaf(label, met)

    def edge(self, label: str, met: float, c: Node, *, up: bool) -> Tree:
        """``c`` turning true (``up``) or false on this bar: it can from the other side only."""
        kept = len(self.leaves)
        tree = self.expression(c, label if up else text_of(c))
        if compiled_part(c, self.interval)(self.ctx)[self.at - 1] == (0 if up else 1):
            return tree if up else (Join("<", Gate(1, (1.0,))), (tree,))
        del self.leaves[kept:]  # its numbers stay, as axes to pick
        return self.leaf(label, met)

    def leaf(self, label: str, met: float, *forms: Binary, off: Binary | None = None) -> int:
        self.leaves.append(Leaf(label, met, forms, off))
        return len(self.leaves) - 1

    def compared(
        self, label: str, met: float, op: str, a: Node, b: Node, *, cross: bool = False
    ) -> int:
        """``a op b``; a ``cross``: on the bar it happens (module docstring)."""
        if isinstance(a, Num) and isinstance(b, Num):
            return self.leaf(label, met)
        (x, x_kind), (y, y_kind) = self.series(a), self.series(b)
        if isinstance(a, Num) or isinstance(b, Num):
            self.number(b if isinstance(a, Num) else a)
            forms = (Binary(op, self.settled(a), self.settled(b), 0),)
        else:
            a, b = self.settled(a), self.settled(b)
            shown = y[self.window]
            if {x_kind, y_kind} & {"price", "volume"} and (shown[np.isfinite(shown)] > 0).all():
                gap = Binary("*", Num(100, 0),
                             Binary("-", Binary("/", a, b, 0), Num(1, 0), 0), 0)  # fmt: skip
                self.add(text_of(gap), f"{text_of(a)} vs {text_of(b)}", "percent",
                         100 * (x / y - 1))  # fmt: skip
            else:
                gap = Binary("-", a, b, 0)
                kind = x_kind if x_kind == y_kind else "number"
                self.add(text_of(gap), text_of(gap), kind, x - y)
            forms = (Binary(op, a, b, 0), Binary(op, gap, Num(0, 0), 0))
        if cross:  # it can happen only from the other side (the window has two bars or more)
            before = x[self.at - 1] - y[self.at - 1]
            if not (before <= 0 if op == ">" else before >= 0):
                return self.leaf(label, met)
        return self.leaf(label, met, *forms)

    def latched(self, label: str, met: float, side: Node, on: float, off: float, bars: int) -> int:
        """A Schmitt trigger: true past ``on``, until past ``off``."""
        x = self.series(side)[0][: self.at + 1].copy()
        self.number(side)
        side = self.settled(side)
        op = "<" if on < off else ">"
        lit = Binary(op, side, Num(on, 0), 0)
        x[-1] = (on + off) / 2
        before = schmitt(x, on, off, bars)[-1]  # what it is anywhere in its band
        if before == 1:
            lit = Binary(f"{op}=", side, Num(off, 0), 0)
        dark = Binary(MIRROR[op], side, Num(off, 0), 0) if np.isnan(before) else None
        return self.leaf(label, met, lit, off=dark)


#: A form's operand as a number of the language (None: a name, a set of values).
_Operand = Callable[[ScreenOperand], Node | None]


def read(
    filters: ScreenFilters,
    inputs: RuleInputs,
    frame: BarFrame,
    interval: Interval,
    window: slice,
    *,
    sectors: Sequence[str] = (),
) -> Rule:
    """The rule on the bars of ``window``; the last of them is the bar the plane stands at.
    ``interval``: the one its expressions are compiled for."""
    reader = Reader(inputs.ctx, interval, window)
    fields_at = len(inputs.outputs) - 1
    names: dict[str, object] = {}  # the indicator that each name stands for

    def number(o: ScreenOperand) -> Node | None:
        if o.expr is not None:
            return parse(o.expr)
        if o.value is not None:
            return Num(o.value, 0)
        if o.values is not None or o.field in ("regime", "sector"):
            return None
        label = named = operand_label(o, filters, inputs.specs, inputs.params)
        values = operand_series(operand(o, fields_at), frame, inputs.outputs)
        n = o.indicator
        own = None if n is None else (filters.indicators[n].interval, inputs.params[n])
        # An RSI of the close and one of the high have the same name.
        for k in count(2):
            if names.setdefault(named, own) == own:
                break
            named = f"{label} ({k})"
        reader.forms[named] = values, operand_kind(o, inputs.specs, inputs.exprs)
        return Name(named, 0)

    rows: list[Int8Array] = []
    with np.errstate(all="ignore"):
        v = verdicts(filters.groups, frame, inputs.outputs, rows)
        written = read_rule(
            filters, inputs, frame, interval, rows, atr=lambda: None, sectors=sectors
        ).conditions
        labelled = zip((c.label for c in written if c.depth == 0), rows, strict=True)
        groups = tuple(
            (group_join(g)[0], tuple(reader.row(r, *next(labelled), number) for r in g.rows))
            for g in filters.groups
        )
    met = np.where(v < 0, np.nan, v)[window]
    tree = (every(len(groups)), groups)
    return Rule(tree, reader.leaves, reader.with_change(), met, reader.now)


def pair(
    x: str, y: str, condition: str | None, ctx: Context, interval: Interval, window: slice
) -> Rule:
    """Two numbers of the language against each other, and a true/false text for the region."""
    reader = Reader(ctx, interval, window)
    with np.errstate(all="ignore"):
        axes = [reader.number(parse(x)), reader.number(parse(y))]
        if condition is None:
            return Rule(None, [], axes, np.full(len(axes[0].values), np.nan), reader.now)
        node = parse(condition)
        tree = reader.expression(node, condition)
        met = compiled_part(node, interval)(ctx)[window]
    return Rule(tree, reader.leaves, axes, met, reader.now)


# ------------------------------------------------------------------------------------ the region


def parts_of(node: Node) -> tuple[Node, ...]:
    """The numbers a function of one bar joins (none: a number of its own)."""
    match node:
        case Unary(x=x):
            return (x,)
        case Binary(a=a, b=b):
            return a, b
        case Call(name=name, args=args) if name in ON_ONE_BAR:
            return args
        case _:
            return ()


def rebuilt(node: Node, parts: Sequence[Node]) -> Node:
    match node:
        case Unary():
            return replace(node, x=parts[0])
        case Binary():
            return replace(node, a=parts[0], b=parts[1])
        case Call():
            return replace(node, args=tuple(parts))
        case _:
            return node


def placed(node: Node, axes: Mapping[str, Name], fix: Callable[[Node], Num]) -> Node:
    """``node`` with the axes in place of their quantities, and every other number fixed."""
    axis = axes.get(text_of(node))
    if axis is not None:
        return axis
    if parts := parts_of(node):
        return rebuilt(node, [placed(p, axes, fix) for p in parts])
    return node if isinstance(node, Num) else fix(node)


def reads_axis(node: Node) -> bool:
    return isinstance(node, Name) or any(reads_axis(p) for p in parts_of(node))


class Spot(NamedTuple):
    """A condition on the plane."""

    nodes: list[Node]  # what it compares there; for a Schmitt trigger, also where it is false
    fixed: dict[str, tuple[float, Kind]]  # the numbers beside the axes
    compiled: list[Compiled]

    def truths(self, ctx: Context) -> FloatArray:
        on, *off = (c(ctx) for c in self.compiled)
        return np.where(on == 1, 1.0, np.where(off[0] == 1, 0.0, np.nan)) if off else on


def folded(node: Node) -> Node:
    """A comparison, a side of it that reads no axis as the one number it is: a line, exact."""
    if not isinstance(node, Binary):
        return node

    def side(x: Node) -> Node:
        if reads_axis(x):
            return x
        value = float(compile_node(x, Interval.MIN1)(ONE_BAR)[0])
        return Num(value, 0) if np.isfinite(value) else x

    return replace(node, a=side(node.a), b=side(node.b))


def on_axes(leaf: Leaf, axes: Mapping[str, Name], now: Now) -> Spot | None:
    """A condition on the plane, in the form with the fewest numbers fixed. None: it is held (it
    reads no axis, a number it needs is missing, or it means nothing with these numbers)."""
    best: Spot | None = None
    for form in leaf.forms:
        fixed: dict[str, tuple[float, Kind]] = {}

        def fix(node: Node, fixed: dict[str, tuple[float, Kind]] = fixed) -> Num:
            value, _ = fixed[text_of(node)] = now(node)
            return Num(value, 0)

        nodes = [placed(f, axes, fix) for f in (form, leaf.off) if f is not None]
        if not reads_axis(nodes[0]) or not np.isfinite([v for v, _ in fixed.values()]).all():
            continue
        try:
            nodes = [folded(node) for node in nodes]
            compiled = [compile_node(node, Interval.MIN1) for node in nodes]
        except ExpressionError:  # e.g. clip's bounds: as series they may cross, as numbers not
            continue
        if best is None or len(fixed) < len(best.fixed):
            best = Spot(nodes, fixed, compiled)
    return best


def line_of(node: Node) -> tuple[Name, float] | None:
    """The axis and the threshold of ``axis op number`` (None: another comparison)."""
    match node:
        case Binary(a=Name() as axis, b=Num(value=k)) | Binary(a=Num(value=k), b=Name() as axis):
            return axis, k
        case _:
            return None


def joined(tree: Tree, truths: Sequence[FloatArray]) -> FloatArray:
    """The conditions' verdicts through the rule's gates, as the check joins them."""
    if isinstance(tree, int):
        return truths[tree]
    join, parts = tree
    under = [joined(p, truths) for p in parts]
    if join.op == "xor":
        return np.sum(under, axis=0) % 2  # one undecided leaves it undecided
    return reaches(join.op, under, join.gate.weights, join.gate.threshold)


def axis_of(values: FloatArray, lines: Sequence[float]) -> Axis:
    """An axis that holds every value and every threshold."""
    seen = np.concatenate([values[np.isfinite(values)], lines])
    if len(seen) == 0:
        return Axis(0.0, 1.0, [])
    lo, hi = float(seen.min()), float(seen.max())
    room = PAD * (hi - lo) or 1.0
    return Axis(lo - room, hi + room, sorted(set(lines)))


def merged(shaded: np.ndarray, xs: FloatArray, ys: FloatArray) -> list[Rect]:
    """The cells ``shaded[y, x]`` between the grid's lines as few rectangles: each row's runs,
    a run that the next row repeats grown upwards."""
    out: list[Rect] = []
    growing: dict[tuple[int, int], int] = {}  # a run (its columns) and the row it starts at
    for j in range(len(shaded) + 1):
        runs: set[tuple[int, int]] = set()
        if j < len(shaded):
            edges = np.flatnonzero(np.diff(np.concatenate([[0], shaded[j], [0]])))
            runs = {(int(a), int(b)) for a, b in edges.reshape(-1, 2)}
        for run in [r for r in growing if r not in runs]:
            a, b = run
            start = growing.pop(run)
            out.append(Rect(float(xs[a]), float(xs[b]), float(ys[start]), float(ys[j])))
        for run in runs - growing.keys():
            growing[run] = j
    return sorted(out)


def region(rule: Rule, x: Quantity, y: Quantity) -> Region:
    """The plane of ``x`` and ``y`` (module docstring)."""
    axes = {x.key: ACROSS, y.key: UP}
    spots = [on_axes(leaf, axes, rule.now) for leaf in rule.leaves]
    lines: dict[str, list[float]] = {ACROSS.name: [], UP.name: []}
    straight = True
    for node in (n for spot in spots if spot is not None for n in spot.nodes):
        line = line_of(node)
        if line is not None:
            lines[line[0].name].append(line[1])
        straight = straight and line is not None
    ax, ay = axis_of(x.values, lines[ACROSS.name]), axis_of(y.values, lines[UP.name])
    xs, ys = (
        np.unique([a.lo, *a.lines, a.hi, *(() if straight else np.linspace(a.lo, a.hi, STEPS + 1))])
        for a in (ax, ay)
    )
    across, up = np.meshgrid((xs[:-1] + xs[1:]) / 2, (ys[:-1] + ys[1:]) / 2)
    cells = across.size
    flat = across.ravel()
    ctx = Context(
        BarFrame.from_columns(np.arange(cells), flat, up.ravel(), flat, flat), lambda _id, _raw: {}
    )
    truths = [
        np.full(cells, leaf.met) if spot is None else spot.truths(ctx)
        for leaf, spot in zip(rule.leaves, spots, strict=True)
    ]

    def true_on(truths: Sequence[FloatArray]) -> np.ndarray:
        if rule.tree is None:
            return np.zeros(cells, dtype=bool)
        return joined(rule.tree, truths) == 1

    shaded = true_on(truths)

    def blocks(k: int) -> bool:
        return any(
            true_on([*truths[:k], np.full(cells, v), *truths[k + 1 :]]).any()
            for v in (1.0, 0.0)
            if v != rule.leaves[k].met
        )

    empty = not shaded.any()
    return Region(
        ax,
        ay,
        merged(shaded.reshape(across.shape), xs, ys),
        [
            (leaf, empty and blocks(k))
            for k, (leaf, spot) in enumerate(zip(rule.leaves, spots, strict=True))
            if spot is None
        ],
        {text: v for spot in spots if spot is not None for text, v in spot.fixed.items()},
    )
