"""The Logic analyzer's lanes and marks (``app.analysis.lanes``, LK9): every gate's lane against
the join of the lanes under it on every bar, the rule's lane against the watcher's verdicts, the
folding and the twelve lanes, and the marks by hand: a firing, a swallowed edge and why."""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.analysis.expr import Node, parse, text_of
from app.analysis.expr_eval import Context, compile_expression
from app.analysis.lanes import (
    MAX_LANES,
    Firing,
    Item,
    arranged,
    keys_of,
    lanes_of,
    marks_of,
    shown,
)
from app.analysis.missing import Join, split
from app.analysis.screen import expressions, gated
from app.analysis.watch import (
    RuleInputs,
    WatchState,
    fell_short,
    holding,
    rule_params,
    step,
    verdicts,
)
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import (
    FilterGroup,
    FilterRow,
    ScreenFilters,
    ScreenIndicator,
    ScreenOperand,
)

ALL = slice(0, None)


def frame_of(x: FloatArray) -> BarFrame:
    return BarFrame.from_columns(
        time=np.arange(len(x)) * 86_400, open=np.roll(x, 1), high=x * 1.02, low=x * 0.98, close=x,
        volume=np.ones(len(x)),
    )  # fmt: skip


def walk(n: int = 90, seed: int = 4) -> BarFrame:
    return frame_of(100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.02, n))))


def text_row(text: str, **more: Any) -> FilterRow:
    return FilterRow(left=ScreenOperand(expr=text), **more)


def one(*rows: FilterRow, **group: Any) -> ScreenFilters:
    return ScreenFilters(groups=[FilterGroup(rows=list(rows), **group)])


def inputs_of(filters: ScreenFilters, frame: BarFrame) -> RuleInputs:
    specs, params = rule_params(filters)
    ctx = Context(frame, lambda i, p: CATALOG[i].run(frame, p))
    exprs = expressions(filters, Interval.D1)
    last = {"price": frame.close, **{f"={text}": c(ctx) for text, c in exprs.items()}}
    outputs = [*(spec.run(frame, p) for spec, p in zip(specs, params, strict=True)), last]
    return RuleInputs(specs, params, outputs, exprs, ctx)


def tree(filters: ScreenFilters, frame: BarFrame, window: slice = ALL) -> list[Item]:
    return lanes_of(filters, inputs_of(filters, frame), frame, Interval.D1, window)[0]


def held(item: Item, k: int) -> bool | None:
    return None if math.isnan(item.truths[k]) else bool(item.truths[k] == 1)


GATED = [
    "close > sma(10) and rsi(7) < 60 and close > open",
    "close > sma(10) or not (rsi(7) < 50)",
    "at_least(2, close > sma(10), rsi(7) < 50, close > open, high > open * 1.01)",
    "score(close > sma(10), 2, rsi(7) < 50, 1.5, close > open, -1) >= 1.5",
    "3 > score(close > sma(30), 2, not (rsi(7) < 50 and close > open), 1.5)",
    "at_least(1, held(close > open, 2), close > sma(5) then close < sma(5) within 3) and high > 0",
]


def nodes(node: Node, depth: int = 0) -> list[tuple[Node, int, Join | None]]:
    """An expression's gates and leaves in the order they are read, each before its parts."""
    found = split(node)
    if found is None:
        return [(node, depth, None)]
    join, parts = found
    return [(node, depth, join), *(x for part in parts for x in nodes(part, depth + 1))]


@pytest.mark.parametrize("text", GATED)
def test_a_gates_lane_is_the_join_of_the_lanes_under_it_on_every_bar(text: str) -> None:
    frame = walk()
    items = tree(one(text_row(text)), frame)
    whole = compile_expression(text, Interval.D1)(
        Context(frame, lambda i, p: CATALOG[i].run(frame, p))
    )
    np.testing.assert_array_equal(items[0].truths, whole)
    walked = nodes(parse(text))
    assert [i.depth for i in items] == [d for _, d, _ in walked]
    gates = 0
    for at, (node, depth, join) in enumerate(walked):
        if join is None:
            assert text_of(node) in items[at].label
            continue
        gates += 1
        end = next((k for k in range(at + 1, len(walked)) if walked[k][1] <= depth), len(walked))
        under = [items[k] for k in range(at + 1, end) if walked[k][1] == depth + 1]
        for bar in range(len(frame)):
            want = gated(join.gate, [held(i, bar) for i in under], join.op)
            assert held(items[at], bar) is want, (text_of(node), bar)
    assert gates >= 1
    assert {"0", "1"} <= set(shown(items, [], False)[0][0].states)


def groups_filters() -> ScreenFilters:
    sma = ScreenIndicator(id="sma", params={"length": 10})
    price, ma = ScreenOperand(field="price"), ScreenOperand(indicator=0, output="ma")
    return ScreenFilters(
        indicators=[sma],
        groups=[
            FilterGroup(rows=[
                FilterRow(left=price, op="gt", right=ma),
                FilterRow(left=price, op="lt", right=ScreenOperand(value=101.0)),
            ], op="or"),
            FilterGroup(rows=[
                text_row("close > open"), text_row(GATED[0]),
                FilterRow(left=price, op="crosses_above", right=ma),
            ], op="at_least", k=2),
        ],
    )  # fmt: skip


def test_the_rule_and_its_groups_are_the_watchers_own_verdicts_on_every_bar() -> None:
    frame, filters = walk(), groups_filters()
    read = inputs_of(filters, frame)
    items, v = lanes_of(filters, read, frame, Interval.D1, ALL)
    np.testing.assert_array_equal(v, verdicts(filters.groups, frame, read.outputs))
    np.testing.assert_array_equal(items[0].truths, np.where(v < 0, np.nan, v))
    assert [(i.depth, i.label) for i in items[:4]] == [
        (0, "Rule"), (1, "any of"), (2, "Price > SMA 10"), (2, "Price < 101.00"),
    ]  # fmt: skip
    a, b = (
        next(k for k, i in enumerate(items) if i.label == x) for x in ("any of", "at least 2 of 3")
    )
    for bar in range(len(frame)):
        both = [held(items[a], bar), held(items[b], bar)]
        assert held(items[0], bar) is (False if False in both else None if None in both else True)
        rows = [items[2], items[3]]
        assert (held(items[a], bar) is True) is (True in [held(i, bar) for i in rows])


def test_the_values_are_the_sides_that_move() -> None:
    frame = walk()
    items = tree(groups_filters(), frame)
    left, right = items[2].left, items[2].right
    assert left is not None
    assert right is not None
    np.testing.assert_array_equal(left, frame.close)
    np.testing.assert_allclose(right[9], np.mean(frame.close[:10]), rtol=1e-12)
    assert math.isnan(right[8])  # its warm-up
    assert items[3].right is None  # 101 is in the label
    assert items[0].left is None
    score = tree(one(text_row(GATED[3])), frame)[0]
    assert score.left is not None  # a score's sum on each bar
    assert {round(float(x), 9) for x in score.left if not math.isnan(x)} <= {
        -1.0, 0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.5,
    }  # fmt: skip


def test_a_window_is_a_cut_of_the_whole_history() -> None:
    frame, filters = walk(), groups_filters()
    whole, part = tree(filters, frame), tree(filters, frame, slice(30, 50))
    for a, b in zip(whole, part, strict=True):
        assert (a.label, a.depth) == (b.label, b.depth)
        np.testing.assert_array_equal(a.truths[30:50], b.truths)
        if a.left is not None:
            assert b.left is not None
            np.testing.assert_array_equal(a.left[30:50], b.left)


def test_one_row_is_its_own_rule_unless_its_group_weighs_it() -> None:
    frame = walk()
    (alone,) = tree(one(text_row("close > open")), frame)
    assert (alone.depth, alone.label) == (0, "close > open")
    # a score of at least 0 with a weight of -1: the rule is the row's opposite
    rule, row = tree(one(text_row("close > open", weight=-1), op="score", threshold=0), frame)
    np.testing.assert_array_equal(rule.truths, 1 - row.truths)
    assert rule.label == "Rule: score of at least 0.00"


# --------------------------------------------------------------------- what is on screen


def item(depth: int, label: str) -> Item:
    return Item(
        depth, label, "number", np.array([1.0, 0.0, math.nan]), np.array([1.5, math.nan, 2])
    )


#: Rule > group 1 (row, gate > two parts) and group 2 (row).
SMALL = [item(d, x) for d, x in [(0, "Rule"), (1, "g1"), (2, "a"), (2, "gate"), (3, "p"), (3, "q"),
                                 (1, "g2"), (2, "b")]]  # fmt: skip


def labels(
    toggled: Sequence[int], items: Sequence[Item] = SMALL, several: bool = True
) -> list[str]:
    return [x.label for x in shown(items, toggled, several)[0]]


def test_groups_start_open_and_expressions_folded() -> None:
    assert labels([]) == ["Rule", "g1", "a", "gate", "g2", "b"]
    assert labels([3]) == ["Rule", "g1", "a", "gate", "p", "q", "g2", "b"]
    assert labels([1, 3]) == ["Rule", "g1", "g2", "b"]  # inside a folded group nothing shows
    assert labels([0, 99]) == labels([])  # the rule does not fold; an id of another rule is no id
    lanes, more = shown(SMALL, [3], True)
    assert more == 0
    assert [(x.id, x.folds, x.open) for x in lanes if x.folds] == [
        (1, True, True), (3, True, True), (6, True, True),
    ]  # fmt: skip
    assert lanes[0].states == "10-"
    assert lanes[0].left == [1.5, None, 2.0]
    assert lanes[0].right is None


def test_a_rule_of_one_group_shows_its_rows_folded() -> None:
    items = [item(0, "Rule: all of"), item(1, "gate"), item(2, "p"), item(1, "b")]
    assert labels([], items, several=False) == ["Rule: all of", "gate", "b"]
    assert labels([1], items, several=False) == ["Rule: all of", "gate", "p", "b"]


def test_twelve_lanes_and_a_fold_makes_room() -> None:
    items = [item(0, "Rule"), item(1, "g1"), *(item(2, f"a{k}") for k in range(10)), item(1, "g2"),
             item(2, "b")]  # fmt: skip
    lanes, more = shown(items, [], True)
    assert (len(lanes), more) == (MAX_LANES, 2)
    lanes, more = shown(items, [1], True)
    assert ([x.label for x in lanes], more) == (["Rule", "g1", "g2", "b"], 0)


def test_the_lanes_past_twelve_are_shown_next_under_the_rules_own() -> None:
    items = [item(0, "Rule: all of"), *(item(1, f"a{k}") for k in range(20))]  # nothing folds
    seen: list[str] = []
    for skip, left in ((0, 9), (11, 0)):
        lanes, more = shown(items, [], False, skip)
        assert (lanes[0].label, more) == ("Rule: all of", left)
        seen += [x.label for x in lanes[1:]]
    assert seen == [f"a{k}" for k in range(20)]


def bused(
    *buses: Sequence[str], toggled: Sequence[int] = (), items: Sequence[Item] = SMALL
) -> list[tuple[int, int, str]]:
    lanes, more = shown(items, toggled, True, 0, buses)
    assert more == 0
    return [(x.id, x.depth, x.label) for x in lanes]


def test_a_bus_stands_under_the_rule_in_its_lanes_place_and_opens_to_them() -> None:
    assert bused(["b", "a"]) == [
        (0, 0, "Rule"), (-1, 1, "Bus of 2 lanes"), (1, 1, "g1"), (3, 2, "gate"), (6, 1, "g2"),
    ]  # fmt: skip
    # opened: its lanes in the rule's order, whatever the order they were picked in
    assert bused(["b", "a"], toggled=[-1])[1:4] == [
        (-1, 1, "Bus of 2 lanes"), (2, 2, "a"), (7, 2, "b"),
    ]  # fmt: skip
    rule, bus, *_ = shown(SMALL, [], True, 0, [["b", "a"]])[0]
    assert (bus.key, bus.states, bus.folds, bus.open) == ("bus:0", "", True, False)
    assert bus.bits is not None
    assert [(b.key, b.label, b.states) for b in bus.bits] == [("a", "a", "10-"), ("b", "b", "10-")]
    assert rule.bits is None


def test_a_lane_in_a_bus_keeps_what_it_opens_to() -> None:
    got = bused(["gate", "b"], toggled=[-1, 3])
    assert got[1:6] == [(-1, 1, "Bus of 2 lanes"), (3, 2, "gate"), (4, 3, "p"), (5, 3, "q"),
                        (7, 2, "b")]  # fmt: skip
    # a part of it in a bus of its own is not under it any more
    got = bused(["gate", "b"], ["p", "a"], toggled=[-1, -2, 3])
    assert [x for x in got if x[1] > 0] == [
        (-1, 1, "Bus of 2 lanes"), (3, 2, "gate"), (5, 3, "q"), (7, 2, "b"),
        (-2, 1, "Bus of 2 lanes"), (2, 2, "a"), (4, 2, "p"), (1, 1, "g1"), (6, 1, "g2"),
    ]  # fmt: skip


def test_a_lane_names_the_lanes_over_it_but_for_the_rules() -> None:
    over = {x.key: x.under for x in shown(SMALL, [3], True)[0]}
    assert (over["Rule"], over["g1"], over["p"], over["b"]) == ([], [], ["g1", "gate"], ["g2"])
    # passed over on the first page, they are still over it
    assert [(x.key, x.under) for x in shown(SMALL, [3], True, 3)[0]][:2] == [
        ("Rule", []), ("p", ["g1", "gate"]),
    ]  # fmt: skip
    opened = shown(SMALL, [-1], True, 0, [["b", "a"]])[0]
    assert next(x.under for x in opened if x.key == "b") == ["bus:0"]


def test_a_bus_takes_only_lanes_of_this_rule_and_each_once() -> None:
    plain = bused()
    assert bused(["a", "of another rule"]) == plain  # one lane is no bus
    assert bused(["Rule", "a"]) == plain  # the rule's own lane stays the first
    assert bused(["a", "b"], ["b", "gate"]) == bused(["a", "b"])  # the first bus has it
    assert [x[0] for x in bused(["a", "gone"], ["b", "gate"])][:2] == [0, -2]  # its own number


def test_the_second_lane_of_a_text_has_a_key_of_its_own() -> None:
    items = [item(0, "Rule"), item(1, "any of"), item(2, "x"), item(1, "any of"), item(2, "x")]
    assert keys_of(items) == ["Rule", "any of", "x", "any of #2", "x #2"]
    assert bused(["x", "x #2"], toggled=[-1], items=items)[2:4] == [(2, 2, "x"), (4, 2, "x")]


@given(st.data())
def test_every_lane_is_shown_once_whatever_is_in_a_bus(data: st.DataObject) -> None:
    depths = [0]
    for _ in range(data.draw(st.integers(2, 14))):
        depths.append(data.draw(st.integers(1, depths[-1] + 1)))
    items = [item(d, str(at)) for at, d in enumerate(depths)]
    names = st.sampled_from([str(at) for at in range(len(items))])
    buses = data.draw(st.lists(st.lists(names, min_size=2, max_size=5), max_size=4))
    got = arranged(items, buses)
    assert sorted(e.id for e in got if e.id >= 0) == list(range(len(items)))
    assert got[0].id == 0
    # a lane is one deeper than the lane it is under, at most
    assert all(b.item.depth <= a.item.depth + 1 for a, b in itertools.pairwise(got))
    assert all(e.item.depth > 0 for e in got[1:])


# ---------------------------------------------------------------------------- the marks


def marks(v: Sequence[int], first: int = 0, logged: dict[int, str] | None = None, **firing: Any):  # noqa: ANN201 - a test's shape
    knobs: dict[str, Any] = {"trigger": "rearm", "rearm_bars": 3, **firing}
    got = marks_of(np.array(v, dtype=np.int8), Firing(**knobs), first, logged or {}, watcher=True)
    return [(m.at, m.kind, m.text) for m in got]


WOULD = "Would have fired: not in the log"


def test_an_edge_before_the_rearm_is_swallowed_and_says_how_far_it_was() -> None:
    #               0  1  2  3  4  5  6  7  8
    assert marks([0, 1, 0, 0, 1, 0, 0, 0, 1]) == [
        (1, "would", WOULD),
        (4, "swallowed", "Not fired: re-arm, 2 of 3 false bars in a row"),
        (8, "would", WOULD),
    ]
    assert marks([0, 1, 0, 0, 1], trigger="every") == [(1, "would", WOULD), (4, "would", WOULD)]


def test_an_edge_inside_the_cooldown_says_which_bar_of_it() -> None:
    assert marks([0, 1, 0, 1, 0, 1], trigger="every", cooldown=3) == [
        (1, "would", WOULD),
        (3, "swallowed", "Not fired: bar 2 of 3 of the cooldown"),
        (5, "would", WOULD),
    ]


def test_a_run_that_ends_before_held_for_is_told_on_the_bar_that_ended_it() -> None:
    #      0  1  2  3  4  5  6  7   8  9
    v = [0, 1, 1, 0, 1, 1, 1, 0, 1, -1, 1]
    assert marks(v, hold_bars=3) == [
        (3, "swallowed", "Not fired: true on 2 of 3 bars in a row"),
        (6, "would", WOULD),
        (9, "swallowed", "Not fired: true on 1 of 3 bars in a row"),
    ]  # the run on the last bar is still going: nothing to tell yet
    # an undecided bar cuts a run of a rule that already fired and still holds: no new edge
    assert marks([1, 1, 1, -1, 1, 0], hold_bars=3) == [(2, "would", WOULD)]


@given(st.lists(st.sampled_from([-1, 0, 1]), max_size=40), st.integers(1, 4))
def test_the_runs_that_fell_short_are_a_plain_loops(v: list[int], hold: int) -> None:
    told: list[tuple[int, int]] = []
    met = fresh = False
    run = 0
    for i, x in enumerate(v):
        if x == 1:
            fresh = not met if run == 0 else fresh
            run += 1
            met = met or run >= hold
            continue
        if fresh and 0 < run < hold:
            told.append((i, run))
        run = 0
        met = met and x != 0
    assert fell_short(np.array(v, dtype=np.int8), hold) == told


def test_the_log_is_drawn_whatever_the_rule_says_today() -> None:
    v = [0, 1, 0, 0, 1, 0]
    assert marks(v, logged={1: "Fired", 4: "Fired", 5: "Fired"}) == [
        (1, "fired", "Fired"), (4, "fired", "Fired"), (5, "fired", "Fired"),
    ]  # fmt: skip


def test_a_firing_logged_past_the_bars_asked_for_is_not_theirs() -> None:
    assert marks([0, 1, 0], logged={1: "Fired", 3: "Fired"}) == [(1, "fired", "Fired")]


def test_a_window_moves_no_mark() -> None:
    v = [0, 1, 0, 0, 1, 0, 0, 0, 1]
    assert marks(v, first=4) == [(at - 4, *rest) for at, *rest in marks(v) if at >= 4]


@given(
    st.lists(st.sampled_from([-1, 0, 1]), max_size=50), st.sampled_from(["rearm", "every"]),
    st.integers(1, 4), st.integers(0, 4), st.integers(1, 4),
)  # fmt: skip
def test_every_edge_is_told_once_and_a_mark_reads_no_later_bar(
    v: list[int], trigger: Any, rearm: int, cooldown: int, hold: int
) -> None:
    knobs: dict[str, Any] = {"trigger": trigger, "rearm_bars": rearm, "cooldown": cooldown}
    got = marks(v, hold_bars=hold, **knobs)
    x = np.array(v, dtype=np.int8)
    h = holding(x, hold)
    _, fires = step(x, WatchState(checked=0), hold=h, **knobs)
    assert [at for at, kind, _ in got if kind == "would"] == fires  # the watcher's own firings
    # every edge of the held rule is one mark: with no re-arm and no cooldown it fires
    _, edges = step(x, WatchState(checked=0), hold=h, trigger="every", rearm_bars=1, cooldown=0)
    short = {
        at for at, _, text in got if "bars in a row" in text and text.startswith("Not fired: true")
    }
    assert {at for at, _, _ in got} - short == set(edges)
    assert not short & set(edges)
    assert len({at for at, _, _ in got}) == len(got)
    for cut in range(len(v)):  # causal: a prefix's marks are the marks of the prefix
        assert marks(v[:cut], hold_bars=hold, **knobs) == [m for m in got if m[0] < cut]
