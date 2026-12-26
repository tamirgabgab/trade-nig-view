"""The trend portfolio (BT2, ADR 0261) against a model kept by hand, and its properties."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, cast

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.backtest import trend_portfolio as tp
from app.backtest.engine import Settings
from app.models.bars import BarFrame, FloatArray, IntArray
from app.models.calc import Calc
from app.models.symbols import SymbolInfo
from tests.golden import trend_portfolio_model as golden

DAY = 86_400
COSTS = Settings(
    capital=100_000, cost=0.0005, slippage=0.0002, calc=Calc(risk_free_pct=2, cash_interest=True)
)
RHYTHMS: tuple[tp.Rhythm, ...] = ("day", "week", "two_weeks", "month", "quarter")


def info(symbol: str) -> SymbolInfo:
    return SymbolInfo(
        symbol=symbol, display=symbol, name=symbol, type="etf", group="t", exchange="NYSE"
    )


def weekdays(n: int) -> IntArray:
    days = np.datetime64("2010-01-04") + np.arange(2 * n).astype("timedelta64[D]")
    return days[np.is_busday(days)][:n].astype("datetime64[s]").astype(np.int64)


def frames(seed: int, n: int, starts: list[int], drift: float = 0.0003) -> list[BarFrame]:
    rng = np.random.default_rng(seed)
    times = weekdays(n)
    out: list[BarFrame] = []
    for k, start in enumerate(starts):
        sd = 0.004 * (k + 1)
        close = 50 * np.exp(np.cumsum(rng.normal(drift, sd, n)))
        opens = close * np.exp(rng.normal(0, sd / 3, n))
        high, low = np.maximum(opens, close) * 1.002, np.minimum(opens, close) * 0.998
        whole = BarFrame.from_columns(times, opens, high, low, close, close, np.ones(n))
        out.append(whole.take(slice(start, None)))
    return out


def assets(seed: int = 1, n: int = 700, starts: tuple[int, ...] = (0, 0, 40, 200)) -> tp.Assets:
    made = frames(seed, n, list(starts))
    return tp.assets_of([(info(f"S{k}"), f) for k, f in enumerate(made)])


def spliced(x: FloatArray, y: FloatArray, k: int) -> FloatArray:
    return np.concatenate((x[:k], y[k:]))


def columns(x: FloatArray) -> list[list[float]]:
    return x.T.tolist()


def single(
    a: tp.Assets, p: tp.Point, start: int, end: int, s: Settings = COSTS, **tweak: Any
) -> tp.Account:
    return tp.walked(a, "search", [p], [p], [start], end, s, tp.Tweak(**tweak))


@pytest.mark.parametrize("rhythm", RHYTHMS)
@pytest.mark.parametrize("late", [0, 1])
def test_equals_the_model_kept_by_hand(rhythm: tp.Rhythm, late: int) -> None:
    a = assets()
    sets = (10, 63, 126)
    got = single(a, tp.Point(sets, rhythm), 300, 560, late=late)
    equity, realised = golden.run(
        columns(a.open), columns(a.close), a.times.tolist(), 300, 560, sets, rhythm, 0.02,
        0.0005, 0.0002, 100_000, late,
    )  # fmt: skip
    np.testing.assert_allclose(got.equity[:, 0], equity, rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(got.realised[:, 0], realised, rtol=1e-9, atol=1e-6)


def _some_stopped(a: tp.Assets, days: list[int], calc: Calc = COSTS.calc) -> tp.Account:
    """Monthly on (10, 63, 126) from bar 300 to 560, the decisions at ``days`` selling only."""
    trend = tp.Trend(a, calc, (10, 63, 126))
    weights = trend.weigh([(10, 63, 126)])
    return tp.follow(
        a,
        300,
        560,
        tp.decision_days(a.times, "month"),
        lambda day: trend.scores(day, weights) * trend.base[day],
        COSTS,
        COSTS.capital,
        sells_only=lambda day: day in days,
        book=True,
    )


@pytest.mark.parametrize("stopped", ["first", "middle", "all"])
def test_a_rebalance_that_only_sells_equals_the_model_kept_by_hand(stopped: str) -> None:
    a = assets()
    every = [299, *(d for d in tp.decision_days(a.times, "month").tolist() if 300 <= d < 559)]
    days = {"first": every[:1], "middle": every[4:8], "all": every}[stopped]
    got = _some_stopped(a, days)
    equity, realised = golden.run(
        columns(a.open), columns(a.close), a.times.tolist(), 300, 560, (10, 63, 126), "month",
        0.02, 0.0005, 0.0002, 100_000, sells_only=days,
    )  # fmt: skip
    np.testing.assert_allclose(got.equity[:, 0], equity, rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(got.realised[:, 0], realised, rtol=1e-9, atol=1e-6)
    for r in got.rebalances:
        if r.day in days:
            assert (r.after <= r.before).all()
    if stopped == "all":  # it opened with nothing, and never bought: the cash and its interest
        assert not got.held.any()
        assert got.equity[-1, 0] == pytest.approx(100_000 * cast("FloatArray", got.idle)[-1])


@given(seed=st.integers(0, 40), stopped=st.sets(st.integers(0, 12)))
@settings(max_examples=25, deadline=None)
def test_the_rebalances_kept_add_up_to_the_account(seed: int, stopped: set[int]) -> None:
    """From the units before and after each open alone: what was sold pays for what was bought and
    the costs, the interest is on the rest, and the last units are the account's."""
    a = assets(seed)
    every = [299, *(d for d in tp.decision_days(a.times, "month").tolist() if 300 <= d < 559)]
    got = _some_stopped(a, [d for k, d in enumerate(every) if k in stopped])
    assert [r.day for r in got.rebalances] == every
    buy, sell = tp.fees(COSTS)
    grown = np.concatenate(([1.0], cast("FloatArray", got.idle)))
    cash, units, k = 100_000.0, np.zeros(4), 0
    for t in range(300, 560):
        if k < len(got.rebalances) and got.rebalances[k].at == t:
            r, price = got.rebalances[k], np.nan_to_num(a.open[t])
            np.testing.assert_array_equal(r.before[0], units)
            assert r.worth[0] == pytest.approx(cash + units @ price, rel=1e-9)
            each = r.after[0] - units
            fee = np.where(each > 0, buy, sell) * np.abs(each) * price
            cash -= float((each * price + fee).sum())
            units, k = r.after[0], k + 1
        cash *= grown[t - 299] / grown[t - 300]
        worth = cash + float(units @ np.nan_to_num(a.close[t]))
        if t < 559:
            assert got.equity[t - 300, 0] == pytest.approx(worth, rel=1e-9)
    np.testing.assert_array_equal(got.units[0], units)
    assert cash >= -1e-6


def test_the_shares_by_hand() -> None:
    """Two assets, the second moving twice as much: it gets a third of the capital, and half of
    that when one of its two times is up."""
    n = 400
    times = weekdays(n)
    wave = np.where(np.arange(n) % 2 == 0, 1.0, -1.0)
    up = 100 * np.cumprod(1 + 0.001 + 0.01 * wave)
    mixed = 100 * np.cumprod(1 + np.where(np.arange(n) < 340, 0.002, -0.002) + 0.02 * wave)
    made = [BarFrame.from_columns(times, c, c, c, c, c, np.ones(n)) for c in (up, mixed)]
    a = tp.assets_of([(info("A"), made[0]), (info("B"), made[1])])
    trend = tp.Trend(a, Calc(), (21, 252))
    day = 399  # B: down over a month, up over a year
    share = trend.scores(day, trend.weigh([(21, 252)]))[0]
    assert share.tolist() == [1.0, 0.5]
    # The deviations: about 1% and 2% (B's turned drift adds a little).
    assert trend.base[day] == pytest.approx([2 / 3, 1 / 3], abs=0.002)
    assert trend.base[day].sum() == pytest.approx(1)


def test_a_choice_that_changes_trades_at_the_windows_first_open() -> None:
    """The stitched account equals its first window's run until the second one starts, and moves
    to the new numbers at that open, not at their next period's end."""
    a = assets()
    slow, fast = tp.Point((252,), "quarter"), tp.Point((10,), "month")
    both = tp.walked(a, "search", [slow, fast], [slow, fast], [300, 437], 600, COSTS)
    alone = single(a, slow, 300, 600)
    np.testing.assert_array_equal(both.equity[:137], alone.equity[:137])
    assert both.traded[137, 0] > 0
    trend = tp.Trend(a, COSTS.calc, (10,))
    wanted = (trend.scores(436, np.ones((1, 1))) * trend.base[436]).sum()
    assert both.held[137, 0] == pytest.approx(wanted, abs=0.02)  # a day's move after the open
    # The same numbers in both windows: one run, nothing traded for the window's sake.
    same = tp.walked(a, "search", [slow, slow], [slow], [300, 437], 600, COSTS)
    np.testing.assert_array_equal(same.equity, alone.equity)


def test_an_early_window_does_not_know_what_a_later_one_chose() -> None:
    """ADR 0271: a later window's choice of a longer time held a young asset back in every window
    before it. Each waits for the menu's longest time, as the in-sample scores do."""
    a = assets()
    short, long = tp.Point((10,), "month"), tp.Point((378,), "month")
    menu = [short, long]
    kept, moved = (
        tp.walked(a, "search", [short, then], menu, [300, 437], 600, COSTS)
        for then in (short, long)
    )
    np.testing.assert_array_equal(kept.equity[:137], moved.equity[:137])
    assert (kept.held[:137, 0] > 0).any()
    young = tp.Trend(a, COSTS.calc, (10,)).ready & ~tp.Trend(a, COSTS.calc, (10, 378)).ready
    assert young[300:437].any()  # one the longer time does hold back


def test_the_average_is_every_point_at_once() -> None:
    """One account a rhythm with every time in it: its scores are the mean over all the sets."""
    a = assets()
    menu = tp.points_of((10, 42, 126), 3, ("week", "month"))
    assert len(menu) == 14
    trend = tp.Trend(a, COSTS.calc, (10, 42, 126))
    sets = trend.weigh([p.times for p in menu if p.rhythm == "week"])
    for day in (300, 411, 655):
        every = trend.scores(day, sets).mean(axis=0)
        np.testing.assert_allclose(every, trend.above[:, day].mean(axis=0), atol=1e-12)
    got = tp.walked(a, "average", [menu[0]], menu, [300], 600, COSTS)
    half = replace(COSTS, capital=COSTS.capital / 2)
    parts = [single(a, tp.Point((10, 42, 126), r), 300, 600, half) for r in ("week", "month")]
    np.testing.assert_allclose(got.equity, parts[0].equity + parts[1].equity, rtol=1e-12)


def test_the_points_are_every_set_on_every_rhythm() -> None:
    points = tp.points_of((5, 10, 21, 42, 63, 126, 189, 252), 4, RHYTHMS)
    assert len(points) == len(set(points)) == 162 * 5
    assert tp.points_of((21,), 4, ("month",)) == [tp.Point((21,), "month")]


def test_the_in_sample_sharpes_are_the_runs_own() -> None:
    a = assets()
    menu = tp.points_of((21, 126), 2, ("week", "quarter"))
    got = tp.in_sample(a, menu, 253, 600, [(253, 450), (400, 590)], COSTS)
    for i, p in enumerate(menu):
        run = single(a, p, 253, 600)
        assert run.idle is not None
        x = np.diff(np.concatenate(([COSTS.capital], run.equity[:, 0]))) / np.concatenate(
            ([COSTS.capital], run.equity[:-1, 0])
        )
        paid = run.idle / np.concatenate(([1.0], run.idle[:-1])) - 1
        part = (x - paid)[400 - 253 : 590 - 253]
        years = (a.times[589] - a.times[400]) / (365.25 * DAY)
        want = part.mean() / part.std(ddof=1) * math.sqrt(189 / years)
        assert got[i, 1] == pytest.approx(want, rel=1e-9)


def test_the_grid_holds_the_days_every_started_symbol_trades() -> None:
    f, g = frames(3, 300, [0, 50])
    hole = np.delete(np.arange(len(g)), 30)  # the second symbol misses a day
    a = tp.assets_of([(info("A"), f), (info("B"), g.take(hole))])
    assert len(a.times) == 299
    assert int(g.time[30]) not in a.times
    assert a.first.tolist() == [0, 50]
    assert np.isnan(a.close[:50, 1]).all()
    assert np.isfinite(a.close[50:]).all()


def test_the_start_waits_for_half_the_symbols_two_at_least() -> None:
    ready = np.zeros((6, 4), dtype=np.bool_)
    ready[1:, 0] = ready[3:, 1] = ready[4:, 2] = True
    assert tp.start_of(ready) == 3
    assert tp.start_of(ready[:, :1]) == 6  # one symbol is no portfolio
    assert tp.start_of(np.zeros((3, 4), dtype=np.bool_)) == 3


@pytest.mark.parametrize(
    ("rhythm", "ends"),
    [
        ("day", ["2024-03-26", "2024-03-27", "2024-03-28", "2024-04-01"]),
        ("week", ["2024-03-28"]),  # Good Friday: the week ends on Thursday
        ("month", ["2024-03-28"]),
        ("quarter", ["2024-03-28"]),
    ],
)
def test_the_decision_days(rhythm: tp.Rhythm, ends: list[str]) -> None:
    days = ["2024-03-26", "2024-03-27", "2024-03-28", "2024-04-01", "2024-04-02"]
    times = np.array(days, dtype="datetime64[s]").astype(np.int64)
    assert [days[k] for k in tp.decision_days(times, rhythm)] == ends
    later = tp.decision_days(times, "month", 1)
    assert [days[k] for k in later] == ["2024-04-01"]


def test_every_second_week_is_counted_from_1970() -> None:
    times = weekdays(60)
    ends = tp.decision_days(times, "two_weeks")
    assert set(np.diff(ends).tolist()) == {10}


def test_holding_starts_each_symbol_when_it_is_ready() -> None:
    """The last symbol is ready 200 days after the others: a quarter of holding waits as cash."""
    a = assets(starts=(0, 0, 0, 200))
    run = single(a, tp.Point((63,), "month"), 300, 700)
    trend = tp.Trend(a, COSTS.calc, (63,))
    held = tp.holding(a, run, trend.ready, COSTS)
    got = tp.against_holding(run, held, COSTS.capital)
    assert got.buy_and_hold.trades == 0
    assert got.strategy.sharpe is not None
    free = replace(COSTS, cost=0, slippage=0, calc=Calc())
    plain = single(a, tp.Point((63,), "month"), 300, 700, free)
    held = tp.holding(a, plain, trend.ready, free)
    begin = [300, 300, 300, 453]
    want = np.mean([a.close[-1, i] / a.open[b, i] for i, b in enumerate(begin)]) - 1
    assert held[-1] / free.capital - 1 == pytest.approx(
        want, abs=2e-3
    )  # whole units leave a little cash


@settings(max_examples=15, deadline=None)
@given(seed=st.integers(0, 10_000), rhythm=st.sampled_from(RHYTHMS), cut=st.integers(330, 560))
def test_no_lookahead(seed: int, rhythm: tp.Rhythm, cut: int) -> None:
    """Later bars change nothing before them."""
    made = frames(seed, 600, [0, 0, 100])
    p = tp.Point((21, 126), rhythm)
    a = tp.assets_of([(info(f"S{k}"), f) for k, f in enumerate(made)])
    other = frames(seed + 1, 600, [0, 0, 100])
    mixed: list[BarFrame] = []
    for f, g in zip(made, other, strict=True):
        k = int(np.searchsorted(f.time, int(a.times[cut])))
        c = spliced(f.close, g.close, k)
        mixed.append(
            BarFrame.from_columns(
                f.time,
                spliced(f.open, g.open, k),
                spliced(f.high, g.high, k),
                spliced(f.low, g.low, k),
                c,
                c,
                spliced(f.volume, g.volume, k),
            )
        )
    b = tp.assets_of([(info(f"S{k}"), f) for k, f in enumerate(mixed)])
    one, two = (single(x, p, 300, 590) for x in (a, b))
    np.testing.assert_array_equal(one.equity[: cut - 300], two.equity[: cut - 300])


@settings(max_examples=25, deadline=None)
@given(seed=st.integers(0, 10_000), rhythm=st.sampled_from(RHYTHMS))
@example(seed=123, rhythm="week")  # what is left after a sale is -1.8e-17 of the money (FLAKES.md)
def test_never_more_than_the_money_and_costs_only_take(seed: int, rhythm: tp.Rhythm) -> None:
    a = assets(seed, 500, (0, 0, 60))
    p = tp.Point((10, 63), rhythm)
    paid, free = single(a, p, 300, 500), single(a, p, 300, 500, replace(COSTS, cost=0, slippage=0))
    assert paid.held.min() >= -1e-12
    assert paid.held.max() <= 1 + 1e-12
    assert paid.equity[-1, 0] < free.equity[-1, 0]
    # What was realised is what the account made: the last close sells everything.
    for run in (paid, free):
        assert run.realised.sum() == pytest.approx(run.equity[-1, 0] - COSTS.capital, abs=1e-5)
