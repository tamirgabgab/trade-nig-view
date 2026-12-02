"""Alpaca's live trade stream on IEX (A3, ADR 0060): the protocol, nothing kept.

CLAUDE.md section 10 and ADR 0040: only ``wss://stream.data.alpaca.markets``, market data only, no
SDK. The frames below were recorded on the user's machine (``scripts/alpaca_stream_probe.py``,
2026-11-30, a paper account on Basic):

- on connect ``[{"T":"success","msg":"connected"}]``;
- ``{"action":"auth","key":...,"secret":...}`` answers ``[{"T":"success","msg":"authenticated"}]``
  or ``[{"T":"error","code":402,"msg":"auth failed"}]``. **The keys travel in this frame's body**:
  it is never logged (the library's own logger is kept above DEBUG, where it would print every
  frame) and an error never quotes it;
- ``{"action":"subscribe","trades":[...]}`` answers ``[{"T":"subscription","trades":[...],...}]``;
  the 31st symbol on Basic answers error 405 and the connection stays open;
- a second connection to the same feed answers error 406 (the first one lives on);
- a trade is ``{"T":"t","S":"AAPL","p":..,"s":..,"t":"<RFC 3339, ns>","c":[...],"z":"C",...}``.

IEX is one venue (about 5% of the consolidated volume): its trades move a live price and are
never stored. A trade sets the price only if every one of its conditions allows it, by the same
:data:`~app.data.seconds.RULES` that build the bars to the second.

Crypto (E5) has a stream of its own, ``/v1beta3/crypto/us``, beside the IEX one (the crypto probe,
2026-12-02: both authenticate with the same keys, and IEX works on after it). Its symbols are
Alpaca's ``BTC/USD``; a quote is ``{"T":"q","S":"BTC/USD","bp":..,"bs":..,"ap":..,"as":..,"t":..}``,
about six a second on BTC against a trade a minute, so a coin's live price is the midpoint of its
latest two-sided, uncrossed quote, :math:`(a + b) / 2`.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any, Protocol, cast

import numpy as np
from websockets.sync.client import connect

from app.data.providers.base import ProviderError
from app.data.seconds import NS, RULES, UNSEEN

STREAM_URL = "wss://stream.data.alpaca.markets/v2/iex"
CRYPTO_STREAM_URL = "wss://stream.data.alpaca.markets/v1beta3/crypto/us"
CAP = 30
"""Symbols one connection may subscribe on the free plan (the 31st answers 405)."""
AUTH_FAILED = 402
SYMBOL_LIMIT = 405
CONNECTION_LIMIT = 406
OPEN_TIMEOUT_S = 15.0
REPLY_TIMEOUT_S = 10.0

# websockets logs every frame at DEBUG, the auth frame with its keys included: its logger here
# never reaches DEBUG, whatever LOG_LEVEL says.
WS_LOGGER = logging.getLogger("app.alpaca_stream.websocket")
WS_LOGGER.setLevel(logging.WARNING)


class Connection(Protocol):
    """What the stream needs of a websocket (``websockets.sync``'s connection)."""

    def recv(self, timeout: float | None = None) -> str | bytes: ...

    def send(self, message: str) -> None: ...


Connect = Callable[[], AbstractContextManager[Connection]]


def open_iex() -> AbstractContextManager[Connection]:
    return connect(STREAM_URL, open_timeout=OPEN_TIMEOUT_S, logger=WS_LOGGER)


def open_crypto() -> AbstractContextManager[Connection]:
    return connect(CRYPTO_STREAM_URL, open_timeout=OPEN_TIMEOUT_S, logger=WS_LOGGER)


class StreamError(ProviderError):
    """Alpaca refused something on the stream; ``code`` is its error code."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(f"Alpaca's stream answered {code}: {message}")
        self.code = code


@dataclass(frozen=True, slots=True)
class Trade:
    symbol: str  # Alpaca's spelling (BRK.B)
    time: float  # the trade's own SIP time, UTC epoch seconds
    price: float


def alpaca_symbol(symbol: str) -> str:
    """Yahoo's class shares (``BRK-B``) are Alpaca's ``BRK.B``."""
    return symbol.replace("-", ".")


def crypto_symbol(symbol: str) -> str:
    """ChartLab's (Yahoo's) ``BTC-USD`` is Alpaca's ``BTC/USD``."""
    return symbol.replace("-", "/")


def messages(raw: str | bytes) -> list[dict[str, Any]]:
    """The messages of one frame (JSON text; a binary frame was not asked for and is skipped)."""
    if isinstance(raw, bytes):
        return []
    body: Any = json.loads(raw)
    if not isinstance(body, list):
        return []
    return [m for m in cast("list[Any]", body) if isinstance(m, dict)]


def raise_errors(
    frame: Sequence[Mapping[str, Any]], *, ignore: frozenset[int] = frozenset()
) -> None:
    for m in frame:
        if m.get("T") == "error" and m.get("code") not in ignore:
            raise StreamError(int(m.get("code") or 0), str(m.get("msg", "")))


def login(conn: Connection, key: str, secret: str) -> None:
    """Read the welcome and authenticate; a refusal is a :class:`StreamError`."""
    raise_errors(messages(conn.recv(REPLY_TIMEOUT_S)))
    conn.send(json.dumps({"action": "auth", "key": key, "secret": secret}))
    answer = messages(conn.recv(REPLY_TIMEOUT_S))
    raise_errors(answer)
    if not any(m.get("msg") == "authenticated" for m in answer):
        raise StreamError(0, "no answer to the authentication")


def subscription(action: str, symbols: Sequence[str]) -> str:
    """The frame that subscribes (or unsubscribes) the trades of ``symbols``."""
    return json.dumps({"action": action, "trades": sorted(symbols)})


def quote_subscription(action: str, symbols: Sequence[str]) -> str:
    """The frame that subscribes (or unsubscribes) the quotes of ``symbols`` (crypto)."""
    return json.dumps({"action": action, "quotes": sorted(symbols)})


def _seconds(stamp: object) -> float:
    # "2026-11-24T15:00:00.005760953Z": numpy reads the nanoseconds without the zone letter.
    return int(np.datetime64(str(stamp).rstrip("Z"), "ns").astype(np.int64)) / NS


def price_quotes(frame: Sequence[Mapping[str, Any]]) -> list[Trade]:
    """The midpoints of a frame's two-sided, uncrossed quotes (crypto), as prices."""
    found: list[Trade] = []
    for m in frame:
        if m.get("T") != "q":
            continue
        try:
            bid, ask, at = float(m["bp"]), float(m["ap"]), _seconds(m["t"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 < bid <= ask:
            found.append(Trade(str(m.get("S", "")), at, (bid + ask) / 2))
    return found


def price_trade(symbol: str, row: Mapping[str, Any]) -> Trade | None:
    """``row`` (a stream trade or a snapshot's ``latestTrade``) as a :class:`Trade`, or None when
    one of its conditions keeps it out of the price (an odd lot, an average-price trade...)."""
    tape = str(row.get("z", ""))
    if not all(RULES.get((tape, str(c)), UNSEEN)[0] for c in row.get("c") or ()):
        return None
    try:
        at, price = _seconds(row["t"]), float(row["p"])
    except (KeyError, ValueError):
        return None
    return Trade(symbol, at, price) if price > 0 else None


def price_trades(frame: Sequence[Mapping[str, Any]]) -> list[Trade]:
    """The price-setting trades of a frame's messages, in the order they came."""
    found = (price_trade(str(m.get("S", "")), m) for m in frame if m.get("T") == "t")
    return [t for t in found if t is not None]
