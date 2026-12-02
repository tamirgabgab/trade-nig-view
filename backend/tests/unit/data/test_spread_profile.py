"""The spread by time of day (A2b): marks, days, samples, the run and the table."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np
import pytest

from app.backtest.measured import TableSpread
from app.data import spread_profile as sp
from app.data.cache.spread_cache import SpreadCache, SpreadMark
from app.data.providers.alpaca import SIP_DELAY_S
from app.data.providers.base import ProviderError
from app.data.quotes import SpreadSample, SpreadSums
from app.models.symbols import SymbolInfo

AAPL = SymbolInfo(
    symbol="AAPL", display="AAPL", name="Apple", type="stock", group="Stocks", exchange="NASDAQ"
)
NVDA = AAPL.model_copy(update={"symbol": "NVDA", "display": "NVDA"})


def utc(stamp: str) -> int:
    return int(np.datetime64(stamp, "s").astype(np.int64))


def day_of(d: date) -> int:
    return (d - date(1970, 1, 1)).days


FULL = (day_of(date(2026, 11, 24)), utc("2026-11-24T14:30"), utc("2026-11-24T21:00"))
HALF = (day_of(date(2026, 11, 27)), utc("2026-11-27T14:30"), utc("2026-11-27T18:00"))


class Sampler:
    """2 c quoted on a $100 stock; one trade paid 1 c, another had no quote; ``unlisted``
    sessions have no quote at all."""

    def __init__(self, fail_at: int | None = None, unlisted: int | None = None) -> None:
        self.fail_at, self.unlisted = fail_at, unlisted
        self.asked: list[int] = []
        self.who: list[str] = []
        self.gate: threading.Event | None = None
        self.entered = threading.Event()

    def spread_sample(self, symbol: SymbolInfo, at: int, span: int) -> SpreadSample:
        self.entered.set()
        if self.gate is not None:
            self.gate.wait(5)
        self.asked.append(at)
        self.who.append(symbol.symbol)
        if at == self.fail_at:
            raise ProviderError("HTTP 500")
        if self.unlisted is not None and at // 86_400 == self.unlisted:
            return SpreadSample(SpreadSums.empty(), np.empty(0), np.empty(0), 0)
        second = np.arange(at, at + span, dtype=np.int64)
        ones = np.ones(span)
        sums = SpreadSums(second, 0.02 * ones, 0.0002 * ones, ones)
        return SpreadSample(sums, np.array([0.01, np.nan]), np.array([0.0001, np.nan]), 3)


@pytest.fixture
def two_days(monkeypatch: pytest.MonkeyPatch) -> None:
    def days(now: float, *, always: bool = False) -> list[tuple[int, int, int]]:
        return [HALF, FULL]

    monkeypatch.setattr(sp, "profile_days", days)


def test_a_full_day_has_23_marks_and_a_half_day_17_on_the_same_closing_slots() -> None:
    full = sp.session_marks(*FULL[1:])
    half = sp.session_marks(*HALF[1:])
    assert (len(full), len(half)) == (23, 17)
    minutes = [slot // 60 for slot, _ in full]
    assert minutes[:7] == [0, 5, 10, 15, 20, 25, 30]
    assert minutes[-7:] == [330, 360, 365, 370, 375, 380, 385]  # 15:00, then 15:30 to 15:55
    assert [s for s, _ in half[-6:]] == [s for s, _ in full[-6:]]
    assert half[-1][1] == utc("2026-11-27T17:55")  # 12:55 New York is the 15:55 slot


def test_the_days_are_the_recent_sessions_and_one_a_quarter_newest_first() -> None:
    now = utc("2026-11-24T21:00") + SIP_DELAY_S  # that session has just closed
    days = [d for d, _, _ in sp.profile_days(now)]
    assert days == sorted(set(days), reverse=True)
    assert days[0] == FULL[0]
    assert sp.profile_days(now - 1)[0][0] == day_of(date(2026, 11, 23))
    assert len(sp.recent_days(now)) == sp.RECENT
    assert day_of(date(2016, 2, 16)) in days  # 15 February 2016 was a holiday
    assert day_of(date(2026, 8, 17)) in days  # the 15th fell on a Saturday
    assert days[-1] == day_of(date(2016, 2, 16))
    assert len(days) == sp.RECENT + 43  # every quarter from 2016 to 2026's third


def test_a_sample_is_the_time_weighted_spread_and_the_median_paid() -> None:
    mark = sp.mark_of(FULL[0], 0, FULL[1], Sampler().spread_sample(AAPL, FULL[1], sp.SPAN_S))
    assert mark.quoted == pytest.approx(2.0)
    assert mark.quoted_bps == pytest.approx(2.0)
    assert mark.paid == pytest.approx(1.0)
    assert mark.paid_bps == pytest.approx(1.0)
    assert (mark.trades, mark.span) == (1, sp.SPAN_S)
    empty = SpreadSample(SpreadSums.empty(), np.empty(0), np.empty(0), 0)
    assert sp.mark_of(FULL[0], 0, FULL[1], empty)[4:8] == (None, None, None, None)


@pytest.mark.usefixtures("two_days")
def test_a_run_samples_each_mark_once_newest_day_first(tmp_path: Path) -> None:
    cache, sampler = SpreadCache(tmp_path / "bars.db"), Sampler()
    sp.fill(sampler, cache, AAPL, 0)
    assert len(sampler.asked) == 17 + 23
    assert sampler.asked[0] == HALF[1]
    assert sp.progress(cache, AAPL, 0) == (40, 40)
    sp.fill(sampler, cache, AAPL, 0)
    assert len(sampler.asked) == 40


@pytest.mark.usefixtures("two_days")
def test_a_failure_keeps_what_was_sampled_and_the_next_run_goes_on(tmp_path: Path) -> None:
    cache = SpreadCache(tmp_path / "bars.db")
    with pytest.raises(ProviderError):
        sp.fill(Sampler(fail_at=HALF[1] + 600), cache, AAPL, 0)
    assert sp.progress(cache, AAPL, 0) == (2, 40)
    again = Sampler()
    sp.fill(again, cache, AAPL, 0)
    assert again.asked[0] == HALF[1] + 600
    assert len(again.asked) == 38


@pytest.mark.usefixtures("two_days")
def test_a_session_without_any_quote_is_stored_empty_after_one_call(tmp_path: Path) -> None:
    cache, sampler = SpreadCache(tmp_path / "bars.db"), Sampler(unlisted=HALF[0])
    sp.fill(sampler, cache, AAPL, 0)
    assert len(sampler.asked) == 1 + 23
    half = [m for m in cache.marks("AAPL") if m.day == HALF[0]]
    assert len(half) == 17
    assert {m.quoted for m in half} == {None}


@pytest.mark.usefixtures("two_days")
def test_a_run_stops_when_asked_and_samples_of_another_span_are_taken_again(
    tmp_path: Path,
) -> None:
    cache = SpreadCache(tmp_path / "bars.db")
    calls = iter(range(100))
    sp.fill(Sampler(), cache, AAPL, 0, lambda: next(calls) < 3)
    assert sp.progress(cache, AAPL, 0) == (3, 40)
    old = SpreadMark(HALF[1] + 900, HALF[0], 900, 60, 9.0, 9.0, None, None, 0)
    cache.store_marks("AAPL", [old])
    assert sp.progress(cache, AAPL, 0) == (3, 40)


def test_the_table_is_by_slot_over_the_recent_days_and_by_year_over_all() -> None:
    def mark(day: int, slot: int, quoted: float | None, paid: float | None) -> SpreadMark:
        return SpreadMark(day * 86_400 + slot, day, slot, sp.SPAN_S, quoted, quoted, paid, paid, 1)

    old = day_of(date(2016, 2, 16))
    marks = [
        mark(FULL[0], 0, 4.0, 2.0),
        mark(HALF[0], 0, 6.0, None),
        mark(HALF[0], 1800, 1.0, 1.0),
        mark(old, 0, 1.0, 1.0),
        mark(old, 1800, None, None),
    ]
    by_slot, by_year = sp.table(marks, {FULL[0], HALF[0]})
    assert [(s, c.n, c.quoted_cents, c.paid_cents) for s, c in by_slot] == [
        (0, 2, 5.0, 2.0),
        (1800, 1, 1.0, 1.0),
    ]
    assert [(y, c.n, c.quoted_cents) for y, c in by_year] == [(2016, 1, 1.0), (2026, 3, 4.0)]


def wait_until(done: Callable[[], bool]) -> None:
    for _ in range(500):
        if done():
            return
        threading.Event().wait(0.01)
    raise AssertionError("timed out")


# ---------------------------------------------------------------- the curve a backtest charges

RECENT_DAYS = [day_of(date(2026, 11, d)) for d in (17, 18, 19, 20, 23, 24)]  # six sessions


def sampled(day: int, quoted_bps: float, paid_bps: float | None = 1.0) -> list[SpreadMark]:
    """Every mark of a full day with ``quoted_bps`` at the open, falling 1 bps a mark."""
    open_ = day * 86_400 + 14 * 3600 + 1800
    return [
        SpreadMark(at, day, slot, sp.SPAN_S, 1.0, quoted_bps - k, 1.0, paid_bps, 1)
        for k, (slot, at) in enumerate(sp.session_marks(open_, open_ + sp.FULL_DAY_S))
    ]


def recent_marks(quoted_bps: float = 40.0) -> list[SpreadMark]:
    return [m for day in RECENT_DAYS for m in sampled(day, quoted_bps)]


def test_the_curve_is_the_recent_shape_of_the_day_linear_between_marks() -> None:
    curve = sp.spread_curve(recent_marks(), set(RECENT_DAYS), "quoted")
    assert curve is not None
    assert (curve.sessions, curve.as_of) == (6, FULL[0])
    open_, close = FULL[1], FULL[2]
    at = np.array(
        [
            open_,  # the 09:30 mark: 40 bps
            open_ + 150,  # halfway to 09:35: 39.5
            open_ + 3600,  # the 10:30 mark, seven marks on (six to 09:55, then 10:00): 33
            open_ + 4500,  # halfway to 11:00: 32.5
            close - 300,  # the 15:55 mark, the last: 18
            close,  # the close itself: the last mark's
            open_ - 60,  # before the open
            close + 1,  # after the close
        ]
    )
    np.testing.assert_allclose(
        curve.half(at) * 2e4, [40, 39.5, 33, 32.5, 18, 18, 0, 0], rtol=1e-12, atol=1e-12
    )


def test_a_half_days_last_half_hour_takes_the_closing_slots() -> None:
    curve = sp.spread_curve(recent_marks(), set(RECENT_DAYS), "quoted")
    assert curve is not None
    close = HALF[2]  # 13:00 New York
    np.testing.assert_allclose(
        curve.half(np.array([close - 1800, close - 300, close])) * 2e4, [23, 18, 18], rtol=1e-12
    )


def test_an_earlier_year_is_scaled_by_its_median_over_the_recent_sessions() -> None:
    # 2018's one sampled session was wider at every mark; 2016 was not sampled: the nearest
    # year's ratio.
    old = day_of(date(2018, 2, 15))
    marks = recent_marks() + sampled(old, 58.0)  # 58 bps at the open, falling 1 bps a mark
    curve = sp.spread_curve(marks, set(RECENT_DAYS), "quoted")
    assert curve is not None
    recent_median = float(np.median([40.0 - k for k in range(23)]))  # 29
    ratio_2018 = float(np.median([58.0 - k for k in range(23)])) / recent_median
    open_2018 = old * 86_400 + 14 * 3600 + 1800  # 09:30 in winter
    open_2016 = day_of(date(2016, 2, 16)) * 86_400 + 14 * 3600 + 1800
    got = curve.half(np.array([open_2018, open_2016, FULL[1]])) * 2e4
    np.testing.assert_allclose(got, [40 * ratio_2018, 40 * ratio_2018, 40.0], rtol=1e-12)


def test_a_backtests_last_hour_bar_closes_at_the_sessions_close() -> None:
    # 1h bars of a full day start at 09:30..15:30: the last one ends at 16:00, not 16:30, and
    # its close pays the close's spread (it paid none). A half day's 12:30 bar ends at 13:00.
    curve = sp.spread_curve(recent_marks(), set(RECENT_DAYS), "quoted")

    class Profiles:
        def request(self, info: SymbolInfo) -> None: ...

        def curve(self, info: SymbolInfo, column: sp.Column) -> sp.SpreadCurve | None:
            return curve

    spread = TableSpread(Profiles(), "quoted")  # pyright: ignore[reportArgumentType]
    full = FULL[1] + 3600 * np.arange(7)
    half = HALF[1] + 3600 * np.arange(4)
    halves = spread.halves(AAPL, np.concatenate([full, half]))
    assert halves is not None
    at_close = halves[1] * 2e4
    np.testing.assert_allclose(at_close[[6, 10]], [18, 18], rtol=1e-12)  # the closing slot
    np.testing.assert_allclose(at_close[:6], halves[0][1:7] * 2e4, rtol=1e-12)  # the next open


def test_a_curve_paid_at_the_mid_charges_nothing_rather_than_nan() -> None:
    marks = [m for day in RECENT_DAYS for m in sampled(day, 40.0, paid_bps=0.0)]
    curve = sp.spread_curve(marks, set(RECENT_DAYS), "paid")
    assert curve is not None
    np.testing.assert_array_equal(curve.half(np.array([FULL[1], FULL[2]])), [0.0, 0.0])


def test_the_curve_waits_for_every_mark_on_five_recent_sessions() -> None:
    days = set(RECENT_DAYS)
    four = [m for day in RECENT_DAYS[:4] for m in sampled(day, 40.0)]
    assert sp.spread_curve(four, days, "quoted") is None
    holed = [m for m in recent_marks() if m.slot != 3600 or m.day in RECENT_DAYS[:4]]
    assert sp.spread_curve(holed, days, "quoted") is None  # 10:30 on four sessions only
    assert sp.spread_curve(recent_marks(), days, "quoted") is not None
    unpaid = [m for day in RECENT_DAYS for m in sampled(day, 40.0, paid_bps=None)]
    assert sp.spread_curve(unpaid, days, "paid") is None  # judged by the column asked for
    assert sp.spread_curve(unpaid, days, "quoted") is not None
    assert sp.spread_curve([], days, "quoted") is None


@pytest.mark.usefixtures("two_days")
def test_the_worker_serves_the_latest_request_first(tmp_path: Path) -> None:
    sampler = Sampler()
    sampler.gate = threading.Event()
    profiles = sp.SpreadProfiles(lambda info: sampler, SpreadCache(tmp_path / "bars.db"))
    try:
        profiles.request(AAPL)
        wait_until(sampler.entered.is_set)  # AAPL waits inside its first call
        profiles.request(NVDA)
        assert profiles.state("NVDA") == (False, True, None)
        sampler.gate.set()
        wait_until(lambda: profiles.progress(AAPL)[0] == 40)
        assert sampler.who == ["AAPL"] + ["NVDA"] * 40 + ["AAPL"] * 39
        wait_until(lambda: profiles.state("AAPL") == (False, False, None))
    finally:
        profiles.stop()


@pytest.mark.usefixtures("two_days")
def test_the_worker_keeps_why_a_run_stopped(tmp_path: Path) -> None:
    profiles = sp.SpreadProfiles(
        lambda info: Sampler(fail_at=HALF[1]), SpreadCache(tmp_path / "bars.db")
    )
    try:
        profiles.request(AAPL)
        wait_until(lambda: profiles.state("AAPL")[2] is not None)
        assert profiles.state("AAPL") == (False, False, "HTTP 500")
    finally:
        profiles.stop()


# ---------------------------------------------------------------- a coin's table (E5)

BTC = SymbolInfo(
    symbol="BTC-USD", display="BTC", name="Bitcoin", type="crypto", group="Crypto",
    exchange="CCC",
)  # fmt: skip


def test_a_coins_day_is_marked_every_hour_on_the_hour_utc() -> None:
    midnight = utc("2026-11-21T00:00")  # a Saturday
    marks = sp.session_marks(midnight, midnight + 86_400, always=True)
    assert len(marks) == 24
    assert [slot for slot, _ in marks] == [3600 * h for h in range(24)]
    assert [at for _, at in marks] == [midnight + 3600 * h for h in range(24)]


def test_a_coins_recent_days_are_the_last_utc_days_weekends_included() -> None:
    now = utc("2026-11-23T00:00") + 60  # Monday, a minute after midnight
    days = [d for d, _, _ in sp.profile_days(now, always=True)]
    recent = [day_of(date(2026, 11, 22)) - k for k in range(sp.RECENT)]
    assert days[: sp.RECENT] == recent  # Sunday first, then Saturday: no gap
    assert sp.profile_days(now - 1, always=True)[0][0] == day_of(date(2026, 11, 21))
    quarterly = days[sp.RECENT :]
    assert quarterly[-1] == day_of(date(2021, 2, 15))  # the first quarter's pick of 2021
    assert all(day_of(date(2021, 1, 1)) <= d for d in days)


def test_a_coins_curve_charges_by_the_utc_clock_on_every_day() -> None:
    days = [day_of(date(2026, 11, 22)) - k for k in range(sp.RECENT)]
    marks = [
        SpreadMark(d * 86_400 + 3600 * h, d, 3600 * h, sp.SPAN_S, 1.0, 10.0 + h, 1.0, 10.0 + h, 1)
        for d in days
        for h in range(24)
    ]
    curve = sp.spread_curve(marks, set(days), "quoted", always=True)
    assert curve is not None
    saturday = utc("2026-11-21T00:00")
    at = np.array([saturday + 3 * 3600, saturday + 3 * 3600 + 1800, saturday + 23 * 3600 + 60])
    np.testing.assert_allclose(curve.half(at) * 2e4, [13.0, 13.5, 33.0], rtol=1e-12)

    class Profiles:
        def request(self, info: SymbolInfo) -> None: ...

        def curve(self, info: SymbolInfo, column: sp.Column) -> sp.SpreadCurve | None:
            return curve

    spread = TableSpread(Profiles(), "quoted")  # pyright: ignore[reportArgumentType]
    hours = saturday + 3600 * np.arange(22, 26)  # 22:00 Saturday to 01:00 Sunday
    halves = spread.halves(BTC, hours)
    assert halves is not None
    # The 23:00 bar ends at midnight, where the next day's first slot starts.
    np.testing.assert_allclose(halves[1] * 2e4, [33.0, 10.0, 11.0, 12.0], rtol=1e-12)
