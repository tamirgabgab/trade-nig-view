"""BarService on a coin (E5): Alpaca's bars of every UTC day, a tail of Alpaca's own minutes (not
Yahoo's) with the live feed's over them, and seconds from the newest UTC day."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx2

from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.live import live_priced
from app.data.universe import Universe
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval, date_to_ts
from app.models.symbols import SymbolInfo
from tests.unit.data.test_alpaca import provider
from tests.unit.data.test_bar_service import FakeProvider
from tests.unit.data.test_bar_service_alpaca import FakeSeconds, Live, live_minute, minutes

BTC = SymbolInfo(
    symbol="BTC-USD", display="BTC", name="Bitcoin", type="crypto", group="Crypto",
    exchange="CCC",
)  # fmt: skip
SATURDAY = date(2026, 1, 17)
MIDNIGHT = date_to_ts(SATURDAY)
NOW = MIDNIGHT + 12 * 3600 + 30  # 12:00:30 UTC


def service(tmp_path: Path, *providers: object, live: object = None) -> BarService:
    return BarService(
        Universe([BTC]),
        BarCache(tmp_path / "bars.db"),
        providers,  # pyright: ignore[reportArgumentType]
        clock=lambda: NOW,
        today=lambda: SATURDAY,
        retry_sleep=lambda _s: None,
        live=live,  # pyright: ignore[reportArgumentType]
    )


def alpaca(frame: BarFrame) -> FakeProvider:
    return FakeProvider("alpaca", BarFrame.empty(), minutes={Interval.MIN1: frame})


def test_a_saturdays_minutes_are_served_whole(tmp_path: Path) -> None:
    result = service(tmp_path, alpaca(minutes(MIDNIGHT, 719))).get_bars("BTC-USD", Interval.MIN1)
    assert len(result.frame) == 719  # 00:00 to 11:58: no weekend gap
    assert result.source == "alpaca"
    assert result.provisional_from is None  # nothing live without a feed


def test_live_minutes_follow_the_last_rest_bar_without_a_tail(tmp_path: Path) -> None:
    feed = Live(
        live_minute(MIDNIGHT + 718 * 60, 1.0, 999.0, 1.0, 1.0, NOW),  # REST has it: left alone
        live_minute(MIDNIGHT + 719 * 60, 107.0, 107.5, 106.9, 107.2, NOW),  # 11:59
        live_minute(MIDNIGHT + 720 * 60, 107.2, 107.3, 107.1, 107.25, NOW),  # 12:00, forming
    )
    result = service(tmp_path, alpaca(minutes(MIDNIGHT, 719)), live=feed).get_bars(
        "BTC-USD", Interval.MIN1
    )
    frame = result.frame
    assert frame.time[-2:].tolist() == [MIDNIGHT + 719 * 60, MIDNIGHT + 720 * 60]
    assert frame.close[-2:].tolist() == [107.2, 107.25]
    assert frame.high[-3] < 999.0
    assert result.provisional_from == MIDNIGHT + 719 * 60  # drawn faded, never stored


def test_the_forming_hour_is_alpacas_minutes_on_the_utc_clock_with_the_live_ones_over_them(
    tmp_path: Path,
) -> None:
    hours = FakeProvider("alpaca", BarFrame.empty())
    hours.hourly = BarFrame.from_columns(
        time=[MIDNIGHT + 3600 * h for h in range(11)],  # 00:00 to 10:00: the whole hours stored
        open=[100.0] * 11,
        high=[101.0] * 11,
        low=[99.0] * 11,
        close=[100.5] * 11,
        volume=[2.0] * 11,
    )
    hours.minutes = {Interval.MIN1: minutes(MIDNIGHT + 11 * 3600, 59, close=102.0)}  # 11:00-11:58
    feed = Live(
        live_minute(MIDNIGHT + 719 * 60, 102.6, 103.0, 102.5, 102.9, NOW + 1)
    )  # 11:59, later
    frame = service(tmp_path, hours, live=feed).get_bars("BTC-USD", Interval.H1).frame
    assert frame.time[-1] == MIDNIGHT + 11 * 3600  # 11:00, the forming hour
    assert frame.open[-1] == 102.0  # Alpaca's 11:00 minute, not the first live one
    assert frame.high[-1] == 103.0  # the live minute's
    assert frame.close[-1] == 102.9
    assert frame.volume[-1] == 59 * 1000.0  # Alpaca's minutes' volume


class CoinSeconds(FakeSeconds):
    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return symbol.always_open


def test_the_first_1s_request_takes_the_half_hour_before_the_minute_behind(tmp_path: Path) -> None:
    fake = CoinSeconds(BarFrame.empty())
    service(tmp_path, fake).history(BTC, Interval.SEC1)
    newest = NOW - 60 - 30 * 60  # a minute behind, then half an hour, on the 30 s grid
    # The UTC day ends at the next midnight; a quiet half hour walks back to one with quotes.
    assert fake.calls[0] == (newest - newest % 30, MIDNIGHT + SECONDS_PER_DAY)
    assert fake.calls[1] == (newest - newest % 30 - 30 * 60, newest - newest % 30 - 1)


def test_scrolling_a_coins_1s_chart_back_past_midnight_takes_the_day_before(
    tmp_path: Path,
) -> None:
    fake = CoinSeconds(BarFrame.empty())
    svc = service(tmp_path, fake)
    svc._cache.store(  # pyright: ignore[reportPrivateUsage]
        "BTC-USD",
        Interval.SEC1,
        BarFrame.empty(),
        covered_start_ts=MIDNIGHT,
        covered_end_ts=MIDNIGHT,
        fetched_at=NOW,
        source="alpaca",
    )
    assert svc.extend_back(BTC, Interval.SEC1)
    assert fake.calls == [(MIDNIGHT - 30 * 60, MIDNIGHT - 1)]  # Friday's last half hour


def test_with_alpaca_a_coin_has_seconds_and_live_prices_but_no_extended_hours(
    tmp_path: Path,
) -> None:
    # The page asks the live stream for the symbols with seconds (``useLivePrices``).
    def nothing(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError(f"no request expected, got {request.url}")

    svc = service(tmp_path, provider(nothing, now=NOW))
    assert svc.has_seconds(BTC)
    assert live_priced(BTC)
    assert not svc.has_extended_hours(BTC)
