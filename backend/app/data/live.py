"""Live prices from Alpaca's IEX feed (A3, ADR 0060). Nothing here is stored.

The free plan's consolidated (SIP) data is 15 minutes behind; IEX is one venue with about 5% of
the volume, but its trades are live. So IEX only moves a **price**: the last trade of each watched
symbol, and the bars of the newest minutes built from them, which
:class:`~app.data.bar_service.BarService` lays over Yahoo's provisional tail.

- **Who is watched:** every subscriber (a page's event stream) names its symbols in order of
  importance; the ordered union is split at the stream's cap (30): the first are subscribed on the
  one websocket, the rest are read every ``POLL_S`` seconds from the multi-symbol snapshot, while
  a regular session is open.
- **A tick** is a trade whose conditions all let it set the price (``app.data.seconds.RULES``).
  It is placed in its minute by **its own** time, never this machine's clock (the user's runs
  seconds ahead); what arrived when is compared on this machine's clock only.
- **The connection** is opened by the first subscriber and kept ``LINGER_S`` after the last one
  (a page reload must not reconnect: a second connection is refused with 406 while the first
  still counts). It reconnects with a doubling delay; a wrong key ends it.
- **Crypto** (E5) is a second :class:`LiveFeed` on the crypto stream (:data:`CRYPTO`): a tick is a
  quote's midpoint, every instant is "regular", and nothing is polled. :class:`LiveFeeds` puts
  both behind one face: a subscriber's symbols go to the feed of their kind, and the sequence
  numbers of the two are packed into one.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from collections.abc import Callable, Collection, Generator, Mapping, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

from app.data.providers.alpaca import serves
from app.data.providers.alpaca_stream import (
    AUTH_FAILED,
    CAP,
    CONNECTION_LIMIT,
    SYMBOL_LIMIT,
    Connect,
    Connection,
    StreamError,
    Trade,
    alpaca_symbol,
    crypto_symbol,
    login,
    messages,
    open_crypto,
    open_iex,
    price_quotes,
    price_trade,
    price_trades,
    quote_subscription,
    raise_errors,
    subscription,
)
from app.data.providers.base import ProviderError
from app.data.trading_calendar import nyse_session_at
from app.models.symbols import SymbolInfo

logger = logging.getLogger(__name__)

LINGER_S = 45.0
POLL_S = 5.0
RECV_S = 1.0
KEEP_S = 20 * 60
"""How far back the minutes built from the stream are kept (SIP serves what is older)."""
FIRST_RETRY_S, LAST_RETRY_S = 1.0, 30.0
HELD_RETRY_S = 30.0
MINUTE_S = 60

NEW_YORK = ZoneInfo("America/New_York")

LatestTrades = Callable[[Sequence[str]], Mapping[str, Mapping[str, Any]]]
"""Alpaca's symbols -> each one's latest IEX trade (``AlpacaProvider.latest_trades``)."""


@dataclass(frozen=True, slots=True)
class Venue:
    """One of Alpaca's streams: how to reach it, name its symbols, subscribe them and read prices
    from its frames, and whether an instant lies in a regular session."""

    label: str
    connect: Connect
    name_of: Callable[[str], str]
    subscription: Callable[[str, Sequence[str]], str]
    prices: Callable[[Sequence[Mapping[str, Any]]], list[Trade]]
    regular: Callable[[float], bool]
    day: Callable[[float], str]
    """The session day ('YYYY-MM-DD') an instant's price is of: its daily bar's date."""


def _day_in(zone: tzinfo) -> Callable[[float], str]:
    return lambda t: datetime.fromtimestamp(t, zone).date().isoformat()


IEX = Venue(
    "IEX",
    open_iex,
    alpaca_symbol,
    subscription,
    price_trades,
    lambda t: nyse_session_at(t) is not None,
    _day_in(NEW_YORK),
)
CRYPTO = Venue(
    "crypto",
    open_crypto,
    crypto_symbol,
    quote_subscription,
    price_quotes,
    lambda _t: True,
    _day_in(UTC),  # a coin's daily bar is a UTC day
)


def live_priced(info: SymbolInfo) -> bool:
    """Whether ``info`` has live prices: a US stock or ETF (IEX), or a coin (crypto)."""
    return serves(info) or info.always_open


@dataclass(frozen=True, slots=True)
class Tick:
    symbol: str
    time: float  # the trade's own time, UTC epoch seconds
    price: float
    regular: bool  # inside an NYSE regular session
    day: str  # the session it is of (New York's date; a coin's: the UTC date)


@dataclass(frozen=True, slots=True)
class Minute:
    """A minute's price-setting IEX trades; ``arrived`` is this machine's clock at the last."""

    time: int
    open: float
    high: float
    low: float
    close: float
    arrived: float
    regular: bool


@dataclass(frozen=True, slots=True)
class Status:
    state: str  # connecting | live | error
    detail: str = ""
    streamed: tuple[str, ...] = ()
    polled: tuple[str, ...] = ()


class LiveFeed:
    def __init__(
        self,
        key: str,
        secret: str,
        latest_trades: LatestTrades | None,
        *,
        venue: Venue = IEX,
        connect: Connect | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        """``latest_trades`` reads the symbols beyond the cap (None: they are not watched)."""
        self._key, self._secret = key, secret
        self._latest_trades = latest_trades
        self._venue = venue
        self._connect = connect or venue.connect
        self._clock = clock
        self._lock = threading.Lock()
        self._subs: dict[int, tuple[tuple[str, ...], Callable[[], None], int]] = {}
        self._next_sub = 0
        self._seq = 0
        self._ticks: dict[str, tuple[int, Tick]] = {}
        self._minutes: dict[str, dict[int, Minute]] = {}
        self._status = Status("connecting")
        self._threads: dict[str, threading.Thread] = {}
        self._stop = threading.Event()
        self._retry_s = FIRST_RETRY_S

    # ------------------------------------------------------------------ subscribers

    @contextmanager
    def subscribe(
        self, symbols: Sequence[str], listener: Callable[[], None], *, background: int = 0
    ) -> Generator[None]:
        """Watch ``symbols`` (most important first) while the block runs; ``listener`` is called,
        from the feed's threads, whenever :meth:`since` has something new. ``background`` ranks a
        subscriber's symbols under the cap: the pages' (0) first, then the alerts' (1 or True),
        then the live board's (2, NT6), so a later one never takes an earlier one's place."""
        with self._lock:
            sub = self._next_sub
            self._next_sub += 1
            self._subs[sub] = (tuple(symbols), listener, background)
            streamed, polled = self._split()
            for name, run, wanted in (
                ("stream", self._run_stream, streamed),
                ("snapshots", self._run_snapshots, polled),
            ):
                if name == "snapshots" and self._latest_trades is None:
                    # shortcut: the coins past CAP get no price (no poller), fine for three coins;
                    # poll the crypto snapshots if the universe ever has more than 30
                    continue
                if wanted and name not in self._threads and not self._stop.is_set():
                    thread = threading.Thread(target=run, daemon=True, name=f"live-{name}")
                    self._threads[name] = thread
                    thread.start()
        try:
            yield
        finally:
            with self._lock:
                del self._subs[sub]

    def since(self, seq: int, symbols: Collection[str]) -> tuple[int, list[Tick], Status]:
        """(the newest sequence number, the last tick of each of ``symbols`` that came after
        ``seq``, the status). Start from 0 for every symbol's last known tick."""
        with self._lock:
            held = (self._ticks.get(s) for s in symbols)
            return self._seq, [h[1] for h in held if h and h[0] > seq], self._status

    def minutes(self, symbol: str) -> list[Minute]:
        """The minutes built from ``symbol``'s streamed trades, oldest first."""
        with self._lock:
            return sorted(self._minutes.get(symbol, {}).values(), key=lambda m: m.time)

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        with self._lock:
            threads = list(self._threads.values())
        for thread in threads:
            thread.join(timeout)

    # ------------------------------------------------------------------ shared state

    def health(self) -> Status | None:
        """The stream's status; None while no page or alert watches a symbol."""
        with self._lock:
            streamed, polled = self._split()
            if not streamed:
                return None
            return replace(self._status, streamed=tuple(streamed), polled=tuple(polled))

    def polled(self) -> list[str]:
        """The watched symbols past the stream's cap (read from the snapshots instead)."""
        with self._lock:
            return self._split()[1]

    def _split(self) -> tuple[list[str], list[str]]:
        """(streamed, polled): the ordered union of what the subscribers watch, cut at the cap.
        Call with the lock held."""
        subs = sorted(self._subs.values(), key=lambda sub: sub[2])  # stable: by rank, then by age
        wanted = list(dict.fromkeys(s for symbols, _, _ in subs for s in symbols))
        return wanted[:CAP], wanted[CAP:]

    def _retire(self, name: str, part: int) -> bool:
        """End the worker ``name`` when no subscriber needs it (a later one starts it again)."""
        with self._lock:
            if self._stop.is_set() or not self._split()[part]:
                self._threads.pop(name, None)
                if name == "stream":  # the next subscriber waits for a new connection
                    self._status = Status("connecting")
                return True
            return False

    def _notify(self) -> None:
        with self._lock:
            listeners = [listener for _, listener, _ in self._subs.values()]
        for listener in listeners:
            listener()

    def _show(self, status: Status) -> None:
        with self._lock:
            changed, self._status = status != self._status, status
        if changed:
            self._notify()

    def _take(self, ticks: Sequence[Tick], *, bars: bool) -> None:
        if not ticks:
            return
        now = self._clock()
        with self._lock:
            for t in ticks:
                held = self._ticks.get(t.symbol)
                if held is None or t.time > held[1].time:
                    self._seq += 1
                    self._ticks[t.symbol] = (self._seq, t)
                if bars:
                    self._into_minute(t, now)
        self._notify()

    def _into_minute(self, t: Tick, now: float) -> None:
        start = int(t.time) // MINUTE_S * MINUTE_S
        minutes = self._minutes.setdefault(t.symbol, {})
        m = minutes.get(start)
        minutes[start] = (
            Minute(start, t.price, t.price, t.price, t.price, now, t.regular)
            if m is None
            else replace(
                m, high=max(m.high, t.price), low=min(m.low, t.price), close=t.price, arrived=now
            )
        )
        for old in [k for k in minutes if k < start - KEEP_S]:
            del minutes[old]

    def _scrub(self, text: str) -> str:
        return text.replace(self._key, "***").replace(self._secret, "***")

    # ------------------------------------------------------------------ the stream

    def _run_stream(self) -> None:
        while not self._retire("stream", 0):
            held = False
            try:
                with self._connect() as conn:
                    self._session(conn)
                continue  # nobody watched for LINGER_S: retire, or connect again for a newcomer
            except StreamError as exc:
                if exc.code == AUTH_FAILED:
                    self._show(Status("error", "Alpaca rejected the keys (check them in .env)"))
                    with self._lock:
                        self._threads.pop("stream", None)
                    return
                held = exc.code == CONNECTION_LIMIT
                detail = (
                    f"Another program holds Alpaca's {self._venue.label} stream with these keys"
                    " (a second ChartLab?); trying again"
                    if held
                    else str(exc)
                )
            except Exception as exc:  # the network, a closed socket: the feed outlives it
                detail = f"{type(exc).__name__}: {exc}"
            detail = self._scrub(detail)  # whatever the text is, never the keys
            logger.warning("Alpaca's %s stream stopped: %s", self._venue.label, detail)
            self._show(Status("error" if held else "connecting", detail))
            wait = HELD_RETRY_S if held else self._retry_s * random.uniform(0.5, 1.0)  # noqa: S311
            self._retry_s = min(2 * self._retry_s, LAST_RETRY_S)
            if self._stop.wait(wait):
                return

    def _session(self, conn: Connection) -> None:
        """One connection's life: follow what the subscribers watch, pass the trades on. Returns
        once nobody has watched for ``LINGER_S``; raises when the connection fails."""
        login(conn, self._key, self._secret)
        self._retry_s = FIRST_RETRY_S
        subscribed: set[str] = set()
        shown: tuple[tuple[list[str], list[str]], str] | None = None
        note = ""
        idle_since: float | None = None
        while not self._stop.is_set():
            with self._lock:
                watched = self._split()
            venue = self._venue
            names = {venue.name_of(s): s for s in watched[0]}
            if gone := subscribed - names.keys():  # first, so the cap is never passed
                conn.send(venue.subscription("unsubscribe", list(gone)))
            if new := names.keys() - subscribed:
                conn.send(venue.subscription("subscribe", list(new)))
            subscribed = set(names)
            if (watched, note) != shown:
                shown = (watched, note)
                self._show(Status("live", note, tuple(watched[0]), tuple(watched[1])))
            if names:
                idle_since = None
            elif idle_since is None:
                idle_since = self._clock()
            elif self._clock() - idle_since >= LINGER_S:
                return
            try:
                frame = messages(conn.recv(RECV_S))
            except TimeoutError:
                continue
            raise_errors(frame, ignore=frozenset({SYMBOL_LIMIT}))
            if not note and any(m.get("code") == SYMBOL_LIMIT for m in frame):
                # The connection lives on, without the symbols the plan refused.
                note = f"Alpaca refused some symbols: the plan streams fewer than {CAP}."
                logger.warning(note)
            self._take(
                [
                    Tick(names[t.symbol], t.time, t.price, venue.regular(t.time), venue.day(t.time))
                    for t in venue.prices(frame)
                    if t.symbol in names
                ],
                bars=True,
            )

    # ------------------------------------------------------------------ the snapshots

    def _run_snapshots(self) -> None:
        latest_trades = self._latest_trades
        if latest_trades is None:  # never started without it
            return
        said = ""
        while not self._retire("snapshots", 1):
            session = nyse_session_at(self._clock())
            if session is not None:
                with self._lock:
                    names = {alpaca_symbol(s): s for s in self._split()[1]}
                try:
                    rows = latest_trades(sorted(names))
                except ProviderError as exc:
                    if str(exc) != said:  # once per cause, not every five seconds
                        said = str(exc)
                        logger.warning("The watchlist's snapshot failed: %s", said)
                else:
                    said = ""
                    trades = (price_trade(a, rows[a]) for a in names if a in rows)
                    self._take(
                        [  # of the session open now: a quiet name's last trade can be days old
                            Tick(names[t.symbol], t.time, t.price, True, IEX.day(t.time))
                            for t in trades
                            if t is not None and session[0] <= t.time < session[1]
                        ],
                        bars=False,
                    )
            if self._stop.wait(POLL_S):
                return


PACK = 1 << 32
"""The coins' sequence number is the low part of a packed one, the stocks' the high part."""


class LiveFeeds:
    """The stocks' feed (IEX) and the coins' (crypto) as one :class:`LiveFeed`: each subscriber's
    symbols go to the feed of their kind; a sequence number is
    :math:`s_{stocks} \\cdot 2^{32} + s_{coins}`; the status is the one of the feeds a subscriber
    watches (the worse state when both)."""

    def __init__(self, stocks: LiveFeed, coins: LiveFeed, is_coin: Callable[[str], bool]) -> None:
        self._stocks, self._coins, self._is_coin = stocks, coins, is_coin

    def _parts(self, symbols: Sequence[str]) -> tuple[list[str], list[str]]:
        coins = [s for s in symbols if self._is_coin(s)]
        return [s for s in symbols if s not in coins], coins

    @contextmanager
    def subscribe(
        self, symbols: Sequence[str], listener: Callable[[], None], *, background: int = 0
    ) -> Generator[None]:
        with ExitStack() as stack:
            for feed, part in zip((self._stocks, self._coins), self._parts(symbols), strict=True):
                if part:
                    stack.enter_context(feed.subscribe(part, listener, background=background))
            yield

    def since(self, seq: int, symbols: Collection[str]) -> tuple[int, list[Tick], Status]:
        stocks, coins = self._parts(list(symbols))
        s_seq, s_ticks, s_status = self._stocks.since(seq // PACK, stocks)
        c_seq, c_ticks, c_status = self._coins.since(seq % PACK, coins)
        shown = [st for st, part in ((s_status, stocks), (c_status, coins)) if part] or [s_status]
        return s_seq * PACK + c_seq, s_ticks + c_ticks, _worst(shown)

    def minutes(self, symbol: str) -> list[Minute]:
        return (self._coins if self._is_coin(symbol) else self._stocks).minutes(symbol)

    def health(self) -> Status | None:
        watched = [s for s in (self._stocks.health(), self._coins.health()) if s is not None]
        return _worst(watched) if watched else None

    def polled(self) -> list[str]:
        return self._stocks.polled() + self._coins.polled()

    def stop(self, timeout: float = 5.0) -> None:
        self._stocks.stop(timeout)
        self._coins.stop(timeout)


def _worst(statuses: Sequence[Status]) -> Status:
    """One status of several: the worst state (error, connecting, live), its details joined, the
    symbols of all."""
    order = ("error", "connecting", "live")
    state = min((s.state for s in statuses), key=order.index)
    return Status(
        state,
        " ".join(s.detail for s in statuses if s.detail),
        tuple(x for s in statuses for x in s.streamed),
        tuple(x for s in statuses for x in s.polled),
    )


Live = LiveFeed | LiveFeeds
"""What serves the pages' and the alerts' live prices."""
