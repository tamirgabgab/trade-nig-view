"""The spread by time of day (A2b): marks, days, samples, the run and the table."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np
import pytest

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
    def days(now: float) -> list[tuple[int, int, int]]:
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
    assert sp.progress(cache, "AAPL", 0) == (40, 40)
    sp.fill(sampler, cache, AAPL, 0)
    assert len(sampler.asked) == 40


@pytest.mark.usefixtures("two_days")
def test_a_failure_keeps_what_was_sampled_and_the_next_run_goes_on(tmp_path: Path) -> None:
    cache = SpreadCache(tmp_path / "bars.db")
    with pytest.raises(ProviderError):
        sp.fill(Sampler(fail_at=HALF[1] + 600), cache, AAPL, 0)
    assert sp.progress(cache, "AAPL", 0) == (2, 40)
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
    assert sp.progress(cache, "AAPL", 0) == (3, 40)
    old = SpreadMark(HALF[1] + 900, HALF[0], 900, 60, 9.0, 9.0, None, None, 0)
    cache.store_marks("AAPL", [old])
    assert sp.progress(cache, "AAPL", 0) == (3, 40)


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
        wait_until(lambda: profiles.progress("AAPL")[0] == 40)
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
