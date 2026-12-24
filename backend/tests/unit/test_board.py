"""The live board's distances (``app.analysis.board``, NT6 and LK8) on values worked by hand:
every row's shape, the gates, what a rule still needs and which condition blocks it, the parts of
an expression, a sequence's progress, N of M, and the state (re-arm and cooldown)."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np
import pytest

from app.analysis.board import BoardCondition, BoardRule, Distance, measure, read_rule, state_of
from app.analysis.expr_eval import Context, compile_expression
from app.analysis.missing import UNKNOWN, UNREAD, Branch, Join, Need, every, need
from app.analysis.screen import expressions, gated
from app.analysis.watch import RuleInputs, WatchState, step, verdicts
from app.indicators.catalog import CATALOG, get_spec
from app.indicators.registry import resolve_params
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import (
    FilterGroup,
    FilterRow,
    Gate,
    ScreenFilters,
    ScreenIndicator,
    ScreenOperand,
)

# ------------------------------------------------------------------------------------- a row


def test_below_a_threshold_missed_and_held() -> None:
    # a < b with a = 105, b = 100: g = 5, 5 / 4 = 1.25 sigma, 5 % of 100, 5 / 2.5 = 2 ATR
    assert measure("below", 105, 100, held=False, move=4, atr=2.5) == (5.0, 1.25, 5.0, 2.0, None)
    # held: a = 95, the margin is 5 (g = -5)
    assert measure("below", 95, 100, held=True, move=4, atr=2.5) == (-5.0, -1.25, -5.0, -2.0, None)


def test_above_a_threshold() -> None:
    # RSI 25 > 30: g = 30 - 25 = 5, 100 * 5 / 30 = 16.67 %, no ATR (not prices)
    d = measure("above", 25, 30, held=False, move=2, atr=None)
    assert d.pct == pytest.approx(100 * 5 / 30, rel=1e-12)
    assert (d.gap, d.sigma, d.atr, d.note) == (5.0, 2.5, None, None)


def test_a_negative_threshold_uses_its_size() -> None:
    # MACD -0.5 > -1? g = -1 - (-0.5) = -0.5, held, 100 * -0.5 / |-1| = -50 %
    assert measure("above", -0.5, -1.0, held=True, move=None, atr=None).pct == pytest.approx(-50.0)


def test_a_zero_threshold_has_no_percent_and_still_a_distance() -> None:
    d = measure("above", -0.2, 0.0, held=False, move=0.1, atr=0.1)
    assert (d.gap, d.pct) == (0.2, None)
    assert (d.sigma, d.atr) == (pytest.approx(2.0), pytest.approx(2.0))


def test_a_cross_below_its_line_counts_the_gap_to_cross() -> None:
    # SMA 50 = 98 crosses above SMA 200 = 100: 2 to go, 4 sigma, 2 %, 1 ATR of 2
    d = measure("above", 98, 100, held=False, move=0.5, atr=2.0, cross=True)
    assert d == (2.0, 4.0, 2.0, 1.0, None)


def test_a_cross_already_past_must_cross_back_first() -> None:
    d = measure("above", 102, 100, held=False, move=0.5, atr=2.0, cross=True)
    assert d == Distance(note="must cross back first")


def test_a_cross_on_this_bar_holds_with_its_margin() -> None:
    d = measure("above", 102, 100, held=True, move=0.5, atr=2.0, cross=True)
    assert d == (-2.0, -4.0, -2.0, -1.0, None)


def test_an_undecided_row_has_no_distance() -> None:
    assert measure("below", math.nan, 100, held=None, move=1, atr=1.0) == Distance()
    assert measure("below", 105, 100, held=None, move=1, atr=1.0) == Distance()


# ------------------------------------------------------------------- what a rule still needs


def join(op: str, *parts: Branch, k: float = 1, weights: Sequence[float] = ()) -> Branch:
    w = tuple(weights) or (1.0,) * len(parts)
    j = every(len(parts)) if op == "and" else Join(op if op != "or" else ">=", Gate(k, w))
    held = [p.met for p in parts]
    met = (held.count(True) % 2 == 1) if op == "xor" else gated(j.gate, held, j.op)
    return Branch(met, None, join=j, parts=parts)


HELD = Branch(True, 0, 1.0)  # a margin of 1 sigma
NEAR, MID, FAR = Branch(False, 1, 1.0), Branch(False, 2, 2.0), Branch(False, 3, 4.0)
LABEL = Branch(False, 4)  # a sector: no distance
WARMING = Branch(None, 5)


def test_an_and_needs_every_missed_row_and_is_its_farthest() -> None:
    assert need(join("and", HELD, NEAR, FAR)) == Need(2, 0, 4.0, 3)
    assert need(join("and", HELD, HELD)) is None


def test_an_or_needs_its_nearest_row() -> None:
    assert need(join("or", FAR, NEAR, MID)) == Need(1, 0, 1.0, 1)
    assert need(join("or", FAR, HELD)) is None
    assert need(join("or", LABEL, MID)) == Need(1, 0, 2.0, 2)  # the one with a distance


def test_a_row_without_a_distance_blocks_and_is_named() -> None:
    # sector in {Tech} misses: the AND's distance is not a guess, and the row is told
    assert need(join("and", NEAR, LABEL)) == Need(2, 0, UNKNOWN, 4)


def test_at_least_needs_only_the_nearest_that_are_short() -> None:
    # 2 of 4, one holds: one more, the nearest
    assert need(join(">=", HELD, FAR, NEAR, MID, k=2)) == Need(1, 0, 1.0, 1)
    # 3 of 4: two more, the two nearest, as far as the farther of them
    assert need(join(">=", HELD, FAR, NEAR, MID, k=3)) == Need(2, 0, 2.0, 2)


def test_a_score_takes_the_fewest_rows_then_the_nearest() -> None:
    # weights 2 (4 sigma), 1 (1 sigma), 1 (2 sigma), to reach 2: the one far row, not the two near
    assert need(join(">=", FAR, NEAR, MID, k=2, weights=(2, 1, 1))) == Need(1, 0, 4.0, 3)
    # to reach 3: the 2 and the nearer 1
    assert need(join(">=", FAR, NEAR, MID, k=3, weights=(2, 1, 1))) == Need(2, 0, 4.0, 3)
    # 0.1 + 0.2 reaches 0.3 (the sum is rounded as the check's)
    assert need(join(">=", NEAR, MID, k=0.3, weights=(0.1, 0.2))) == Need(2, 0, 2.0, 2)


def test_a_negative_weight_and_a_not_wait_for_a_row_to_stop_holding() -> None:
    # score(held, -1, missed, 1) >= 1: the held one must stop (1 sigma of margin), the other start
    assert need(join(">=", HELD, MID, k=1, weights=(-1, 1))) == Need(2, 0, 2.0, 2)
    assert need(join(">=", HELD, NEAR, k=0, weights=(-1, 1))) == Need(1, 0, 1.0, 0)
    assert need(join("<", HELD)) == Need(1, 0, 1.0, 0)
    # not (a and b), both held: one of them, the nearer
    wide = Branch(True, 9, 3.0)
    assert need(join("<", join("and", HELD, wide))) == Need(1, 0, 1.0, 0)


def test_an_xor_needs_its_cheapest_part_and_has_no_distance() -> None:
    assert need(join("xor", NEAR, MID)) == Need(1, 0, UNKNOWN, None)
    # a and b and c, d and e: the two of the second
    both = (join("and", NEAR, MID, FAR), join("and", NEAR, FAR))
    assert need(join("xor", *both)) == Need(2, 0, UNKNOWN, None)
    assert need(join("xor", HELD, MID)) is None


def test_the_watcher_is_its_farthest_missed_group() -> None:
    # an AND (2 sigma), an OR (its nearest: 1) and a held one: two conditions, the first's row
    watcher = join("and", join("and", HELD, MID), join("or", NEAR, FAR), join("and", HELD))
    assert need(watcher) == Need(2, 0, 2.0, 2)


def test_an_undecided_row_counts_and_is_not_measured() -> None:
    assert need(join("and", WARMING, MID)) == Need(2, 1, 2.0, 2)
    assert need(join("and", WARMING, HELD)) == Need(1, 1, UNREAD, 5)
    # with a choice, the measured ones are taken
    assert need(join(">=", WARMING, FAR, NEAR, k=2)) == Need(2, 0, 4.0, 3)


def test_a_score_no_choice_reaches_can_never_hold() -> None:
    got = need(join("and", NEAR, join(">=", NEAR, MID, k=5)))
    assert got is not None
    assert (math.isinf(got.turns), got.far, got.at) == (True, UNKNOWN, None)


# ------------------------------------------------------------------------------------ the state


def test_the_states_through_a_firing_its_cooldown_and_its_rearm() -> None:
    # verdicts: false, true (fires), true, false, false, false (re-armed after 3); a cooldown
    # of 2 bars swallows the edges of the two bars after the firing
    s = WatchState(checked=0)
    seen: list[tuple[str, int | None]] = []
    for v in [0, 1, 1, 0, 0, 0]:
        s, fired = step([v], s, trigger="rearm", rearm_bars=3, cooldown=2)
        seen.append(state_of(s, fired=bool(fired), trigger="rearm", rearm_bars=3))
    assert seen == [
        ("not_met", None),
        ("fired", 3),
        ("cooling", 3),  # one bar of the cooldown left
        ("not_met", 2),
        ("not_met", 1),
        ("not_met", None),  # armed again
    ]


def test_every_never_waits_to_rearm() -> None:
    s, fired = step([0, 1], WatchState(checked=0), trigger="every", rearm_bars=3, cooldown=0)
    assert state_of(s, fired=bool(fired), trigger="every", rearm_bars=3) == ("fired", None)


def test_no_state_is_no_data() -> None:
    assert state_of(None, fired=False, trigger="rearm", rearm_bars=3) == ("no_data", None)


# ------------------------------------------------------------------------- off the check's arrays


def frame_of(close: Sequence[float]) -> BarFrame:
    n = len(close)
    x = np.asarray(close, dtype=np.float64)
    return BarFrame.from_columns(
        time=np.arange(n) * 86_400, open=x, high=x + 1, low=x - 1, close=x, volume=np.ones(n)
    )


def sector_row(*rows: FilterRow, **group: Any) -> ScreenFilters:
    return ScreenFilters(groups=[FilterGroup(rows=list(rows), **group)])


def text_row(text: str, **more: Any) -> FilterRow:
    return FilterRow(left=ScreenOperand(expr=text), **more)


def on(frame: BarFrame) -> Context:
    return Context(frame, lambda i, p: CATALOG[i].run(frame, dict(resolve_params(get_spec(i), p))))


def ruled(
    filters: ScreenFilters,
    frame: BarFrame,
    fields: dict[str, FloatArray] | None = None,
    atr: Callable[[], float] = lambda: 2.0,
    **kw: Any,
) -> BoardRule:
    """The rule read as the watcher's check reads it: its verdicts, then the board."""
    specs = [get_spec(i.id) for i in filters.indicators]
    params: list[dict[str, Any]] = [
        dict(resolve_params(spec, i.params))
        for spec, i in zip(specs, filters.indicators, strict=True)
    ]
    ctx = on(frame)
    exprs = expressions(filters, Interval.D1)
    base: dict[str, FloatArray] = {"price": frame.close, **(fields or {})}
    base |= {f"={text}": c(ctx) for text, c in exprs.items()}
    outputs = [*(spec.run(frame, p) for spec, p in zip(specs, params, strict=True)), base]
    rows: list[Any] = []
    verdicts(filters.groups, frame, outputs, rows)
    inputs = RuleInputs(specs, params, outputs, exprs, ctx)
    return read_rule(filters, inputs, frame, Interval.D1, rows, atr=atr, **kw)


def zigzag(last: float, n: int = 80) -> list[float]:
    """Closes 100, 102, 100, 102, ... then ``last``: moves of 2 a bar until the last one."""
    return [*(100.0 + 2 * (i % 2) for i in range(n)), last]


def test_rows_read_off_the_checks_arrays() -> None:
    price = ScreenOperand(field="price")
    filters = ScreenFilters(
        indicators=[ScreenIndicator(id="sma", params={"length": 2})],
        groups=[
            FilterGroup(rows=[
                # close 104 < SMA 2 (103): g = 1, 0.97 %, 0.5 ATR of 2
                FilterRow(left=price, op="lt", right=ScreenOperand(indicator=0, output="ma")),
                # close > 103 (a constant takes the price's kind): held, g = -1
                FilterRow(left=price, op="gt", right=ScreenOperand(value=103)),
            ])
        ],
    )  # fmt: skip
    asked: list[int] = []

    def atr() -> float:
        asked.append(1)
        return 2.0

    got = ruled(filters, frame_of(zigzag(104)), atr=atr)
    below, above = got.conditions
    assert (below.label, below.kind, below.left, below.right) == (
        "Price < SMA 2",
        "price",
        104,
        103,
    )
    assert (below.met, below.gap, below.atr) == (False, 1.0, 0.5)
    assert below.pct == pytest.approx(100 / 103)
    # the gap close - SMA 2 is +-1 and 1 at the end (the last close moved 2, from 102): changes of
    # 2, 59 of them, and one of 0
    assert below.sigma == pytest.approx(1 / math.sqrt(59 * 4 / 60))
    assert (above.label, above.met, above.gap, above.atr) == ("Price > 103.00", True, -1.0, -0.5)
    assert above.sigma == pytest.approx(-1 / 2)  # every change of close is 2
    assert len(asked) == 2
    assert (got.met, got.total, got.needed, got.deciding) == (1, 2, 1, 0)
    assert [(g.label, g.met, g.score) for g in got.groups] == [("all of", False, None)]


def test_a_young_symbol_has_its_gap_and_no_sigma() -> None:
    row = FilterRow(left=ScreenOperand(field="price"), op="lt", right=ScreenOperand(value=100))
    for bars, known in ((60, False), (61, True)):  # 60 changes need 61 bars
        got = ruled(sector_row(row), frame_of(zigzag(104, bars - 1)))
        (c,) = got.conditions
        assert c.gap == 4.0
        assert (c.sigma is not None) is known
        assert (got.needed, got.deciding) == (1, 0)


def test_a_row_with_until_is_measured_against_what_it_waits_for() -> None:
    row = FilterRow(
        left=ScreenOperand(field="price"), op="lt", right=ScreenOperand(value=30), until=35
    )

    def last(close: list[float]) -> BoardCondition:
        return ruled(sector_row(row), frame_of(close)).conditions[0]

    waits = last([36, 33])  # off: 3 above the 30 it must fall below
    assert (waits.label, waits.met, waits.right) == ("Price < 30.00 until > 35.00", False, 30)
    assert (waits.gap, waits.pct) == (3.0, pytest.approx(10.0))
    holds = last([29, 33])  # on: 2 below the 35 that lets it go
    assert (holds.met, holds.right, holds.gap) == (True, 35, -2.0)
    assert holds.pct == pytest.approx(-100 * 2 / 35)
    unknown = last([33, 33])
    assert (unknown.met, unknown.gap) == (None, None)
    # the same trigger written in an expression
    for close in ([36.0, 33.0], [29.0, 33.0], [33.0, 33.0]):
        a, b = last(close), ruled(sector_row(text_row("schmitt(close, 30, 35)")), frame_of(close))
        same = {"label", "kind"}
        assert b.conditions[0].model_dump(exclude=same) == a.model_dump(exclude=same)


def test_a_comparison_expression_reads_its_two_sides() -> None:
    got = ruled(sector_row(text_row("close > 110")), frame_of(zigzag(104)))
    (c,) = got.conditions
    assert (c.label, c.kind, c.met, c.left, c.right) == ("close > 110", "price", False, 104, 110)
    assert (c.gap, c.sigma, c.atr) == (6.0, 3.0, 3.0)
    mirrored = ruled(sector_row(text_row("110 < close")), frame_of(zigzag(104))).conditions[0]
    assert (mirrored.gap, mirrored.sigma) == (6.0, 3.0)
    assert ruled(sector_row(text_row("close == 5")), frame_of([1, 2])).conditions[0].gap is None


def test_a_crossing_in_an_expression_is_measured_as_a_rows() -> None:
    def crossing(text: str, *close: float) -> BoardCondition:
        return ruled(sector_row(text_row(text)), frame_of(close)).conditions[0]

    assert crossing("cross_above(close, 100)", 95, 97).gap == 3.0
    assert crossing("cross_above(close, 100)", 95, 101).gap == -1.0
    assert crossing("cross_above(close, 100)", 101, 102).note == "must cross back first"
    assert crossing("cross_below(close, 100)", 103, 101).gap == 1.0


def test_a_crossing_that_blocks_by_holding_clears_on_the_next_bar() -> None:
    got = ruled(sector_row(text_row("not cross_above(close, 103)")), frame_of(zigzag(104)))
    assert (got.needed, got.deciding) == (1, 1)
    c = got.conditions[1]
    assert (c.met, c.gap, c.sigma, c.pct, c.atr) == (True, None, None, None, None)
    assert c.note == "clears on the next bar"
    # so does a condition that has just turned true
    got = ruled(sector_row(text_row("not rose(close > 103)")), frame_of(zigzag(104)))
    assert (got.deciding, got.conditions[1].note) == (1, "clears on the next bar")
    # one that holds the rule keeps its margin
    (held,) = ruled(
        sector_row(text_row("cross_above(close, 103)")), frame_of(zigzag(104))
    ).conditions
    assert (held.gap, held.note) == (-1.0, None)


def test_a_clock_or_a_counter_has_its_own_units_and_no_sigma() -> None:
    frame = frame_of(zigzag(104))
    for text, left, gap in (
        ("count(close == 100, 10) >= 5", 4.0, 1.0),
        ("bars_since(close == 104) > 3", 0.0, 3.0),
        ("weekday * 2 > 20", None, None),
        ("days_to('holiday') < 1", None, None),
        ("calendar().day < 1", None, None),
        ("squeeze().state > 5", None, None),
        ("regime(length=64) > 1", None, None),
        ("sign(close - 103) < 0", 1.0, 1.0),
        ("if(close > 103, 1, 0) < 0.5", 1.0, 0.5),
        ("keltner(mult=9).squeeze < 1", 1.0, 0.0),
        ("chandelier(5, 1).direction < 0", 1.0, 1.0),
    ):
        (c,) = ruled(sector_row(text_row(text)), frame).conditions
        assert (c.sigma, c.atr, c.kind) == (None, None, "number"), text
        if gap is not None:
            assert (c.left, c.gap) == (left, gap), text
    calendar = ScreenIndicator(id="calendar")
    row = FilterRow(left=ScreenOperand(indicator=0, output="day"), op="gt",
                    right=ScreenOperand(value=40))  # fmt: skip
    rule = ScreenFilters(indicators=[calendar], groups=[FilterGroup(rows=[row])])
    (c,) = ruled(rule, frame).conditions
    assert (c.met, c.sigma) == (False, None)
    assert c.gap is not None
    # an if's condition is not its value
    (c,) = ruled(sector_row(text_row("if(weekday < 3, close, open) > 110")), frame).conditions
    assert c.sigma is not None


def test_a_flag_and_a_longer_interval_have_no_sigma_in_a_forms_row() -> None:
    frame = frame_of(zigzag(104))

    def row(indicator: ScreenIndicator, output: str) -> BoardCondition:
        side = FilterRow(left=ScreenOperand(indicator=0, output=output), op="lt",
                         right=ScreenOperand(value=1))  # fmt: skip
        rule = ScreenFilters(indicators=[indicator], groups=[FilterGroup(rows=[side])])
        (c,) = ruled(rule, frame).conditions
        return c

    c = row(ScreenIndicator(id="keltner", params={"mult": 9}), "squeeze")
    assert (c.left, c.sigma, c.atr, c.kind) == (1.0, None, None, "number")
    # A daily RSI moves once in a day of five-minute bars (LK16).
    assert row(ScreenIndicator(id="rsi"), "rsi").sigma is not None
    c = row(ScreenIndicator(id="rsi", interval=Interval.W1), "rsi")
    assert (c.sigma, c.gap is not None) == (None, True)
    # The price moves on every bar, so its gap from a weekly average does too.
    week = ScreenIndicator(id="sma", params={"length": 5}, interval=Interval.W1)
    sides = [ScreenOperand(field="price"), ScreenOperand(indicator=0, output="ma")]
    for left, sigma in ((sides[0], True), (sides[1], False)):
        side = FilterRow(left=left, op="gt", right=sides[1])
        rule = ScreenFilters(indicators=[week], groups=[FilterGroup(rows=[side])])
        (c,) = ruled(rule, frame).conditions
        assert (c.sigma is not None, c.atr is not None) == (sigma, True)


def test_a_volume_is_written_as_one() -> None:
    (c,) = ruled(sector_row(text_row("volume > 1000")), frame_of(zigzag(104))).conditions
    assert c.kind == "volume"


def test_a_sum_with_an_undecided_part_is_not_known() -> None:
    rows = [text_row("close > 0"), text_row("close > sma(500)")]
    text = text_row("score(close > 0, 2, close > sma(500), 1) >= 1")
    got = ruled(sector_row(*rows, op="at_least", k=1), frame_of(zigzag(104)))
    assert (got.groups[0].score, got.groups[0].met) == (None, True)
    (head, *_) = ruled(sector_row(text), frame_of(zigzag(104))).conditions
    assert (head.left, head.met) == (None, True)


def test_a_decided_comparison_with_an_empty_side_has_no_distance() -> None:
    """``bars_since`` past its reach (LK6): the comparison is false, its left side has no value."""
    got = ruled(
        sector_row(text_row("bars_since(close == 20, 5) <= 3")), frame_of([20.0] + [10.0] * 9)
    )
    (c,) = got.conditions
    assert (c.met, c.left, c.right, c.gap) == (False, None, 3.0, None)
    assert (got.met, got.total, got.needed, got.deciding) == (0, 1, 1, 0)


def test_an_expressions_gates_are_opened_into_their_parts() -> None:
    text = (
        "(close < 103 or close > 110) and not close > 101 "
        "and at_least(2, close > 0, close < 1, close < 2)"
    )
    got = ruled(sector_row(text_row(text)), frame_of(zigzag(104)))
    assert [(c.depth, c.label, c.met) for c in got.conditions] == [
        (0, text, False),
        (1, "any of", False),
        (2, "close < 103", False),
        (2, "close > 110", False),
        (1, "not", False),
        (2, "close > 101", True),
        (1, "at least 2 of 3", False),
        (2, "close > 0", True),
        (2, "close < 1", False),
        (2, "close < 2", False),
    ]
    gate = got.conditions[6]
    assert (gate.left, gate.right, gate.kind) == (1, 2, "count")
    # one of the or (the nearer), the not's own to stop, one of the gate (close < 2, at 102)
    assert (got.met, got.total, got.needed, got.deciding) == (0, 1, 3, 9)


def test_a_score_shows_where_it_stands_in_the_form_and_in_the_text() -> None:
    frame = frame_of(zigzag(104))
    rows = [text_row("close > 103", weight=1.5), text_row("close < 103"),
            text_row("close > 200", weight=0.5)]  # fmt: skip
    form = ruled(sector_row(*rows, op="score", threshold=2), frame)
    assert [(g.label, g.met, g.score, g.kind) for g in form.groups] == [
        ("score of at least 2.00", False, 1.5, "number")
    ]
    assert [c.label for c in form.conditions] == [
        "close > 103 [1.50]", "close < 103 [1.00]", "close > 200 [0.50]"
    ]  # fmt: skip
    assert (form.met, form.total, form.needed, form.deciding) == (1, 3, 1, 1)
    text = "score(close > 103, 1.5, close < 103, 1, close > 200, 0.5) >= 2"
    (whole, *parts) = ruled(sector_row(text_row(text)), frame).conditions
    assert (whole.label, whole.left, whole.right, whole.kind) == (text, 1.5, 2, "number")
    assert [p.model_copy(update={"depth": 0}) for p in parts] == form.conditions


def test_the_other_groups_say_how_they_join() -> None:
    rows = [text_row("close > 103"), text_row("close > 200")]
    frame = frame_of(zigzag(104))
    for op, more, label, met, score in (
        ("or", {}, "any of", True, None),
        ("xor", {}, "an odd number of", True, None),
        ("at_least", {"k": 2}, "at least 2 of 2", False, 1.0),
    ):
        (g,) = ruled(sector_row(*rows, op=op, **more), frame).groups
        assert (g.label, g.met, g.score, g.kind) == (label, met, score, "count")


def test_a_sequence_tells_how_far_along_it_is() -> None:
    def note(text: str, *close: float) -> str | None:
        (c,) = ruled(sector_row(text_row(text)), frame_of(close)).conditions
        return c.note

    two = "close == 1 then close == 2 within 3"
    assert note(two, 0, 0, 0, 0) == "0 of 2 steps"
    assert note(two, 0, 0, 0, 1) == "1 of 2 steps, 3 bars left"  # the next three bars
    assert note(two, 0, 1, 0, 0) == "1 of 2 steps, 1 bar left"
    assert note(two, 1, 0, 0, 0) == "0 of 2 steps"  # its three bars have passed
    assert note(two, 0, 1, 0, 2) is None  # it holds
    three = "close == 1 then close == 2 within 3 then close == 3 within 2"
    assert note(three, 1, 0, 2, 0) == "2 of 3 steps, 1 bar left"
    assert note(three, 0, 0, 1, 0) == "1 of 3 steps, 2 bars left"
    late = "close == 1 then close == 2 within 3 to 5"
    assert note(late, 0, 1) == "1 of 2 steps, the next in 3 to 5 bars"
    assert note(late, 0, 1, 0, 0) == "1 of 2 steps, 3 bars left"
    assert note(late, 1, 1, 1, 0) == "1 of 2 steps, 4 bars left"  # the first 1 can go on at once
    assert note(late.replace("3", "5"), 0, 1) == "1 of 2 steps, the next in 5 bars"
    calm = "close == 1 then close == 2 within 5 while close < 3"
    assert note(calm, 0, 1, 0, 0) == "1 of 2 steps, 3 bars left"
    assert note(calm, 0, 1, 3, 0) == "0 of 2 steps"  # broken: a 2 now would complete nothing
    assert note(calm, 1, 3, 1, 0) == "1 of 2 steps, 4 bars left"
    assert note("held(close == 1, 4)", 0, 0, 1, 1) == "2 of 4 bars"
    assert note("held(close == 1, 4)", 1, 1, 1, 0) == "0 of 4 bars"
    assert note("within(close == 1, 3)", 1, 0, 0, 0) == "not in the last 3 bars"
    assert note("within(close == 1, 3)", 0, 0, 1, 0) == "lasts 1 more bar"
    assert note("rising(close, 1)", 2, 1) is None


@pytest.mark.parametrize("ago", range(4))
def test_a_steps_bars_left_are_the_bars_it_can_still_come_on(ago: int) -> None:
    """The promise of ``N bars left``: the second step on the N-th bar from now completes the
    sequence, and one bar later does not."""
    text = "close == 1 then close == 2 within 4"
    bars = [0.0, 0.0, 0.0, 0.0, 1.0, *[0.0] * ago]
    left = 4 - ago
    (c,) = ruled(sector_row(text_row(text)), frame_of(bars)).conditions
    assert c.note == f"1 of 2 steps, {left} bar{'' if left == 1 else 's'} left"
    for wait, holds in ((left, True), (left + 1, False)):
        after = frame_of([*bars, *[0.0] * (wait - 1), 2.0])
        assert ruled(sector_row(text_row(text)), after).conditions[0].met is holds


@pytest.mark.parametrize("before", range(1, 32))
def test_a_ranges_bars_are_the_first_it_can_come_on(before: int) -> None:
    """Whatever bars the first step was true on: the second completes the sequence on each bar the
    note names, on none before them and not on the one after."""
    text = "close == 1 then close == 2 within 4 to 5"
    bars = [0.0, *(float(before >> k & 1) for k in range(5))]

    def met(wait: int) -> bool | None:
        after = frame_of([*bars, *[0.0] * (wait - 1), 2.0])
        return ruled(sector_row(text_row(text)), after).conditions[0].met

    comes = [bool(met(wait)) for wait in range(1, 8)]
    first = comes.index(True) + 1
    last = first + comes[first - 1 :].index(False) - 1
    span = f"{last} bar{'' if last == 1 else 's'}"
    if first == 1:
        want = f"1 of 2 steps, {span} left"
    else:
        want = f"1 of 2 steps, the next in {'' if first == last else f'{first} to '}{span}"
    (c,) = ruled(sector_row(text_row(text)), frame_of(bars)).conditions
    assert c.note == want


GATED = (
    "close > open and (close < sma(5) or not rsi(5) < 50)",
    "at_least(2, close > sma(5), rsi(5) > 60, volume > mean(volume, 10), rising(close, 2))",
    "not at_least(2, close > sma(5), rsi(5) > 60, close > sma(30))",
    "score(close > sma(5), 2, rsi(5) > 60, -1.5, close > sma(30), 0.5) > 0.5",
    "0.5 >= score(close > sma(5), 2, rsi(5) > 60, -1.5, not close > sma(30), 0.5)",
    "score(close > sma(5) and close > open, 1, held(close > sma(3), 2), 1) < 2",
)


@pytest.mark.parametrize("text", GATED)
def test_an_opened_expression_is_the_checks_own_verdict(text: str) -> None:
    """The parts joined on the board are the compiled whole, on every bar, the warm-up too."""
    rng = np.random.default_rng(11)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 60)))
    frame = BarFrame.from_columns(
        time=np.arange(60) * 86_400, open=np.roll(close, 1), high=close * 1.02, low=close * 0.98,
        close=close, volume=rng.uniform(1, 2, 60),
    )  # fmt: skip
    whole = compile_expression(text, Interval.D1)
    seen: set[bool | None] = set()
    for n in range(1, 61):
        part = frame.take(slice(0, n))
        v = float(whole(on(part))[-1])
        want = None if math.isnan(v) else v == 1
        got = ruled(sector_row(text_row(text)), part)
        assert got.conditions[0].met is want
        assert (got.needed == 0) is (want is True)
        assert (got.deciding is None) is (want is True)
        seen.add(want)
    assert {True, False} <= seen


def test_a_label_row_has_no_distance_and_can_be_the_one_that_blocks() -> None:
    row = FilterRow(left=ScreenOperand(field="sector"), op="in", right=ScreenOperand(values=[1, 2]))
    got = ruled(
        sector_row(row, text_row("close > 0")), frame_of([1, 2, 3]), {"sector": np.full(3, 3.0)},
        atr=lambda: 1.0,
    )  # fmt: skip
    c = got.conditions[0]
    assert (c.met, c.gap, c.sigma, c.pct, c.atr) == (False, None, None, None, None)
    assert (got.needed, got.deciding) == (1, 0)


def test_an_order_of_labels_has_no_sigma() -> None:
    row = FilterRow(left=ScreenOperand(field="regime"), op="gt", right=ScreenOperand(value=0))
    regime = np.tile([1.0, -1.0], 40)
    (c,) = ruled(sector_row(row), frame_of([1.0] * 80), {"regime": regime}).conditions
    assert (c.met, c.gap, c.sigma) == (False, 1.0, None)


def test_a_sector_or_a_regime_row_reads_as_names() -> None:
    filters = sector_row(
        FilterRow(left=ScreenOperand(field="sector"), op="in", right=ScreenOperand(values=[1, 2])),
        FilterRow(left=ScreenOperand(field="regime"), op="eq", right=ScreenOperand(value=1)),
        FilterRow(left=ScreenOperand(field="price"), op="gt", right=ScreenOperand(value=101)),
    )
    got = ruled(
        filters, frame_of([100, 101, 102]),
        {"sector": np.full(3, 3.0), "regime": np.full(3, -1.0)},
        decimals=4, sectors=["Energy", "Materials", "Industrials", "Utilities"],
    ).conditions  # fmt: skip
    assert [g.label for g in got] == [
        "Sector in {Materials, Industrials}",
        "Regime = trend",
        "Price > 101.0000",  # a constant in its other side's tick
    ]
    assert [g.value_text for g in got] == ["Utilities", "reversion", None]


def test_a_part_is_written_as_the_language_writes_it() -> None:
    got = ruled(sector_row(text_row("close>1 and ((close<5))")), frame_of([1, 2]))
    assert [c.label for c in got.conditions][1:] == ["close > 1", "close < 5"]
