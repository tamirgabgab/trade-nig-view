"""The gate schematic (LK12, ADR 0233): a rule as blocks and the wires between them, each block with
its value on every bar of a window.

**A block** is a part of the rule with a value of its own: a gate, a comparison, a function, an
indicator, a price. What it takes are its **pins**, in the order they are written: one that is read
bar by bar has a wire from another block, or a number or a word written in the rule; one that is not
(a length, a weight, an indicator's parameters) belongs to the block itself, and is in its label.
Which is which is the compiler's own answer (``expr_eval.Probes``), so it cannot differ from how
the rule is read. The blocks and their pins are enough to write the expression again
(``test_schematic_properties.py``).

**The values** are those of the parts themselves: an expression's from one run of the whole
(``Probes.values``), a form's rows and groups from the check's own verdicts (``watch.verdicts``).
A block is never worked out from what goes into it: ``bars_since(c) > 10`` is decided where
``bars_since(c)`` alone is not.

**One text is one block**, whose wire splits: a part written twice in the rule has all its places.
A saved expression (``$name``) is a block of its own over its parts; they stand where the ``$name``
does, and are shared with each other, not with the text around it. In a form what is written is
rounded, so one block there is also one set of numbers behind it.

**The text** is a line a row of the rule (an expression alone: one line). A gate of a form stands on
all the lines that it joins.

**A draft** (LK13, ADR 0237) is an expression being edited: a text that may have empty pins, a line
for each loose part (what is drawn and not wired to the rule), a Result block that the whole goes
into, and with each block what can be changed in it (``Block.edit``); ``schematic_edit`` changes it.
"""

from __future__ import annotations

from collections.abc import Hashable, Mapping, Sequence
from typing import NamedTuple

import numpy as np
from pydantic import BaseModel, Field

from app.analysis.blocks import HOLE, THEN, Param, params_of, swaps_of
from app.analysis.board import ROW_WORDS, row_sides
from app.analysis.conditions import operand_series
from app.analysis.expr import (
    MAX_NODES,
    Binary,
    Bool,
    Call,
    Logic,
    Name,
    Node,
    Num,
    Output,
    Saved,
    Str,
    Then,
    Unary,
    placed,
    text_of,
)
from app.analysis.expr_eval import MAX_ARGS, MAX_GATE, Context, Part, Probes, hole
from app.analysis.expr_eval import Kind as Taken
from app.analysis.lanes import states_of, values_of
from app.analysis.screen import REGIMES, operand
from app.analysis.watch import (
    Int8Array,
    RuleInputs,
    gate_text,
    holding,
    truths_of,
    until_text,
    value_text,
    verdicts,
)
from app.display import Kind, fmt, plural
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import FilterRow, ScreenFilters, ScreenOperand

#: What the pins of a block are called, where their order alone does not tell.
ROLES: dict[str, tuple[str, ...]] = {
    "then": ("first", "then", "while"),
    "if": ("if", "then", "else"),
    "clip": ("x", "low", "high"),
    "latch": ("S", "R"),
    "toggle": ("T", "R"),
    "value_when": ("when", "x"),
    "highest_since": ("since", "x"),
    "lowest_since": ("since", "x"),
    "count_since": ("count", "since"),
}


class Pin(BaseModel):
    """What a block takes: a wire from another block, or a value written in the rule. In a draft it
    may have neither: an empty pin."""

    block: int | None = Field(default=None, description="The block whose value comes in")
    text: str | None = Field(default=None, description="No wire: the value as written")
    read: bool = Field(description="Read bar by bar; false: a parameter, in the block's label")
    role: str | None = Field(default=None, description="What the block calls it, or its weight")
    key: str | None = Field(default=None, description="The parameter's name, when written with it")
    takes: Taken | None = Field(
        default=None, description="A draft: what can come in (null: either, or a parameter)"
    )
    options: list[str] = Field(default=[], description="A draft: a parameter's values, as written")


class Editing(BaseModel):
    """What can be changed in a draft's block."""

    ops: list[str] = Field(default=[], description="What it can be, itself included")
    more: list[Pin] = Field(default=[], description="Its pins that are left out, by their defaults")
    grows: bool = Field(default=False, description="It takes another input")
    spare: list[int] = Field(default=[], description="The pins that can be taken out")


class Place(BaseModel):
    """Where a block stands in the rule's text."""

    line: int
    start: int
    end: int


class Block(BaseModel):
    """A part of the rule with a value on every bar."""

    op: str = Field(description="The operator's or the function's name in the language, or $name")
    label: str
    text: str = Field(description="The whole of it, in the language's words")
    kind: Kind | None = Field(description="How its values are written (null: a true/false)")
    pins: list[Pin]
    places: list[Place]
    states: str | None = Field(
        default=None, description="A true/false: a character a bar, 1, 0 or - (undecided)"
    )
    values: list[float | None] | None = Field(default=None, description="A number: one a bar")
    names: dict[str, str] | None = Field(
        default=None, description="A regime's or a sector's name, by its value"
    )
    edit: Editing | None = Field(
        default=None, description="A draft: null for the parts of a saved expression"
    )


class Schematic(NamedTuple):
    lines: list[str]  # the rule's text
    blocks: list[Block]  # each after the blocks it reads
    root: int  # the rule itself
    loose: Sequence[int] = ()  # a draft: the parts not wired to it


class _Builder:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.blocks: list[Block] = []
        self.at: dict[Hashable, int] = {}

    def add(self, block: Block, series: FloatArray | None, scope: Hashable = ()) -> int:
        """``block`` with its values, or the one like it with its places too; ``scope``: what else
        tells it from one that is written the same (an empty pin's own name)."""
        pins = tuple((p.block, p.text, p.key) for p in block.pins)
        at = self.at.setdefault((scope, block.op, block.label, pins), len(self.blocks))
        if at < len(self.blocks):
            known = self.blocks[at].places
            known += [p for p in block.places if p not in known]
            return at
        if series is not None and block.kind is None:
            block.states = states_of(series)
        elif series is not None:
            block.values = values_of(series)
        self.blocks.append(block)
        return at


#: A draft's last block: what comes into it is the expression.
RESULT = "result"
#: The least and the most inputs of a block that can take more or fewer. A gate of two that loses
#: one is the other (``schematic_edit``).
INPUTS: Mapping[str, tuple[int, int]] = {
    "and": (1, MAX_NODES), "or": (1, MAX_NODES), "min": (1, MAX_ARGS), "max": (1, MAX_ARGS),
    "at_least": (2, MAX_GATE), "score": (2, MAX_GATE),
}  # fmt: skip

# --------------------------------------------------------------------------------- an expression


def operands(  # noqa: PLR0911 - one return a kind of node
    node: Node,
) -> list[tuple[str | None, Node]]:
    """What is written inside ``node``, in the text's order, a parameter given by name with it."""
    match node:
        case Unary(x=x):
            return [(None, x)]
        case Binary(a=a, b=b):
            return [(None, a), (None, b)]
        case Logic(args=args):
            return [(None, a) for a in args]
        case Then(a=a, b=b, n=n, least=least, guard=guard):
            named = (("from", least), ("within", n), ("while", guard))
            return [(None, a), (None, b), *((k, x) for k, x in named if x is not None)]
        case Call(args=args, kwargs=kwargs):
            return [*((None, a) for a in args), *kwargs]
        case Output(base=base):
            return operands(base)
        case Num() | Bool() | Str() | Name():
            return []


def _op(node: Node) -> str:
    match node:
        case Unary(op="-"):
            return "negate"
        case Unary(op=op) | Binary(op=op) | Logic(op=op):
            return op
        case Then():
            return "then"
        case Call(name=name) | Name(name=name):
            return name
        case Output(base=base, name=name):
            return f"{base.name}.{name}"
        case Num() | Bool() | Str():
            return "value"


def _kind(node: Node, part: Part) -> Kind | None:
    if part.kind == "bool":
        return None
    volume = isinstance(node, Name) and node.name == "volume"
    return "price" if part.price else "volume" if volume else "number"


class _Expression:
    """One expression's blocks, on the line ``line`` from its character ``offset`` on; ``home``:
    what tells a draft's blocks from those of its other parts."""

    def __init__(
        self, out: _Builder, text: str, interval: Interval, saved: Saved | None = None,
        *, draft: bool = False, home: tuple[str, ...] = (),
    ) -> None:  # fmt: skip
        self.out, self.draft, self.home = out, draft, home
        self.tree, self.places = placed(text, saved)
        self.probes = Probes(self.tree, interval, draft)
        self.seen: Mapping[int, FloatArray] = {}

    def build(self, line: int, offset: int = 0) -> int:
        self.line, self.offset = line, offset
        return self.block(self.tree)

    def block(self, node: Node, scope: tuple[str, ...] = (), opened: int = 0) -> int:
        """``node``'s block; ``scope``: the saved expressions around it, the last ``opened`` of
        them being the whole of it."""
        start, end, names, _ = self.places[id(node)]
        part, series = self.probes.parts[id(node)], self.seen.get(id(node))
        place = Place(line=self.line, start=self.offset + start, end=self.offset + end)
        edit, empty = None, ()
        if len(names) > opened:  # it is written as $name
            op = f"${names[opened]}"
            pins = [self.pin(node, (*scope, names[opened]), opened=opened + 1)]
            label = text = op
            edit = Editing() if self.draft and scope == self.home else None
        else:
            op, text = _op(node), text_of(node)
            inside = operands(node)
            pins = [self.pin(x, scope, key) for key, x in inside]
            self.name(op, pins)
            label = _label(op, pins, text)
            if self.draft:
                empty = tuple(x.name for _, x in inside if isinstance(x, Name) and hole(x))
                text = HOLE.sub("_", text)
                if scope == self.home:
                    edit = self.editing(node, op, pins)
        return self.out.add(
            Block(op=op, label=label, text=text, kind=_kind(node, part), pins=pins,
                  places=[place], edit=edit), series, (*scope, *empty),
        )  # fmt: skip

    def pin(
        self, node: Node, scope: tuple[str, ...], key: str | None = None, opened: int = 0
    ) -> Pin:
        names = self.places[id(node)].names
        if id(node) not in self.probes.parts:
            return Pin(text=self.value(node), read=False, key=key)
        takes = self.probes.parts[id(node)].kind if self.draft else None
        if takes is not None and hole(node) is not None:
            return Pin(read=True, key=key, takes=takes)
        if isinstance(node, Num | Bool) and len(names) == opened:
            return Pin(text=self.value(node, opened), read=True, key=key, takes=takes)
        return Pin(block=self.block(node, scope, opened), read=True, key=key, takes=takes)

    def value(self, node: Node, opened: int = 0) -> str:
        """A value as it is shown; a draft, which is written again, keeps a saved one's name."""
        place = self.places[id(node)]
        if self.draft and place.names[opened:]:
            return f"${place.names[opened]}"
        if self.draft and place.minus:
            return f"-${place.minus[0]}"
        return text_of(node)

    def editing(self, node: Node, op: str, pins: Sequence[Pin]) -> Editing:
        """What can be changed in ``node``'s block; its parameters get their names."""
        read = [i for i, p in enumerate(pins) if p.read]
        more: list[Pin] = []
        if isinstance(node, Then):
            given = {p.key: p for p in pins if p.key is not None}
            for p in THEN:
                if p.key in given:
                    given[p.key].role = p.name
                else:
                    more.append(_left_out(p))
            if "while" not in given:
                more.append(Pin(read=True, key="while", role="while", takes="bool"))
            return Editing(more=more, spare=[i for i in read if pins[i].key == "while"])
        written, left = params_of(node)
        for pin, p in zip([p for p in pins if not p.read], written, strict=False):
            pin.role, pin.options = p.name, list(p.options)
        least, most = INPUTS.get(op, (len(read), len(read)))
        if op == "score":
            for weight in pins[1::2]:
                weight.role = "weight"
        # Of the functions of a series, only lag takes a condition.
        alone = op == "lag" and pins[0].takes == "bool"
        return Editing(
            ops=[] if alone else swaps_of(op, node),
            more=[_left_out(p) for p in left],
            grows=len(read) < most,
            spare=read if len(read) > least else [],
        )

    def name(self, op: str, pins: Sequence[Pin]) -> None:
        """The pins' roles; a condition of a score has its weight for one."""
        if op == "score":
            for condition, weight in zip(pins[::2], pins[1::2], strict=True):
                w = weight.text or "0"
                condition.role = f"[{w if '$' in w else fmt(float(w), 'number')}]"
            return
        for pin, role in zip([p for p in pins if p.read], ROLES.get(op, ()), strict=False):
            pin.role = role


def _left_out(p: Param) -> Pin:
    return Pin(text=p.default, read=False, key=p.key, role=p.name, options=list(p.options))


def _label(op: str, pins: Sequence[Pin], text: str) -> str:
    """The block's name with the parameters in it: ``mean 20``, ``at least 2 of 3``."""
    if not any(p.read for p in pins):
        return text
    given = [p.text or "" for p in pins if not p.read]
    if op == "score":
        return op
    if op == "at_least":
        return f"at least {given[0]} of {fmt(len(pins) - 1, 'count')}"
    if op == "then":
        return f"then within {' to '.join(given)}"
    return " ".join([op, *(g.strip('"') for g in given)])


def expression(
    text: str, saved: Saved | None, interval: Interval, ctx: Context | None, window: slice
) -> Schematic:
    """An expression's blocks (``ctx`` None: with no values)."""
    out = _Builder()
    out.lines.append(text)
    one = _Expression(out, text, interval, saved)
    if ctx is not None:
        one.seen = one.probes.values(ctx, window)
    return Schematic(out.lines, out.blocks, one.build(0))


def draft(
    texts: Sequence[str], saved: Saved | None, ctx: Context | None = None,
    window: slice = slice(0),
) -> Schematic:  # fmt: skip
    """An expression being edited, the first of ``texts``, and its loose parts: what ``expression``
    draws of each, and the Result block."""
    out = _Builder()
    wires: list[Pin] = []
    for line, text in enumerate(texts):
        home = (str(line),) if line else ()  # two parts share no block: each is moved alone
        one = _Expression(out, text, Interval.MIN1, saved, draft=True, home=home)
        if ctx is not None:
            one.seen = one.probes.values(ctx, window)
        one.line, one.offset = line, 0
        wires.append(one.pin(one.tree, home))
        out.lines.append(text)
    result = wires[0].model_copy(update={"takes": None})  # a number or a true/false
    whole = Block(op=RESULT, label="Result", text="Result", kind=None, pins=[result], places=[],
                  edit=Editing())  # fmt: skip
    loose = [w.block for w in wires[1:] if w.block is not None]
    return Schematic(out.lines, out.blocks, out.add(whole, None), loose)


# --------------------------------------------------------------------------------- a whole rule


def rule(
    filters: ScreenFilters,
    inputs: RuleInputs,
    frame: BarFrame,
    interval: Interval,
    window: slice,
    *,
    hold_bars: int = 1,
    decimals: int | None = None,
    sectors: Sequence[str] = (),
) -> Schematic:
    """A form's rule: a line a row, its groups' gates, the ``and`` of the groups, and the bars it
    must hold. Its expressions are compiled for ``interval``, as its check compiles them."""
    out = _Builder()
    judged: list[Int8Array] = []
    joined: list[Int8Array] = []
    with np.errstate(all="ignore"):
        v = verdicts(filters.groups, frame, inputs.outputs, judged, joined)

    def gate(
        op: str, label: str, blocks: Sequence[int], truth: Int8Array,
        first: int = 0, score: tuple[float | None, ...] = (),
    ) -> int:  # fmt: skip
        """A gate over the lines from ``first`` on; ``score``: its threshold and its weights."""
        places = [
            Place(line=at, start=0, end=len(out.lines[at])) for at in range(first, len(out.lines))
        ]
        named = [f"[{fmt(w, 'number')}]" for w in score[1:]] or [None] * len(blocks)
        pins = [Pin(block=b, read=True, role=x) for b, x in zip(blocks, named, strict=True)]
        block = Block(op=op, label=label, text=label, kind=None, pins=pins, places=places)
        return out.add(block, truths_of(truth)[window], score)

    def written(text: str, offset: int) -> int:
        """An expression at ``offset`` of the line being made."""
        one = _Expression(out, text, interval)
        one.seen = one.probes.values(inputs.ctx, window)
        return one.build(len(out.lines), offset)

    def side(o: ScreenOperand, text: str, kind: Kind, offset: int) -> Pin:
        """One side of a row, written ``text`` at ``offset`` of the line being made."""
        if o.value is not None or o.values is not None:
            return Pin(text=text, read=True)
        if o.expr is not None:
            return Pin(block=written(o.expr, offset), read=True)
        series = operand_series(operand(o, len(inputs.outputs) - 1), frame, inputs.outputs)
        read = o.field if o.indicator is None else (  # an RSI of the close and one of the high,
            filters.indicators[o.indicator].interval,  # and one on 1D bars, have the same name
            repr(sorted(inputs.params[o.indicator].items())),
        )  # fmt: skip
        codes = {"regime": range(-1, len(REGIMES) - 1), "sector": range(len(sectors))}
        names = {str(c): value_text(c, o.field, kind, decimals=decimals, sectors=sectors)
                 for c in codes.get(o.field or "", ())} or None  # fmt: skip
        block = Block(op="operand", label=text, text=text, kind=kind, pins=[], names=names,
                      places=[Place(line=len(out.lines), start=offset, end=offset + len(text))],
        )  # fmt: skip
        return Pin(block=out.add(block, series[window], read), read=True)

    def row(r: FilterRow, truth: Int8Array) -> int:
        if r.op is None or r.right is None:  # one true/false expression
            text = r.left.expr or ""
            at = written(text, 0)
            out.lines.append(text)
            return at
        (left, left_kind), (right, right_kind) = row_sides(
            r, filters, inputs, decimals=decimals, sectors=sectors
        )
        word = ROW_WORDS[r.op]
        pins = [
            side(r.left, left, left_kind, 0),
            side(r.right, right, right_kind, len(left) + len(word) + 2),
        ]
        until = until_text(
            r, lambda x: value_text(x, r.left.field, left_kind, decimals=decimals, sectors=sectors)
        )
        line = f"{left} {word} {right}{until}"
        out.lines.append(line)
        block = Block(op=word, label=word + until, text=line, kind=None, pins=pins,
                      places=[Place(line=len(out.lines) - 1, start=0, end=len(line))])  # fmt: skip
        given = (r.left.value, r.right.value, *(r.right.values or ()), r.until)
        return out.add(block, truths_of(truth)[window], given)

    verdict = iter(judged)
    groups: list[int] = []
    for g, truth in zip(filters.groups, joined, strict=True):
        first = len(out.lines)
        rows = [row(r, next(verdict)) for r in g.rows]
        counted = g.op in ("at_least", "score")
        label = gate_text(g) if counted else g.op
        score = (g.threshold, *g.weights) if g.op == "score" else ()
        alone = len(rows) == 1 and not counted
        groups.append(rows[0] if alone else gate(g.op, label, rows, truth, first, score))
    root = groups[0] if len(groups) == 1 else gate("and", "and", groups, v)
    if hold_bars > 1:
        root = gate("held", f"held {plural(hold_bars, 'bar')}", [root], holding(v, hold_bars))
    return Schematic(out.lines, out.blocks, root)
