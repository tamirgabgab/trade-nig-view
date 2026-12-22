"""Random expressions as blocks (LK12): the blocks and their pins are enough to write the
expression again, each block's values are those of its own text compiled alone, and each one stands
where its text does."""

from __future__ import annotations

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from app.analysis.expr import COMPARISONS, parse, text_of
from app.analysis.expr_eval import Context, compile_expression
from app.analysis.lanes import states_of, values_of
from app.analysis.schematic import Block, Pin, expression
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
    assert text_of(parse(written(s.blocks, s.root))) == text_of(parse(draw.text))
    for i, b in enumerate(s.blocks):
        assert all(p.block is None or p.block < i for p in b.pins)
        for p in b.places:
            assert text_of(parse(draw.text[p.start : p.end])) == b.text
        with np.errstate(all="ignore"):
            alone = compile_expression(b.text, Interval.D1)(context(frame))[window]
        assert b.states == (states_of(alone) if b.kind is None else None)
        assert b.values == (values_of(alone) if b.kind is not None else None)
