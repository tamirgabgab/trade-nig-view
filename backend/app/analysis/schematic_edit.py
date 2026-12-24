"""The changes to a drawn expression (LK13, ADR 0237): a block added, removed, wired or changed, and
the expression written again.

**A draft is its texts:** the expression's own and one for each loose part, with ``_number`` and
``_truth`` for the empty pins (``expr_eval.HOLES``). An edit draws them (``schematic.draft``),
changes the blocks, and writes every part again (``_Drawing.node``), so the parentheses are the
language's own (``expr.text_of``). What it gives must be a draft that the compiler takes: an edit
that it refuses changes nothing and says why.

A block that is read twice is one block: a change to it is a change in both places. What is no
longer read by anything stays in the drawing as a loose part.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from http import HTTPStatus
from typing import Annotated, Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from app.analysis.blocks import HOLE
from app.analysis.expr import (
    COMPARISONS,
    MAX_LENGTH,
    Binary,
    Bool,
    Call,
    ExpressionError,
    Logic,
    Name,
    Node,
    Num,
    Output,
    Saved,
    Str,
    Then,
    Unary,
    parse,
    text_of,
    tokenize,
)
from app.analysis.expr_eval import HOLES, NAMES, PRICES, SOURCES, Kind, compile_expression
from app.analysis.schematic import RESULT, Block, Pin, draft
from app.errors import ChartLabError
from app.models.bars import Interval

#: The most loose parts a drawing keeps.
MAX_LOOSE = 30
_SAVED = re.compile(r"-?\$[A-Za-z_][A-Za-z0-9_]*")
_EMPTY: dict[Kind, str] = {kind: name for name, kind in HOLES.items()}
_KINDS: dict[Kind, str] = {"number": "a number", "bool": "a true/false"}


class SchematicEditError(ChartLabError):
    """A change that would not leave an expression, or a part of one."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_schematic_edit"


class _Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    block: int = Field(ge=0, description="The block that is changed, by its place in the drawing")


class Wire(_Edit):
    """What comes into a pin: another block, a text (its own new blocks), or nothing."""

    do: Literal["wire"]
    pin: int = Field(ge=0)
    source: int | None = Field(default=None, ge=0, description="A block that is in the drawing")
    text: str | None = Field(default=None, max_length=MAX_LENGTH, description="In the language")
    between: bool = Field(
        default=False, description="What came in goes into the text's first pin of its kind"
    )


class Remove(_Edit):
    do: Literal["remove"]


class Change(_Edit):
    """Another operator, function or output in the block's place."""

    do: Literal["change"]
    op: str


class Give(_Edit):
    """A parameter's value; ``pin``: among the block's pins, then those left out."""

    do: Literal["give"]
    pin: int = Field(ge=0)
    role: str | None = Field(
        default=None, description="Its name: it is found by it where a change before moved it"
    )
    text: str = Field(default="", max_length=64)


class Grow(_Edit):
    """Another input."""

    do: Literal["grow"]


class Spare(_Edit):
    """An input taken out."""

    do: Literal["spare"]
    pin: int = Field(ge=0)


class WriteOut(_Edit):
    """A saved expression's parts in its place."""

    do: Literal["write_out"]


Edit = Annotated[Wire | Remove | Change | Give | Grow | Spare | WriteOut, Field(discriminator="do")]


class Edited(NamedTuple):
    texts: list[str]
    whole: bool  # the first has no empty pin: it is an expression
    block: int | None  # what was changed or added, in the drawing of the new texts


class _Drawing:
    def __init__(self, texts: Sequence[str], saved: Saved | None) -> None:
        self.saved = saved
        s = draft(texts, saved)
        self.blocks, self.root, self.loose = s.blocks, s.root, list(s.loose)

    # --- reading it
    def at(self, block: int) -> Block:
        """A block that can be changed."""
        if block >= len(self.blocks):
            raise SchematicEditError("No such block in the drawing")
        b = self.blocks[block]
        if b.edit is None:
            raise SchematicEditError(
                "This is a part of a saved expression: write it out to change it"
            )
        return b

    def pin(self, b: Block, pin: int, read: bool = True) -> Pin:
        if pin >= len(b.pins) or b.pins[pin].read != read:
            raise SchematicEditError(f"{b.label} has no such {'input' if read else 'parameter'}")
        return b.pins[pin]

    def reached(self, roots: Iterable[int]) -> set[int]:
        seen = set(roots)
        todo = list(seen)
        while todo:
            for p in self.blocks[todo.pop()].pins:
                if p.block is not None and p.block not in seen:
                    seen.add(p.block)
                    todo.append(p.block)
        return seen

    def kind(self, pin: Pin) -> Kind | None:
        """What comes into ``pin`` (None: nothing)."""
        if pin.block is not None:
            return "bool" if self.blocks[pin.block].kind is None else "number"
        if pin.text is None:
            return None
        return "bool" if pin.text in ("true", "false") else "number"

    # --- changing it
    def keep(self, blocks: Iterable[int | None]) -> None:
        """What nothing reads any more is a loose part, and what is read is not."""
        for b in blocks:
            if b is not None and b not in self.reached([self.root, *self.loose]):
                self.loose.append(b)
        self.loose = [
            b for b in self.loose
            if b not in self.reached([self.root, *(x for x in self.loose if x != b)])
        ]  # fmt: skip

    def add(self, text: str) -> Pin:
        """New blocks for ``text``, and the wire from them."""
        s = draft([text], self.saved)
        more = len(self.blocks)
        for b in s.blocks:
            for p in b.pins:
                p.block = None if p.block is None else p.block + more
        self.blocks += s.blocks
        return self.blocks[more + s.root].pins[0]

    def fill(self, wire: Pin, given: Pin) -> None:
        """``given`` into the first empty pin of its kind of what ``wire`` brings."""
        kind = self.kind(given)
        todo = [wire]
        while todo:
            p = todo.pop(0)
            if p.block is None:
                if p.text is None and p.takes == kind:
                    p.block, p.text = given.block, given.text
                    return
            else:
                todo = [*self.blocks[p.block].pins, *todo]
        raise SchematicEditError(f"This has no input for {_KINDS[kind or 'number']}")

    def wire(self, e: Wire) -> int:
        """The block that now comes in, or the one whose pin it is."""
        b = self.at(e.block)
        if b.op.startswith("$"):
            raise SchematicEditError(f"{b.op} is a saved expression: write it out to change it")
        pin = self.pin(b, e.pin)
        before = pin.model_copy()
        if e.source is not None:
            self.at(e.source)
            if e.block in self.reached([e.source]):
                raise SchematicEditError("A block cannot read itself")
            pin.block, pin.text = e.source, None
        elif e.text is not None:
            new = self.add(e.text)
            if e.between and (before.block, before.text) != (None, None):
                self.fill(new, before)
            pin.block, pin.text = new.block, new.text
        else:
            pin.block = pin.text = None
        self.keep([before.block])
        return e.block if e.text is None or pin.block is None else pin.block

    def remove(self, e: Remove) -> int | None:
        """Marks the block that read it, whose input is empty now."""
        b = self.at(e.block)
        if b.op == RESULT:
            raise SchematicEditError("The result stays: change what comes into it")
        reads = (i for i, x in enumerate(self.blocks) if any(p.block == e.block for p in x.pins))
        reader = next(reads, None)
        self.replace(e.block, Pin(read=True))
        self.loose = [x for x in self.loose if x != e.block]
        if not b.op.startswith("$"):  # the parts of a saved one are not the drawing's
            self.keep(p.block for p in b.pins)
        return reader

    def replace(self, block: int, by: Pin) -> None:
        """``by`` wherever ``block`` is read."""
        for p in (p for b in self.blocks for p in b.pins if p.block == block):
            p.block, p.text = by.block, by.text

    def change(self, e: Change) -> int:
        b = self.at(e.block)
        if b.edit is None or e.op not in b.edit.ops:
            raise SchematicEditError(f"{b.label} cannot be changed to {e.op}")
        b.op = e.op
        return e.block

    def give(self, e: Give) -> int:
        b = self.at(e.block)
        more = [] if b.edit is None else b.edit.more
        place = e.pin
        if e.role is not None:
            named = [i for i, p in enumerate([*b.pins, *more]) if p.role == e.role]
            place = place if place in named else next(iter(named), place)
        at = place - len(b.pins)
        if at >= len(more):
            raise SchematicEditError(f"{b.label} has no such parameter")
        if at < 0:
            pin = self.pin(b, place, read=False)
        else:
            pin = more[at]
            # One with no name is written after those before it.
            b.pins += [pin] if pin.key is not None else more[: at + 1]
        if not pin.read:
            pin.text = text_of(_value(e.text))
        return e.block

    def grow(self, e: Grow) -> int:
        b = self.at(e.block)
        if b.edit is None or not b.edit.grows:
            raise SchematicEditError(f"{b.label} takes no more inputs")
        takes: Kind | None = next(p.takes for p in b.pins if p.read)
        b.pins.append(Pin(read=True, takes=takes))
        if b.op == "score":
            b.pins.append(Pin(text="1", read=False))
        return e.block

    def spare(self, e: Spare) -> int | None:
        b = self.at(e.block)
        gone = self.pin(b, e.pin)
        if b.edit is None or e.pin not in b.edit.spare:
            raise SchematicEditError(f"{b.label} needs this input")
        del b.pins[e.pin : e.pin + (2 if b.op == "score" else 1)]
        read = [p for p in b.pins if p.read]
        left: int | None = e.block
        if len(read) == 1 and b.op != "then":  # a gate of one input is that input
            left = read[0].block
            self.replace(e.block, read[0])
            self.loose = [x for x in self.loose if x != e.block]
            self.keep([left])
        self.keep([gone.block])
        return left

    def write_out(self, e: WriteOut) -> int | None:
        b = self.at(e.block)
        if not b.op.startswith("$"):
            raise SchematicEditError("Only a saved expression is written out")
        inside = b.pins[0]
        self.replace(e.block, inside)
        loose = [inside.block if x == e.block else x for x in self.loose]
        self.loose = [x for x in loose if x is not None]
        return inside.block

    def apply(self, edit: Edit) -> int | None:  # noqa: PLR0911 - one return an edit
        """The block to show after ``edit``."""
        match edit:
            case Wire():
                return self.wire(edit)
            case Remove():
                return self.remove(edit)
            case Change():
                return self.change(edit)
            case Give():
                return self.give(edit)
            case Grow():
                return self.grow(edit)
            case Spare():
                return self.spare(edit)
            case WriteOut():
                return self.write_out(edit)

    # --- writing it
    def value(self, block: int, at: int) -> Node:
        p = self.blocks[block].pins[at]
        if p.block is not None:
            return self.node(p.block)
        if p.text is not None:
            return _read(p.text)
        self.holes.setdefault((block, at), len(self.holes) + 1)
        return Name(f"{_EMPTY[p.takes or 'bool']}{self.holes[block, at]}", 0)

    def node(self, at: int) -> Node:  # noqa: PLR0911 - one return a kind of block
        """The tree of the block ``at``, from what its pins bring."""
        b = self.blocks[at]
        if b.op.startswith("$"):
            return Name(b.op, 0)
        given = [(p.key, self.value(at, i)) for i, p in enumerate(b.pins)]
        read = [x for _, x in given]
        match b.op:
            case "not" | "negate":
                return Unary("not" if b.op == "not" else "-", read[0], 0)
            case "and" | "or":
                return Logic(b.op, tuple(read), 0)
            case "then":
                named = dict(given[2:])
                return Then(
                    read[0], read[1], named["within"], 0, named.get("from"), named.get("while")
                )
            case op if op in (*COMPARISONS, "+", "-", "*", "/", "**"):
                return Binary(op, read[0], read[1], 0)
            case op if op in NAMES or op.startswith("@"):  # @: a state machine remembers it
                return Name(op, 0)
            case _:
                name, _, output = b.op.partition(".")
        plain = [x for key, x in given if key is None]
        if name == "latch":  # who wins is its last value
            plain.sort(key=lambda x: isinstance(x, Str))
        call = Call(name, tuple(plain), tuple((k, x) for k, x in given if k is not None), 0)
        return Output(call, output, 0) if output else call

    def texts(self) -> list[str]:
        self.holes: dict[tuple[int, int], int] = {}
        return [text_of(self.value(self.root, 0)), *(text_of(self.node(b)) for b in self.loose)]

    def way(self, block: int | None) -> list[int] | None:
        """The pins to pass to ``block`` from the parts' ends (the first: which part)."""
        ends = [self.root, *self.loose]
        ways = {b: [i] for i, b in enumerate(ends)}
        for b in ends:  # it grows as it is read
            for i, p in enumerate(self.blocks[b].pins):
                if p.block is not None and p.block not in ways:
                    ways[p.block] = [*ways[b], i]
                    ends.append(p.block)
        return None if block is None else ways.get(block)


def _read(text: str) -> Node:
    """A value at a pin; a saved one stays its name."""
    if text.startswith("-$"):
        return Unary("-", Name(text[1:], 0), 0)
    return Name(text, 0) if text.startswith("$") else parse(text)


def _value(text: str) -> Node:
    """A parameter as it is typed."""
    if _SAVED.fullmatch(text):
        return _read(text)
    node = parse(text)
    if isinstance(node, Num | Bool | Str) or (
        isinstance(node, Name) and node.name in (*PRICES, *SOURCES)
    ):
        return node
    raise SchematicEditError("A parameter is a number, a word in quotes, true, false or a price")


def edited(texts: Sequence[str], edit: Edit, saved: Saved | None) -> Edited:
    """The draft ``texts`` after ``edit`` (module docstring)."""
    try:
        d = _Drawing(texts, saved)
        changed = d.apply(edit)
        d.keep([])
        if len(d.loose) > MAX_LOOSE:
            raise SchematicEditError(f"At most {MAX_LOOSE} loose parts: remove some of them first")
        written = d.texts()
        new = _Drawing(written, saved)
        if len(new.loose) < len(d.loose):
            raise SchematicEditError("This makes a loose part a number: type it where it goes into")
        whole = HOLE.search(written[0]) is None
        if whole:
            names = {t.text[1:]: True for t in tokenize(written[0]) if t.text.startswith("@")}
            compile_expression(written[0], Interval.MIN1, saved, names)
    except ExpressionError as e:  # its column is in a text that nobody typed
        raise SchematicEditError(e.message) from None
    way = d.way(changed)
    if way is None:
        return Edited(written, whole, None)
    block = [new.root, *new.loose][way[0]]
    for i in way[1:]:
        inner = new.blocks[block].pins[i].block
        if inner is None:  # it is a number now, at this pin: - of 5
            break
        block = inner
    return Edited(written, whole, block)
