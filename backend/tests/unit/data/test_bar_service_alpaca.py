"""BarService with an Alpaca series (ADR 0042): one source per series, Yahoo's bars dropped on
the switch, older chunks on demand back to 2016, and Yahoo's provisional tail of the newest
minutes that is drawn but never stored."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest

from app.data.bar_service import BarService, LiveMinutes
from app.data.cache.bar_cache import BarCache
from app.data.collect import backfill as collect_backfill
from app.data.live import Minute
from app.data.providers.alpaca import HISTORY_START as ALPACA_START
from app.data.providers.alpaca import first_start as alpaca_first_start
from app.data.providers.base import ProviderError
from app.data.ratelimit import CircuitBreaker
from app.data.universe import Universe
from app.errors import IntervalUnavailableError
from app.models.bars import BASE_INTERVALS, BarFrame, Interval, date_to_ts, ts_to_date
from app.models.symbols import SymbolInfo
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

    def factory(
        *providers: FakeProvider, now: float | None = None, live: LiveMinutes | None = None
    ) -> tuple[BarService, Clock]:
        clock = Clock(now if now is not None else date_to_ts(TODAY) + 23 * 3600)  # after close
        service = BarService(
            Universe([AAA, IDX]),
            cache,
            providers,
            clock=clock,
            today=lambda: TODAY,
            retry_sleep=lambda _s: None,
            live=live,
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

    cut = service.get_bars("AAA", Interval.MIN1, limit=500, before=oldest)
    assert len(a.minute_calls) == 1  # without load_older (an indicator's cut): the cache only
    assert ts_to_date(int(cut.frame.time[0])) == DAY1

    page = service.get_bars("AAA", Interval.MIN1, limit=500, before=oldest, load_older=True)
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


def test_a_request_up_to_the_charts_last_bar_gets_the_tail_and_an_older_page_does_not(
    make: Factory,
) -> None:
    # An indicator is computed over the bars up to the chart's last one (``before`` = its start
    # + 1): on a live chart that bar is Yahoo's, and the values must reach it.
    now = OPEN + 50 * 60
    service, _ = make(alpaca(minutes(OPEN, 30)), yahoo(minutes(OPEN, 50)), now=now)
    last = int(service.get_bars("AAA", Interval.MIN1).frame.time[-1])
    assert last == OPEN + 49 * 60
    upto = service.get_bars("AAA", Interval.MIN1, limit=10**9, before=last + 1)
    assert upto.frame.time[-1] == last
    assert upto.provisional_from == OPEN + 30 * 60
    older = service.get_bars("AAA", Interval.MIN1, before=OPEN + 20 * 60)  # scrolling back
    assert older.frame.time[-1] == OPEN + 19 * 60
    assert older.provisional_from is None


def test_a_resampled_charts_last_bar_gets_the_tail_when_it_holds_sip_bars(make: Factory) -> None:
    # SIP's 5m bars to 14:35 and Yahoo's to 14:40: the chart's last 15m bar starts at 14:30,
    # before SIP's last bar, and the indicators' request up to it must still carry Yahoo's.
    def fives(count: int) -> BarFrame:
        m = minutes(OPEN, count)
        return BarFrame.from_columns(
            time=OPEN + 300 * np.arange(count),
            open=m.open,
            high=m.high,
            low=m.low,
            close=m.close,
            volume=m.volume,
        )

    sip = FakeProvider("alpaca", BarFrame.empty(), minutes={Interval.MIN5: fives(2)})
    yh = FakeProvider("yahoo", BarFrame.empty(), minutes={Interval.MIN5: fives(3)})
    service, _ = make(sip, yh, now=OPEN + 46 * 60)
    chart = service.get_bars("AAA", Interval.MIN15)
    assert chart.provisional_from == OPEN
    upto = service.get_bars(
        "AAA", Interval.MIN15, limit=10**9, before=int(chart.frame.time[-1]) + 1
    )
    assert upto.frame.close[-1] == chart.frame.close[-1]
    assert upto.provisional_from == OPEN


def test_a_resampled_bar_that_mixes_sip_and_yahoo_is_provisional(make: Factory) -> None:
    now = OPEN + 50 * 60
    a = alpaca(minutes(OPEN, 31))  # 14:30-15:00
    y = yahoo(minutes(OPEN, 50))
    service, _ = make(a, y, now=now)
    result = service.get_bars("AAA", Interval.MIN2)
    assert result.provisional_from == OPEN + 30 * 60  # the 15:00 bar holds Yahoo's 15:01


class Live:
    """The live feed's minutes of every symbol (A3)."""

    def __init__(self, *minutes: Minute) -> None:
        self._minutes = minutes

    def minutes(self, symbol: str) -> Sequence[Minute]:
        return self._minutes


def live_minute(start: int, o: float, h: float, lo: float, c: float, arrived: float) -> Minute:
    return Minute(start, o, h, lo, c, arrived, regular=True)


def test_live_trades_move_the_tails_bars_and_add_the_minute_yahoo_lacks(make: Factory) -> None:
    now = OPEN + 50 * 60  # Yahoo is read now and has 15:00-15:19 after SIP's 14:30-14:59
    a = alpaca(minutes(OPEN, 30))
    y = yahoo(minutes(OPEN, 50, close=101.0))
    feed = Live(
        live_minute(OPEN + 10 * 60, 1.0, 999.0, 1.0, 1.0, now + 5),  # SIP's by now: left alone
        live_minute(OPEN + 48 * 60, 101.5, 103.0, 99.0, 102.0, now - 5),  # before Yahoo was read
        live_minute(OPEN + 49 * 60, 101.5, 104.0, 98.0, 102.5, now + 5),  # after it
        live_minute(OPEN + 50 * 60, 102.5, 102.7, 102.4, 102.6, now + 20),  # Yahoo lacks it
        live_minute(OPEN + 51 * 60, 102.6, 102.9, 102.6, 102.8, now + 70),
    )
    service, _ = make(a, y, now=now, live=feed)
    frame = service.get_bars("AAA", Interval.MIN1).frame
    assert frame.time[-1] == OPEN + 51 * 60
    assert frame.high[10] == pytest.approx(100.1 + 0.05)  # no live trade reaches SIP's bars
    # 15:18, read by Yahoo after the last live trade: its close stands, its range stretches.
    assert (frame.high[48], frame.low[48]) == (103.0, 99.0)
    assert frame.close[48] == pytest.approx(101.48)
    assert frame.volume[48] == 1000.0  # Yahoo's volume stays
    # 15:19, traded on after Yahoo was read: the live close.
    assert (frame.high[49], frame.low[49], frame.close[49]) == (104.0, 98.0, 102.5)
    # 15:20 and 15:21: IEX alone, no volume.
    assert frame.open[50:].tolist() == [102.5, 102.6]
    assert frame.close[50:].tolist() == [102.6, 102.8]
    assert frame.volume[50:].tolist() == [0.0, 0.0]
    cached = service.history(AAA, Interval.MIN1).frame
    assert cached.time[-1] == OPEN + 29 * 60  # nothing live is stored


def test_live_minutes_fall_into_the_bars_of_a_longer_interval(make: Factory) -> None:
    now = OPEN + 50 * 60
    feed = Live(
        live_minute(OPEN + 50 * 60, 102.5, 102.7, 102.4, 102.6, now + 20),
        live_minute(OPEN + 51 * 60, 102.6, 102.9, 102.3, 102.8, now + 70),
    )
    service, _ = make(alpaca(minutes(OPEN, 30)), yahoo(minutes(OPEN, 50)), now=now, live=feed)
    frame = service.get_bars("AAA", Interval.MIN2).frame
    assert frame.time[-1] == OPEN + 50 * 60
    assert (frame.open[-1], frame.high[-1], frame.low[-1], frame.close[-1]) == (
        102.5,
        102.9,
        102.3,
        102.8,
    )


def test_without_yahoos_tail_no_live_bar_is_added(make: Factory) -> None:
    # Live bars straight after SIP's last one would hide the 15 minutes between them.
    now = OPEN + 50 * 60
    feed = Live(live_minute(OPEN + 50 * 60, 102.5, 102.7, 102.4, 102.6, now + 20))
    y = yahoo(minutes(OPEN, 50), fail=ProviderError("Yahoo is down"))
    service, _ = make(alpaca(minutes(OPEN, 30)), y, now=now, live=feed)
    result = service.get_bars("AAA", Interval.MIN1)
    assert result.frame.time[-1] == OPEN + 29 * 60
    assert result.provisional_from is None


def test_extended_hours_trades_stay_out_of_a_regular_hours_chart(make: Factory) -> None:
    now = OPEN + 50 * 60
    after = Minute(OPEN + 50 * 60, 150.0, 150.0, 150.0, 150.0, now + 20, regular=False)
    service, _ = make(
        alpaca(minutes(OPEN, 30)), yahoo(minutes(OPEN, 50)), now=now, live=Live(after)
    )
    assert service.get_bars("AAA", Interval.MIN1).frame.time[-1] == OPEN + 49 * 60


@pytest.mark.parametrize(
    ("now", "today_bars", "kwargs"),
    [
        (OPEN + 50 * 60, 30, {"until": TODAY}),  # replay: the cursor's bars only
        (OPEN + 50 * 60, 30, {"before": OPEN, "load_older": True}),  # an older page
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


# ---------------------------------------------------------------- bars to the second


class FakeSeconds:
    """Serves 1s bars from a fixed frame for ``start..end``; records the calls."""

    id = "alpaca"

    def __init__(self, frame: BarFrame) -> None:
        self.frame = frame
        self.calls: list[tuple[int, int]] = []
        self.fail: Exception | None = None

    def supports(self, symbol: SymbolInfo) -> bool:
        return False

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return symbol.type in {"stock", "etf"}

    def fetch_daily(self, symbol: SymbolInfo, start: date, end: date) -> BarFrame:
        raise ProviderError("no daily bars")

    def fetch_intraday(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame:
        raise ProviderError("not used for seconds")

    def fetch_seconds(self, symbol: SymbolInfo, start: int, end: int) -> BarFrame:
        self.calls.append((start, end))
        if self.fail is not None:
            raise self.fail
        return self.frame.take((self.frame.time >= start) & (self.frame.time <= end))


def seconds(day: date, count: int, first: int = 0) -> BarFrame:
    """``count`` one-second bars from the session's open + ``first`` seconds."""
    start = date_to_ts(day) + 14 * 3600 + 1800 + first
    closes = [100.0 + 0.01 * (i % 50) for i in range(count)]
    return BarFrame.from_columns(
        time=[start + i for i in range(count)],
        open=closes,
        high=[c + 0.01 for c in closes],
        low=[c - 0.01 for c in closes],
        close=closes,
        volume=[100.0] * count,
    )


def session_bounds(day: date) -> tuple[int, int]:
    return date_to_ts(day) + 14 * 3600 + 1800, date_to_ts(day) + 21 * 3600


SESSION_S = 390 * 60
HALF_HOUR = 30 * 60


def last(day: date, count: int) -> BarFrame:
    """The session's last ``count`` one-second bars."""
    return seconds(day, count, first=SESSION_S - count)


def test_the_first_1s_request_takes_the_newest_half_hour(make: Factory) -> None:
    fake = FakeSeconds(BarFrame.concat([last(DAY2, 600), last(TODAY, 2400)]))
    service, _ = make(fake)  # after today's close
    result = service.history(AAA, Interval.SEC1)
    _, close = session_bounds(TODAY)
    assert fake.calls == [(close - HALF_HOUR, close)]
    assert result.source == "alpaca"
    assert len(result.frame) == HALF_HOUR


def test_1s_refreshes_only_the_trades_since_the_last_second(make: Factory) -> None:
    open_, close = session_bounds(TODAY)
    fake = FakeSeconds(seconds(TODAY, 3600))
    service, clock = make(fake, now=open_ + 30 * 60)  # 10:00: SIP has 09:30-09:44
    fake.frame = seconds(TODAY, 14 * 60)
    service.history(AAA, Interval.SEC1)
    assert fake.calls == [(open_, close)]  # less than half an hour of the session so far
    clock.now += 30  # inside the minute: the cache answers
    service.history(AAA, Interval.SEC1)
    assert len(fake.calls) == 1
    fake.frame = seconds(TODAY, 15 * 60)
    clock.now += 60
    result = service.history(AAA, Interval.SEC1)
    assert fake.calls[1][0] == open_ + 14 * 60  # the second after the last cached one
    assert len(result.frame) == 15 * 60


def test_a_1s_cache_more_than_a_session_behind_starts_again(make: Factory) -> None:
    fake = FakeSeconds(BarFrame.concat([last(DAY1, 100), last(TODAY, 100)]))
    old, _ = make(fake, now=date_to_ts(DAY1) + 23 * 3600)
    old.history(AAA, Interval.SEC1)
    service, _ = make(fake, now=date_to_ts(TODAY) + 23 * 3600)  # DAY2 was missed
    result = service.history(AAA, Interval.SEC1)
    _, close = session_bounds(TODAY)
    assert fake.calls[-1] == (close - HALF_HOUR, close)
    assert ts_to_date(int(result.frame.time[0])) == TODAY  # DAY1's seconds were dropped


def test_a_1s_chart_left_for_hours_starts_again_from_the_newest_half_hour(
    make: Factory,
) -> None:
    open_, close = session_bounds(TODAY)
    fake = FakeSeconds(seconds(TODAY, SESSION_S))
    service, clock = make(fake, now=open_ + 30 * 60)
    service.history(AAA, Interval.SEC1)  # 09:30-09:44
    clock.now = close - 60  # five hours later, the same session
    result = service.history(AAA, Interval.SEC1)
    cut = close - 60 - 16 * 60
    assert fake.calls[-1] == (cut - HALF_HOUR, close)  # not the five hours in between
    assert int(result.frame.time[0]) == cut - HALF_HOUR  # the old seconds were dropped


def test_a_quiet_newest_half_hour_opens_on_the_half_hour_with_trades(make: Factory) -> None:
    service, _ = make(FakeSeconds(seconds(TODAY, 60)))  # one minute at the open, then nothing
    open_, _ = session_bounds(TODAY)
    result = service.history(AAA, Interval.SEC1)
    assert int(result.frame.time[0]) == open_
    assert len(result.frame) == 60


def test_scrolling_a_1s_chart_back_loads_the_half_hour_before(make: Factory) -> None:
    fake = FakeSeconds(BarFrame.concat([last(DAY2, 300), seconds(TODAY, SESSION_S)]))
    service, _ = make(fake)
    _, close = session_bounds(TODAY)
    first = service.get_bars("AAA", Interval.SEC1, seconds=True, limit=HALF_HOUR)
    assert first.has_more_before
    assert int(first.frame.time[0]) == close - HALF_HOUR
    page = service.get_bars(
        "AAA", Interval.SEC1, seconds=True, limit=HALF_HOUR, before=int(first.frame.time[0]),
        load_older=True,
    )  # fmt: skip
    assert fake.calls[-1] == (close - 2 * HALF_HOUR, close - HALF_HOUR - 1)  # one per page
    assert int(page.frame.time[0]) == close - 2 * HALF_HOUR
    assert len(fake.calls) == 2


def test_scrolling_back_past_the_open_takes_the_last_half_hour_before(make: Factory) -> None:
    fake = FakeSeconds(BarFrame.concat([last(DAY2, 300), seconds(TODAY, 600)]))
    service, clock = make(fake)
    open_, _ = session_bounds(TODAY)
    clock.now = open_ + 26 * 60  # SIP has 09:30-09:39: all of it is the first load
    first = service.get_bars("AAA", Interval.SEC1, seconds=True, limit=1000)
    assert int(first.frame.time[0]) == open_
    page = service.get_bars(
        "AAA", Interval.SEC1, seconds=True, limit=1000, before=open_, load_older=True
    )
    _, day2_close = session_bounds(DAY2)
    assert fake.calls[-1] == (day2_close - HALF_HOUR, day2_close - 1)
    assert ts_to_date(int(page.frame.time[0])) == DAY2


def test_half_hours_without_trades_are_passed_within_one_page(make: Factory) -> None:
    # Trades at 09:30 and in the last half hour; nothing in between.
    fake = FakeSeconds(BarFrame.concat([seconds(TODAY, 60), last(TODAY, 60)]))
    service, _ = make(fake)
    open_, _ = session_bounds(TODAY)
    first = service.get_bars("AAA", Interval.SEC1, seconds=True, limit=60)
    page = service.get_bars(
        "AAA", Interval.SEC1, seconds=True, limit=60, before=int(first.frame.time[0]),
        load_older=True,
    )  # fmt: skip
    assert int(page.frame.time[0]) == open_  # one page walked back over the quiet half hours


def test_seconds_resample_and_are_kept_from_other_callers(make: Factory) -> None:
    fake = FakeSeconds(last(TODAY, 600))
    service, _ = make(fake)
    fives = service.get_bars("AAA", Interval.SEC5, seconds=True)
    assert len(fives.frame) == 120
    assert fives.frame.volume.tolist() == [500.0] * 120
    with pytest.raises(IntervalUnavailableError, match="chart and its indicators"):
        service.get_bars("AAA", Interval.SEC5)


def test_seconds_bars_sit_on_the_clock_whatever_the_first_cached_second(make: Factory) -> None:
    # The first trade of the cached half hour at 20:50:13: the 5s/30s bars still start on the
    # clock (ADR 0059), where the spread pane looks their spread up.
    fake = FakeSeconds(seconds(TODAY, 587, first=SESSION_S - 600 + 13))
    service, _ = make(fake)
    for interval in (Interval.SEC5, Interval.SEC10, Interval.SEC15, Interval.SEC30):
        times = service.get_bars("AAA", interval, seconds=True).frame.time
        assert (times % interval.seconds == 0).all(), interval
    fives = service.get_bars("AAA", Interval.SEC5, seconds=True).frame
    assert fives.volume[:2].tolist() == [200.0, 500.0]  # 20:50:10 holds :13 and :14 only


def test_the_first_seconds_bar_is_whole_whatever_the_time_of_the_request(make: Factory) -> None:
    # Asked at 12:30:13 the newest half hour would start at 11:44:13: it starts on the 30 s grid,
    # so the first 5s-30s bar holds all its seconds (and stays whole when older ones load).
    fake = FakeSeconds(seconds(TODAY, SESSION_S))
    service, _ = make(fake, now=OPEN + 3 * 3600 + 13)
    for interval in (Interval.SEC5, Interval.SEC30):
        bars = service.get_bars("AAA", interval, seconds=True).frame
        assert bars.volume[0] == 100.0 * interval.seconds, interval


def test_seconds_need_alpaca(make: Factory) -> None:
    service, _ = make(yahoo(series(DAY1)))
    assert not service.has_seconds(AAA)
    with pytest.raises(IntervalUnavailableError, match="Alpaca"):
        service.history(AAA, Interval.SEC1)
    with_alpaca, _ = make(FakeSeconds(BarFrame.empty()))
    assert with_alpaca.has_seconds(AAA)
    assert not with_alpaca.has_seconds(IDX)


def test_a_failing_1s_refresh_serves_the_cache(make: Factory) -> None:
    fake = FakeSeconds(last(TODAY, 100))
    service, clock = make(fake)
    service.history(AAA, Interval.SEC1)
    fake.fail = ProviderError("down")
    clock.now += 120
    result = service.history(AAA, Interval.SEC1)
    assert result.stale
    assert len(result.frame) == 100


def test_a_paused_1s_refresh_lets_the_breaker_close(make: Factory) -> None:
    # A call skipped while the breaker is open is no new failure: after the cooldown the
    # next refresh reaches Alpaca again, while the chart keeps refreshing every minute.
    fake = FakeSeconds(last(TODAY, 100))
    service, clock = make(fake)
    service._breakers["alpaca"] = CircuitBreaker(clock=clock)  # pyright: ignore[reportPrivateUsage]
    service.history(AAA, Interval.SEC1)
    fake.fail = ProviderError("down")
    for _ in range(2):  # two failures open it for 600 s
        clock.now += 60
        service.history(AAA, Interval.SEC1)
    fake.fail = None
    asked = len(fake.calls)
    for _ in range(9):  # paused until the 600 s are up
        clock.now += 60
        assert service.history(AAA, Interval.SEC1).stale
    clock.now += 60
    assert not service.history(AAA, Interval.SEC1).stale
    assert len(fake.calls) == asked + 1


def test_the_quality_tab_calls_1s_bars_stale_after_a_minute(make: Factory) -> None:
    # 1s bars refresh every minute (like 1m), so the data-quality tab flags them after one.
    service, clock = make(FakeSeconds(last(TODAY, 100)))
    service.history(AAA, Interval.SEC1)

    def stale() -> bool:
        [status] = [s for s in service.series_status(AAA) if s.key == "1s"]
        return status.stale

    clock.now += 30
    assert not stale()  # fresh within the minute (V7-5)
    clock.now += 90
    assert stale()


def test_every_interval_maps_to_a_base_it_is_built_from() -> None:
    for interval in Interval:
        assert interval.base in BASE_INTERVALS
        if interval.is_intraday:
            assert interval.base is not Interval.D1
            assert interval.seconds % interval.base.seconds == 0
    assert [i for i in Interval if i.is_seconds] == [
        Interval.SEC1, Interval.SEC5, Interval.SEC10, Interval.SEC15, Interval.SEC30,
    ]  # fmt: skip


# ---------------------------------------------------------------- extended hours (ADR 0045)


class FakeExtended(FakeProvider):
    """A FakeProvider that also serves the extended hours (``ext``) of the minute bases."""

    def __init__(self, provider_id: str, regular: BarFrame, ext: BarFrame) -> None:
        bases = {Interval.MIN1: regular, Interval.MIN5: regular}
        super().__init__(provider_id, BarFrame.empty(), minutes=bases)
        self.ext = ext
        self.ext_calls: list[tuple[date, date]] = []

    def fetch_extended(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame:
        self.ext_calls.append((start, end))
        t = self.ext.time
        return self.ext.take((t >= date_to_ts(start)) & (t < date_to_ts(end) + 86_400))


US = SymbolInfo(
    symbol="USA", display="USA", name="U", type="stock", group="Stocks", exchange="NYSE"
)
PRE = OPEN - 5 * 3600 - 1800  # 04:00 New York


def with_extended(day: date) -> BarFrame:
    """Pre-market 04:00-04:59, the regular session, after-hours 16:00-16:59 (New York)."""
    pre = minutes(date_to_ts(day) + 9 * 3600, 60)
    after = minutes(date_to_ts(day) + 21 * 3600, 60)
    return BarFrame.concat([pre, session(day), after])


@pytest.fixture
def make_us(tmp_path: Path) -> Callable[..., tuple[BarService, Clock]]:
    cache = BarCache(tmp_path / "us.db")

    def factory(*providers: FakeProvider, now: float | None = None) -> tuple[BarService, Clock]:
        clock = Clock(now if now is not None else date_to_ts(TODAY) + 23 * 3600)
        service = BarService(
            Universe([US, IDX]), cache, providers, clock=clock, today=lambda: TODAY,
            retry_sleep=lambda _s: None,
        )  # fmt: skip
        return service, clock

    return factory


def test_the_oldest_utc_day_drops_the_after_hours_of_the_day_before(
    make_us: Callable[..., tuple[BarService, Clock]],
) -> None:
    # In winter 00:00 UTC is 19:00 New York: the first download's first hour is the last hour of
    # the day before's after-hours, a lone fragment of a session that is otherwise not there.
    first = alpaca_first_start(Interval.MIN1, TODAY)
    fragment = minutes(date_to_ts(first), 60)
    a = FakeExtended("alpaca", series(DAY2), BarFrame.concat([fragment, with_extended(DAY2)]))
    service, _ = make_us(a)
    extended = service.get_bars("USA", Interval.MIN1, extended=True)
    assert int(extended.frame.time[0]) == date_to_ts(DAY2) + 9 * 3600  # DAY2's 04:00
    assert len(extended.frame) == 510


def test_extended_hours_are_their_own_series(
    make_us: Callable[..., tuple[BarService, Clock]],
) -> None:
    a = FakeExtended("alpaca", series(DAY2), with_extended(DAY2))
    service, _ = make_us(a)
    regular = service.get_bars("USA", Interval.MIN1)
    extended = service.get_bars("USA", Interval.MIN1, extended=True)
    assert len(regular.frame) == 390
    assert len(extended.frame) == 510
    assert regular.regular_hours is None
    open_, close = session_bounds(DAY2)
    assert extended.regular_hours == [(open_, close)]
    assert service.history(US, Interval.MIN1).frame.time[0] == open_  # the regular series is intact
    assert [s.key for s in service.series_status(US)] == ["1m", "1m+ext"]


def test_extended_hours_resample_on_the_regular_grid(
    make_us: Callable[..., tuple[BarService, Clock]],
) -> None:
    a = FakeExtended("alpaca", series(DAY2), with_extended(DAY2))
    service, _ = make_us(a)
    fifteen = service.get_bars("USA", Interval.MIN15, extended=True).frame
    open_, _ = session_bounds(DAY2)
    assert open_ in fifteen.time.tolist()  # 04:00 + 22 blocks of 15 minutes = 09:30


@pytest.mark.parametrize(
    ("symbol", "interval"), [("USA", Interval.H1), ("USA", Interval.MIN90), ("^IDX", Interval.MIN1)]
)
def test_extended_hours_only_where_they_make_sense(
    make_us: Callable[..., tuple[BarService, Clock]], symbol: str, interval: Interval
) -> None:
    service, _ = make_us(FakeExtended("alpaca", series(DAY2), with_extended(DAY2)))
    with pytest.raises(IntervalUnavailableError, match="Extended hours"):
        service.get_bars(symbol, interval, extended=True)


def test_the_pre_market_tail_comes_from_yahoo(
    make_us: Callable[..., tuple[BarService, Clock]],
) -> None:
    now = PRE + 50 * 60  # 04:50 New York: SIP has 04:00-04:29 (the fake ignores the 15 minutes)
    a = FakeExtended("alpaca", series(DAY2), BarFrame.concat([session(DAY2), minutes(PRE, 30)]))
    y = FakeExtended("yahoo", series(DAY2), BarFrame.concat([session(DAY2), minutes(PRE, 50)]))
    service, _ = make_us(a, y, now=now)
    result = service.get_bars("USA", Interval.MIN1, extended=True)
    assert result.provisional_from == PRE + 30 * 60
    assert y.ext_calls  # Yahoo's extended bars, not its regular ones
    assert y.minute_calls == []


def test_the_after_hours_tail_runs_past_midnight_utc() -> None:
    from app.data import bar_service  # noqa: PLC0415

    friday_close = date_to_ts(TODAY) + 21 * 3600  # 16:00 New York (EST)
    now = friday_close + 3 * 3600 + 1800  # 19:30 New York = 00:30 UTC on Saturday
    behind = bar_service._sip_behind  # pyright: ignore[reportPrivateUsage]
    assert behind(friday_close + 3600, 60, now, extended=True)
    assert not behind(friday_close + 3600, 60, now)  # the regular session is over
    assert not behind(friday_close + 3600, 60, now + 3600, extended=True)  # 20:30: closed


def test_extended_blocks_keep_the_regular_grid_for_a_thin_symbol(
    make_us: Callable[..., tuple[BarService, Clock]],
) -> None:
    # Pre-market trades at 06:40 and 07:05 only: the first bars are off the 30-minute grid.
    day1, day2 = DAY1, DAY2
    thin = BarFrame.concat(
        [
            minutes(date_to_ts(day1) + 11 * 3600 + 40 * 60, 1),
            session(day1),
            minutes(date_to_ts(day2) + 12 * 3600 + 5 * 60, 1),
            session(day2),
        ]
    )
    service, _ = make_us(FakeExtended("alpaca", series(day1, day2), thin))
    halves = service.get_bars("USA", Interval.MIN30, extended=True).frame
    for day in (day1, day2):
        open_, _ = session_bounds(day)
        times = halves.time.tolist()
        # 09:30, 10:00, ...: off-grid blocks (06:40 + k x 30 min) would start bars at 09:40.
        assert {open_, open_ + 1800} <= set(times)
        assert open_ + 600 not in times
