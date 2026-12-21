"""QB-D11's common bars by hand: a benchmark is read on the periods both symbols have."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.data.resample import resample
from app.indicators.catalog import CATALOG
from app.indicators.registry import bar_keys, common_bars
from app.models.bars import BarFrame, Interval
from tests.unit.indicators.test_qb6 import DAY, closes, same

NAN = math.nan
#: Monday 2024-01-08 (day 19,730); 2024-01-15 is a Monday holiday in the US (MLK).
MONDAY = 19_730


def daily(days: list[int], close: list[float]) -> BarFrame:
    return BarFrame.from_columns([DAY * d for d in days], close, close, close, close)


def test_a_week_is_its_iso_week_whatever_its_first_trading_day() -> None:
    """SPY's week of the holiday starts on Tuesday, a crypto's on Monday: the same week."""
    crypto = resample(daily(list(range(MONDAY, MONDAY + 14)), [1.0] * 14), Interval.W1)
    spy_days = [MONDAY + i for i in (0, 1, 2, 3, 4, 8, 9, 10, 11)]
    spy = resample(daily(spy_days, [1.0] * 9), Interval.W1)
    assert (spy.time // DAY).tolist() == [MONDAY, MONDAY + 8]  # keyed by the first trading day
    assert bar_keys(crypto.time, Interval.W1).tolist() == bar_keys(spy.time, Interval.W1).tolist()
    index, (at,) = common_bars(crypto.time, [spy.time], Interval.W1)
    assert index.tolist() == [0, 1]
    assert at.tolist() == [0, 1]


def test_a_crypto_reads_spy_on_its_trading_days_only() -> None:
    """Fri, Sat, Sun, Mon: the weekend has no value; Monday's return runs from Friday."""
    days = [MONDAY + 4, MONDAY + 5, MONDAY + 6, MONDAY + 7]
    crypto = daily(days, [100, 50, 300, 200])
    spy = daily([MONDAY + 4, MONDAY + 7], [10, 40])
    rs = CATALOG["rel_strength"]
    peers = {"SPY": spy}
    ratio = rs.run(crypto, {"benchmark": "SPY"}, peers=peers, interval=Interval.D1)["ratio"]
    same(ratio, [10, NAN, NAN, 5])
    slope = {"benchmark": "SPY", "show": "slope", "slope_length": 2}
    got = rs.run(crypto, slope, peers=peers, interval=Interval.D1)["slope"]
    same(got, [NAN, NAN, NAN, -0.5])  # the ratio halves from Friday to Monday
    # Without the interval, as before: the bars' own times, the weekend a gap in the window.
    same(rs.run(crypto, slope, peers=peers)["slope"], [NAN, NAN, NAN, NAN])


@pytest.mark.parametrize("name", ["beta_vs", "corr_vs", "rel_strength", "rotation"])
def test_the_same_calendar_gives_the_same_values(name: str) -> None:
    rng = np.random.default_rng(3)
    stock = closes((100 * np.exp(np.cumsum(rng.normal(0, 0.01, 80)))).tolist())
    bench = closes((50 * np.exp(np.cumsum(rng.normal(0, 0.01, 80)))).tolist())
    spec, params = CATALOG[name], {"benchmark": "SPY", "length": 10}
    if name == "rel_strength":
        params = {"benchmark": "SPY", "show": "slope", "slope_length": 10}
    elif name == "rotation":
        params = {"benchmark": "SPY", "strength": 10, "momentum": 5}
    plain = spec.run(stock, params, peers={"SPY": bench})
    for interval in (Interval.D1, Interval.H1):  # intraday: always the bars' own times
        common = spec.run(stock, params, peers={"SPY": bench}, interval=interval)
        for out in plain:
            np.testing.assert_array_equal(common[out], plain[out])


def test_the_s_score_reads_the_days_all_three_have() -> None:
    """A day the sector's ETF lacks drops out of the stock's fit, as a day SPY lacks would."""
    rng = np.random.default_rng(5)
    n = 120
    m, s = rng.normal(0, 0.01, n), rng.normal(0, 0.01, n)
    y = 1.2 * m + 0.5 * s + rng.normal(0, 0.004, n)
    stock, market, sector = (closes((100 * np.exp(np.cumsum(r))).tolist()) for r in (y, m, s))
    gone = np.delete(np.arange(n), [30, 31])
    spec, params = CATALOG["residual_mr"], {"benchmark": "XLK", "length": 40}
    peers = {"SPY": market, "XLK": sector.take(gone)}
    got = spec.run(stock, params, peers=peers, interval=Interval.D1)["s"]
    want = spec.run(stock.take(gone), params, peers={"SPY": market.take(gone), "XLK": sector})
    assert np.isnan(got[[30, 31]]).all()
    np.testing.assert_array_equal(got[gone], want["s"])


def test_no_common_period_has_no_value() -> None:
    stock, bench = daily([MONDAY], [1.0]), daily([MONDAY + 1], [1.0])
    out = CATALOG["rel_strength"].run(
        stock, {"benchmark": "SPY"}, peers={"SPY": bench}, interval=Interval.D1
    )
    assert np.isnan(out["ratio"]).all()
