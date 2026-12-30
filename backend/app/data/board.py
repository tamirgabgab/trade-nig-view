"""The live board (NT6, ADR 0169): every active watcher x symbol, its state and its distance to
firing, kept as the watchers' check leaves them and served as a sequence of changes.

* **Rows** are written by the alerts' thread at the end of each check, from what the check
  already computed (``app.analysis.board``): one transaction a check in ``watch_board``
  (``app.db``), so the board's first answer after a restart comes from the table, not from a
  check. No price is stored.
* **Changes** carry one sequence number each (a row written, a row removed, a symbol's price): a
  subscriber asks :meth:`BoardService.since` for what came after the last number it saw. The
  numbers start again with the process; its ``boot`` id tells a reconnecting page that its number
  belongs to an older process (it then takes a snapshot). Removals older than :data:`KEPT` changes
  are forgotten: a subscriber behind :attr:`floor` takes a snapshot too.
* **Prices** come from the live feed (A3) while a board is open: one background subscription,
  after the alerts' own (it never takes a price alert's place under the stream's 30), read every
  Settings > Notifications' ``board_price_s`` seconds; a symbol's price changes once a round.
  The research universe's members have no live price: their last close, feed "nightly".
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable, Generator, Iterable, Sequence
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.analysis.board import BoardRule, State
from app.backtest.market import close_times, session_hours
from app.data.live import Live, Tick, live_priced
from app.models.bars import Interval
from app.models.layouts import omit_null
from app.models.machines import MachineStands
from app.models.symbols import SymbolInfo
from app.pulse import Pulse
from app.storage.documents import connect

logger = logging.getLogger(__name__)

#: Removals remembered for a reconnecting page; one behind them takes a snapshot.
KEPT = 5000
DAY = 86_400

Feed = Literal["live", "polled", "delayed", "nightly"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS watch_board (
    key TEXT PRIMARY KEY,
    alert_id TEXT NOT NULL,
    body TEXT NOT NULL
);
"""


class WatchRow(BoardRule):
    """One watcher x symbol, as its last check left it."""

    key: str = Field(description="`<alert id>|<symbol>`")
    alert_id: str
    title: str = Field(description="The watcher's title")
    symbol: str
    interval: Interval
    research: bool = Field(default=False, description="The research universe's nightly check")
    strategy: bool = Field(default=False, description="A Python strategy (NT3): no rows")
    machine: MachineStands | None = Field(
        default=None,
        description="A state machine (LK14): where it stands; the conditions are its state's moves",
        exclude_if=omit_null,
    )
    state: State
    rearm_in: int | None = Field(default=None, description="False bars still needed to re-arm")
    hold_in: int | None = Field(
        default=None,
        description="The rule is true now, and needs so many true bars more to have held (LK7)",
        exclude_if=omit_null,
    )
    cool: int = Field(default=0, description="Bars of the cooldown left")
    warming: bool = Field(default=False, description="The last bar was undecided (a warm-up)")
    bar: int | None = Field(default=None, description="The last closed bar (UTC epoch seconds)")
    closed_at: float | None = Field(default=None, description="When that bar closed")
    close: float | None = Field(default=None, description="Its close")
    decimals: int | None = Field(default=None, description="The symbol's tick (decimals)")
    checked_at: float | None = Field(default=None, description="The last check that read it")
    next_check: float | None = Field(default=None, description="When its next bar closes")
    reason: str | None = Field(default=None, description="Why it has no data")
    paused: bool = False
    muted: bool = False
    telegram: bool = Field(default=True, description="The watcher rings Telegram")


class BoardPrice(BaseModel):
    price: float | None = None
    time: float | None = Field(default=None, description="The trade's time (UTC epoch seconds)")
    feed: Feed


class TelegramState(BaseModel):
    state: str = Field(description="Settings > Notifications' Telegram state")
    capped: bool = Field(default=False, description="Today's messages reached the daily cap")


class BoardSnapshot(BaseModel):
    boot: str
    seq: int
    rows: list[WatchRow]
    prices: dict[str, BoardPrice]
    telegram: TelegramState


class BoardChanges(BaseModel):
    seq: int
    rows: list[WatchRow] = Field(default_factory=list[WatchRow])
    removed: list[str] = Field(default_factory=list[str])
    prices: dict[str, BoardPrice] = Field(default_factory=dict[str, BoardPrice])
    telegram: TelegramState | None = None


def key_of(alert_id: str, symbol: str) -> str:
    return f"{alert_id}|{symbol}"


def next_close(info: SymbolInfo, interval: Interval, bar: int) -> float | None:  # noqa: PLR0911 - one a kind of bar
    """When the bar after ``bar`` closes: the next intraday bar inside a session (the next
    session's first one after its close), the next session's close for a day, a week or a month
    later for those (shortcut: its period's end as ``close_times`` gives it)."""
    end = int(close_times(np.array([bar], dtype=np.int64), interval, info)[0])
    hours = None if interval in (Interval.W1, Interval.M1) else session_hours(info)
    if interval.is_intraday:
        step = end + interval.seconds
        if hours is None:
            return float(step)
        _, opens, closes = hours
        i = int(np.searchsorted(closes, end, side="right"))
        if i >= len(closes):
            return None
        if opens[i] < end:  # within that session
            return float(min(step, closes[i]))
        return float(min(opens[i] + interval.seconds, closes[i]))
    if interval is Interval.D1:
        if hours is None:
            return float(end + DAY)
        closes = hours[2]
        i = int(np.searchsorted(closes, end, side="right"))
        return float(closes[i]) if i < len(closes) else None
    later = bar + (8 if interval is Interval.W1 else 32) * DAY
    return float(close_times(np.array([later], dtype=np.int64), interval, info)[0])


class BoardStore:
    """``watch_board`` in ``app.db``; thread-safe."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def load(self) -> list[WatchRow]:
        with self._lock:
            found = self._conn.execute("SELECT body FROM watch_board").fetchall()
        rows: list[WatchRow] = []
        for (body,) in found:
            try:
                rows.append(WatchRow.model_validate_json(body))
            except ValueError:  # a later version dropped a field's value: the next check writes it
                logger.warning("Dropped a stored board row that is no longer valid")
        return rows

    def write(self, rows: Sequence[WatchRow], removed: Iterable[str]) -> None:
        with self._lock, self._conn:
            self._conn.executemany("DELETE FROM watch_board WHERE key = ?", [(k,) for k in removed])
            self._conn.executemany(
                "INSERT OR REPLACE INTO watch_board (key, alert_id, body) VALUES (?, ?, ?)",
                [(r.key, r.alert_id, r.model_dump_json()) for r in rows],
            )

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class BoardService:
    """The rows, their changes and the prices (module docstring); thread-safe."""

    def __init__(
        self,
        store: BoardStore,
        live: Live | None,
        *,
        resolve: Callable[[str], SymbolInfo | None],
        telegram: Callable[[], TelegramState],
        price_s: Callable[[], float],
    ) -> None:
        self._store, self._live, self._resolve = store, live, resolve
        self._telegram, self._price_s = telegram, price_s
        self.boot = uuid.uuid4().hex[:12]
        self._lock = threading.Lock()
        self._seq = 0
        self._rows: dict[str, tuple[int, WatchRow]] = {}
        self._removed: dict[str, int] = {}
        self.floor = 0
        self._prices: dict[str, tuple[int, BoardPrice]] = {}
        self._said: tuple[int, TelegramState] | None = None
        self._listeners: dict[int, Callable[[], None]] = {}
        self._next = 0
        self._thread: threading.Thread | None = None
        self.pulse = Pulse()
        self._stop = threading.Event()
        for row in store.load():
            self._seq += 1
            self._rows[row.key] = (self._seq, row)

    # ------------------------------------------------------------ the alerts' side

    def apply(self, rows: Sequence[WatchRow], removed: Iterable[str] = ()) -> None:
        """Write a check's rows and remove the keys gone (one transaction), then wake the
        subscribers. A row equal to the one held is not a change."""
        with self._lock:
            gone = [k for k in dict.fromkeys(removed) if k in self._rows]
            fresh = [r for r in rows if r.key not in self._rows or self._rows[r.key][1] != r]
            if not gone and not fresh:
                return
            self._store.write(fresh, gone)
            for key in gone:
                self._seq += 1
                del self._rows[key]
                self._removed[key] = self._seq
            for row in fresh:
                self._seq += 1
                self._rows[row.key] = (self._seq, row)
                self._removed.pop(row.key, None)
            if len(self._removed) > KEPT:
                old = sorted(self._removed.items(), key=lambda kv: kv[1])[: len(self._removed) // 2]
                self.floor = old[-1][1]
                for key, _ in old:
                    del self._removed[key]
        self._wake()

    def keys(self, alert_id: str | None = None) -> list[str]:
        """The keys of a watcher's rows (None: every row's)."""
        with self._lock:
            return [k for k, (_, r) in self._rows.items() if alert_id in (None, r.alert_id)]

    def row(self, key: str) -> WatchRow | None:
        with self._lock:
            held = self._rows.get(key)
            return None if held is None else held[1]

    def drop(self, alert_id: str) -> None:
        """A watcher deleted or paused: its rows go."""
        self.apply([], self.keys(alert_id))

    # ------------------------------------------------------------ the subscribers' side

    def snapshot(self) -> BoardSnapshot:
        with self._lock:
            rows = [r for _, r in self._rows.values()]
            seq = self._seq
        prices = self._prices_of(rows)
        return BoardSnapshot(
            boot=self.boot,
            seq=seq,
            rows=rows,
            prices=prices,
            telegram=self._telegram(),
        )

    def since(self, seq: int) -> BoardChanges | None:
        """What changed after ``seq`` (None: ``seq`` is behind the removals kept, or ahead of
        this process: take a snapshot)."""
        with self._lock:
            if seq < self.floor or seq > self._seq:
                return None
            rows = [r for s, r in self._rows.values() if s > seq]
            removed = [k for k, s in self._removed.items() if s > seq]
            prices = {k: p for k, (s, p) in self._prices.items() if s > seq}
            said = self._said
            telegram = said[1] if said is not None and said[0] > seq else None
            last = self._seq
        prices = self._prices_of(rows) | prices  # a new row's feed (and price held) at once
        return BoardChanges(seq=last, rows=rows, removed=removed, prices=prices, telegram=telegram)

    @contextmanager
    def subscribe(self, listener: Callable[[], None]) -> Generator[None]:
        """Call ``listener`` (from another thread) on every change while the block runs; the
        prices are read while anyone is subscribed."""
        with self._lock:
            sub = self._next
            self._next += 1
            self._listeners[sub] = listener
            if self._thread is None or not self._thread.is_alive():
                self._stop.clear()
                self._thread = threading.Thread(target=self._run, daemon=True, name="board")
                self._thread.start()
        try:
            yield
        finally:
            with self._lock:
                del self._listeners[sub]

    def watched(self) -> bool:
        """Whether a page reads the board now."""
        with self._lock:
            return bool(self._listeners)

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(5.0)

    def close(self) -> None:
        self.stop()
        self._store.close()

    # ------------------------------------------------------------ prices

    def _wake(self) -> None:
        with self._lock:
            listeners = list(self._listeners.values())
        for listener in listeners:
            try:
                listener()
            except Exception:  # a closed page never stops the board
                logger.exception("A board subscriber failed")

    def _feed(self, symbol: str, research: bool, polled: Sequence[str]) -> Feed:
        if research:
            return "nightly"
        info = self._resolve(symbol)
        if self._live is None or info is None or not live_priced(info):
            return "delayed"
        return "polled" if symbol in polled else "live"

    def _prices_of(self, rows: Iterable[WatchRow]) -> dict[str, BoardPrice]:
        """Each row's symbol's price: the live one held, else its feed alone."""
        polled = [] if self._live is None else self._live.polled()
        with self._lock:
            held = {k: p for k, (_, p) in self._prices.items()}
        out: dict[str, BoardPrice] = {}
        for r in rows:
            if r.symbol in out:
                continue
            feed = self._feed(r.symbol, r.research, polled)
            got = held.get(r.symbol)
            out[r.symbol] = BoardPrice(
                price=None if got is None else got.price,
                time=None if got is None else got.time,
                feed=feed,
            )
        return out

    def _live_symbols(self) -> tuple[str, ...]:
        with self._lock:
            rows = [r for _, r in self._rows.values() if not r.research]
        found = (self._resolve(r.symbol) for r in rows)
        return tuple(dict.fromkeys(i.symbol for i in found if i is not None and live_priced(i)))

    def _run(self) -> None:
        """Read the live prices every ``board_price_s`` while anyone is subscribed."""
        stack, watched, seen = ExitStack(), (), 0
        self.pulse.begin()
        try:
            while not self._stop.is_set():
                with self._lock:
                    if not self._listeners:
                        self._thread = None
                        return
                try:
                    seen, watched = self._round(stack, watched, seen)
                except Exception as exc:  # the thread outlives anything
                    logger.exception("Reading the board's prices failed")
                    self.pulse.end(exc)
                else:
                    self.pulse.end()
                self._stop.wait(max(1.0, self._price_s()))
        finally:
            stack.close()

    def _round(
        self, stack: ExitStack, watched: tuple[str, ...], seen: int
    ) -> tuple[int, tuple[str, ...]]:
        """One round: follow the rows' live symbols, take the prices and Telegram's state that
        changed, and wake the subscribers once."""
        changed = False
        if self._live is not None:
            symbols = self._live_symbols()
            ticks: list[Tick] = []
            if symbols != watched:
                stack.close()
                if symbols:  # after the pages' (0) and the alerts' (1) under the cap
                    stack.enter_context(self._live.subscribe(symbols, lambda: None, background=2))
                added = [s for s in symbols if s not in watched]
                if added:  # their last tick, from before this round's number
                    ticks = self._live.since(0, added)[1]
                watched = symbols
            seen, newer, _ = self._live.since(seen, watched)
            ticks += newer
            polled = self._live.polled()
            with self._lock:
                for t in ticks:
                    feed: Feed = "polled" if t.symbol in polled else "live"
                    self._seq += 1
                    self._prices[t.symbol] = (self._seq, BoardPrice(price=t.price, time=t.time,
                                                               feed=feed))  # fmt: skip
                    changed = True
        now = self._telegram()
        with self._lock:
            if self._said is None or self._said[1] != now:
                self._seq += 1
                self._said = (self._seq, now)
                changed = True
        if changed:
            self._wake()
        return seen, watched
