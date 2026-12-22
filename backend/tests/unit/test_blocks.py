"""The blocks a schematic is edited with (LK13): the whole language can be added from the list, each
block's parameters are named with the defaults that the compiler uses, and what a block can be
changed to is an expression too."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis.blocks import HOLE, PARAMS, Template, params_of, templates
from app.analysis.expr import COMPARISONS, Call, parse, text_of
from app.analysis.expr_eval import (
    FUNCTIONS,
    HOLES,
    NAMES,
    Probes,
    bind,
    compile_expression,
    refused,
)
from app.analysis.schematic import draft
from app.analysis.schematic_edit import Change, Give, edited
from app.indicators.catalog import CATALOG
from app.indicators.registry import resolve_params
from app.models.bars import Interval
from tests.property.test_expr_properties import walk
from tests.property.test_schematic_properties import context

ALL = templates(Interval.MIN1)
FILL = {"number": "sma(close, 3)", "bool": "close > open"}


def filled(t: Template) -> str:
    """The template with a value in each empty pin."""
    return HOLE.sub(lambda m: f"({FILL[HOLES[m[1]]]})", t.text)


def test_the_whole_language_can_be_added() -> None:
    ops = {b.op for t in ALL for b in draft([t.text], None).blocks}
    usable = {s.id for s in CATALOG.values() if refused(s, Interval.MIN1) is None}
    logic = {"and", "or", "not", "then", "negate"}
    assert {*FUNCTIONS, *NAMES, *COMPARISONS, *logic, "+", "-", "*", "/", "**"} <= ops
    assert usable == {op.partition(".")[0] for op in ops} & CATALOG.keys()


@pytest.mark.parametrize("t", ALL, ids=lambda t: t.text)
def test_a_template_is_what_it_says(t: Template) -> None:
    assert t.label == HOLE.sub("_", t.text)
    tree = parse(filled(t))
    assert Probes(tree, Interval.MIN1).parts[id(tree)].kind == t.kind
    # An empty pin takes what the list says it does, in the drawing's order.
    blocks = draft([t.text], None).blocks
    assert [p.takes for b in blocks for p in b.pins if p.read and not (p.block or p.text)
            and p.block is None][: len(t.takes)] == t.takes  # fmt: skip


def test_each_is_listed_once_and_a_daily_chart_has_no_hour() -> None:
    texts = [t.text for t in ALL]
    assert len(texts) == len(set(texts))
    daily = {t.text for t in templates(Interval.D1)}
    assert {t for t in texts if t not in daily if "order_flow" not in t} == {
        "hour",
        "minute",
        "vwap()",
    }


def test_a_saved_expression_is_listed_by_its_name_unless_it_no_longer_reads() -> None:
    saved = {"dip": "rsi(14) < 30", "gone": "$dip and $deleted"}
    mine = [t for t in templates(Interval.D1, list(saved), saved.get) if t.text.startswith("$")]
    assert [(t.text, t.kind, t.group) for t in mine] == [("$dip", "bool", "Saved expressions")]


@pytest.mark.parametrize("t", [t for t in ALL if t.group != "Indicators"], ids=lambda t: t.text)
def test_a_block_changes_to_all_that_it_offers(t: Template) -> None:
    whole = filled(t)
    s = draft([whole], None)
    at = s.blocks[s.root].pins[0].block
    assert at is not None
    b = s.blocks[at]
    assert b.edit is not None
    assert not b.edit.ops or b.op in b.edit.ops
    for op in b.edit.ops:
        got = edited([whole], Change(do="change", block=at, op=op), None)
        assert got.whole
        assert draft(got.texts, None).blocks[got.block or 0].op == op


@pytest.mark.parametrize("name", PARAMS)
def test_a_functions_parameters_left_out_are_its_defaults(name: str) -> None:
    t = next(t for t in ALL if t.text.startswith(f"{name}("))
    frame = walk(3, 260)
    node = parse(filled(t))
    given, left = params_of(node)
    assert [p.name for p in given + left] == [p.name for p in PARAMS[name]]
    text, plain = filled(t), compile_expression(filled(t), Interval.D1)(context(frame))
    if left:
        s = draft([text], None)
        at = s.blocks[s.root].pins[0].block or 0
        last = len(s.blocks[at].pins) + len(left) - 1
        assert left[-1].default is not None
        got = edited([text], Give(do="give", block=at, pin=last, text=left[-1].default), None)
        text = got.texts[0]
        assert params_of(parse(text))[1] == []
    np.testing.assert_array_equal(compile_expression(text, Interval.D1)(context(frame)), plain)


@pytest.mark.parametrize("name", [s.id for s in CATALOG.values() if not refused(s, Interval.MIN1)])
def test_an_indicators_parameters_left_out_are_its_defaults(name: str) -> None:
    spec = CATALOG[name]
    node = parse(f"{name}()")
    given, left = params_of(node)
    assert not given
    assert [p.key for p in left] == [p.name for p in spec.params]
    for p in left:
        if p.default is None or (p.options and p.default not in p.options):
            continue  # a value the language cannot write, such as a time zone's
        call = parse(f"{name}({p.key}={p.default})")
        assert isinstance(call, Call)
        assert text_of(call) == f"{name}({p.key}={p.default})"
        assert resolve_params(spec, bind(spec, call)) == spec.defaults()
