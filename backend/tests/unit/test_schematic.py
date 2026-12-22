"""The gate schematic (``app.analysis.schematic``, LK12): what is a pin and what a parameter for
every function of the language, a saved expression as a block of its own, one block for what is
written twice, and a form's rule against its lanes on every bar."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis.expr import ExpressionError, Node, parse, placed, text_of
from app.analysis.expr_eval import FUNCTIONS, Context
from app.analysis.lanes import lanes_of, states_of
from app.analysis.schematic import ROLES, Block, Schematic, expression, operands, rule
from app.analysis.watch import holding, truths_of, verdicts
from app.display import MINUS
from app.indicators.catalog import CATALOG
from app.models.bars import Interval
from app.models.screens import (
    FilterGroup,
    FilterRow,
    ScreenFilters,
    ScreenIndicator,
    ScreenOperand,
)
from tests.unit.test_lanes import ALL, groups_filters, inputs_of, one, text_row, walk

C, D, X = "close > open", "close < open", "close"
#: Each function: a call of it, its label, and what comes in by a pin (the rest are parameters).
CALLS: dict[str, tuple[str, str, list[str]]] = {
    **{f: (f"{f}({X}, 5)", f"{f} 5", [X]) for f in (
        "lag", "change", "pct", "rising", "falling", "mean", "std", "zscore", "highest", "lowest",
        "slope", "percentile_rank",
    )},
    **{f: (f"{f}({X})", f, [X]) for f in ("abs", "log", "sqrt", "sign")},
    **{f: (f"{f}({X}, 3)", f, [X, "3"]) for f in ("min", "max", "cross_above", "cross_below")},
    **{f: (f"{f}({C}, 5)", f"{f} 5", [C]) for f in ("within", "count", "bars_since", "held")},
    **{f: (f"{f}({C})", f, [C]) for f in ("rose", "fell")},
    "if": (f"if({C}, {X}, 3)", "if", [C, X, "3"]),
    "clip": (f"clip({X}, 1, 3)", "clip", [X, "1", "3"]),
    "at_least": (f"at_least(1, {C}, {D})", "at least 1 of 2", [C, D]),
    "score": (f"score({C}, 2, {D}, -1)", "score", [C, D]),
    "schmitt": (f"schmitt({X}, 1, 3, 9)", "schmitt 1 3 9", [X]),
    "latch": (f'latch({C}, {D}, 9, "set")', "latch 9 set", [C, D]),
    "toggle": (f"toggle({C}, {D})", "toggle", [C, D]),
    "value_when": (f"value_when({C}, {X}, 9)", "value_when 9", [C, X]),
    "highest_since": (f"highest_since({C}, {X})", "highest_since", [C, X]),
    "lowest_since": (f"lowest_since({C}, {X})", "lowest_since", [C, X]),
    "count_since": (f"count_since({C}, {D})", "count_since", [C, D]),
    "days_to": ('days_to("holiday")', 'days_to("holiday")', []),
}  # fmt: skip
#: Their pins need no name: the order they are written in is the way they read.
IN_ORDER = {"min", "max", "cross_above", "cross_below", "at_least"}


def drawn(text: str, saved: dict[str, str] | None = None) -> Schematic:
    frame = walk()
    ctx = Context(frame, lambda i, p: CATALOG[i].run(frame, p))
    return expression(text, (saved or {}).get, Interval.D1, ctx, ALL)


def comes_in(s: Schematic, b: Block) -> list[str]:
    return [p.text or "" if p.block is None else s.blocks[p.block].text for p in b.pins if p.read]


def test_every_function_has_its_label_and_its_pins() -> None:
    assert set(CALLS) == set(FUNCTIONS)  # a new function says here what its pins are
    for f, (text, label, pins) in CALLS.items():
        s = drawn(text)
        b = s.blocks[s.root]
        assert (b.op, b.label, comes_in(s, b)) == (f, label, pins)
        roles = [p.role for p in b.pins if p.read]
        if len(pins) < 2 or f in IN_ORDER:
            assert roles == [None] * len(pins), f
        elif f == "score":
            assert roles == ["[2.00]", f"[{MINUS}1.00]"]
        else:
            assert roles == list(ROLES[f]), f


def test_a_sequence_names_its_steps_and_its_bars() -> None:
    s = drawn(f"{C} then {D} within 3 to 10 while volume > 0 then {C} within 5")
    last = s.blocks[s.root]
    first = s.blocks[last.pins[0].block or 0]
    assert (last.op, last.label, first.label) == ("then", "then within 5", "then within 3 to 10")
    assert [p.role for p in first.pins if p.read] == ["first", "then", "while"]
    assert comes_in(s, first) == [C, D, "volume > 0"]
    assert first.text == f"{C} then {D} within 3 to 10 while volume > 0"
    (place,) = first.places
    assert s.lines[0][place.start : place.end] == first.text  # a link of a chain has its place


def test_an_indicators_parameters_are_its_own_and_its_output_named() -> None:
    s = drawn("bb(20, mult=2).upper - sma(close, 50) > 0")
    assert [(b.op, b.label, b.kind) for b in s.blocks] == [
        ("bb.upper", "bb(20, mult=2).upper", "price"),
        ("sma", "sma(close, 50)", "price"),
        ("-", "-", "price"),
        (">", ">", None),
    ]
    assert not any(p.read for b in s.blocks[:2] for p in b.pins)
    assert comes_in(s, s.blocks[3]) == ["bb(20, mult=2).upper - sma(close, 50)", "0"]


def test_what_is_written_twice_is_one_block_with_both_places() -> None:
    text = "rsi(14) < 30 or (rsi( 14 ) > 70)"
    s = drawn(text)
    (rsi,) = [b for b in s.blocks if b.op == "rsi"]
    assert [text[p.start : p.end] for p in rsi.places] == ["rsi(14)", "rsi( 14 )"]
    assert len(s.blocks) == 4
    over = next(b for b in s.blocks if b.op == ">")
    assert [text[p.start : p.end] for p in over.places] == ["rsi( 14 ) > 70"]  # no parentheses


def test_a_saved_expression_is_a_block_over_its_own_parts() -> None:
    saved = {"dip": "rsi(14) < 30", "low": "$dip and close < $line", "line": "50", "n": "14"}
    text = "$low or rsi(14) < 30 or not $dip or rsi($n) > 60"
    s = drawn(text, saved)
    assert [b.op for b in s.blocks if b.op.startswith("$")] == ["$dip", "$line", "$low", "$dip"]
    low = next(b for b in s.blocks if b.op == "$low")
    inside = s.blocks[low.pins[0].block or 0]
    assert (inside.op, inside.text) == ("and", "rsi(14) < 30 and close < 50")
    assert low.states == inside.states
    # Its parts stand at the name in the text; the same words outside it are another block.
    assert {(p.start, p.end) for b in (low, inside) for p in b.places} == {(0, 4)}
    below = [b for b in s.blocks if b.text == "rsi(14) < 30"]
    assert len(below) == 3  # in $low's $dip, in the $dip alone, and in the text itself
    assert len({b.states for b in below}) == 1
    (line,) = [b for b in s.blocks if b.op == "$line"]
    assert [(p.text, p.read) for p in line.pins] == [("50", True)]
    # A saved length is a parameter: its indicator is the one that is written out.
    rsi = [[text[p.start : p.end] for p in b.places] for b in s.blocks if b.op == "rsi"]
    assert rsi == [["$low"], ["rsi(14)", "rsi($n)"], ["$dip"]]
    whole = drawn("$outer", {"outer": "$dip", "dip": "close > open"})
    assert [b.op for b in whole.blocks] == ["close", "open", ">", "$dip", "$outer"]


def test_a_place_never_outlives_its_node() -> None:
    """The places are kept by ``id()``: a node that the parser dropped (the number of a negative
    one, a chain's inner sums) must not leave its place to another."""
    text = " + ".join(f"(-{i} * -({i} - close))" for i in range(1, 16))
    tree, places = placed(text)

    def check(node: Node) -> None:
        place = places[id(node)]
        assert text_of(parse(text[place.start : place.end])) == text_of(node)
        for _, x in operands(node):
            check(x)

    check(tree)


def test_an_error_is_the_languages_own() -> None:
    with pytest.raises(ExpressionError, match="col 9"):
        drawn("close > nothing")


def _row(s: Schematic, line: str) -> Block:
    at = s.lines.index(line)
    whole = (at, 0, len(line))
    return next(b for b in s.blocks if whole in [(p.line, p.start, p.end) for p in b.places])


def test_a_forms_rule_is_its_lanes_on_every_bar() -> None:
    frame, filters = walk(), groups_filters()
    inputs = inputs_of(filters, frame)
    items, v = lanes_of(filters, inputs, frame, Interval.D1, ALL)
    s = rule(filters, inputs, frame, Interval.D1, ALL)
    assert s.lines == [
        "Price > SMA 10", "Price < 101.00", "close > open",
        "close > sma(10) and rsi(7) < 60 and close > open", "Price crosses above SMA 10",
    ]  # fmt: skip
    for line in s.lines:
        lane = next(i for i in items if i.label == line)
        assert _row(s, line).states == states_of(lane.truths)
    root = s.blocks[s.root]
    assert (root.op, root.states) == ("and", states_of(truths_of(v)))
    either, two = (s.blocks[p.block or 0] for p in root.pins)
    assert (either.op, either.label) == ("or", "or")
    assert (two.op, two.label) == ("at_least", "at least 2 of 3")
    assert [p.line for p in two.places] == [2, 3, 4]
    for gate, label in ((either, "any of"), (two, "at least 2 of 3")):
        assert gate.states == states_of(next(i for i in items if i.label == label).truths)
    price, ma = (next(b for b in s.blocks if b.label == x) for x in ("Price", "SMA 10"))
    assert (price.op, price.kind, len(price.places), len(ma.places)) == ("operand", "price", 3, 2)
    assert [s.lines[p.line][p.start : p.end] for p in ma.places] == ["SMA 10"] * 2
    assert price.values == frame.close.tolist()
    # The two rows that read close > open read one block.
    (over,) = [b for b in s.blocks if b.text == "close > open"]
    assert [p.line for p in over.places] == [2, 3]


def test_a_rows_band_the_weights_and_the_bars_it_must_hold() -> None:
    price = ScreenOperand(field="price")
    filters = one(
        FilterRow(left=price, op="lt", right=ScreenOperand(value=99.0), until=101.0),
        text_row("close > open", weight=2.5),
        FilterRow(left=ScreenOperand(expr="rsi(7) + 1"), op="gt", right=ScreenOperand(expr="50")),
        op="score", threshold=2.0,
    )  # fmt: skip
    frame = walk()
    inputs = inputs_of(filters, frame)
    s = rule(filters, inputs, frame, Interval.D1, ALL, hold_bars=3)
    assert s.lines == ["Price < 99.00 until > 101.00", "close > open", "rsi(7) + 1 > 50"]
    held = s.blocks[s.root]
    assert (held.op, held.label) == ("held", "held 3 bars")
    v = verdicts(filters.groups, frame, inputs.outputs)
    assert held.states == states_of(truths_of(holding(v, 3)))
    score = s.blocks[held.pins[0].block or 0]
    assert (score.label, score.states) == ("score of at least 2.00", states_of(truths_of(v)))
    assert [p.role for p in score.pins] == ["[1.00]", "[2.50]", "[1.00]"]
    band = _row(s, s.lines[0])
    assert (band.op, band.label) == ("<", "< until > 101.00")
    assert [(p.text, p.read) for p in band.pins if p.block is None] == [("99.00", True)]
    plus = next(b for b in s.blocks if b.op == "+")
    (at,) = plus.places
    assert s.lines[2][at.start : at.end] == "rsi(7) + 1"


def test_one_name_for_two_indicators_is_two_blocks() -> None:
    rows = [
        FilterRow(left=ScreenOperand(indicator=i, output="rsi"), op="lt",
                  right=ScreenOperand(value=40.0 + i))
        for i in range(3)
    ]  # fmt: skip
    filters = ScreenFilters(
        indicators=[ScreenIndicator(id="rsi", params={"source": x}) for x in ("close", "high")]
        + [ScreenIndicator(id="rsi", params={"source": "close"})],
        groups=[FilterGroup(rows=rows)],
    )
    frame = walk()
    s = rule(filters, inputs_of(filters, frame), frame, Interval.D1, ALL)
    close, high = (b for b in s.blocks if b.op == "operand")
    assert [p.line for p in close.places] == [0, 2]
    assert [p.line for p in high.places] == [1]
    assert close.values != high.values


def _below(x: float) -> FilterRow:
    return FilterRow(left=ScreenOperand(expr="close / 1000"), op="lt",
                     right=ScreenOperand(value=x))  # fmt: skip


def _of(*groups: FilterGroup, hold_bars: int = 1) -> Schematic:
    frame, filters = walk(), ScreenFilters(groups=list(groups))
    return rule(
        filters, inputs_of(filters, frame), frame, Interval.D1, ALL, hold_bars=hold_bars
    )  # fmt: skip


def test_what_is_only_written_alike_is_not_one_block() -> None:
    """Constants and weights are written with two decimals: every gate is still what its own pins
    make it, on every bar."""
    near = [_below(x) for x in (0.098, 0.099, 0.1, 0.101, 0.102)]
    rng = np.random.default_rng(12)
    split = 0
    for _ in range(40):
        s = _of(*(
            FilterGroup(op=op, rows=[near[i] for i in rng.choice(5, 3, replace=False)])
            for op in ("and", "or", "and")
        ))  # fmt: skip
        rows = [b for b in s.blocks if b.op == "<"]
        split += len({b.states for b in rows}) > 1 == len({b.text for b in rows})
        for b in s.blocks:
            if b.op in ("and", "or"):
                into = [s.blocks[p.block or 0].states or "" for p in b.pins]
                first = min if b.op == "and" else max  # a decided bar: 0 < 1
                assert b.states == "".join(first(bar) for bar in zip(*into, strict=True))
    assert split > 30

    def score(*weights: float) -> FilterGroup:
        rows = [r.model_copy(update={"weight": w}) for r, w in zip(near[1:3], weights, strict=True)]
        return FilterGroup(op="score", threshold=2.0, rows=rows)

    s = _of(score(2.0, 1.0), score(1.0, 2.0), score(2.001, 1.0))
    assert [b.label for b in s.blocks].count("score of at least 2.00") == 3
    band = _below(0.1).model_copy(update={"until": 0.101})
    s = _of(FilterGroup(rows=[band, band.model_copy(update={"until": 0.102}), band]))
    assert len([b for b in s.blocks if b.op == "<"]) == 2


def test_a_gate_stands_on_its_own_groups_lines() -> None:
    up, down, over = (text_row(f"close {x}") for x in ("> 3", "< 3", "> 4"))
    s = _of(
        FilterGroup(op="or", rows=[up, down]), FilterGroup(op="or", rows=[up, over]), hold_bars=2
    )
    gates = [b for b in s.blocks if b.op in ("or", "and", "held")]
    assert [(b.op, [p.line for p in b.places]) for b in gates] == [
        ("or", [0, 1]), ("or", [2, 3]), ("and", [0, 1, 2, 3]), ("held", [0, 1, 2, 3]),
    ]  # fmt: skip


def test_a_regime_is_named() -> None:
    row = FilterRow(left=ScreenOperand(field="regime"), op="in",
                    right=ScreenOperand(values=[-1.0, 1.0]))  # fmt: skip
    frame, filters = walk(), one(row)
    inputs = inputs_of(filters, frame)
    regimes = np.resize([-1.0, 0.0, 1.0], len(frame))
    inputs = inputs._replace(outputs=[{**inputs.outputs[-1], "regime": regimes}])
    s = rule(filters, inputs, frame, Interval.D1, ALL)
    regime, inside = s.blocks
    assert regime.names == {"-1": "reversion", "0": "random", "1": "trend"}
    assert s.lines == [f"{regime.label} in {{reversion, trend}}"]
    assert (inside.op, (inside.states or "")[:3]) == ("in", "101")
