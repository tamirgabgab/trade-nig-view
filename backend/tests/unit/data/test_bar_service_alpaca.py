"""BarService with an Alpaca series (ADR 0042): one source per series, Yahoo's bars dropped on
the switch, older chunks on demand back to 2016, and Yahoo's provisional tail of the newest
minutes that is drawn but never stored."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest

from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.collect import backfill as collect_backfill
from app.data.providers.alpaca import HISTORY_START as ALPACA_START
from app.data.providers.base import ProviderError
from app.data.universe import Universe
from app.models.bars import BarFrame, Interval, date_to_ts, ts_to_date
from tests.unit.data.test_bar_service import AAA, IDX, FakeProvider

TODAY = date(2026, 1, 16)  # a Friday session: 14:30-21:00 UTC
OPEN = date_to_ts(TODAY) + 14 * 3600 + 1800


def minutes(start: int, count: int, close: float = 100.0) -> BarFrame:
    """``count`` one-minute bars from ``start`` (UTC epoch seconds)."""
    closes = [close + 0.01 * i for i in range(count)]
    return BarFrame.from_columns(
        time=[start + 60 * i for i in range(count)],
        open=closes,
        high=[c + 0.05 for c in closes],
        low=[c - 0.05 for c in closes],
        close=closes,
        volume=[1000.0] * count,
    )


def session(day: date, count: int = 390, close: float = 100.0) -> BarFrame:
    return minutes(date_to_ts(day) + 14 * 3600 + 1800, count, close)


def series(*days: date) -> BarFrame:
    return BarFrame.concat([session(d) for d in days])


class Clock:
    def __init__(self, now: float) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


Factory = Callable[..., tuple[BarService, Clock]]


@pytest.fixture
def make(tmp_path: Path) -> Factory:
    cache = BarCache(tmp_path / "bars.db")  # shared: a second service sees the first one's cache

    def factory(*providers: FakeProvider, now: float | None = None) -> tuple[BarService, Clock]:
        clock = Clock(now if now is not None else date_to_ts(TODAY) + 23 * 3600)  # after close
        service = BarService(
            Universe([AAA, IDX]),
            cache,
            providers,
            clock=clock,
            today=lambda: TODAY,
            retry_sleep=lambda _s: None,
        )
        return service, clock

    return factory


def alpaca(frame: BarFrame, **kwargs: object) -> FakeProvider:
    return FakeProvider("alpaca", BarFrame.empty(), minutes={Interval.MIN1: frame}, **kwargs)  # pyright: ignore[reportArgumentType]


def yahoo(frame: BarFrame, **kwargs: object) -> FakeProvider:
    return FakeProvider("yahoo", BarFrame.empty(), minutes={Interval.MIN1: frame}, **kwargs)  # pyright: ignore[reportArgumentType]


DAY1, DAY2 = date(2026, 1, 14), date(2026, 1, 15)


# ---------------------------------------------------------------- one source per series


def test_the_first_download_windows_follow_the_provider(make: Factory) -> None:
    a = FakeProvider(
        "alpaca",
        BarFrame.empty(),
        minutes={Interval.MIN1: series(DAY1)},
        hourly=series(DAY1),
    )
    service, _ = make(a)
    service.history(AAA, Interval.MIN1)
    service.history(AAA, Interval.H1)
    assert a.minute_calls[0][1] == TODAY - timedelta(days=60)
    assert a.hourly_calls[0][1] == ALPACA_START


def test_alpaca_takes_over_a_yahoo_series_and_drops_its_bars(make: Factory) -> None:
    y = yahoo(series(DAY1, DAY2, TODAY))
    old, clock = make(y)
    assert old.history(AAA, Interval.MIN1).source == "yahoo"

    a = alpaca(series(DAY2, TODAY))  # SIP's bars differ: no Yahoo bar of DAY1 may remain
    service, clock = make(a, y, now=clock.now + 3600)
    result = service.history(AAA, Interval.MIN1)
    assert result.source == "alpaca"
    assert any("dropped" in w for w in result.warnings)
    assert ts_to_date(int(result.frame.time[0])) == DAY2
    np.testing.assert_array_equal(result.frame.time, series(DAY2, TODAY).time)


def test_a_failing_alpaca_leaves_the_yahoo_series_refreshing(make: Factory) -> None:
    y = yahoo(series(DAY1, DAY2))
    old, clock = make(y)
    old.history(AAA, Interval.MIN1)
    a = alpaca(series(DAY2), fail=ProviderError("down"))
    service, _ = make(a, y, now=clock.now + 3600)
    result = service.history(AAA, Interval.MIN1)
    assert result.source == "yahoo"
    assert not result.stale
    assert len(y.minute_calls) == 2  # the first download and this refresh


def test_an_alpaca_series_is_never_refreshed_from_yahoo(make: Factory) -> None:
    a = alpaca(series(DAY1, DAY2))
    y = yahoo(series(DAY1, DAY2, TODAY))
    service, clock = make(a, y)
    service.history(AAA, Interval.MIN1)
    a.fail = ProviderError("down")
    clock.now += 3600
    result = service.history(AAA, Interval.MIN1)
    assert result.source == "alpaca"
    assert result.stale
    assert y.minute_calls == []
    np.testing.assert_array_equal(result.frame.time, series(DAY1, DAY2).time)


def test_an_alpaca_series_without_alpaca_in_the_chain_is_served_stale(make: Factory) -> None:
    a = alpaca(series(DAY1))
    first, clock = make(a)
    first.history(AAA, Interval.MIN1)
    y = yahoo(series(DAY1, TODAY))
    service, _ = make(y, now=clock.now + 3600)
    result = service.history(AAA, Interval.MIN1)
    assert result.source == "alpaca"
    assert result.stale
    assert "not in DATA_PROVIDERS" in result.warnings[0]
    assert y.minute_calls == []


def test_alpaca_series_have_no_provider_window(make: Factory) -> None:
    service, _ = make(alpaca(series(DAY1, DAY2)))
    result = service.get_bars("AAA", Interval.MIN1)
    assert result.provider_window_days is None
    assert result.has_more_before  # older chunks exist back to 2016


# ---------------------------------------------------------------- older chunks


def test_scrolling_back_downloads_older_chunks(make: Factory) -> None:
    old = date(2025, 10, 1)  # older than the first 60 days
    a = alpaca(series(old, DAY1, DAY2))
    service, _ = make(a)
    first = service.get_bars("AAA", Interval.MIN1, limit=500)
    assert ts_to_date(int(first.frame.time[0])) == DAY1
    oldest = int(first.frame.time[0])

    page = service.get_bars("AAA", Interval.MIN1, limit=500, before=oldest)
    assert ts_to_date(int(page.frame.time[0])) == old
    assert page.frame.time[-1] < oldest
    assert page.has_more_before
    chunks = a.minute_calls[1:]
    assert chunks[0] == (Interval.MIN1, TODAY - timedelta(days=90), TODAY - timedelta(days=61))
    assert all(later[2] < earlier[1] for earlier, later in pairwise(chunks))


def test_backfill_reaches_2016_and_stops(make: Factory) -> None:
    a = alpaca(series(DAY1))
    service, _ = make(a)
    chunks = service.backfill(AAA, Interval.MIN1, ALPACA_START)
    coverage_start = service.get_bars("AAA", Interval.MIN1).frame  # still only DAY1's bars
    assert len(coverage_start) == 390
    assert chunks == len(a.minute_calls) - 1
    assert a.minute_calls[-1][1] == ALPACA_START
    assert not service.extend_back(AAA, Interval.MIN1)  # nothing older than 2016
    assert not service.get_bars("AAA", Interval.MIN1).has_more_before


def test_older_chunks_never_come_from_yahoo(make: Factory) -> None:
    y = yahoo(series(DAY1))
    service, _ = make(y)
    service.history(AAA, Interval.MIN1)
    assert not service.extend_back(AAA, Interval.MIN1)
    assert len(y.minute_calls) == 1


def test_collect_backfill_reports_each_base(
    make: Factory, capsys: pytest.CaptureFixture[str]
) -> None:
    a = FakeProvider(
        "alpaca",
        BarFrame.empty(),
        minutes={Interval.MIN1: series(DAY1), Interval.MIN5: series(DAY1)},
        hourly=series(DAY1),
    )
    service, _ = make(a)
    assert collect_backfill(service, Universe([AAA]), ["2025-12-01", "AAA", "NOPE"]) == 1
    out = capsys.readouterr().out
    assert out.count("OK   AAA") == 3
    assert "FAIL NOPE" in out
    assert collect_backfill(service, Universe([AAA]), ["yesterday"]) == 2


# ---------------------------------------------------------------- the provisional tail


def test_the_newest_minutes_come_from_yahoo_faded_and_unstored(make: Factory) -> None:
    now = OPEN + 50 * 60  # 15:20 UTC: SIP has bars to 14:59 (the fake ignores the 15 minutes)
    a = alpaca(BarFrame.concat([session(DAY2), minutes(OPEN, 30)]))
    y = yahoo(BarFrame.concat([session(DAY2, close=999.0), minutes(OPEN, 50, close=101.0)]))
    service, _ = make(a, y, now=now)
    result = service.get_bars("AAA", Interval.MIN1)
    assert result.provisional_from == OPEN + 30 * 60
    assert result.frame.time[-1] == OPEN + 49 * 60
    assert result.frame.close[-1] == pytest.approx(101.0 + 0.49)
    assert not np.any(result.frame.close == 999.0)  # Yahoo's older bars are not used
    cached = service.history(AAA, Interval.MIN1).frame
    assert cached.time[-1] == OPEN + 29 * 60  # the tail is never stored

    service.get_bars("AAA", Interval.MIN1)
    assert len(y.minute_calls) == 1  # fetched at most once a minute


def test_a_resampled_bar_that_mixes_sip_and_yahoo_is_provisional(make: Factory) -> None:
    now = OPEN + 50 * 60
    a = alpaca(minutes(OPEN, 31))  # 14:30-15:00
    y = yahoo(minutes(OPEN, 50))
    service, _ = make(a, y, now=now)
    result = service.get_bars("AAA", Interval.MIN2)
    assert result.provisional_from == OPEN + 30 * 60  # the 15:00 bar holds Yahoo's 15:01


@pytest.mark.parametrize(
    ("now", "today_bars", "kwargs"),
    [
        (OPEN + 50 * 60, 30, {"until": TODAY}),  # replay: the cursor's bars only
        (OPEN + 50 * 60, 30, {"before": OPEN}),  # an older page
        (date_to_ts(TODAY) + 23 * 3600, 390, {}),  # after the close: SIP has the whole session
        (OPEN - 3600, 0, {}),  # before the open
    ],
)
def test_no_tail_outside_a_running_session_or_on_older_pages(
    make: Factory, now: int, today_bars: int, kwargs: dict[str, object]
) -> None:
    a = alpaca(BarFrame.concat([session(DAY2), minutes(OPEN, today_bars)]))
    y = yahoo(minutes(OPEN, 50))
    service, _ = make(a, y, now=now)
    result = service.get_bars("AAA", Interval.MIN1, **kwargs)  # pyright: ignore[reportArgumentType]
    assert result.provisional_from is None
    assert y.minute_calls == []


def test_a_failing_yahoo_tail_only_drops_the_tail(make: Factory) -> None:
    a = alpaca(minutes(OPEN, 30))
    y = yahoo(minutes(OPEN, 50), fail=ProviderError("down"))
    service, _ = make(a, y, now=OPEN + 50 * 60)
    result = service.get_bars("AAA", Interval.MIN1)
    assert result.provisional_from is None
    assert len(result.frame) == 30
