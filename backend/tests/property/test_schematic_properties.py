"""Random expressions as blocks (LK12): the blocks and their pins are enough to write the
expression again, each block's values are those of its own text compiled alone, and each one stands
where its text does. The edits of a drawing (LK13): a block taken out and put back is the same
expression, and whatever is changed gives a draft that is drawn again, or is refused."""

from __future__ import annotations

from unittest.mock import patch

import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st

from app.analysis import expr
from app.analysis.blocks import HOLE
from app.analysis.expr import COMPARISONS, parse, text_of
from app.analysis.expr_eval import Context, compile_expression
from app.analysis.lanes import states_of, values_of
from app.analysis.schematic import Block, Pin, draft, expression
from app.analysis.schematic_edit import (
    Change,
    Edit,
    Give,
    Grow,
    Remove,
    SchematicEditError,
    Spare,
    Wire,
    WriteOut,
    edited,
)
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, Interval
from tests.property.test_expr_properties import Draw, expressions, seeds, walk

INFIX = {*COMPARISONS, "+", "-", "*", "/", "**", "and", "or"}


def written(blocks: list[Block], at: int) -> str:
    """The text of the block ``at``, from what its pins bring alone."""
    b = blocks[at]

    def of(p: Pin) -> str:
        return p.text or "" if p.block is None else f"({written(blocks, p.block)})"

    if not any(p.read for p in b.pins):
        return b.text
    if b.op in INFIX:
        return f" {b.op} ".join(of(p) for p in b.pins)
    if b.op in ("not", "negate"):
        return f"{'not' if b.op == 'not' else '-'} {of(b.pins[0])}"
    if b.op == "then":
        named = {p.key: of(p) for p in b.pins[2:]}
        least = f"{named['from']} to " if "from" in named else ""
        guard = f" while {named['while']}" if "while" in named else ""
        return f"{of(b.pins[0])} then {of(b.pins[1])} within {least}{named['within']}{guard}"
    return f"{b.op}({', '.join(of(p) if p.key is None else f'{p.key}={of(p)}' for p in b.pins)})"


def context(frame: BarFrame) -> Context:
    return Context(frame, lambda i, p: CATALOG[i].run(frame, p))


@given(draw=expressions, seed=seeds, data=st.data())
def test_the_blocks_are_the_expression(draw: Draw, seed: int, data: st.DataObject) -> None:
    frame = walk(seed, 120)
    first = data.draw(st.integers(0, 119))
    window = slice(first, data.draw(st.integers(first, 120)))
    s = expression(draw.text, None, Interval.D1, context(frame), window)
    with patch.multiple(expr, MAX_LENGTH=100_000, MAX_DEPTH=200):  # each block in parentheses
        again = parse(written(s.blocks, s.root))
    assert text_of(again) == text_of(parse(draw.text))
    for i, b in enumerate(s.blocks):
        assert all(p.block is None or p.block < i for p in b.pins)
        for p in b.places:
            assert text_of(parse(draw.text[p.start : p.end])) == b.text
        with np.errstate(all="ignore"):
            alone = compile_expression(b.text, Interval.D1)(context(frame))[window]
        assert b.states == (states_of(alone) if b.kind is None else None)
        assert b.values == (values_of(alone) if b.kind is not None else None)


# ------------------------------------------------------------------------------ the edits (LK13)


def named(draw: Draw, data: st.DataObject) -> tuple[str, dict[str, str]]:
    """The expression with one of its parts saved under a name, now and then."""
    parts = [p for b in draft([draw.text], None).blocks for p in b.places]
    part = data.draw(st.none() | st.sampled_from(parts))
    if part is None:
        return draw.text, {}
    inside = draw.text[part.start : part.end]
    return f"{draw.text[: part.start]}($x){draw.text[part.end :]}", {"x": inside}


def leaves(texts: list[str], saved: dict[str, str]) -> set[str]:
    """What the drawing's blocks start from."""
    blocks = draft(texts, saved.get).blocks
    return {b.text for b in blocks if not any(p.read for p in b.pins)}


@given(draw=expressions, data=st.data())
def test_a_drawing_is_written_as_it_was_and_a_block_put_back_is_the_same(
    draw: Draw, data: st.DataObject
) -> None:
    text, saved = named(draw, data)
    whole = [text_of(parse(text, saved.get))]
    s = draft([text], saved.get)
    nothing = Wire(do="wire", block=s.root, pin=0, source=s.blocks[s.root].pins[0].block)
    assume(nothing.source is not None)
    first = edited([text], nothing, saved.get)
    assert first.whole
    assert text_of(parse(first.texts[0], saved.get)) == whole[0]
    assert ("$x" in first.texts[0]) == ("$x" in text)
    mine = [i for i, b in enumerate(s.blocks) if b.edit is not None and i != s.root]
    at = data.draw(st.sampled_from(mine))
    gone = s.blocks[at].op if s.blocks[at].op.startswith("$") else s.blocks[at].text
    got = edited([text], Remove(do="remove", block=at), saved.get)
    assert not got.whole
    while not got.whole:
        s = draft(got.texts, saved.get)
        i, k = next(
            (i, k) for i, b in enumerate(s.blocks) for k, p in enumerate(b.pins)
            if p.read and p.block is None and p.text is None
        )  # fmt: skip
        got = edited(got.texts, Wire(do="wire", block=i, pin=k, text=gone), saved.get)
    assert text_of(parse(got.texts[0], saved.get)) == whole[0]


EDITS = ("join", "cut", "between", "remove", "grow", "spare", "give", "change", "write_out")


def fits(what: str, b: Block) -> bool:
    """The block offers the change."""
    if b.edit is None:
        return False
    offered = {"grow": b.edit.grows, "spare": bool(b.edit.spare), "change": bool(b.edit.ops)}
    return offered.get(what, what != "write_out" or b.op.startswith("$"))


def change(what: str, blocks: list[Block], at: int, data: st.DataObject) -> Edit:  # noqa: PLR0911
    """A change of the block ``at``, of a pin that it has or one past its last."""
    edit = blocks[at].edit
    pin = data.draw(st.integers(0, len(blocks[at].pins) + 1))
    match what:
        case "join":
            source = data.draw(st.integers(0, len(blocks) - 1))
            return Wire(do="wire", block=at, pin=pin, source=source)
        case "cut":
            return Wire(do="wire", block=at, pin=pin)
        case "between":
            text = data.draw(st.sampled_from(["-_number", "not _truth"]))
            return Wire(do="wire", block=at, pin=pin, text=text, between=True)
        case "remove":
            return Remove(do="remove", block=at)
        case "grow":
            return Grow(do="grow", block=at)
        case "spare":
            spare = data.draw(st.sampled_from((edit and edit.spare) or [pin]))
            return Spare(do="spare", block=at, pin=spare)
        case "give":
            return Give(do="give", block=at, pin=pin, text="7")
        case "change":
            ops = (edit and edit.ops) or ["?"]
            return Change(do="change", block=at, op=data.draw(st.sampled_from(ops)))
        case _:
            return WriteOut(do="write_out", block=at)


@given(draw=expressions, other=expressions, data=st.data())
def test_every_change_gives_a_draft_or_is_refused(
    draw: Draw, other: Draw, data: st.DataObject
) -> None:
    text, saved = named(draw, data)
    texts = [text, other.text]
    for what in data.draw(st.lists(st.sampled_from(EDITS), min_size=1, max_size=5)):
        blocks = draft(texts, saved.get).blocks
        likely = [i for i, b in enumerate(blocks) if fits(what, b)] or [0]
        at = data.draw(st.sampled_from(likely) | st.integers(0, len(blocks) - 1))
        try:
            got = edited(texts, change(what, blocks, at, data), saved.get)
        except SchematicEditError:
            continue
        s = draft(got.texts, saved.get)
        assert len(s.loose) == len(got.texts) - 1
        assert got.whole == (HOLE.search(got.texts[0]) is None)
        # Nothing is lost but what was taken out (a saved expression: with what is inside it).
        lost, was = leaves(texts, saved) - leaves(got.texts, saved), blocks[at]
        out = {was.text} | (leaves([was.text], saved) if was.op.startswith("$") else set[str]())
        assert lost <= (out if what in ("remove", "give", "change") else set())
        if got.block is not None:
            new = s.blocks[got.block]
            assert new.edit is not None
            if what in ("join", "cut", "grow", "give"):
                assert new.op == blocks[at].op
            elif what == "between":
                assert new.op in ("not", "negate")
        texts = got.texts
