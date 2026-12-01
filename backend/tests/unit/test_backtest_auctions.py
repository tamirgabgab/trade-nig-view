"""E7: fills at the official auctions (ADR 0075), every number computed by hand. The engine on a
hand-built ``AuctionFills``; ``auction_fills`` on real session ends; buy-and-hold."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.backtest.engine import AuctionFills, Fills, Market, Settings, run
from app.backtest.market import auction_fills
from app.backtest.runs import hold
from app.backtest.strategy import Exits, Sizing
from app.data.auctions import DayAuction, place
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from tests.golden.auction_models import utc
from tests.unit.test_backtest_engine import CAPITAL, flat, market, signals

AAPL = SymbolInfo(
    symbol="AAPL", display="AAPL", name="Apple", type="stock", group="Stocks", exchange="NASDAQ"
)
IDX = SymbolInfo(
    symbol="^GSPC", display="SPX", name="Index", type="index", group="Indices", exchange="SNP"
)
NAN = np.nan
HALF = 0.01  # the measured half spread at every open and close


def fills(
    open_: list[float],
    close: list[float],
    official: tuple[list[int], list[int]] = ([], []),
    missed: tuple[list[int], list[int]] = ([0], [0]),
) -> AuctionFills:
    n = len(open_)

    def mask(idx: list[int]) -> np.ndarray:
        m = np.zeros(n, dtype=np.bool_)
        m[idx] = True
        return m

    def why(codes: list[int]) -> np.ndarray:
        return np.asarray(codes if len(codes) == n else codes * n, dtype=np.int64)

    return AuctionFills(
        np.asarray(open_),
        np.asarray(close),
        (mask(official[0]), mask(official[1])),
        (why(missed[0]), why(missed[1])),
    )


def with_spread(rows: list[tuple[float, float, float, float]]) -> Market:
    m = market(rows)
    return replace(m, half_spread=(np.full(len(rows), HALF), np.full(len(rows), HALF)))


def test_an_open_at_the_auction_takes_its_price_and_pays_no_spread() -> None:
    m = with_spread([flat(10), flat(10), flat(11), flat(11)])
    auction = fills(
        [10, 10.2, 11, 11], [10, 10, 11, 11], official=([1], []), missed=([0, 0, 3, 0], [0])
    )
    sig = signals(4, long_entry=[0], long_exit=[1])
    r = run(replace(m, auction=auction), sig, Exits(), 10, Settings(cost=0, auction_fills=True))
    (t,) = r.trades
    # Bought at bar 1's official open, no spread; sold at bar 2's open, not downloaded: the
    # bar's open less the half spread, and counted.
    assert (t.entry_index, t.entry_price) == (1, 10.2)
    assert (t.exit_index, t.exit_price) == (2, pytest.approx(11 * (1 - HALF)))
    assert r.decisions.fell_back == {"not_downloaded": 1}


def test_a_close_at_the_auction_takes_its_price_for_the_fill_and_the_marks() -> None:
    m = with_spread([flat(10), flat(10), flat(12), flat(12)])
    auction = fills(
        [10, 10, 12, 12], [10, 10.5, 12.4, 12], official=([], [1, 2]), missed=([0], [0])
    )
    sig = signals(4, long_entry=[1], long_exit=[2])
    at_close = Fills(long_entry="close", long_exit="close")
    settings = Settings(cost=0, auction_fills=True)
    r = run(replace(m, auction=auction), sig, Exits(), 10, settings, fills=at_close)
    (t,) = r.trades
    assert (t.entry_price, t.exit_price) == (10.5, 12.4)
    assert t.ret == pytest.approx(12.4 / 10.5 - 1, rel=1e-12)
    assert r.equity[2] == pytest.approx(CAPITAL * 12.4 / 10.5)
    assert r.decisions.fell_back == {}


def test_each_end_without_an_auction_is_counted_by_why() -> None:
    m = with_spread([flat(10)] * 6)
    auction = fills([10] * 6, [10] * 6, missed=([0, 1, 2, 0, 0, 0], [0]))
    sig = signals(6, long_entry=[0, 2], long_exit=[1])
    r = run(replace(m, auction=auction), sig, Exits(), 10, Settings(cost=0, auction_fills=True))
    assert [t.entry_index for t in r.trades] == [1, 3]
    # The entry at bar 1's open and the exit at bar 2's; bar 3's open and the last close have
    # nothing to miss.
    assert r.decisions.fell_back == {"market": 1, "before_2016": 1}


def test_an_entry_that_opens_nothing_is_no_fill_to_count() -> None:
    m = with_spread([flat(10)] * 4)
    auction = fills([10] * 4, [10] * 4, missed=([3], [0]))  # no open downloaded
    no_size = Sizing(kind="risk", value=1)  # a fixed risk without a stop: no size
    settings = Settings(cost=0, auction_fills=True)
    r = run(
        replace(m, auction=auction),
        signals(4, long_entry=[0]),
        Exits(),
        10,
        settings,
        sizing=no_size,
    )
    assert (r.trades, r.decisions.unsized, r.decisions.fell_back) == ([], 1, {})


def test_with_nothing_official_the_run_is_the_run_without_auctions() -> None:
    rows = [flat(10), (10, 11, 9, 10.5), flat(11), (11, 12, 10, 11), flat(11), flat(12)]
    m = with_spread(rows)
    sig = signals(6, long_entry=[0, 3], long_exit=[1], short_entry=[4])
    plain = run(m, sig, Exits(), 10, Settings(cost=0.001))
    same = fills([r[0] for r in rows], [r[3] for r in rows])
    on = run(replace(m, auction=same), sig, Exits(), 10, Settings(cost=0.001, auction_fills=True))
    assert on.trades == plain.trades
    np.testing.assert_array_equal(on.equity, plain.equity)
    assert on.decisions.fell_back == {}


# --- the session ends of real bars --------------------------------------------------------------

DAY = (date(2026, 1, 16) - date(1970, 1, 1)).days  # a Friday


def hour_bars(open_price: float = 10.0) -> BarFrame:
    """The seven hour bars of 2026-01-16's session (14:30 to 21:00 UTC), opening at 10, 11, ..."""
    times = [utc(2026, 1, 16, 14, 30) + 3600 * i for i in range(7)]
    opens = [open_price + i for i in range(7)]
    closes = [o + 0.5 for o in opens]
    return BarFrame.from_columns(times, opens, [c + 1 for c in closes], opens, closes)


def test_an_hour_bar_fills_at_the_auction_only_at_the_sessions_open_and_close() -> None:
    frame = hour_bars()
    stored = [DayAuction(DAY, 9.9, 1000.0, 16.7, 3000.0)]
    frame = replace(frame, auction=place(frame, Interval.H1, stored))
    got = auction_fills(frame, Interval.H1, AAPL)
    assert got.open.tolist() == [9.9, 11, 12, 13, 14, 15, 16]
    assert got.close.tolist() == [10.5, 11.5, 12.5, 13.5, 14.5, 15.5, 16.7]
    assert got.official[0].tolist() == [True] + [False] * 6
    assert got.official[1].tolist() == [False] * 6 + [True]
    assert got.missed[0].tolist() == got.missed[1].tolist() == [0] * 7


@pytest.mark.parametrize(
    ("info", "day", "why"),
    [
        (IDX, DAY, 1),  # an index: no auctions
        (AAPL, (date(2015, 12, 31) - date(1970, 1, 1)).days, 2),  # before Alpaca's first day
        (AAPL, DAY, 3),  # not downloaded
    ],
)
def test_a_session_end_without_its_auction_says_why(info: SymbolInfo, day: int, why: int) -> None:
    times = [day * SECONDS_PER_DAY, (day + 1) * SECONDS_PER_DAY]
    frame = BarFrame.from_columns(times, [10.0, 11.0], [11.0, 11.0], [10.0, 11.0], [10.0, 11.0])
    got = auction_fills(frame, Interval.D1, info)
    assert got.open.tolist() == [10.0, 11.0]  # the bars' own prices
    assert not got.official[0].any()
    assert got.missed[0][0] == got.missed[1][0] == why
    # 2016-01-01 and Saturday 2026-01-17 are no sessions: nothing to miss.
    assert got.missed[0][1] == 0


def test_buy_and_hold_buys_the_first_official_open_and_sells_the_last_official_close() -> None:
    days = [date(2026, 1, d) for d in (12, 13, 14)]
    frame = BarFrame.from_columns(
        [date_to_ts(d) for d in days], [10.0, 11.0, 12.0], [13.0] * 3, [9.0] * 3, [10.5, 11.5, 12.5]
    )
    first = (days[0] - date(1970, 1, 1)).days
    stored = [DayAuction(first, 9.8, NAN, 10.6, NAN), DayAuction(first + 2, 12.1, NAN, 12.4, NAN)]
    frame = replace(frame, auction=place(frame, Interval.D1, stored))
    equity, metrics = hold(frame, 0, Settings(cost=0, auction_fills=True), AAPL)
    units = CAPITAL // 9.8
    assert equity[-1] == pytest.approx(CAPITAL + units * (12.4 - 9.8))
    plain, _ = hold(frame, 0, Settings(cost=0), AAPL)
    assert plain[-1] == pytest.approx(CAPITAL + (CAPITAL // 10) * (12.5 - 10))
    assert metrics.trades == 1
