"""NT6's distances (``app.analysis.board``) on values worked by hand: every row's shape, the AND,
OR and XOR groups, the watcher, N of M, the state (re-arm and cooldown) and the sort."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest

from app.analysis.board import (
    BoardCondition,
    conditions,
    measure,
    state_of,
    summarize,
)
from app.analysis.expr_eval import Context, compile_expression
from app.analysis.watch import WatchState, step, verdicts
from app.indicators.catalog import get_spec
from app.indicators.registry import resolve_params
from app.models.bars import BarFrame, Interval
from app.models.screens import (
    FilterGroup,
    FilterRow,
    Gate,
    ScreenFilters,
    ScreenIndicator,
    ScreenOperand,
)


def c(group: int, met: bool | None, pct: float | None, atr: float | None = None) -> BoardCondition:
    return BoardCondition(group=group, label="x", met=met, pct=pct, atr=atr)


# ------------------------------------------------------------------------------------- a row


def test_below_a_threshold_missed_and_held() -> None:
    # a < b with a = 105, b = 100: g = 5, 5 % of 100, 5 / 2.5 = 2 ATR
    assert measure("below", 105, 100, held=False, atr=2.5) == (5.0, 2.0, None)
    # held: a = 95, the margin is 5 (g = -5)
    assert measure("below", 95, 100, held=True, atr=2.5) == (-5.0, -2.0, None)


def test_above_a_threshold() -> None:
    # RSI 25 > 30: g = 30 - 25 = 5, 100 * 5 / 30 = 16.67 %, no ATR (not prices)
    pct, atr, note = measure("above", 25, 30, held=False, atr=None)
    assert pct == pytest.approx(100 * 5 / 30, rel=1e-12)
    assert atr is None
    assert note is None


def test_a_negative_threshold_uses_its_size() -> None:
    # MACD -0.5 > -1? g = -1 - (-0.5) = -0.5, held, 100 * -0.5 / |-1| = -50 %
    assert measure("above", -0.5, -1.0, held=True, atr=None)[0] == pytest.approx(-50.0)


def test_a_zero_threshold_has_no_percent() -> None:
    assert measure("above", -0.2, 0.0, held=False, atr=None) == (None, None, None)
    # ...but a price gap still has ATRs
    assert measure("above", -0.2, 0.0, held=False, atr=0.1)[1] == pytest.approx(2.0)


def test_a_cross_below_its_line_counts_the_gap_to_cross() -> None:
    # SMA 50 = 98 crosses above SMA 200 = 100: 2 to go, 2 %, 1 ATR of 2
    assert measure("above", 98, 100, held=False, atr=2.0, cross=True) == (2.0, 1.0, None)


def test_a_cross_already_past_must_cross_back_first() -> None:
    assert measure("above", 102, 100, held=False, atr=2.0, cross=True) == (
        None,
        None,
        "must cross back first",
    )


def test_a_cross_on_this_bar_holds_with_its_margin() -> None:
    assert measure("above", 102, 100, held=True, atr=2.0, cross=True) == (-2.0, -1.0, None)


def test_an_undecided_row_has_no_distance() -> None:
    assert measure("below", math.nan, 100, held=None, atr=1.0) == (None, None, None)
    assert measure("below", 105, 100, held=None, atr=1.0) == (None, None, None)
    assert measure(None, 105, 100, held=False, atr=1.0) == (None, None, None)


# --------------------------------------------------------------------------- groups and N of M


def test_and_is_its_farthest_missed_row() -> None:
    s = summarize(["and"], [c(0, True, -1.0), c(0, False, 4.0, 2.0), c(0, False, 1.5)])
    assert (s.met, s.total, s.pct, s.atr, s.deciding) == (1, 3, 4.0, 2.0, 1)


def test_or_is_its_nearest_missed_row() -> None:
    s = summarize(["or"], [c(0, False, 4.0), c(0, False, 1.5, 0.5), c(0, False, 9.0)])
    assert (s.met, s.pct, s.atr, s.deciding) == (0, 1.5, 0.5, 1)


def test_an_or_with_a_row_held_is_held() -> None:
    s = summarize(["or"], [c(0, False, 4.0), c(0, True, -1.0)])
    assert (s.met, s.pct, s.deciding) == (1, None, None)


def test_xor_has_no_distance() -> None:
    s = summarize(["xor"], [c(0, False, 4.0), c(0, False, 1.0)])
    assert (s.met, s.pct, s.deciding) == (0, None, None)


def test_a_gate_tells_only_whether_it_holds() -> None:
    """LK7: 2 of 3 by hand, and a score of 2.5 from weights 2, 1 and 0.5. No distance (LK8)."""
    two = Gate(2, (1.0, 1.0, 1.0))
    s = summarize([two], [c(0, True, -1.0), c(0, False, 4.0), c(0, False, 1.0)])
    assert (s.met, s.total, s.pct, s.deciding) == (1, 3, None, None)
    rows = [c(0, True, -1.0), c(0, None, None), c(0, False, 1.0)]
    # missed, and undecided: beside a missed AND group the watcher's distance is unknown only when
    # the gate itself is missed (the third row alone cannot lift 2 + 0 to 2.5; a missing one can)
    for gate, pct in ((Gate(3.0, (2, 0.5, 1)), None), (Gate(2.5, (2, 0.5, 1)), 7.0)):
        s = summarize([gate, "and"], [*rows, c(1, False, 7.0)])
        assert s.pct == pct
    held = summarize([Gate(2.0, (2, 0.5, 1)), "and"], [*rows, c(1, False, 7.0)])
    assert held.pct == 7.0  # the gate holds whatever the undecided row turns out to be


def test_and_with_a_missed_row_without_distance_is_unknown() -> None:
    # sector in {Tech} misses and has no distance: the AND's distance is not a guess
    s = summarize(["and"], [c(0, False, None), c(0, False, 2.0)])
    assert (s.pct, s.deciding) == (None, None)


def test_the_watcher_is_its_farthest_missed_group() -> None:
    # group 0 (AND): 3 %; group 1 (OR): nearest 1 %; group 2 held. The watcher: 3 %, row 1.
    conds = [
        c(0, True, -2.0),
        c(0, False, 3.0, 1.5),
        c(1, False, 1.0),
        c(1, False, 6.0),
        c(2, True, -4.0),
    ]
    s = summarize(["and", "or", "and"], conds)
    assert (s.met, s.total, s.pct, s.atr, s.deciding) == (2, 5, 3.0, 1.5, 1)


def test_a_held_watcher_has_no_distance() -> None:
    s = summarize(["and", "or"], [c(0, True, -2.0), c(1, True, -1.0), c(1, False, 3.0)])
    assert (s.met, s.pct, s.deciding) == (2, None, None)


def test_an_undecided_group_leaves_the_watcher_without_distance() -> None:
    s = summarize(["and", "and"], [c(0, None, None), c(1, False, 2.0)])
    assert (s.pct, s.deciding) == (2.0, 1)  # the undecided group is not missed: group 1 decides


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


def frame_of(close: list[float]) -> BarFrame:
    n = len(close)
    x = np.asarray(close)
    return BarFrame.from_columns(
        time=np.arange(n) * 86_400, open=x, high=x + 1, low=x - 1, close=x, volume=np.ones(n)
    )


def test_rows_read_off_the_checks_arrays() -> None:
    frame = frame_of([100, 101, 102, 104])
    sma = {"sma": np.array([np.nan, 100.0, 101.0, 102.0])}
    rsi = {"rsi": np.array([np.nan, 40.0, 35.0, 25.0])}
    filters = ScreenFilters(
        indicators=[
            ScreenIndicator(id="sma", params={"length": 2}),
            ScreenIndicator(id="rsi", params={"length": 14}),
        ],
        groups=[
            FilterGroup(
                op="and",
                rows=[
                    # close 104 < SMA 102: g = 2, 1.96 %, 1 ATR of 2
                    FilterRow(
                        left=ScreenOperand(field="price"),
                        op="lt",
                        right=ScreenOperand(indicator=0, output="sma"),
                    ),
                    # RSI 25 < 30: held, g = -5, -16.67 %, no ATR
                    FilterRow(
                        left=ScreenOperand(indicator=1, output="rsi"),
                        op="lt",
                        right=ScreenOperand(value=30),
                    ),
                    # close > 103 (a constant takes the price's kind): held, g = -1
                    FilterRow(
                        left=ScreenOperand(field="price"), op="gt", right=ScreenOperand(value=103)
                    ),
                ],
            )
        ],
    )
    specs = [get_spec("sma"), get_spec("rsi")]
    params: list[dict[str, Any]] = [
        dict(resolve_params(spec, ind.params))
        for spec, ind in zip(specs, filters.indicators, strict=True)
    ]
    outputs = [sma, rsi, {"price": frame.close}]
    rows: list[Any] = []
    verdicts(filters.groups, frame, outputs, rows)
    asked: list[int] = []

    def atr() -> float:
        asked.append(1)
        return 2.0

    got = conditions(
        filters, specs, params, frame, outputs, [int(r[-1]) for r in rows],
        exprs={}, side=lambda _: (math.nan, False), atr=atr,
    )  # fmt: skip
    assert [g.label for g in got] == ["Price < SMA 2", "RSI 14 RSI < 30.00", "Price > 103.00"]
    assert [g.met for g in got] == [False, True, True]
    assert got[0].kind == "price"
    assert (got[0].left, got[0].right) == (104.0, 102.0)
    assert got[0].pct == pytest.approx(100 * 2 / 102)
    assert got[0].atr == pytest.approx(1.0)
    assert got[1].kind == "number"
    assert got[1].pct == pytest.approx(-100 * 5 / 30)
    assert got[1].atr is None
    assert got[2].kind == "price"
    assert got[2].pct == pytest.approx(-100 / 103)
    assert got[2].atr == pytest.approx(-0.5)
    assert len(asked) == 2  # ATR asked only for the price rows
    s = summarize(["and"], got)
    assert (s.met, s.total, s.deciding) == (2, 3, 0)


def test_a_row_with_until_is_measured_against_what_it_waits_for() -> None:
    row = FilterRow(
        left=ScreenOperand(field="price"), op="lt", right=ScreenOperand(value=30), until=35
    )
    filters = ScreenFilters(groups=[FilterGroup(rows=[row])])

    def last(close: list[float]) -> BoardCondition:
        frame, rows = frame_of(close), list[Any]()
        outputs = [{"price": frame.close}]
        verdicts(filters.groups, frame, outputs, rows)
        (got,) = conditions(
            filters, [], [], frame, outputs, [int(rows[0][-1])],
            exprs={}, side=lambda _: (math.nan, False), atr=lambda: None,
        )  # fmt: skip
        return got

    waits = last([36, 33])  # off: 3 above the 30 it must fall below
    assert (waits.label, waits.met, waits.right) == ("Price < 30.00 until > 35.00", False, 30)
    assert waits.pct == pytest.approx(10.0)
    holds = last([29, 33])  # on: 2 below the 35 that lets it go
    assert (holds.met, holds.right) == (True, 35)
    assert holds.pct == pytest.approx(-100 * 2 / 35)
    unknown = last([33, 33])
    assert (unknown.met, unknown.pct) == (None, None)


def test_a_comparison_expression_reads_its_two_sides() -> None:
    frame = frame_of([100, 101, 102])
    filters = ScreenFilters(
        groups=[FilterGroup(op="and", rows=[FilterRow(left=ScreenOperand(expr="rsi(14) < 30"))])]
    )
    sides = {"rsi(14)": (34.0, False), "30": (30.0, False)}
    got = conditions(
        filters, [], [], frame, [{"price": frame.close}], [0],
        exprs={}, side=sides.__getitem__, atr=lambda: None,
    )  # fmt: skip
    assert got[0].met is False
    assert (got[0].left, got[0].right) == (34.0, 30.0)
    assert got[0].pct == pytest.approx(100 * 4 / 30)


def test_a_decided_comparison_with_an_empty_side_has_no_distance() -> None:
    """``bars_since`` past its reach (LK6): the comparison is false, its left side has no value."""
    text = "bars_since(close == 20, 5) <= 3"
    frame = frame_of([20.0] + [10.0] * 9)
    ctx = Context(frame, lambda i, p: {})

    def value(t: str) -> tuple[float, bool]:
        c = compile_expression(t, Interval.D1)
        return float(c(ctx)[-1]), c.price

    assert value(text)[0] == 0.0
    filters = ScreenFilters(
        groups=[FilterGroup(op="and", rows=[FilterRow(left=ScreenOperand(expr=text))])]
    )
    got = conditions(
        filters, [], [], frame, [{"price": frame.close}], [0],
        exprs={}, side=value, atr=lambda: None,
    )  # fmt: skip
    assert (got[0].met, got[0].left, got[0].right, got[0].pct) == (False, None, 3.0, None)
    s = summarize(["and"], got)
    assert (s.met, s.total, s.deciding) == (0, 1, None)


def test_a_composite_expression_shows_only_its_state() -> None:
    frame = frame_of([100, 101, 102])
    filters = ScreenFilters(
        groups=[
            FilterGroup(
                op="and",
                rows=[FilterRow(left=ScreenOperand(expr="rsi(14) < 30 and close > sma(20)"))],
            )
        ]
    )
    got = conditions(
        filters, [], [], frame, [{"price": frame.close}], [1],
        exprs={}, side=lambda _: pytest.fail("no side is read"), atr=lambda: None,
    )  # fmt: skip
    assert (got[0].met, got[0].pct, got[0].left) == (True, None, None)


def test_a_label_row_has_no_distance() -> None:
    frame = frame_of([100, 101, 102])
    filters = ScreenFilters(
        groups=[
            FilterGroup(
                op="and",
                rows=[
                    FilterRow(
                        left=ScreenOperand(field="sector"),
                        op="in",
                        right=ScreenOperand(values=[1, 2]),
                    )
                ],
            )
        ]
    )
    got = conditions(
        filters, [], [], frame, [{"price": frame.close, "sector": np.full(3, 3.0)}], [0],
        exprs={}, side=lambda _: (math.nan, False), atr=lambda: pytest.fail("no ATR"),
    )  # fmt: skip
    assert (got[0].met, got[0].pct, got[0].atr) == (False, None, None)


def test_a_sector_or_a_regime_row_reads_as_names() -> None:
    frame = frame_of([100, 101, 102])
    filters = ScreenFilters(
        groups=[
            FilterGroup(
                op="and",
                rows=[
                    FilterRow(
                        left=ScreenOperand(field="sector"),
                        op="in",
                        right=ScreenOperand(values=[1, 2]),
                    ),
                    FilterRow(
                        left=ScreenOperand(field="regime"), op="eq", right=ScreenOperand(value=1)
                    ),
                    FilterRow(
                        left=ScreenOperand(field="price"), op="gt", right=ScreenOperand(value=101)
                    ),
                ],
            )
        ]
    )
    fields = {"price": frame.close, "sector": np.full(3, 3.0), "regime": np.full(3, -1.0)}
    got = conditions(
        filters, [], [], frame, [fields], [0, 0, 1],
        exprs={}, side=lambda _: (math.nan, False), atr=lambda: None,
        decimals=4, sectors=["Energy", "Materials", "Industrials", "Utilities"],
    )  # fmt: skip
    assert [g.label for g in got] == [
        "Sector in {Materials, Industrials}",
        "Regime = trend",
        "Price > 101.0000",  # a constant in its other side's tick
    ]
    assert [g.value_text for g in got] == ["Utilities", "reversion", None]
