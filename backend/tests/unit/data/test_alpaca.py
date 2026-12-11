"""AlpacaProvider against hand-made payloads in Alpaca's shape (the repository is public: real
recordings stay on the user's machine, ``test_alpaca_recordings.py``)."""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import cast

import httpx2
import numpy as np
import pytest

from app.agent.reconcile import AlpacaTape
from app.data.order_flow import Carry
from app.data.providers.alpaca import (
    HISTORY_START,
    AlpacaProvider,
    first_start,
    frame_from_bars,
    regular_hours,
)
from app.data.providers.base import ProviderError, RateLimitedError
from app.data.quotes import spread_bars
from app.data.ratelimit import TokenBucket
from app.data.spread_service import SpreadSource
from app.models.bars import Interval
from app.models.symbols import SymbolInfo

AAPL = SymbolInfo(
    symbol="AAPL", display="AAPL", name="Apple", type="stock", group="Stocks", exchange="NASDAQ"
)
SPX = SymbolInfo(
    symbol="^GSPC", display="SPX", name="S&P 500", type="index", group="Indices", exchange="SNP"
)
TEVA = SymbolInfo(
    symbol="TEVA.TA", display="TEVA", name="Teva", type="stock", group="TASE", exchange="TASE"
)
BRKB = SymbolInfo(
    symbol="BRK-B", display="BRK.B", name="Berkshire", type="stock", group="Stocks", exchange="NYSE"
)
KEY_ID, SECRET = "PKSENTINEL0123456789", "sentinel-secret-abcdefghijklmnop"
NO_WAIT = TokenBucket(rate=1e9, capacity=1e9)
# 2026-11-24 is a Tuesday in EST: the session is 14:30-21:00 UTC. 2026-11-27 closes at 18:00 UTC.
LATE = datetime(2026, 11, 28, 12, tzinfo=UTC).timestamp()  # long after both sessions


def utc(text: str) -> int:
    return int(datetime.fromisoformat(f"{text}+00:00").timestamp())


def bar(t: str, close: float = 100.0, volume: float = 10.0) -> dict[str, object]:
    return {"t": f"{t}Z", "o": close - 0.5, "h": close + 1, "l": close - 1, "c": close,
            "v": volume, "n": 3, "vw": close}  # fmt: skip


Handler = Callable[[httpx2.Request], httpx2.Response]


def provider(handler: Handler, *, now: float = LATE) -> AlpacaProvider:
    client = httpx2.Client(
        base_url="https://data.alpaca.markets", transport=httpx2.MockTransport(handler)
    )
    return AlpacaProvider(
        KEY_ID, SECRET, client=client, bucket=NO_WAIT, clock=lambda: now, sleep=lambda _s: None
    )


def serve(*pages: list[dict[str, object]]) -> tuple[Handler, list[httpx2.Request]]:
    """A handler serving ``pages`` in order, linked by next_page_token."""
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        i = len(seen) - 1
        token = f"page{i + 1}" if i + 1 < len(pages) else None
        return httpx2.Response(
            200, json={"bars": pages[i], "symbol": "AAPL", "next_page_token": token}
        )

    return handler, seen


# ---------------------------------------------------------------- requests


def test_requests_carry_the_keys_sip_split_and_an_explicit_range() -> None:
    handler, seen = serve([bar("2026-11-24T14:30:00")])
    provider(handler).fetch_intraday(AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24))
    request = seen[0]
    assert request.url.host == "data.alpaca.markets"
    assert request.url.path == "/v2/stocks/AAPL/bars"
    assert request.headers["APCA-API-KEY-ID"] == KEY_ID
    assert request.headers["APCA-API-SECRET-KEY"] == SECRET
    params = request.url.params
    assert params["feed"] == "sip"
    assert params["adjustment"] == "split"
    assert params["timeframe"] == "1Min"
    assert params["limit"] == "10000"
    assert params["start"] == "2026-11-24T00:00:00Z"
    assert params["end"] == "2026-11-24T23:59:59Z"


def test_pages_are_followed_and_joined() -> None:
    handler, seen = serve(
        [bar("2026-11-24T14:30:00"), bar("2026-11-24T14:31:00")], [bar("2026-11-24T14:32:00")]
    )
    frame = provider(handler).fetch_intraday(
        AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24)
    )
    assert len(seen) == 2
    assert "page_token" not in seen[0].url.params
    assert seen[1].url.params["page_token"] == "page1"  # noqa: S105 (a page token, not a password)
    assert seen[1].url.params["start"] == seen[0].url.params["start"]
    assert frame.time.tolist() == [utc("2026-11-24T14:30:00") + 60 * i for i in range(3)]


def test_malformed_bars_and_trades_are_provider_errors() -> None:
    # A null price or a missing field: a provider failure (stale cache, next provider), not a 500.
    handler, _ = serve([{**bar("2026-11-24T14:30:00"), "c": None}])
    with pytest.raises(ProviderError, match="Alpaca"):
        provider(handler).fetch_intraday(
            AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24)
        )
    broken = {k: v for k, v in trade("2026-11-24T14:30:00.1", 100.0).items() if k != "p"}
    handler, _ = seconds_server([[broken]], raw_volume=1000, split_volume=1000)
    with pytest.raises(ProviderError, match="Alpaca"):
        provider(handler, now=utc("2026-11-24T15:30:00")).fetch_seconds(
            AAPL, utc("2026-11-24T14:30:00"), utc("2026-11-24T14:31:00")
        )


def test_hourly_bars_are_asked_as_30_minute_bars() -> None:
    handler, seen = serve([])
    provider(handler).fetch_intraday(AAPL, Interval.H1, date(2026, 11, 24), date(2026, 11, 24))
    assert seen[0].url.params["timeframe"] == "30Min"


def test_yahoo_style_class_shares_use_alpaca_dots() -> None:
    handler, seen = serve([])
    provider(handler).fetch_intraday(BRKB, Interval.MIN5, date(2026, 11, 24), date(2026, 11, 24))
    assert seen[0].url.path == "/v2/stocks/BRK.B/bars"


def test_start_is_clamped_to_alpacas_history() -> None:
    handler, seen = serve([])
    provider(handler).fetch_intraday(AAPL, Interval.MIN5, date(2010, 1, 1), date(2016, 1, 5))
    assert seen[0].url.params["start"] == "2016-01-01T00:00:00Z"
    assert first_start(Interval.H1, date(2026, 11, 28)) == HISTORY_START
    assert first_start(Interval.MIN1, date(2026, 11, 28)) == date(2026, 9, 29)


def test_daily_bars_for_the_research_universe_are_adjusted_and_on_their_day() -> None:
    """QB4: ``1Day`` bars with ``adjustment=all``, the day before ``end`` the last asked; a bar
    at midnight New York (05:00 UTC in winter, 04:00 in summer) is that day's."""
    handler, seen = serve(
        [bar("2019-01-02T05:00:00", 40.0), bar("2019-07-01T04:00:00", 42.0)],
        [bar("2019-07-02T04:00:00")],
    )
    frame = provider(handler).fetch_daily_adjusted(BRKB, date(2010, 1, 1), date(2019, 7, 3))
    params = seen[0].url.params
    assert seen[0].url.path == "/v2/stocks/BRK.B/bars"
    assert (params["timeframe"], params["adjustment"], params["feed"]) == ("1Day", "all", "sip")
    assert params["start"] == "2016-01-01T00:00:00Z"
    assert params["end"] == "2019-07-02T23:59:59Z"
    assert frame.time.tolist() == [utc("2019-01-02T00:00:00"), utc("2019-07-01T00:00:00"),
                                   utc("2019-07-02T00:00:00")]  # fmt: skip
    assert frame.close.tolist()[:2] == [40.0, 42.0]
    assert np.array_equal(frame.adj_close, frame.close)


# ---------------------------------------------------------------- the 15-minute rule


def test_requests_end_16_minutes_ago_and_unfinished_bars_are_dropped() -> None:
    now = utc("2026-11-24T15:30:00")  # 10:30 New York: the cut is 15:14 UTC
    handler, seen = serve([bar("2026-11-24T15:12:00"), bar("2026-11-24T15:13:00"),
                           bar("2026-11-24T15:14:00")])  # fmt: skip
    frame = provider(handler, now=now).fetch_intraday(
        AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24)
    )
    assert seen[0].url.params["end"] == "2026-11-24T15:14:00Z"
    assert frame.time.tolist() == [utc("2026-11-24T15:12:00"), utc("2026-11-24T15:13:00")]


def test_a_5_minute_bar_that_ends_after_the_cut_is_dropped() -> None:
    now = utc("2026-11-24T15:30:00")  # cut 15:14: the 15:10 bar would end at 15:15
    handler, _ = serve([bar("2026-11-24T15:05:00"), bar("2026-11-24T15:10:00")])
    frame = provider(handler, now=now).fetch_intraday(
        AAPL, Interval.MIN5, date(2026, 11, 24), date(2026, 11, 24)
    )
    assert frame.time.tolist() == [utc("2026-11-24T15:05:00")]


def test_nothing_is_asked_inside_the_last_16_minutes() -> None:
    handler, seen = serve([])
    now = utc("2026-11-24T00:10:00")  # the requested day began 10 minutes ago
    frame = provider(handler, now=now).fetch_intraday(
        AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24)
    )
    assert len(frame) == 0
    assert seen == []


# ---------------------------------------------------------------- regular hours


def test_extended_hours_are_cut_by_the_nyse_session() -> None:
    times = ["2026-11-24T09:00:00", "2026-11-24T14:29:00", "2026-11-24T14:30:00",
             "2026-11-24T20:59:00", "2026-11-24T21:00:00", "2026-11-25T00:30:00"]  # fmt: skip
    handler, _ = serve([bar(t) for t in times])
    frame = provider(handler).fetch_intraday(
        AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 25)
    )
    assert frame.time.tolist() == [utc("2026-11-24T14:30:00"), utc("2026-11-24T20:59:00")]


def test_a_half_day_ends_at_its_early_close() -> None:
    times = ["2026-11-27T17:59:00", "2026-11-27T18:00:00", "2026-11-27T20:59:00"]
    handler, _ = serve([bar(t) for t in times])
    frame = provider(handler).fetch_intraday(
        AAPL, Interval.MIN1, date(2026, 11, 27), date(2026, 11, 27)
    )
    assert frame.time.tolist() == [utc("2026-11-27T17:59:00")]


def test_holidays_and_weekends_keep_no_bars() -> None:
    frame = frame_from_bars(
        [bar("2026-11-26T15:00:00"), bar("2026-11-28T15:00:00")]
    )  # holiday, Saturday
    kept, _ = regular_hours(frame, 60, LATE)
    assert len(kept) == 0


# ---------------------------------------------------------------- 1h from 30Min


def halves(day: str, first: str, count: int) -> list[dict[str, object]]:
    start = utc(f"{day}T{first}")
    return [
        bar(datetime.fromtimestamp(start + 1800 * i, UTC).strftime("%Y-%m-%dT%H:%M:%S"),
            close=100.0 + i, volume=10.0 * (i + 1))
        for i in range(count)
    ]  # fmt: skip


def test_hours_are_built_from_halves_anchored_at_the_open() -> None:
    # 14:00 is pre-market (dropped); 14:30-20:30 are the 13 regular halves; 21:00 is after hours.
    handler, _ = serve(halves("2026-11-24", "14:00:00", 15))
    frame = provider(handler).fetch_intraday(
        AAPL, Interval.H1, date(2026, 11, 24), date(2026, 11, 24)
    )
    open_ = utc("2026-11-24T14:30:00")
    assert frame.time.tolist() == [open_ + 3600 * k for k in range(7)]
    # Halves i = 1..13 (i = 0 is 14:00): hour k holds halves 2k + 1 and 2k + 2, the last one alone.
    assert frame.open.tolist() == [100.0 + 2 * k + 1 - 0.5 for k in range(7)]
    assert frame.close.tolist() == [100.0 + 2 * k + 2 for k in range(6)] + [113.0]
    assert frame.high.tolist() == [100.0 + 2 * k + 2 + 1 for k in range(6)] + [114.0]
    assert frame.low.tolist() == [100.0 + 2 * k + 1 - 1 for k in range(7)]
    assert frame.volume.tolist() == [10.0 * (2 * k + 2) + 10.0 * (2 * k + 3) for k in range(6)] + [
        140.0
    ]
    np.testing.assert_array_equal(frame.adj_close, frame.close)


def test_a_half_day_has_four_hours_the_last_one_half_long() -> None:
    handler, _ = serve(halves("2026-11-27", "14:30:00", 7))  # 14:30-17:30, closes at 18:00
    frame = provider(handler).fetch_intraday(
        AAPL, Interval.H1, date(2026, 11, 27), date(2026, 11, 27)
    )
    assert len(frame) == 4
    assert frame.time[-1] == utc("2026-11-27T17:30:00")
    assert frame.volume[-1] == 70.0


def test_an_hour_whose_second_half_is_inside_the_15_minutes_is_dropped() -> None:
    now = utc("2026-11-24T16:20:00")  # cut 16:04: the 15:30 hour ends at 16:30
    handler, _ = serve(halves("2026-11-24", "14:30:00", 3))  # 14:30, 15:00, 15:30
    frame = provider(handler, now=now).fetch_intraday(
        AAPL, Interval.H1, date(2026, 11, 24), date(2026, 11, 24)
    )
    assert frame.time.tolist() == [utc("2026-11-24T14:30:00")]


# ---------------------------------------------------------------- symbols


def test_supports_us_stocks_and_etfs_intraday_only() -> None:
    p = provider(serve()[0])
    assert p.supports_intraday(AAPL, Interval.MIN1)
    assert p.supports_intraday(AAPL, Interval.H1)
    assert not p.supports_intraday(SPX, Interval.MIN1)  # no indices
    assert not p.supports_intraday(TEVA, Interval.MIN1)  # no TASE
    assert not p.supports(AAPL)  # daily bars stay with Yahoo
    with pytest.raises(ProviderError):
        p.fetch_daily(AAPL, date(2026, 1, 1), date(2026, 1, 2))


def test_keys_are_required() -> None:
    with pytest.raises(ValueError, match="ALPACA_API_KEY_ID"):
        AlpacaProvider("", SECRET)


# ---------------------------------------------------------------- errors and the keys


def failing(status: int, body: object) -> Handler:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, json=body)

    return handler


@pytest.mark.parametrize(
    ("status", "message", "error", "expected"),
    [
        (401, "unauthorized.", ProviderError, "rejected the keys"),
        (403, "forbidden", ProviderError, "rejected the keys"),
        (403, "subscription does not permit querying recent SIP data", ProviderError, "15 minutes"),
        (422, "invalid timeframe", ProviderError, "HTTP 422: invalid timeframe"),
        (500, "internal", ProviderError, "HTTP 500"),
        (429, "too many requests", RateLimitedError, "rate limit"),
    ],
)
def test_http_errors_say_what_went_wrong(
    status: int, message: str, error: type[ProviderError], expected: str
) -> None:
    with pytest.raises(error, match=expected):
        provider(failing(status, {"message": message})).fetch_intraday(
            AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24)
        )


def test_a_429_retries_the_page_not_the_download() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx2.Response(
                200, json={"bars": [bar("2026-11-24T14:30:00")], "next_page_token": "p2"}
            )
        if len(seen) == 2:
            return httpx2.Response(429, json={"message": "too many requests"})
        return httpx2.Response(
            200, json={"bars": [bar("2026-11-24T14:31:00")], "next_page_token": None}
        )

    frame = provider(handler).fetch_intraday(
        AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24)
    )
    assert len(frame) == 2
    assert [r.url.params.get("page_token") for r in seen] == [None, "p2", "p2"]


def leaky(request: httpx2.Request) -> httpx2.Response:
    """A server that echoes the keys back: they must still never reach an error message."""
    echo = f"bad key {request.headers['APCA-API-KEY-ID']} {request.headers['APCA-API-SECRET-KEY']}"
    return httpx2.Response(400, json={"message": echo})


def network_down(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError(f"cannot reach {request.url}", request=request)


def not_json(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(200, text="<html>portal</html>")


def not_an_object(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(200, json=[1, 2])


@pytest.mark.parametrize(
    "handler",
    [
        leaky,
        network_down,
        not_json,
        not_an_object,
        failing(401, {"message": "unauthorized"}),
        failing(403, {"message": "forbidden"}),
        failing(429, {}),
        failing(500, "plain text"),
    ],
)
def test_the_keys_never_reach_an_error_or_a_log(
    handler: Handler, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    with pytest.raises(ProviderError) as info:
        provider(handler).fetch_intraday(
            AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 24)
        )
    texts = [str(info.value), repr(info.value), caplog.text]
    texts += [str(e) for e in (info.value.__cause__, info.value.__context__) if e is not None]
    for text in texts:
        assert KEY_ID not in text
        assert SECRET not in text


# ---------------------------------------------------------------- bars to the second


def trade(
    t: str, price: float, size: float = 100.0, codes: tuple[str, ...] = ("@",)
) -> dict[str, object]:
    return {"t": f"{t}Z", "x": "Q", "p": price, "s": size, "c": list(codes), "i": 1, "z": "C"}


def seconds_server(
    pages: list[list[dict[str, object]]], raw_volume: float, split_volume: float
) -> tuple[Handler, list[httpx2.Request]]:
    """Trades in ``pages`` (each request gets the pages' trades inside its ``start..end``, page by
    page); the daily bars that give the split factor."""
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        if request.url.path.endswith("/trades"):
            lo, hi = request.url.params["start"].rstrip("Z"), request.url.params["end"].rstrip("Z")
            mine = [
                kept
                for page in pages
                if (kept := [t for t in page if lo <= str(t["t"]).rstrip("Z") <= hi])
            ]
            i = int(request.url.params.get("page_token", "0"))
            body = mine[i] if mine else []
            token = str(i + 1) if i + 1 < len(mine) else None
            return httpx2.Response(200, json={"trades": body, "next_page_token": token})
        volume = raw_volume if request.url.params["adjustment"] == "raw" else split_volume
        day = [bar("2026-11-24T05:00:00", volume=volume)]
        return httpx2.Response(200, json={"bars": day, "next_page_token": None})

    return handler, seen


def test_seconds_are_built_from_pages_of_trades() -> None:
    now = utc("2026-11-24T15:30:00")  # cut 15:14
    handler, seen = seconds_server(
        [
            [trade("2026-11-24T14:29:59.5", 1.0), trade("2026-11-24T14:30:00.1", 100.0),
             trade("2026-11-24T14:30:00.9", 101.0)],
            [trade("2026-11-24T14:30:00.95", 99.5, 50), trade("2026-11-24T14:30:02.0", 100.2)],
        ],
        raw_volume=1000,
        split_volume=1000,
    )  # fmt: skip
    p = provider(handler, now=now)
    frame = p.fetch_seconds(AAPL, utc("2026-11-24T14:00:00"), utc("2026-11-24T21:00:00"))
    asked = [r for r in seen if r.url.path == "/v2/stocks/AAPL/trades"]
    assert {r.url.params["feed"] for r in asked} == {"sip"}
    # Five-minute slices, asked a few at once, up to the last whole second before the cut.
    assert len({r.url.params["start"] for r in asked}) == 15  # 14:00 to 15:13:59
    assert max(r.url.params["end"] for r in asked) == "2026-11-24T15:13:59.999999999Z"
    assert frame.time.tolist() == [utc("2026-11-24T14:30:00"), utc("2026-11-24T14:30:02")]
    assert frame.open.tolist() == [100.0, 100.2]
    assert frame.high.tolist() == [101.0, 100.2]
    assert frame.low.tolist() == [99.5, 100.2]
    assert frame.close.tolist() == [99.5, 100.2]  # the second spans the two pages
    assert frame.volume.tolist() == [250.0, 100.0]


def test_slices_asked_at_once_merge_in_time_order() -> None:
    times = [f"2026-11-24T15:{m:02d}:{sec:02d}.5" for m in range(0, 20, 3) for sec in (0, 59)]
    handler, _ = seconds_server(
        [[trade(t, 100.0 + i) for i, t in enumerate(times)]], raw_volume=1, split_volume=1
    )
    p = provider(handler, now=utc("2026-11-24T16:00:00"))
    frame = p.fetch_seconds(AAPL, utc("2026-11-24T15:00:00"), utc("2026-11-24T15:19:59"))
    assert frame.time.tolist() == [utc(t[:-2]) for t in times]  # four slices, one series
    assert frame.close.tolist() == [100.0 + i for i in range(len(times))]


def test_seconds_are_split_adjusted_once_per_day() -> None:
    handler, seen = seconds_server(
        [[trade("2026-11-24T15:00:00.1", 1200.0, 10)]], raw_volume=1_000, split_volume=10_000
    )
    p = provider(handler)
    frame = p.fetch_seconds(AAPL, utc("2026-11-24T15:00:00"), utc("2026-11-24T15:00:59"))
    assert frame.close.tolist() == [120.0]
    assert frame.volume.tolist() == [100.0]
    assert sorted(r.url.params.get("adjustment", "") for r in seen) == ["", "raw", "split"]
    p.fetch_seconds(AAPL, utc("2026-11-24T15:00:00"), utc("2026-11-24T15:00:59"))
    assert len(seen) == 4  # the day's factor is kept: only the trades are asked again


def quote(t: str, bid: float, ask: float) -> dict[str, object]:
    return {"t": f"{t}Z", "bx": "P", "bp": bid, "bs": 1, "ax": "Q", "ap": ask, "as": 1,
            "c": ["R"], "z": "C"}  # fmt: skip


def quote_server(rows: list[dict[str, object]]) -> tuple[Handler, list[httpx2.Request]]:
    """Serves the quotes from start to end (``sort=desc``: the newest ``limit`` of them)."""
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        params = request.url.params
        lo, hi = params["start"].rstrip("Z"), params["end"].rstrip("Z")
        mine = [q for q in rows if lo <= str(q["t"]).rstrip("Z") <= hi]
        if params.get("sort") == "desc":
            mine = mine[::-1][: int(params["limit"])]
        return httpx2.Response(200, json={"quotes": mine, "next_page_token": None})

    return handler, seen


SPREAD_QUOTES = [
    quote("2026-11-24T14:59:59.5", 99.99, 100.01),  # in force at 15:00: 2 c
    quote("2026-11-24T15:00:30", 99.98, 100.02),  # 4 c
    quote("2026-11-24T15:01:30", 99.99, 100.01),  # 2 c
]


def test_the_spread_starts_from_the_quote_in_force_and_runs_across_slices() -> None:
    handler, seen = quote_server(SPREAD_QUOTES)
    start = utc("2026-11-24T15:00:00")
    sums = provider(handler).fetch_spread(AAPL, start, start + 119)
    _, cents, bps = spread_bars(sums, 30)
    np.testing.assert_allclose(cents, [2.0, 4.0, 4.0, 2.0])
    np.testing.assert_allclose(bps, [2.0, 4.0, 4.0, 2.0], rtol=1e-3)
    asked = [r.url.params for r in seen if r.url.path == "/v2/stocks/AAPL/quotes"]
    [before] = [a for a in asked if a.get("sort") == "desc"]
    assert (before["start"], before["end"], before["limit"]) == (
        "2026-11-24T00:00:00Z", "2026-11-24T14:59:59.999999999Z", "1"
    )  # fmt: skip
    slices = sorted((a["start"], a["end"]) for a in asked if "sort" not in a)
    assert slices == [
        ("2026-11-24T15:00:00Z", "2026-11-24T15:00:59.999999999Z"),
        ("2026-11-24T15:01:00Z", "2026-11-24T15:01:59.999999999Z"),
    ]
    assert {a["feed"] for a in asked} == {"sip"}


def test_the_spread_stops_at_the_cut() -> None:
    handler, _ = quote_server(SPREAD_QUOTES)
    start = utc("2026-11-24T15:00:00")
    p = provider(handler, now=utc("2026-11-24T15:17:30"))  # cut 15:01:30
    sums = p.fetch_spread(AAPL, start, start + 119)
    assert int(sums.second[-1]) == utc("2026-11-24T15:01:29")
    np.testing.assert_allclose(spread_bars(sums, 30)[1], [2.0, 4.0, 4.0])


def test_a_sample_pays_the_price_setting_trades_against_the_quote_in_force() -> None:
    quotes, seen = quote_server(SPREAD_QUOTES)
    trades = [
        trade("2026-11-24T15:00:01", 100.01),  # 2|100.01 - 100.00| = 2 c
        trade("2026-11-24T15:00:02", 100.05, 40, ("@", "I")),  # an odd lot sets no price
        trade("2026-11-24T15:00:20", 100.00),  # after the span
    ]

    def handler(request: httpx2.Request) -> httpx2.Response:
        if not request.url.path.endswith("/trades"):
            return quotes(request)
        seen.append(request)
        lo, hi = request.url.params["start"].rstrip("Z"), request.url.params["end"].rstrip("Z")
        mine = [t for t in trades if lo <= str(t["t"]).rstrip("Z") <= hi]
        return httpx2.Response(200, json={"trades": mine, "next_page_token": None})

    at = utc("2026-11-24T15:00:00")
    sample = provider(handler).spread_sample(AAPL, at, 10)
    np.testing.assert_allclose(sample.paid, [0.02], atol=1e-12)
    np.testing.assert_allclose(spread_bars(sample.sums, 10)[1], [2.0])
    assert sample.rows == 1  # the quote in force; none inside the span
    assert len(seen) == 3
    unquoted = provider(quote_server([])[0]).spread_sample(AAPL, at, 10)
    assert unquoted.rows == 0


def test_the_order_flow_of_a_chunk_from_the_quote_in_force() -> None:
    """E10: three background calls (the quote in force, the quotes, the trades); the tick test
    starts from the state given and its state after comes back. The sums are in shares of their
    day, and the day's split factor is the one the seconds use."""
    quotes, seen = quote_server(SPREAD_QUOTES)  # 99.99 / 100.01 until 15:00:30, then 99.98 / 100.02
    trades = [
        trade("2026-11-24T15:00:01", 100.01, 300),  # at the ask: a buy
        trade("2026-11-24T15:00:02", 99.99, 200),  # at the bid: a sell
        trade("2026-11-24T15:00:03", 100.00, 50),  # the midpoint, an uptick from 99.99: a buy
        trade("2026-11-24T15:00:04", 100.02, 40, ("@", "I")),  # an odd lot: unclassified
        trade("2026-11-24T15:01:00", 100.00, 10),  # the next minute: the midpoint, a zero tick
        trade("2026-11-24T15:05:00", 100.02, 999),  # after the chunk
    ]

    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/quotes"):
            return quotes(request)
        seen.append(request)
        params = request.url.params
        if request.url.path.endswith("/bars"):  # the day's factor: a 4:1 split since
            day = [
                bar("2026-11-24T05:00:00", volume=1_000 if params["adjustment"] == "raw" else 4_000)
            ]
            return httpx2.Response(200, json={"bars": day, "next_page_token": None})
        lo, hi = params["start"].rstrip("Z"), params["end"].rstrip("Z")
        mine = [t for t in trades if lo <= str(t["t"]).rstrip("Z") <= hi]
        return httpx2.Response(200, json={"trades": mine, "next_page_token": None})

    start = utc("2026-11-24T15:00:00")
    p = provider(handler)
    sums, carry = p.fetch_flow(AAPL, start, start + 299, Carry())
    assert sums.minute.tolist() == [start, start + 60]
    assert sums.buy.tolist() == [350, 10]  # shares of their day: the service applies the factor
    assert sums.sell.tolist() == [200, 0]
    assert sums.other.tolist() == [40, 0]
    assert carry == Carry(100.00, 1)  # at the day's own prices: the next chunk compares with it
    kinds = [r.url.path.rsplit("/", 1)[-1] for r in seen]
    assert sorted(kinds) == ["quotes", "quotes", "trades"]
    assert p.day_factors(AAPL, np.array([start // 86_400])).tolist() == [4.0]
    assert {r.url.host for r in seen} == {"data.alpaca.markets"}
    # The state carried in decides a first trade at the midpoint.
    first, _ = provider(handler).fetch_flow(AAPL, start + 60, start + 119, Carry(100.05, 1))
    assert (first.buy.tolist(), first.sell.tolist()) == ([0], [10])  # a downtick from 100.05


def test_background_calls_wait_while_the_chart_loads() -> None:
    entered, release = threading.Event(), threading.Event()
    order: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/quotes"):
            order.append("background")
            return httpx2.Response(200, json={"quotes": []})
        order.append("chart")
        entered.set()
        release.wait(5)
        return httpx2.Response(200, json={"bars": [], "next_page_token": None})

    p = provider(handler)
    day = date(2026, 11, 24)
    chart = threading.Thread(target=p.fetch_intraday, args=(AAPL, Interval.MIN1, day, day))
    chart.start()
    assert entered.wait(5)
    background = threading.Thread(
        target=p.quote_before, args=(AAPL, utc("2026-11-24T15:00:00")), kwargs={"background": True}
    )
    background.start()
    background.join(0.2)
    assert background.is_alive()
    assert order == ["chart"]
    release.set()
    chart.join(5)
    background.join(5)
    assert order == ["chart", "background"]


def test_bars_asked_in_the_background_wait_for_the_chart_and_hold_nothing_back() -> None:
    """The backfill queue (E1): its bars are background calls, on the thread that says so."""
    entered, release = threading.Event(), threading.Event()
    order: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        chart = request.url.params["timeframe"] == "1Min"
        order.append("chart" if chart else "queue")
        if chart:
            entered.set()
            release.wait(5)
        return httpx2.Response(200, json={"bars": [], "next_page_token": None})

    p = provider(handler)
    day = date(2026, 11, 24)

    def queue() -> None:
        with p.background():
            p.fetch_intraday(AAPL, Interval.MIN5, day, day)
            loading.append(p._loading)  # pyright: ignore[reportPrivateUsage]
        p.fetch_intraday(AAPL, Interval.MIN5, day, day)  # outside the block: a chart's load

    loading: list[int] = []
    chart = threading.Thread(target=p.fetch_intraday, args=(AAPL, Interval.MIN1, day, day))
    chart.start()
    assert entered.wait(5)
    worker = threading.Thread(target=queue)
    worker.start()
    worker.join(0.2)
    assert worker.is_alive()
    assert order == ["chart"]
    release.set()
    chart.join(5)
    worker.join(5)
    assert order == ["chart", "queue", "queue"]
    assert loading == [0]  # it never counted as a chart's load


def test_1s_is_served_for_us_stocks_only() -> None:
    p = provider(serve()[0])
    assert isinstance(p, SpreadSource)  # the spread pane finds Alpaca by these methods
    assert p.supports_intraday(AAPL, Interval.SEC1)
    assert not p.supports_intraday(SPX, Interval.SEC1)


# ---------------------------------------------------------------- extended hours


def test_extended_hours_keep_the_new_york_day_of_a_session() -> None:
    # 04:00, 09:30 and 19:59 New York on a session day; 20:00 New York; Thanksgiving.
    times = ["2026-11-24T09:00:00", "2026-11-24T14:30:00", "2026-11-25T00:59:00",
             "2026-11-25T01:00:00", "2026-11-26T15:00:00"]  # fmt: skip
    handler, _ = serve([bar(t) for t in times])
    frame = provider(handler).fetch_extended(
        AAPL, Interval.MIN1, date(2026, 11, 24), date(2026, 11, 26)
    )
    assert frame.time.tolist() == [utc(t) for t in times[:3]]


def test_extended_hours_come_as_minutes_only() -> None:
    with pytest.raises(ProviderError, match="1m and 5m"):
        provider(serve()[0]).fetch_extended(
            AAPL, Interval.H1, date(2026, 11, 24), date(2026, 11, 24)
        )


@pytest.mark.parametrize("wrapped", [False, True])
def test_the_snapshot_gives_each_symbols_latest_iex_trade_in_one_call(wrapped: bool) -> None:
    seen: list[httpx2.Request] = []
    last = {"t": "2026-11-24T15:00:01.5Z", "p": 190.5, "s": 100, "c": ["@"], "z": "C"}
    body = {"AAPL": {"latestTrade": last, "minuteBar": {}}, "BRK.B": {"latestTrade": None}}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json={"snapshots": body} if wrapped else body)

    p = provider(handler)
    assert p.latest_trades(["AAPL", "BRK.B"]) == {"AAPL": last}  # BRK.B has not traded
    assert seen[0].url.path == "/v2/stocks/snapshots"
    assert dict(seen[0].url.params) == {"symbols": "AAPL,BRK.B", "feed": "iex"}
    assert p.latest_trades([]) == {}
    assert len(seen) == 1


# ---------------------------------------------------------------- auctions (E7)


def test_the_auctions_of_a_span_are_paged_and_read_at_the_listing_exchange() -> None:
    day1 = {"d": "2026-11-24", "o": [{"x": "N", "p": 500.0, "s": 900, "c": ["O"]}],
            "c": [{"x": "N", "p": 501.0, "s": 4000, "c": ["6"]},
                  {"x": "N", "p": 501.2, "s": 0, "c": ["M"]}]}  # fmt: skip
    day2 = {"d": "2026-11-25", "o": [{"x": "P", "p": 1.0, "s": 1, "c": ["O"]}], "c": []}
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        if len(seen) == 1:
            return httpx2.Response(
                200, json={"auctions": {"BRK.B": [day1]}, "next_page_token": "n"}
            )
        return httpx2.Response(200, json={"auctions": {"BRK.B": [day2]}, "next_page_token": None})

    days = provider(handler).auctions(BRKB, date(2026, 11, 24), date(2026, 11, 25))
    assert seen[0].url.path == "/v2/stocks/auctions"
    params = seen[0].url.params
    assert (params["symbols"], params["feed"]) == ("BRK.B", "sip")
    assert (params["start"], params["end"]) == ("2026-11-24", "2026-11-25")
    assert "page_token" in seen[1].url.params  # the next page asked
    assert [d.day for d in days] == [20781, 20782]  # days since 1970-01-01
    assert (days[0].open_price, days[0].open_size, days[0].close_price) == (500.0, 900.0, 501.2)
    assert np.isnan([days[1].open_price, days[1].close_price]).all()  # only another venue's


def test_a_span_without_auctions_is_empty_and_an_unknown_exchange_is_refused() -> None:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"auctions": {}, "next_page_token": None})

    assert provider(handler).auctions(AAPL, date(2016, 1, 4), date(2016, 12, 30)) == []
    with pytest.raises(ProviderError, match="no auctions"):
        provider(handler).auctions(SPX, date(2016, 1, 4), date(2016, 12, 30))


# ---------------------------------------------------------------- the prices around a halt (E8)


def test_the_prices_around_a_halt_skip_odd_lots_and_ask_from_the_halts_own_second() -> None:
    seen: list[httpx2.Request] = []
    odd = {"t": "2026-11-24T15:03:26.9Z", "p": 99.0, "s": 5, "c": ["@", "I"], "z": "C"}
    last = {"t": "2026-11-24T15:03:20.1Z", "p": 100.0, "s": 100, "c": ["@"], "z": "C"}
    first = {"t": "2026-11-24T15:08:30.5Z", "p": 90.0, "s": 300, "c": ["@"], "z": "C"}

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        rows = [odd, last] if request.url.params.get("sort") == "desc" else [first]
        return httpx2.Response(200, json={"trades": rows, "next_page_token": None})

    start = 1_795_532_607.25  # 2026-11-24T15:03:27.25Z
    end = 1_795_532_910.5
    assert provider(handler).halt_prices(AAPL, start, end) == (100.0, 90.0)
    before, after = (r.url.params for r in seen)
    assert seen[0].url.path == "/v2/stocks/AAPL/trades"
    assert (before["start"], before["end"]) == (
        "2026-11-24T00:00:00Z",
        "2026-11-24T15:03:27.999999999Z",  # no trade prints during the halt: its second is safe
    )
    assert (before["sort"], before["feed"], after["feed"]) == ("desc", "sip", "sip")
    assert (after["start"], after["end"]) == (
        "2026-11-24T15:08:30Z",
        "2026-11-24T23:59:59.999999999Z",
    )


def test_a_halt_with_no_trade_after_it_has_no_price_there() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        rows = [{"t": "2026-11-24T20:59:00Z", "p": 50.0, "s": 100, "c": ["@"], "z": "C"}]
        found = rows if request.url.params.get("sort") == "desc" else []
        return httpx2.Response(200, json={"trades": found, "next_page_token": None})

    before, after = provider(handler).halt_prices(AAPL, 1_795_550_400.0, 1_795_550_700.0)
    assert (before, math.isnan(after)) == (50.0, True)


# ---------------------------------------------------------------- news (E9)


def test_the_news_of_several_symbols_are_paged_oldest_first() -> None:
    item = {"id": 7, "headline": "Berkshire buys", "created_at": "2026-11-24T15:00:00Z",
            "updated_at": "2026-11-24T15:00:00Z", "url": "https://x/7",
            "symbols": ["BRK.B", "AAPL"], "source": "benzinga"}  # fmt: skip
    pages = [[item], [{**item, "id": 8, "symbols": []}]]
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        token = "n" if len(seen) < len(pages) else None
        return httpx2.Response(200, json={"news": pages[len(seen) - 1], "next_page_token": token})

    first, last = utc("2026-11-24T00:00:00"), utc("2026-11-25T00:00:00")
    found = provider(handler).news([AAPL, BRKB], first, last)
    assert seen[1].url.params["page_token"] == "n"  # noqa: S105 - a page token, no secret
    assert seen[0].url.path == "/v1beta1/news"
    params = seen[0].url.params
    assert (params["symbols"], params["sort"], params["limit"]) == ("AAPL,BRK.B", "asc", "50")
    assert (params["start"], params["end"]) == ("2026-11-24T00:00:00Z", "2026-11-25T00:00:00Z")
    assert [(h.id, h.symbols) for h in found] == [(7, ("BRK-B", "AAPL")), (8, ())]
    assert found[0].time == utc("2026-11-24T15:00:00")


def test_a_news_page_without_a_list_is_refused() -> None:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"news": {"id": 1}, "next_page_token": None})

    with pytest.raises(ProviderError, match="news"):
        provider(handler).news([AAPL], 0, 100)


def test_trade_pages_are_read_only_as_far_as_the_caller_reads_them() -> None:
    """AG3's scan: a page a request, SIP's, in the background; the next page is asked only when
    the caller reads on."""
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        i = int(request.url.params.get("page_token", "0"))
        rows = [{"t": f"2026-11-24T15:00:0{i}.5Z", "p": 100.0 + i, "s": 10, "c": ["@"], "z": "C"}]
        return httpx2.Response(200, json={"trades": rows, "next_page_token": str(i + 1)})

    pages = provider(handler).trade_pages(
        AAPL, utc("2026-11-24T15:00:00"), utc("2026-11-24T15:59:59")
    )
    first = next(pages)
    assert (first.price.tolist(), len(seen)) == ([100.0], 1)
    assert next(pages).price.tolist() == [101.0]
    assert len(seen) == 2  # never more than read
    assert seen[0].url.path.endswith("/v2/stocks/AAPL/trades")
    assert seen[0].url.params["feed"] == "sip"
    assert seen[1].url.params["page_token"] == "1"  # noqa: S105 (a page token, not a password)


def test_the_reconciliation_tape_asks_nothing_of_a_symbol_alpaca_does_not_serve() -> None:
    tape = AlpacaTape(cast(AlpacaProvider, object()))  # any call would fail
    synthetic = AAPL.model_copy(update={"symbol": "SYN:X", "type": "synthetic"})
    days = np.array([20000, 20001], dtype=np.int64)
    assert tape.quote(synthetic, 1_700_000_000) is None
    assert list(tape.trades(synthetic, 0, 1)) == []
    assert tape.splits(synthetic, days).tolist() == [1.0, 1.0]
