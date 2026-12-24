"""Interest on idle cash (BT1, ADR 0258) against scalar loops written from the rules: the curve of
one idle unit, the returns above it, buy-and-hold's leftover, the shared account and the walk's
flat bars. The engine's own is in its golden model (``tests/golden/test_backtest_golden.py``)."""

from __future__ import annotations

import math
import statistics
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis.synthetic import Scenario, synthetic_bars
from app.backtest.cash import earned, growth, idle, since
from app.backtest.engine import Settings, Trade, run
from app.backtest.leaderboard import _Track  # pyright: ignore[reportPrivateUsage]
from app.backtest.market import build_market
from app.backtest.metrics import compute, excess_returns
from app.backtest.portfolio import Sleeve, combine, held_equally
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.runs import hold
from app.backtest.signals import Signals
from app.backtest.strategy import Exits
from app.models.bars import Interval
from app.models.calc import Calc
from app.models.settings import Calculations
from app.models.symbols import SymbolInfo

DAY = 86_400
YEAR = 365.25 * DAY
PAID = Calc(risk_free_pct=2, cash_interest=True)
INFO = SymbolInfo(symbol="T", display="T", name="T", type="stock", group="G", exchange="NYSE")


def _trade(entry: int, exit_: int, side: int = 1) -> Trade:
    return Trade(
        side=side, entry_index=entry, entry_price=1.0, exit_index=exit_, exit_price=1.0,
        reason="exit", bars=exit_ - entry + 1, pnl=0.0, ret=0.0, r_multiple=None, mae=0.0, mfe=0.0,
    )  # fmt: skip


def test_one_idle_unit_grows_by_the_rate_over_the_time_that_passed() -> None:
    times = np.array([0, 1, 2, 5, 366], dtype=np.int64) * DAY  # a weekend, then most of a year
    g = idle(times, 1, PAID)
    assert g is not None
    want = [1.02 ** ((int(t) - 0) / YEAR) for t in times[1:]]  # from the bar before the first
    np.testing.assert_allclose(g, want, rtol=1e-12)
    np.testing.assert_allclose(np.prod(1 + earned(g)), g[-1], rtol=1e-12)
    # From the first bar of the data no time has passed yet.
    assert idle(times, 0, PAID)[0] == 1.0  # pyright: ignore[reportOptionalSubscript]
    assert (since(times, 0), since(times, 3)) == (0, 2 * DAY)


@pytest.mark.parametrize("calc", [Calc(), Calc(risk_free_pct=2), Calc(cash_interest=True)])
def test_without_the_interest_nothing_grows(calc: Calc) -> None:
    assert growth(np.arange(3, dtype=np.int64), 0, calc) is None


def test_windows_that_follow_each_other_lose_no_day() -> None:
    times = np.cumsum(np.random.default_rng(1).integers(1, 5, 60)) * DAY
    whole = idle(times, 10, PAID)
    parts = [idle(times[:b], a, PAID) for a, b in ((10, 25), (25, 40), (40, 60))]
    assert whole is not None
    assert math.prod(float(p[-1]) for p in parts if p is not None) == pytest.approx(
        float(whole[-1]), rel=1e-12
    )


def _run(entry: bool, calc: Calc):  # noqa: ANN202 - the engine's Run
    frame = synthetic_bars(Scenario.UPTREND, 3, 300)
    n = len(frame)
    on = np.zeros(n, dtype=np.bool_)
    on[50] = entry
    off = np.zeros(n, dtype=np.bool_)
    market = build_market(frame, Interval.D1, PROFILES[ProfileId.POSITION], INFO, 14, 20)
    s = Settings(capital=10_000, calc=calc)
    return frame, run(market, Signals(on, off, off, off), Exits(), 12, s, 20)


def test_an_account_that_never_trades_earns_the_rate_and_has_no_sharpe() -> None:
    frame, r = _run(entry=False, calc=PAID)
    years = float(frame.time[-1] - frame.time[19]) / YEAR
    assert float(r.equity[-1]) == pytest.approx(10_000 * 1.02**years, rel=1e-12)
    # A run's years are from its first bar; the annual return adds that bar's own time.
    span = float(frame.time[-1] - frame.time[20]) / YEAR
    m = compute(r.equity, [], r.in_market, span, 252, 10_000, idle=r.idle)
    assert (m.sharpe, m.sortino) == (None, None)
    assert np.all(excess_returns(r.equity, 10_000, r.idle) == 0)
    assert m.cagr == pytest.approx(0.02, abs=1e-4)


def test_the_interest_moves_no_trade() -> None:
    _, off = _run(entry=True, calc=Calc())
    _, on = _run(entry=True, calc=PAID)
    assert [(t.entry_index, t.exit_index, t.ret) for t in off.trades] == [
        (t.entry_index, t.exit_index, pytest.approx(t.ret, rel=1e-9)) for t in on.trades
    ]
    assert float(on.equity[-1]) > float(off.equity[-1])


def test_the_sharpe_reads_the_return_above_the_interest() -> None:
    rng = np.random.default_rng(5)
    times = np.arange(400, dtype=np.int64) * DAY
    equity = 1_000 * np.cumprod(1 + rng.normal(0.0008, 0.01, 400))
    g = growth(times, -DAY, PAID)
    m = compute(equity, [], np.ones(400, dtype=np.bool_), 400 / 365.25, 365.25, 1_000, idle=g)
    a = 1.02 ** (1 / 365.25) - 1
    r: list[float] = []
    before = 1_000.0
    for e in map(float, equity):
        r.append(e / before - 1)
        before = e
    x = [v - a for v in r]
    root = math.sqrt(365.25)
    assert m.sharpe == pytest.approx(statistics.fmean(x) / statistics.stdev(x) * root, rel=1e-9)
    down = math.sqrt(statistics.fmean(min(v, 0.0) ** 2 for v in x))
    assert m.sortino == pytest.approx(statistics.fmean(x) / down * root, rel=1e-9)
    assert m.volatility == pytest.approx(statistics.stdev(r) * root, rel=1e-9)  # the account's own


def test_holding_earns_on_the_cash_it_could_not_spend() -> None:
    frame = synthetic_bars(Scenario.UPTREND, 3, 300)
    price = float(frame.open[20])
    s = Settings(capital=2.6 * price, cost=0.0)  # two whole shares, and more than half a share
    off, _ = hold(frame, 20, s, INFO)
    on, _ = hold(frame, 20, replace(s, calc=PAID), INFO)
    left = 0.6 * price
    for k in (0, 100, 279):
        years = float(frame.time[20 + k] - frame.time[19]) / YEAR
        assert on[k] - off[k] == pytest.approx(left * (1.02**years - 1), rel=1e-6)


# --- The shared account ---------------------------------------------------------------------------


def _golden_account(
    curves: list[tuple[int, list[float], list[tuple[int, int]]]], capital: float, rate: float
) -> tuple[list[float], float]:
    """Each symbol: (its first grid bar, its equity, its (entry, exit) bars). One bar a day; 1/N of
    the last close's equity at each entry; the cash left earns each day, before a hand-back."""
    cash, last, paid = capital, capital, 0.0
    given: dict[int, tuple[float, float]] = {}
    out: list[float] = []
    for g in range(max(first + len(e) for first, e, _ in curves)):
        for i, (first, equity, trades) in enumerate(curves):
            k = g - first
            if any(k == a for a, _ in trades):
                amount = min(last / len(curves), cash)
                cash -= amount
                given[i] = amount, equity[k - 1] if k > 0 else capital
        interest = cash * ((1 + rate) ** (1 / 365.25) - 1)  # the bar before the grid is a day back
        cash, paid = cash + interest, paid + interest
        total = 0.0
        for i, (first, equity, trades) in enumerate(curves):
            if i not in given:
                continue
            amount, base = given[i]
            worth = amount * equity[min(g - first, len(equity) - 1)] / base
            if any(g - first == b for _, b in trades):
                cash += worth
                del given[i]
            else:
                total += worth
        last = cash + total
        out.append(last)
    return out, paid


@settings(max_examples=60, deadline=None)
@given(seed=st.integers(0, 10_000), rate=st.sampled_from([0.0, 0.02, 0.1]))
def test_the_account_equals_a_scalar_loop(seed: int, rate: float) -> None:
    rng = np.random.default_rng(seed)
    curves: list[tuple[int, list[float], list[tuple[int, int]]]] = []
    for i in range(int(rng.integers(1, 4))):
        first = 0 if i == 0 else int(rng.integers(0, 10))
        n = 60 - first
        trades: list[tuple[int, int]] = []
        at = int(rng.integers(0, 5))
        while at < n - 2:
            end = min(at + int(rng.integers(1, 12)), n - 1)
            trades.append((at, end))
            at = end + int(rng.integers(1, 8))
        moves = np.zeros(n)
        for a, b in trades:
            moves[a : b + 1] = rng.normal(0.001, 0.02, b + 1 - a)
        curves.append((first, (1_000 * np.cumprod(1 + moves)).tolist(), trades))
    sleeves = [
        Sleeve(
            np.arange(first, first + len(e), dtype=np.int64) * DAY,
            np.array(e),
            [_trade(a, b) for a, b in trades],
            since=(first - 1) * DAY,
        )
        for first, e, trades in curves
    ]
    calc = Calc(risk_free_pct=100 * rate, cash_interest=True)
    c = combine(sleeves, 1_000, lambda _i, _k: 1 / len(sleeves), calc=calc)
    want, paid = _golden_account(curves, 1_000, rate)
    np.testing.assert_allclose(c.equity, want, rtol=1e-9)
    assert float(c.interest.sum()) == pytest.approx(paid, rel=1e-9, abs=1e-9)
    # The identity: what each sleeve added and the interest are the whole result.
    assert float(c.added.sum() + c.interest.sum()) == pytest.approx(
        float(c.equity[-1]) - 1_000, abs=1e-8
    )


def test_holding_a_symbol_that_starts_later_earns_until_then() -> None:
    grid = np.arange(5, dtype=np.int64) * DAY
    g = growth(grid, -DAY, PAID)
    assert g is not None
    early = (grid, np.array([100.0, 110, 120, 130, 140]))
    late = (grid[3:], np.array([100.0, 90]))
    got = held_equally([early, late], 100, grid, g)
    a = 1.02 ** (1 / 365.25)
    want = [
        (100 + 100 * a) / 2,
        (110 + 100 * a**2) / 2,
        (120 + 100 * a**3) / 2,
        (130 + 100 * a**3) / 2,  # bought at the open after three days of interest
        (140 + 90 * a**3) / 2,
    ]
    assert got.tolist() == pytest.approx(want, rel=1e-12)


def test_the_money_of_a_symbol_that_ends_earns_as_the_accounts_does() -> None:
    """Review: sold at its last bar, its money is idle cash; the account's grew, holding's did
    not."""
    grid = np.arange(400, dtype=np.int64) * DAY
    whole, short = np.full(400, 100.0), np.full(100, 100.0)
    sleeves = [
        Sleeve(grid, whole, [_trade(0, 399)], since=-DAY),
        Sleeve(grid[:100], short, [_trade(0, 99)], since=-DAY),
    ]
    c = combine(sleeves, 100, lambda _i, _k: 1 / 2, calc=PAID)
    held = held_equally([(grid, whole), (grid[:100], short)], 100, grid, c.idle)
    sold = [1.02 ** (max(d - 99, 0) / 365.25) for d in range(400)]
    assert held.tolist() == pytest.approx([50 + 50 * g for g in sold], rel=1e-12)
    assert held.tolist() == pytest.approx(c.equity.tolist(), rel=1e-12)
    # Without the interest its last value stays, as before.
    still = held_equally([(grid, whole), (grid[:100], short)], 100, grid)
    assert still.tolist() == [100.0] * 400


def test_a_window_out_of_the_market_earns_and_the_next_starts_from_it() -> None:
    times = np.arange(11, dtype=np.int64) * DAY
    track = _Track(100.0)
    track.flat(times, 1, 6, PAID)
    track.flat(times, 6, 11, PAID)
    assert track.curve == pytest.approx([100 * 1.02 ** (d / 365.25) for d in range(1, 11)])
    assert track.equity == track.curve[-1]
    assert track.in_market == [False] * 10
    still = _Track(100.0)
    still.flat(times, 1, 11, Calc())
    assert (still.curve, still.equity) == ([100.0] * 10, 100.0)


def test_a_run_from_settings_takes_the_interest_or_no_rate_at_all() -> None:
    """Review: with the interest off, a leaderboard run chose by a 2% hurdle and ranked by 0%."""
    on = Calculations(risk_free_pct=3, sigma="population")
    assert on.interest() == Calc(risk_free_pct=3, cash_interest=True)
    assert Calculations(risk_free_pct=3, cash_interest=False).interest() == Calc()
