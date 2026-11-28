"""Alpaca's market data: intraday bars from the consolidated tape (SIP). Data only.

CLAUDE.md section 10 and ADR 0040: only ``https://data.alpaca.markets``, plain HTTP with the keys in
two headers (the official SDK ships trading clients and is not used). ADR 0042 is this provider.

Every request asks ``feed=sip`` (all US venues; IEX, one venue, is never stored) and
``adjustment=split``: prices divided and volume multiplied by the later split factors, the ChartLab
convention. ``adj_close == close``: dividends come later from the daily factors.

What ``scripts/alpaca-probe.ps1`` measured (2026-11-28), and what follows from it:

* A bar carries its start time :math:`t`, and ``end`` keeps the bars that *start* by it.
* The free plan refuses SIP data of the last 15 minutes (HTTP 403). Every request ends at the cut
  :math:`t_{cut} = now - 16\\,min` and only bars that ended by it are kept,
  :math:`\\min(t + \\Delta, close) \\le t_{cut}`, so a still-forming bar is never returned.
* Responses include the extended hours (04:00-20:00 New York). Only the regular session is kept,
  :math:`open \\le t < close` by the NYSE calendar, whose half days close at 13:00.
* ``1Hour`` bars start on the clock hour (09:00-10:00 holds half an hour of pre-market), so ``1h``
  is built from ``30Min`` bars in hour blocks counted from the session's open,
  :math:`k = \\lfloor (t - open) / 3600 \\rfloor`; the session's last block may be half an hour
  long (15:30-16:00), as Yahoo's.
* Pages hold at most 10,000 bars and are linked by ``next_page_token``; a 429 retries that page.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

import httpx2
import numpy as np

from app.data.providers.base import ProviderError, RateLimitedError
from app.data.ratelimit import TokenBucket, retry_with_backoff
from app.data.resample import aggregate
from app.data.trading_calendar import calendar_for, nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, IntArray, Interval, date_to_ts
from app.models.symbols import SymbolInfo

BASE_URL = "https://data.alpaca.markets"
HISTORY_START = date(2016, 1, 1)
"""Oldest SIP bars ChartLab asks for (Alpaca's history starts in 2016)."""
SIP_DELAY_S = 16 * 60
"""The free plan's 15 minutes, plus a minute against clock skew."""
PAGE_LIMIT = 10_000
TIMEFRAMES: dict[Interval, tuple[str, int]] = {
    Interval.MIN1: ("1Min", 60),
    Interval.MIN5: ("5Min", 300),
    Interval.H1: ("30Min", 1800),  # 1Hour bars start on the clock hour: 1h is built from 30Min
}
FIRST_DAYS: dict[Interval, int | None] = {Interval.MIN1: 60, Interval.MIN5: 365, Interval.H1: None}
"""Days downloaded on a series' first request (None: everything since HISTORY_START). Older
bars load on demand, chunk by chunk (``app.data.bar_service``)."""
HTTP_TOO_MANY_REQUESTS = 429
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403


def first_start(base: Interval, today: date) -> date:
    """Oldest session date of a series' first download."""
    days = FIRST_DAYS[base]
    return HISTORY_START if days is None else max(HISTORY_START, today - timedelta(days=days))


def frame_from_bars(rows: list[dict[str, Any]]) -> BarFrame:
    """Alpaca bar objects (``t, o, h, l, c, v``) as a frame, times in UTC epoch seconds."""
    if not rows:
        return BarFrame.empty()
    # "2026-11-24T14:30:00Z": seconds precision; numpy parses it without the zone letter.
    stamps = np.array([str(row["t"])[:19] for row in rows], dtype="datetime64[s]")

    def column(name: str) -> np.ndarray[Any, np.dtype[np.float64]]:
        return np.array([float(row[name]) for row in rows], dtype=np.float64)

    close = column("c")
    return BarFrame(
        time=stamps.astype(np.int64),
        open=column("o"),
        high=column("h"),
        low=column("l"),
        close=close,
        adj_close=close.copy(),
        volume=column("v"),
    )


def regular_hours(frame: BarFrame, step: int, cut: float) -> tuple[BarFrame, IntArray]:
    """The bars inside a NYSE regular session that ended by ``cut``, with each bar's session open.

    A bar at :math:`t` of length :math:`\\Delta` is kept when :math:`open \\le t < close` and
    :math:`\\min(t + \\Delta, close) \\le cut`.
    """
    days, opens, closes = nyse_hours()
    i = np.searchsorted(days, frame.time // SECONDS_PER_DAY)
    i = np.minimum(i, len(days) - 1)
    known = days[i] == frame.time // SECONDS_PER_DAY  # bar times are on their UTC session date
    o, c = opens[i], closes[i]
    keep = known & (frame.time >= o) & (frame.time < c) & (np.minimum(frame.time + step, c) <= cut)
    return frame.take(keep), o[keep]


def hours_from_halves(frame: BarFrame, opens: IntArray, cut: float) -> BarFrame:
    """1h bars from regular-session 30-minute bars, in hour blocks from each session's open.

    A block's time is :math:`open + 3600 k`; a block that has not ended by ``cut`` is dropped
    (its second half is still inside the 15 minutes).
    """
    if len(frame) == 0:
        return frame
    start = opens + (frame.time - opens) // 3600 * 3600
    merged = aggregate(frame, start)  # frame is sorted, so each block is one run of `start`
    times = np.unique(start)
    days, _, closes = nyse_hours()
    close = closes[np.searchsorted(days, times // SECONDS_PER_DAY)]
    hours = BarFrame(
        times, merged.open, merged.high, merged.low, merged.close, merged.adj_close, merged.volume
    )
    return hours.take(np.minimum(times + 3600, close) <= cut)


class AlpacaProvider:
    """SIP bars for US stocks and ETFs: ``1m`` and ``5m`` as served, ``1h`` from ``30Min``.

    Daily bars stay with Yahoo (decades of history; Alpaca starts in 2016).
    """

    id = "alpaca"

    def __init__(
        self,
        key_id: str,
        secret_key: str,
        *,
        client: httpx2.Client | None = None,
        bucket: TokenBucket | None = None,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not key_id or not secret_key:
            raise ValueError("AlpacaProvider needs ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY")
        self._secrets = (key_id, secret_key)
        self._client = client or httpx2.Client(base_url=BASE_URL, timeout=30.0)
        self._headers = {
            "APCA-API-KEY-ID": key_id,
            "APCA-API-SECRET-KEY": secret_key,
            "Accept": "application/json",
        }
        # The free plan allows 200 calls a minute; stay just under it.
        self._bucket = bucket or TokenBucket(rate=190 / 60, capacity=10)
        self._clock = clock
        self._sleep = sleep

    def supports(self, symbol: SymbolInfo) -> bool:
        return False  # no daily bars from Alpaca

    def fetch_daily(self, symbol: SymbolInfo, start: date, end: date) -> BarFrame:
        raise ProviderError("ChartLab takes daily bars from Yahoo, not Alpaca")

    def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
        return (
            base in TIMEFRAMES
            and symbol.type in {"stock", "etf"}
            and calendar_for(symbol) == "nyse"
        )

    def fetch_intraday(
        self, symbol: SymbolInfo, base: Interval, start: date, end: date
    ) -> BarFrame:
        timeframe, step = TIMEFRAMES[base]
        cut = self._clock() - SIP_DELAY_S
        first = date_to_ts(max(start, HISTORY_START))
        last = min(date_to_ts(end) + SECONDS_PER_DAY - 1, int(cut))
        if last < first:
            return BarFrame.empty()
        params = {
            "timeframe": timeframe,
            "start": _rfc3339(first),
            "end": _rfc3339(last),
            "limit": str(PAGE_LIMIT),
            "adjustment": "split",
            "feed": "sip",
        }
        path = f"/v2/stocks/{quote(symbol.symbol.replace('-', '.'), safe='.')}/bars"
        rows: list[dict[str, Any]] = []
        while True:
            payload = retry_with_backoff(
                lambda p=dict(params): self._get(path, p),
                retry_on=(RateLimitedError,),
                attempts=4,
                sleep=self._sleep,
            )
            rows += payload.get("bars") or []
            token = payload.get("next_page_token")
            if not token:
                break
            params["page_token"] = str(token)
        frame, opens = regular_hours(frame_from_bars(rows), step, cut)
        return hours_from_halves(frame, opens, cut) if base is Interval.H1 else frame

    def _get(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        self._bucket.acquire()
        try:
            response = self._client.get(path, params=params, headers=self._headers)
        except httpx2.HTTPError as exc:
            raise ProviderError(self._scrub(f"Alpaca request failed: {exc}")) from None
        if response.status_code == HTTP_TOO_MANY_REQUESTS:
            raise RateLimitedError("Alpaca rate limit (200 calls a minute on the free plan)")
        if response.is_error:
            raise ProviderError(self._scrub(error_text(response)))
        try:
            payload: Any = response.json()
        except ValueError:
            raise ProviderError("Alpaca returned a body that is not JSON") from None
        if not isinstance(payload, dict):
            raise ProviderError("Unexpected Alpaca response (not a JSON object)")
        return payload  # pyright: ignore[reportUnknownVariableType]

    def _scrub(self, text: str) -> str:
        """``text`` without the keys (they are never meant to be in it; this makes sure)."""
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text


def _rfc3339(ts: int) -> str:
    return f"{np.datetime64(ts, 's')}Z"


def error_text(response: httpx2.Response) -> str:
    """What to tell the user about an HTTP error: a rejected key, the 15-minute rule, or other."""
    try:
        body: Any = response.json()
        message = str(body.get("message", "")) if isinstance(body, dict) else ""  # pyright: ignore[reportUnknownMemberType, reportUnknownArgumentType]
    except ValueError:
        message = response.text[:200]
    status = response.status_code
    if status == HTTP_FORBIDDEN and "recent" in message.lower():
        return f"Alpaca refused SIP data of the last 15 minutes (free plan): {message}"
    if status in {HTTP_UNAUTHORIZED, HTTP_FORBIDDEN}:
        return (
            "Alpaca rejected the keys (check ALPACA_API_KEY_ID and ALPACA_API_SECRET_KEY in .env)"
        )
    return f"Alpaca returned HTTP {status}: {message}"
