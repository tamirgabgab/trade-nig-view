"""The phase plane's kernel (``app.analysis.plane``, LK10): the region against the rule worked out
by hand on random points, the last bar's point in the region exactly when the rule is true on it
(on every bar, over rules of every kind), and what is held, fixed and blocks."""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np
import pytest

from app.analysis.expr_eval import Context
from app.analysis.plane import Region, Rule, axis_of, merged, pair, read, region
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import (
    FilterGroup,
    FilterRow,
    ScreenFilters,
    ScreenIndicator,
    ScreenOperand,
)
from tests.unit.test_lanes import frame_of, inputs_of, one, text_row, walk

RSI, FAST = "rsi(7)", "sma(5)"


def value_of(text: str, frame: BarFrame) -> FloatArray:
    return pair(text, "close", None, context(frame), Interval.D1, slice(0, len(frame)))[2][0].values


def context(frame: BarFrame) -> Context:
    return Context(frame, lambda i, p: CATALOG[i].run(frame, p))


def rule_at(filters: ScreenFilters, frame: BarFrame, at: int, bars: int = 40) -> Rule:
    window = slice(max(at + 1 - bars, 0), at + 1)
    return read(filters, inputs_of(filters, frame), frame, Interval.D1, window)


def plane_at(filters: ScreenFilters, frame: BarFrame, at: int, x: int = 0, y: int = 1) -> Region:
    rule = rule_at(filters, frame, at)
    return region(rule, rule.quantities[x], rule.quantities[y])


def inside(r: Region, x: float, y: float) -> bool:
    return any(a.x0 <= x <= a.x1 and a.y0 <= y <= a.y1 for a in r.rects)


def spots(r: Region, n: int = 300) -> list[tuple[float, float]]:
    rng = np.random.default_rng(3)
    xs, ys = rng.uniform(r.x.lo, r.x.hi, n), rng.uniform(r.y.lo, r.y.hi, n)
    return list(zip(xs.tolist(), ys.tolist(), strict=True))


BY_HAND: list[tuple[str, Callable[[float, float], bool]]] = [
    (f"{RSI} < 40 and close > {FAST}", lambda x, y: x < 40 and y > 0),
    (f"{RSI} < 40 or not (close > {FAST})", lambda x, y: x < 40 or not y > 0),
    (f"40 > {RSI} and {FAST} > sma(20) or {RSI} > 70", lambda x, y: (x < 40 and y > 0) or x > 70),
    (f"at_least(2, {RSI} < 60, close > {FAST}, {RSI} > 30)",
     lambda x, y: (x < 60) + (y > 0) + (x > 30) >= 2),
    (f"score({RSI} < 40, 2, close > {FAST}, -1) >= 1",
     lambda x, y: 2 * (x < 40) - (y > 0) >= 1),
]  # fmt: skip


@pytest.mark.parametrize(("text", "true"), BY_HAND)
def test_a_region_of_lines_is_the_rule_worked_out_by_hand(
    text: str, true: Callable[[float, float], bool]
) -> None:
    for at in (40, 61, 80):
        r = plane_at(one(text_row(text)), walk(), at)
        assert r.held == []
        assert r.fixed == {}
        got = [inside(r, x, y) for x, y in spots(r)]
        assert got == [true(x, y) for x, y in spots(r)]
        assert True in got
        assert False in got


def test_two_sides_that_move_are_a_gap_whose_line_is_zero() -> None:
    frame = walk()
    rule = rule_at(
        one(text_row(f"close > {FAST} and {RSI} > {FAST} and rsi(7) > rsi(14)")), frame, 80
    )
    price, mixed, rsi = rule.quantities
    assert (price.label, price.kind) == ("close vs sma(5)", "percent")
    ma = value_of(FAST, frame)
    np.testing.assert_allclose(price.values, (100 * (frame.close / ma - 1))[41:81], rtol=1e-12)
    # An RSI has no percent of its own, but against a price it is the price's gap.
    assert mixed.kind == "percent"
    assert (rsi.label, rsi.kind) == ("rsi(7) - rsi(14)", "number")
    r = region(rule, price, rsi)
    assert (r.x.lines, r.y.lines) == ([0.0], [0.0])


def test_one_number_is_set_against_its_own_change() -> None:
    frame = walk()
    rule = rule_at(one(text_row(f"{RSI} < 30")), frame, 80)
    state, speed = rule.quantities
    rsi = value_of(RSI, frame)
    assert speed.label == "rsi(7): 5-bar change"
    np.testing.assert_allclose(speed.values, (rsi[5:] - rsi[:-5])[36:76], rtol=1e-12)
    r = region(rule, state, speed)
    ((x0, x1, y0, y1),) = r.rects
    assert (x0, x1, y0, y1) == (r.x.lo, 30.0, r.y.lo, r.y.hi)


def test_a_line_across_both_axes_is_drawn_on_the_grid() -> None:
    frame = walk()
    window = slice(30, 81)
    rule = pair("rsi(7)", "rsi(14)", "rsi(7) < rsi(14) and rsi(14) < 55", context(frame),
                Interval.D1, window)  # fmt: skip
    r = region(rule, *rule.quantities)
    step = (r.x.hi - r.x.lo) / 160 + (r.y.hi - r.y.lo) / 160
    far = [(x, y) for x, y in spots(r) if abs(x - y) > step]
    assert [inside(r, x, y) for x, y in far] == [x < y < 55 for x, y in far]
    assert len(r.rects) <= 400


def form() -> ScreenFilters:
    price, ma = ScreenOperand(field="price"), ScreenOperand(indicator=0, output="ma")
    rsi = ScreenOperand(indicator=1, output="rsi")
    return ScreenFilters(
        indicators=[
            ScreenIndicator(id="sma", params={"length": 10}),
            ScreenIndicator(id="rsi", params={"length": 7}),
        ],
        groups=[
            FilterGroup(op="or", rows=[
                FilterRow(left=price, op="gt", right=ma),
                FilterRow(left=rsi, op="lt", right=ScreenOperand(value=35.0), until=55.0),
            ]),
            FilterGroup(op="xor", rows=[
                FilterRow(left=rsi, op="crosses_above", right=ScreenOperand(value=50.0)),
                text_row("held(close > open, 2)"), text_row(f"{RSI} < 60 and volume > 0"),
            ]),
        ],
    )  # fmt: skip


RULES = [
    *(one(text_row(text)) for text, _ in BY_HAND),
    form(),
    one(text_row(f"cross_above({RSI}, 50) or cross_below(close, {FAST})")),
    one(text_row(f"schmitt({RSI}, 30, 50) and close > {FAST}")),
    one(text_row(f"schmitt({RSI}, 60, 45, 10) or close < {FAST} * 0.98")),
    one(text_row(f"2 * {RSI} < 90 + close / {FAST} and {RSI} > lag({RSI}, 3)")),
    one(text_row(f"within(close > {FAST}, 3) and max({RSI}, 40) > 50 and close > {FAST}")),
    one(text_row(f"{RSI} == 50 or close > {FAST} and {RSI} != 50")),
]


@pytest.mark.parametrize("filters", RULES)
def test_the_last_bar_is_in_the_region_exactly_when_the_rule_is_true_on_it(
    filters: ScreenFilters,
) -> None:
    frame = walk(140, seed=9)
    whole = rule_at(filters, frame, 139, 140).met
    seen: set[bool] = set()
    for at in range(25, 140):
        rule = rule_at(filters, frame, at)
        assert np.array_equal(rule.met, whole[max(at - 39, 0) : at + 1], equal_nan=True)
        x, y = rule.quantities[:2]
        r = region(rule, x, y)
        if math.isnan(rule.met[-1]):
            continue
        assert inside(r, x.values[-1], y.values[-1]) == (rule.met[-1] == 1), at
        seen.add(bool(rule.met[-1]))
    assert seen == {True, False}


@pytest.mark.parametrize(
    "text",
    [
        "schmitt(open, 98, 103) and volume > 50",
        "not schmitt(open, 98, 103, 4) and volume > 50",
        "not schmitt(open, 103, 98, 4) or volume > 90",
        "rose(open < 100) or volume > 80",
        "not rose(volume > 50) and open > 97",
        "fell(open < 100 or volume > 60)",
        "open > 0.99 * sma(5) and volume < 2 * lag(volume, 1) - 3",
    ],
)
def test_the_region_is_the_rule_on_a_last_bar_that_stands_there(text: str) -> None:
    """Against the rule itself, on bars whose last one is moved to each place (LK16)."""
    rng = np.random.default_rng(11)
    n = 60
    opens, close, volumes = rng.normal(100, 3, n), rng.normal(100, 3, n), rng.uniform(0, 100, n)

    def frame(at: int, x: float, y: float) -> BarFrame:
        first, volume, c = (v[: at + 1].copy() for v in (opens, volumes, close))
        first[-1], volume[-1] = x, y
        return BarFrame.from_columns(np.arange(at + 1) * 86_400, first, c, c, c, volume=volume)

    held: set[bool] = set()
    for at in range(30, n):
        whole = frame(at, opens[at], volumes[at])
        rule = pair("open", "volume", text, context(whole), Interval.D1, slice(at - 20, at + 1))
        r = region(rule, *rule.quantities)
        for x, y in spots(r, 12):
            moved = context(frame(at, x, y))
            true = pair("open", "volume", text, moved, Interval.D1, slice(at, at + 1)).met[-1]
            assert inside(r, x, y) == (true == 1), (at, x, y)
        held.add(bool(r.held))
    assert held == ({False, True} if "rose" in text or "fell" in text else {False})


def test_a_held_condition_blocks_when_its_other_verdict_alone_would_shade() -> None:
    frame = frame_of(np.linspace(100, 140, 60) + np.sin(np.arange(60.0)))
    text = f"{RSI} < 40 and close > {FAST} and close < 90 and held(close > 0, 2)"
    rule = rule_at(one(text_row(text)), frame, 59)
    assert [q.label for q in rule.quantities] == ["rsi(7)", "close vs sma(5)", "close"]
    r = region(rule, *rule.quantities[:2])
    assert r.rects == []
    assert [(leaf.label, leaf.met, blocks) for leaf, blocks in r.held] == [
        ("close < 90", 0.0, True),
        ("held(close > 0, 2)", 1.0, False),
    ]
    # Two that are false hold it closed together: neither would open it alone.
    r = plane_at(one(text_row(f"{text} and close < 80")), frame, 59)
    assert [blocks for _, blocks in r.held] == [False, False, False]


def test_a_number_beside_an_axis_stands_at_its_value_and_is_told() -> None:
    frame = walk()
    rule = pair("close", RSI, f"close > {FAST} and {RSI} < 60", context(frame), Interval.D1,
                slice(30, 81))  # fmt: skip
    r = region(rule, *rule.quantities)
    ma = float(value_of(FAST, frame)[80])
    assert r.fixed == {FAST: (ma, "price")}
    assert r.x.lines == [ma]
    assert r.held == []


def test_a_number_written_in_two_ways_is_one_axis() -> None:
    frame = walk()
    text = "rsi() < 40 and rsi(14).rsi > 20 and 2 * rsi(length=14) < 90 and adx(14).adx < 30"
    rule = pair("rsi(14)", "adx(14)", text, context(frame), Interval.D1, slice(30, 81))
    r = region(rule, *rule.quantities)
    assert (r.held, r.fixed) == ([], {})
    assert (r.x.lines, r.y.lines) == ([20.0, 40.0], [30.0])
    # The form's price and RSI are the expression's.
    labels = [q.label for q in rule_at(form(), frame, 80).quantities]
    assert labels == ["Price vs SMA 10", "RSI 7 RSI", "volume"]


def test_two_indicators_of_one_name_are_two_axes() -> None:
    frame = walk()
    rsi = {"id": "rsi", "params": {"length": 7}}
    rows = [
        {"left": {"indicator": k, "output": "rsi"}, "op": "gt", "right": {"value": 20 + 10 * k}}
        for k in (0, 1, 0)
    ]
    filters = ScreenFilters.model_validate(
        {
            "indicators": [rsi, {**rsi, "params": {"length": 7, "source": "open"}}],
            "groups": [{"op": "and", "rows": rows}],
        }
    )
    rule = rule_at(filters, frame, 80)
    assert [q.label for q in rule.quantities] == ["RSI 7 RSI", "RSI 7 RSI (2)"]
    close, first = value_of(RSI, frame)[80], value_of("rsi(7, source=open)", frame)[80]
    assert [q.values[-1] for q in rule.quantities] == [close, first]


def test_two_numbers_with_no_value_yet_stay_two() -> None:
    text = f"close > sma(100) and close > sma(150) and {RSI} < 60"
    short = walk().take(slice(0, 81))
    rule = pair("sma(100)", "sma(150)", text, context(short), Interval.D1, slice(30, 81))
    assert [q.key for q in rule.quantities] == ["sma(100)", "sma(150)"]
    rows = one(text_row(text))
    labels = [q.label for q in rule_at(rows, short, 80).quantities]
    assert labels == ["close vs sma(100)", "close vs sma(150)", "rsi(7)"]


@pytest.mark.parametrize(
    "row",
    [
        text_row("clip(close, high, low) > 100"),  # its bounds cross
        FilterRow(left=ScreenOperand(expr="close > open"), op="gt", right=ScreenOperand(value=0.5)),
    ],
)
def test_a_condition_that_means_nothing_with_the_other_numbers_fixed_is_held(
    row: FilterRow,
) -> None:
    frame = walk()
    rule = rule_at(one(text_row(f"close > 1 and {RSI} < 99"), row), frame, 80)
    close = next(q for q in rule.quantities if q.label == "close")
    rsi = next(q for q in rule.quantities if q.label == RSI)
    ((held, _),) = region(rule, close, rsi).held
    assert held is rule.leaves[-1]


def test_two_numbers_with_no_rule_and_a_number_in_its_warm_up_shade_nothing() -> None:
    frame = walk()
    alone = pair("close", RSI, None, context(frame), Interval.D1, slice(0, 81))
    r = region(alone, *alone.quantities)
    assert (r.rects, r.held) == ([], [])
    assert np.isnan(alone.met).all()
    # sma(50) is not known on bar 30: the condition is undecided, and so is the plane.
    early = pair(RSI, "close", "close > sma(50)", context(frame), Interval.D1, slice(0, 31))
    r = region(early, *early.quantities)
    assert r.rects == []
    assert math.isnan(r.held[0][0].met)


def test_an_axis_holds_the_points_and_the_lines() -> None:
    a = axis_of(np.array([1.0, np.nan, 3.0]), [5.0, 5.0])
    assert (a.lo, a.hi, a.lines) == (1 - 0.24, 5 + 0.24, [5.0])
    flat = axis_of(np.array([2.0, 2.0]), [])
    assert (flat.lo, flat.hi) == (1.0, 3.0)
    assert axis_of(np.array([np.nan]), [])[:2] == (0.0, 1.0)


def test_cells_join_into_as_few_rectangles_as_their_rows_allow() -> None:
    shaded = np.array([[1, 1, 0], [1, 1, 0], [0, 1, 1]], dtype=bool)
    edges = np.arange(4.0)
    assert merged(shaded, edges, edges) == [(0, 2, 0, 2), (1, 3, 2, 3)]
    assert merged(np.zeros((3, 3), dtype=bool), edges, edges) == []
