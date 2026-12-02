"""AlpacaProvider's crypto endpoints (E5) against hand-made payloads in the shape the crypto probe
recorded (2026-12-02): the symbol in ``symbols=`` as ``BTC/USD``, the answer keyed by it, no feed,
no adjustment, quotes ``ap, as, bp, bs, t`` and trades ``i, p, s, t, tks``."""

from __future__ import annotations

from datetime import UTC, date, datetime

import httpx2
import numpy as np
import pytest

from app.data.providers.alpaca import (
    CRYPTO_DELAY_S,
    SIP_DELAY_S,
    crypto_name,
    delay_of,
)
from app.data.providers.base import ProviderError
from app.data.quotes import Quotes
from app.data.trading_calendar import hours_of, nyse_hours
from app.models.bars import SECONDS_PER_DAY, Interval
from app.models.symbols import SymbolInfo
from tests.unit.data.test_alpaca import AAPL, Handler, bar, provider, utc

BTC = SymbolInfo(
    symbol="BTC-USD", display="BTC", name="Bitcoin", type="crypto", group="Crypto",
    exchange="CCC", currency="USD",
)  # fmt: skip
NAME = "BTC/USD"
# Saturday 2026-11-21, 12:00:30 UTC: a crypto day is every UTC day.
NOW = datetime(2026, 11, 21, 12, 0, 30, tzinfo=UTC).timestamp()


def keyed(what: str, pages: list[list[dict[str, object]]]) -> tuple[Handler, list[httpx2.Request]]:
    """Serves ``pages`` of ``what`` keyed by the coin, linked by next_page_token."""
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        i = len(seen) - 1
        token = f"page{i + 1}" if i + 1 < len(pages) else None
        return httpx2.Response(200, json={what: {NAME: pages[i]}, "next_page_token": token})

    return handler, seen


def test_a_coins_name_and_delay() -> None:
    assert crypto_name(BTC) == "BTC/USD"
    assert delay_of(BTC) == CRYPTO_DELAY_S
    assert delay_of(AAPL) == SIP_DELAY_S


def test_crypto_bars_come_from_the_crypto_endpoint_without_feed_or_adjustment() -> None:
    handler, seen = keyed("bars", [[bar("2026-11-21T00:00:00")], [bar("2026-11-21T00:01:00")]])
    frame = provider(handler, now=NOW).fetch_intraday(
        BTC, Interval.MIN1, date(2026, 11, 21), date(2026, 11, 21)
    )
    assert len(frame) == 2  # both pages
    request = seen[0]
    assert request.url.host == "data.alpaca.markets"
    assert request.url.path == "/v1beta3/crypto/us/bars"
    params = request.url.params
    assert params["symbols"] == NAME
    assert params["timeframe"] == "1Min"
    assert "feed" not in params
    assert "adjustment" not in params
    assert seen[1].url.params["page_token"] == "page1"  # noqa: S105 (a page token, not a password)


def test_a_saturdays_bars_are_all_kept_but_the_ones_still_forming() -> None:
    minutes = [bar(f"2026-11-21T{h:02d}:{m:02d}:00") for h in range(12) for m in range(60)]
    minutes += [bar("2026-11-21T11:59:00"), bar("2026-11-21T12:00:00")]
    handler, seen = keyed("bars", [minutes[:-2] + minutes[-1:]])
    frame = provider(handler, now=NOW).fetch_intraday(
        BTC, Interval.MIN1, date(2026, 11, 21), date(2026, 11, 21)
    )
    # 00:00 to 11:58 ended a minute before now; 11:59 ended 30 s ago; 12:00 is still forming.
    assert len(frame) == 12 * 60 - 1
    assert frame.time[0] == utc("2026-11-21T00:00:00")
    assert seen[0].url.params["end"] == "2026-11-21T11:59:30Z"  # now minus the minute


def test_nothing_before_2021_is_asked_of_a_coin() -> None:
    handler, seen = keyed("bars", [[bar("2021-01-01T00:00:00")]])
    p = provider(handler, now=NOW)
    # A backfill's chunk entirely before Alpaca's crypto history: no request at all.
    assert len(p.fetch_intraday(BTC, Interval.MIN5, date(2019, 1, 1), date(2020, 6, 30))) == 0
    assert seen == []
    p.fetch_intraday(BTC, Interval.H1, date(2016, 1, 1), date(2021, 1, 1))
    assert seen[0].url.params["start"] == "2021-01-01T00:00:00Z"


def test_crypto_hours_are_asked_as_hours_on_the_utc_clock() -> None:
    hours = [bar(f"2026-11-21T{h:02d}:00:00") for h in range(11)]
    handler, seen = keyed("bars", [hours])
    frame = provider(handler, now=NOW).fetch_intraday(
        BTC, Interval.H1, date(2026, 11, 21), date(2026, 11, 21)
    )
    assert seen[0].url.params["timeframe"] == "1Hour"
    assert len(frame) == 11  # 10:00 to 11:00 ended before 11:59:30
    assert np.all(frame.time % 3600 == 0)


def test_an_answer_not_keyed_by_the_coin_is_a_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"bars": [bar("2026-11-21T00:00:00")]})

    with pytest.raises(ProviderError, match="not keyed by symbol"):
        provider(handler, now=NOW).fetch_intraday(
            BTC, Interval.MIN1, date(2026, 11, 21), date(2026, 11, 21)
        )


def test_crypto_is_served_intraday_and_to_the_second() -> None:
    p = provider(keyed("bars", [[]])[0])
    for base in (Interval.MIN1, Interval.MIN5, Interval.H1, Interval.SEC1):
        assert p.supports_intraday(BTC, base)
    assert not p.supports(BTC)  # daily bars from Yahoo


def crypto_quote(t: str, bid: float, ask: float) -> dict[str, object]:
    return {"t": f"{t}Z", "bp": bid, "bs": 0.001, "ap": ask, "as": 0.001}


def crypto_trade(t: str, price: float, size: float) -> dict[str, object]:
    return {"t": f"{t}Z", "p": price, "s": size, "i": 1, "tks": "B"}


QUOTES = [
    crypto_quote("2026-11-21T11:00:00.1", 100.0, 102.0),  # mid 101
    crypto_quote("2026-11-21T11:00:00.6", 101.0, 105.0),  # mid 103
    crypto_quote("2026-11-21T11:00:00.9", 0.0, 104.0),  # one-sided: no price
    crypto_quote("2026-11-21T11:00:02.2", 99.0, 101.0),  # mid 100
    crypto_quote("2026-11-21T11:00:02.4", 103.0, 101.0),  # crossed: no price
]
TRADES = [
    crypto_trade("2026-11-21T11:00:00.5", 101.5, 0.25),
    crypto_trade("2026-11-21T11:00:01.5", 102.0, 0.5),  # a second without a quote: no bar
    crypto_trade("2026-11-21T11:00:02.3", 100.2, 0.125),
]


def seconds_server() -> tuple[Handler, list[httpx2.Request]]:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        what = request.url.path.rsplit("/", 1)[-1]
        params = request.url.params
        lo, hi = params["start"].rstrip("Z"), params["end"].rstrip("Z")
        rows = QUOTES if what == "quotes" else TRADES
        mine = [r for r in rows if lo <= str(r["t"]).rstrip("Z") <= hi]
        if params.get("sort") == "desc":
            mine = mine[::-1][: int(params["limit"])]
        return httpx2.Response(200, json={what: {NAME: mine}, "next_page_token": None})

    return handler, seen


def test_a_coins_seconds_are_priced_by_the_midpoints_and_sized_by_the_trades() -> None:
    handler, seen = seconds_server()
    start = utc("2026-11-21T11:00:00")
    frame = provider(handler, now=NOW).fetch_seconds(BTC, start, start + 59)
    assert frame.time.tolist() == [start, start + 2]
    assert frame.open.tolist() == [101.0, 100.0]
    assert frame.high.tolist() == [103.0, 100.0]
    assert frame.low.tolist() == [101.0, 100.0]
    assert frame.close.tolist() == [103.0, 100.0]
    assert frame.volume.tolist() == [0.25, 0.125]  # second 1's trade has no bar to count in
    assert {r.url.path for r in seen} == {
        "/v1beta3/crypto/us/quotes",
        "/v1beta3/crypto/us/trades",
    }
    assert all(r.url.params["symbols"] == NAME for r in seen)


def test_the_quote_in_force_is_found_across_midnight() -> None:
    rows = [crypto_quote("2026-11-20T23:59:59.8", 100.0, 101.0)]

    def handler(request: httpx2.Request) -> httpx2.Response:
        params = request.url.params
        lo, hi = params["start"].rstrip("Z"), params["end"].rstrip("Z")
        mine = [r for r in rows if lo <= str(r["t"]).rstrip("Z") <= hi]
        return httpx2.Response(200, json={"quotes": {NAME: mine}, "next_page_token": "more"})

    midnight = utc("2026-11-21T00:00:00")
    found: Quotes = provider(handler, now=NOW).quote_before(BTC, midnight)
    assert len(found) == 1  # one page only, though Alpaca links a next one
    assert found.bid.tolist() == [100.0]


def test_a_coin_has_no_split_factors() -> None:
    days = np.array([20_000, 20_001])
    assert provider(keyed("bars", [[]])[0]).day_factors(BTC, days).tolist() == [1.0, 1.0]


def test_a_coins_sessions_are_the_utc_days() -> None:
    days, opens, closes = hours_of(BTC)
    saturday = utc("2026-11-21T00:00:00") // SECONDS_PER_DAY
    i = int(np.searchsorted(days, saturday))
    assert days[i] == saturday
    assert opens[i] == saturday * SECONDS_PER_DAY
    assert closes[i] - opens[i] == SECONDS_PER_DAY
    assert np.all(np.diff(days) == 1)  # no weekend, no holiday
    assert hours_of(AAPL) is nyse_hours()
