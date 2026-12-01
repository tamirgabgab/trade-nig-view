"""Recording the trading halts of the universe's US stocks and ETFs (E8, ADR 0076).

**One connection of its own** to Alpaca's stream of trading statuses (``STATUS_URL``: the delayed
SIP feed, 15 minutes late on the free plan; a second connection to the IEX feed of the live
prices would be refused with 406) subscribes the statuses of every US stock and ETF in the
universe; if the plan refuses that many symbols (405), every symbol's (``*``), of which the
universe's are kept. Each halt and resumption is recorded as it comes (``HaltCache``), at the
SIP's time. There is no history: what is recorded is what the backtester knows.

**The prices around a halt**: once a halt ended the SIP delay ago, the last trade before it and
the first after it are asked of Alpaca's trades (two background calls), which the backtester fills
at (``app.data.halts``).

It runs while the app runs with Alpaca's keys (not with ``OFFLINE=1``), reconnects with a doubling
delay, waits while another program holds the connection (406), and ends on a wrong key. The keys
travel only in the login frame: never logged, never shown (``_scrub``).
"""

from __future__ import annotations

import json
import logging
import random
import threading
import time
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from typing import Literal, Protocol

from websockets.sync.client import connect

from app.data.cache.halt_cache import HaltCache
from app.data.halts import change
from app.data.providers.alpaca import SIP_DELAY_S
from app.data.providers.alpaca_stream import (
    AUTH_FAILED,
    CONNECTION_LIMIT,
    OPEN_TIMEOUT_S,
    SYMBOL_LIMIT,
    WS_LOGGER,
    Connect,
    Connection,
    StreamError,
    alpaca_symbol,
    login,
    messages,
    raise_errors,
)
from app.data.providers.base import ProviderError
from app.models.symbols import SymbolInfo

logger = logging.getLogger(__name__)

STATUS_URL = "wss://stream.data.alpaca.markets/v2/delayed_sip"
DELAY_S = 15 * 60
"""How late ``STATUS_URL``'s statuses come (0 on a live feed): the badge says so."""
RECV_S = 1.0
PRICE_S = 60.0
"""How often the halts ended the SIP delay ago are priced."""
FIRST_RETRY_S, LAST_RETRY_S, HELD_RETRY_S = 1.0, 60.0, 60.0

State = Literal["connecting", "live", "error"]


class HaltPrices(Protocol):
    """The trades around a halt (``AlpacaProvider.halt_prices``)."""

    def halt_prices(self, symbol: SymbolInfo, start: float, end: float) -> tuple[float, float]: ...


def open_statuses() -> AbstractContextManager[Connection]:
    return connect(STATUS_URL, open_timeout=OPEN_TIMEOUT_S, logger=WS_LOGGER)


def subscribe_statuses(symbols: Sequence[str]) -> str:
    return json.dumps({"action": "subscribe", "statuses": sorted(symbols)})


class HaltFeed:
    def __init__(
        self,
        key: str,
        secret: str,
        cache: HaltCache,
        symbols: Sequence[SymbolInfo],
        prices: HaltPrices | None,
        *,
        connect: Connect = open_statuses,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._key, self._secret = key, secret
        self._cache = cache
        self._infos = {i.symbol: i for i in symbols}
        self._names = {alpaca_symbol(i.symbol): i.symbol for i in symbols}
        self._prices = prices
        self._connect = connect
        self._clock = clock
        self._retry_s = FIRST_RETRY_S
        self._said = ""
        #: (connecting | live | error, why): read by ``GET /api/halts``.
        self.status: tuple[State, str] = ("connecting", "")
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="halts")

    def start(self) -> None:
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout)

    def _scrub(self, text: str) -> str:
        return text.replace(self._key, "***").replace(self._secret, "***")

    def _run(self) -> None:
        while not self._stop.is_set():
            held = False
            try:
                with self._connect() as conn:
                    self._session(conn)
                return  # stopped
            except StreamError as exc:
                if exc.code == AUTH_FAILED:
                    self.status = ("error", "Alpaca rejected the keys (check them in .env)")
                    return
                held = exc.code == CONNECTION_LIMIT
                detail = (
                    "Another program holds Alpaca's status stream with these keys"
                    " (a second ChartLab?); trying again"
                    if held
                    else str(exc)
                )
            except Exception as exc:  # the network, a closed socket: the recorder outlives it
                detail = f"{type(exc).__name__}: {exc}"
            detail = self._scrub(detail)  # whatever the text is, never the keys
            logger.warning("Alpaca's status stream stopped: %s", detail)
            self.status = ("error" if held else "connecting", detail)
            wait = HELD_RETRY_S if held else self._retry_s * random.uniform(0.5, 1.0)  # noqa: S311
            self._retry_s = min(2 * self._retry_s, LAST_RETRY_S)
            if self._stop.wait(wait):
                return

    def _session(self, conn: Connection) -> None:
        """One connection's life: record what comes, price what has ended. Returns once stopped;
        raises when the connection fails."""
        login(conn, self._key, self._secret)
        self._retry_s = FIRST_RETRY_S
        conn.send(subscribe_statuses(list(self._names)))
        self.status = ("live", "")
        every = False
        priced = None
        while not self._stop.is_set():
            if priced is None or self._clock() - priced >= PRICE_S:
                priced = self._clock()
                self._price()
            try:
                frame = messages(conn.recv(RECV_S))
            except TimeoutError:
                continue
            raise_errors(frame, ignore=frozenset({SYMBOL_LIMIT}))
            if not every and any(m.get("code") == SYMBOL_LIMIT for m in frame):
                every = True  # the plan refuses the list: every symbol's, the universe's kept
                logger.info("Alpaca refused the statuses of so many symbols: asking for all")
                conn.send(subscribe_statuses(["*"]))
            for c in filter(None, map(change, frame)):  # the halts and resumptions
                symbol = self._names.get(c.symbol)
                if symbol is None:
                    continue
                if c.halted:
                    self._cache.begin(symbol, c.time, c.kind, c.reason)
                else:
                    self._cache.resume(symbol, c.time)

    def _price(self) -> None:
        """The prices around each halt that ended the SIP delay ago (until a call fails)."""
        if self._prices is None:
            return
        for symbol, start, end in self._cache.unpriced(self._clock() - SIP_DELAY_S):
            info = self._infos.get(symbol)
            try:
                found = (
                    self._prices.halt_prices(info, start, end)
                    if info is not None
                    else (float("nan"),) * 2
                )
            except ProviderError as exc:
                if str(exc) != self._said:  # once per cause, not every minute
                    self._said = str(exc)
                    logger.warning("The prices around %s's halt failed: %s", symbol, exc)
                return
            self._said = ""
            self._cache.price(symbol, start, *found)
