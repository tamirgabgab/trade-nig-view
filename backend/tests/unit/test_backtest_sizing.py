"""B3: the engine's sizing and cost model (ADR 0046), every number by hand, two properties, and the
causal inputs the sizing reads (the HAR forecast, the 99 % VaR)."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from app.analysis.synthetic import Scenario, synthetic_bars
from app.analysis.volatility import REFIT, har_features, har_fit, har_target
from app.backtest.engine import Market, Settings, run
from app.backtest.sizing import VAR_BARS, H, har_volatility, var99
from app.backtest.strategy import Exits, Level, RulesStrategy, Sizing
from app.models.bars import BarFrame, FloatArray
from tests.unit.test_backtest_engine import CAPITAL, flat, market, signals

NO_COST = Settings(cost=0.0)


def test_fixed_risk_loses_its_percent_at_the_stop() -> None:
    # Enter at 100 with a 5 % stop: 1 % of 100,000 at risk over a distance of 5 is 200 units.
    m = market([flat(100), flat(100), (100, 101, 94, 95), flat(95)])
    sizing = Sizing(kind="risk", value=1)
    exits = Exits(stop=Level(kind="percent", value=5))
    r = run(m, signals(4, long_entry=[0]), exits, 10, NO_COST, sizing=sizing)
    (t,) = r.trades
    assert (t.reason, t.exit_price, t.pnl) == ("stop", 95, pytest.approx(-1_000))
    assert t.ret == pytest.approx(-0.05)  # the position's return: 200 units of 100
    assert t.r_multiple == pytest.approx(-1)


def test_the_sizes_never_exceed_the_equity() -> None:
    m = market([flat(100), flat(100), flat(110), flat(110)])
    sig = signals(4, long_entry=[0], long_exit=[1])

    def pnl(sizing: Sizing) -> float:
        return run(m, sig, Exits(), 10, NO_COST, sizing=sizing).trades[0].pnl

    assert pnl(Sizing(kind="equity", value=25)) == pytest.approx(2_500)  # 250 units gain 10
    assert pnl(Sizing(kind="units", value=30)) == pytest.approx(300)
    assert pnl(Sizing(kind="money", value=5_000)) == pytest.approx(500)
    assert pnl(Sizing(kind="money", value=1e9)) == pytest.approx(10_000)  # capped at the equity
    vol = replace(m, vol=np.array([0.3, 0.3, 0.3, 0.3]))  # 15 % target over a 30 % forecast
    r = run(vol, sig, Exits(), 10, NO_COST, sizing=Sizing(kind="volatility", value=15))
    assert r.trades[0].pnl == pytest.approx(5_000)
    var = replace(m, var_long=np.full(4, 0.04))  # at most 2 % of the equity lost in a 99 % bar
    r = run(var, sig, Exits(), 10, NO_COST, sizing=Sizing(var_cap=2))
    assert r.trades[0].pnl == pytest.approx(5_000)  # 50,000 of 100,000: 4 % of it is 2,000


def test_a_var_of_zero_cannot_bind_the_cap() -> None:
    # No losing bar in the window: the 99 % VaR of a long is 0, and the cap leaves the size alone.
    m = replace(market([flat(100), flat(100), flat(110), flat(110)]), var_long=np.zeros(4))
    r = run(
        m, signals(4, long_entry=[0], long_exit=[1]), Exits(), 10, NO_COST, sizing=Sizing(var_cap=2)
    )
    assert r.trades[0].pnl == pytest.approx(10_000)
    assert r.decisions.unsized == 0


def test_a_sale_never_fills_below_zero() -> None:
    s = Settings(slippage_range=1.0)
    assert s.slipped(10.0, -1, 15.0) == 0.0  # a crash bar's range of 15 against a price of 10
    assert s.slipped(10.0, 1, 15.0) == 25.0


def test_a_size_that_cannot_be_computed_opens_nothing_and_is_counted() -> None:
    m = market([flat(100)] * 4)
    sig = signals(4, long_entry=[0, 2])
    no_forecast = replace(m, vol=np.full(4, np.nan))
    r = run(no_forecast, sig, Exits(), 10, NO_COST, sizing=Sizing(kind="volatility", value=15))
    assert (r.trades, r.decisions.unsized) == ([], 2)
    whole = replace(m, whole_units=True)
    r = run(whole, sig, Exits(), 10, NO_COST, sizing=Sizing(kind="money", value=99))
    assert r.decisions.unsized == 2  # 0.99 of a share rounds down to none


def test_whole_units_keep_the_rest_in_cash() -> None:
    m = replace(market([flat(300), flat(300), flat(330), flat(330)]), whole_units=True)
    r = run(m, signals(4, long_entry=[0], long_exit=[1]), Exits(), 10, NO_COST)
    (t,) = r.trades
    assert t.pnl == pytest.approx(333 * 30)  # 100,000 / 300 = 333.3: 333 shares
    assert r.equity[-1] == pytest.approx(CAPITAL + 333 * 30)


def test_commission_slippage_and_borrow_by_hand() -> None:
    # A short from the open of bar 1 (100) to the open of bar 3 (90), held at two closes (100, 95).
    m = market([(100, 102, 98, 100), flat(100), flat(95), flat(90), flat(90)])
    costs = Settings(
        cost=0.001, per_unit=0.01, per_fill=5, slippage=0.0005, slippage_range=0.1, borrow=0.0252
    )
    sizing = Sizing(kind="units", value=100)
    r = run(m, signals(5, short_entry=[0], short_exit=[2]), Exits(), 10, costs, sizing=sizing)
    (t,) = r.trades
    sell = 100 * (1 - 0.0005) - 0.1 * 4  # the previous bar's range was 102 - 98
    buy = 90 * (1 + 0.0005) + 0.1 * 0  # flat bar before
    fees = 0.001 * 100 * sell + 1 + 5 + 0.001 * 100 * buy + 1 + 5
    borrow = 0.0252 / 252 * 100 * (100 + 95)
    assert (t.entry_price, t.exit_price) == (pytest.approx(sell), pytest.approx(buy))
    assert t.pnl == pytest.approx(100 * (sell - buy) - fees - borrow)
    assert t.ret == pytest.approx(t.pnl / (100 * sell))


def test_a_fill_pays_half_the_measured_spread_of_its_instant_by_hand() -> None:
    # Half the spread at each bar's open and at its close, a fraction of the price (A4b).
    bars = [flat(100), flat(100), (100, 101, 94, 95), flat(95), flat(95)]
    at_open = np.array([0.0, 0.0010, 0.0020, 0.0030, 0.0040])
    at_close = np.array([0.0, 0.0005, 0.0050, 0.0015, 0.0002])
    m = replace(market(bars), half_spread=(at_open, at_close))
    units = Sizing(kind="units", value=100)

    # In at the open of bar 1, out at the open of bar 3: each fill pays its bar's opening spread.
    r = run(m, signals(5, long_entry=[0], long_exit=[2]), Exits(), 10, NO_COST, sizing=units)
    (t,) = r.trades
    assert (t.entry_price, t.exit_price) == (pytest.approx(100.10), pytest.approx(95 * 0.997))

    # A stop hit inside bar 2 pays the wider of the bar's two ends (0.5 % here), on its level.
    stop = Exits(stop=Level(kind="percent", value=5))
    (t,) = run(m, signals(5, long_entry=[0]), stop, 10, NO_COST, sizing=units).trades
    level = 100.10 * 0.95
    assert (t.reason, t.exit_price) == ("stop", pytest.approx(level * (1 - 0.0050)))

    # Still held at the last close: the closing spread of the last bar.
    (t,) = run(m, signals(5, long_entry=[2]), Exits(), 10, NO_COST, sizing=units).trades
    assert (t.entry_price, t.exit_price) == (pytest.approx(95 * 1.003), pytest.approx(95 * 0.9998))


def test_the_sizing_is_checked_with_the_strategy() -> None:
    rules = {
        "profile": "position",
        "long": {"entry": [[{"left": {"value": 1}, "op": "gt", "right": {"value": 0}}]]},
    }
    with pytest.raises(ValidationError, match="needs a stop"):
        RulesStrategy.model_validate(rules | {"sizing": {"kind": "risk", "value": 1}})
    with pytest.raises(ValidationError, match="at most 100"):
        Sizing(kind="equity", value=150)
    stop = {"stop": {"kind": "percent", "value": 5}}
    RulesStrategy.model_validate(rules | {"sizing": {"kind": "risk", "value": 1}, "exits": stop})


@settings(max_examples=60, deadline=None)
@given(
    seed=st.integers(0, 9999),
    sig_seed=st.integers(0, 2**31),
    scale=st.floats(1.01, 4),
    base=st.sampled_from(
        [
            Settings(cost=0.0005),
            Settings(cost=0.0005, slippage=0.0005, per_fill=2),
            Settings(cost=0.0, per_unit=0.01, slippage_range=0.05, borrow=0.02),
        ]
    ),
    sizing=st.sampled_from([Sizing(), Sizing(kind="units", value=50)]),
    measured=st.booleans(),
)
def test_a_higher_cost_never_raises_the_net_profit(
    seed: int, sig_seed: int, scale: float, base: Settings, sizing: Sizing, measured: bool
) -> None:
    """Every cost times ``scale`` > 1, with no level that the fill price moves and no decision
    learned from the costs (``decide_after`` beyond reach): the final equity never rises."""
    frame = synthetic_bars(Scenario.RANDOM_WALK, seed, 150)
    rng = np.random.default_rng(sig_seed)
    sig = signals(150)
    sig = type(sig)(*(rng.random(150) < 0.08 for _ in range(4)))
    m = Market(
        frame=frame,
        atr=np.ones(150),
        period=np.arange(150),
        session_end=np.zeros(150, dtype=np.bool_),
        no_entry=np.zeros(150, dtype=np.bool_),
        session_open=np.zeros(150, dtype=np.bool_),
        bars_per_year=252.0,
    )
    base = replace(base, decide_after=10_000)
    more = replace(
        base,
        cost=base.cost * scale,
        per_unit=base.per_unit * scale,
        per_fill=base.per_fill * scale,
        slippage=base.slippage * scale,
        slippage_range=base.slippage_range * scale,
        borrow=base.borrow * scale,
    )
    dear = m
    if measured:  # a measured spread too, and a wider one
        halves = rng.uniform(0, 0.002, 150), rng.uniform(0, 0.002, 150)
        m = replace(m, half_spread=halves)
        dear = replace(m, half_spread=(halves[0] * scale, halves[1] * scale))
    low = run(m, sig, Exits(), 10, base, sizing=sizing).equity[-1]
    high = run(dear, sig, Exits(), 10, more, sizing=sizing).equity[-1]
    assert high <= low + 1e-6


@settings(max_examples=40, deadline=None)
@given(
    seed=st.integers(0, 9999),
    risk=st.floats(0.1, 5),
    stop=st.floats(1, 20),
    capital=st.floats(1_000, 1e7),
)
def test_fixed_risk_loss_at_the_stop_is_the_percent(
    seed: int, risk: float, stop: float, capital: float
) -> None:
    """Without slippage, costs or a gap: the loss at the stop is ``risk`` % of the equity, unless
    that size would exceed the equity (a risk above the stop's distance): then the whole equity
    loses the stop's distance (no leverage)."""
    rng = np.random.default_rng(seed)
    p = float(rng.uniform(10, 500))
    level = p * (1 - stop / 100)
    m = market([flat(p), flat(p), (p, p * 1.01, level * 0.99, level), flat(level)])
    r = run(
        m,
        signals(4, long_entry=[0]),
        Exits(stop=Level(kind="percent", value=stop)),
        10,
        Settings(capital=capital, cost=0.0),
        sizing=Sizing(kind="risk", value=risk),
    )
    (t,) = r.trades
    assert t.reason == "stop"
    assert -t.pnl == pytest.approx(capital * min(risk, stop) / 100, rel=1e-9)


def test_the_forecast_and_the_var_are_causal() -> None:
    frame = synthetic_bars(Scenario.RANDOM_WALK, 7, 600)
    vol = har_volatility(frame, 252.0)
    long_, short = var99(frame)
    for k in (180, 299, 420, 599):
        cut = frame.take(slice(0, k + 1))
        np.testing.assert_allclose(har_volatility(cut, 252.0)[k], vol[k], rtol=1e-9)
        np.testing.assert_allclose(var99(cut)[0][k], long_[k], rtol=1e-12)
        np.testing.assert_allclose(var99(cut)[1][k], short[k], rtol=1e-12)
    assert np.isnan(long_[:VAR_BARS]).all()
    assert np.isfinite(long_[VAR_BARS:]).all()
    assert 0.05 < np.nanmedian(vol) < 1.0  # a plausible volatility a year


def golden_har(frame: BarFrame, bars_per_year: float) -> FloatArray:
    """The forecast as first written: ``har_fit``'s least squares on all its rows at every refit,
    then one bar at a time (the golden model of the running sums, V1a-5)."""
    x, y = har_features(frame, H), har_target(frame, "yang_zhang", H)
    out = np.full(len(frame), np.nan)
    model: tuple[FloatArray, float] | None = None
    for t in range(len(frame)):
        if t % REFIT == 0 and (fit := har_fit(x, y, H, t)) is not None:
            model = (fit[0], float(np.mean(np.exp(fit[1]))))
        if model is not None and np.isfinite(x[t]).all():
            out[t] = math.sqrt(math.exp(float(x[t] @ model[0])) * model[1] * bars_per_year)
    return out


@pytest.mark.parametrize("scenario", list(Scenario))
@pytest.mark.parametrize(("n", "intraday"), [(150, False), (700, False), (2500, True)])
def test_the_forecast_matches_its_golden_model(scenario: Scenario, n: int, intraday: bool) -> None:
    frame = synthetic_bars(scenario, 3, n, intraday=intraday)
    want = golden_har(frame, 252.0)
    got = har_volatility(frame, 252.0)
    np.testing.assert_array_equal(np.isnan(got), np.isnan(want))
    np.testing.assert_allclose(got, want, rtol=1e-12)  # ADR 0053: the running sums move ~1e-13


def test_a_flat_series_forecasts_its_floor() -> None:
    # Constant features: X'X is singular once centred, and both fits give the same fitted value.
    close = np.full(400, 100.0)
    frame = BarFrame.from_columns(
        time=[k * 86_400 for k in range(400)], open=close, high=close, low=close, close=close
    )
    np.testing.assert_allclose(har_volatility(frame, 252.0), golden_har(frame, 252.0), rtol=1e-12)
    assert np.isfinite(har_volatility(frame, 252.0)[-1])


def test_the_var_by_hand() -> None:
    # Returns of +1 % and -2 % alternating: a long's 99 % loss is 2 %, a short's 1 %.
    closes = [100.0]
    for i in range(VAR_BARS + 2):
        closes.append(closes[-1] * (1.01 if i % 2 else 0.98))
    m = market([flat(c) for c in closes])
    long_, short = var99(m.frame)
    assert long_[-1] == pytest.approx(0.02)
    assert short[-1] == pytest.approx(0.01)
    assert math.isnan(long_[VAR_BARS - 1])
