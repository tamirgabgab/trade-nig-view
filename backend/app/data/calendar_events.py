"""The calendar (LP1, ADR 0150): dated events from several sources, answered from what is held.

**Kinds and sources.**

- ``holiday`` and ``early_close``: the NYSE's and Tel Aviv's (``trading_calendar.nyse_days_off``
  and ``tase_days_off``, no network), within the calendars' known days only; ``source`` says whose.
- ``earnings``: the user's date of a symbol's next report (DT8, ``app.data.earnings``) and Yahoo's
  calendar (``YahooProvider.fetch_earnings``: unofficial, may move; "estimated" when Yahoo gives a
  window). The user's date wins over Yahoo's for the same symbol and calendar quarter.
  Yahoo's dates are the calendar's only: DT8's earnings check reads the user's date alone.
- ``dividend`` and ``split``: Alpaca's corporate actions (``AlpacaProvider.corporate_actions``,
  the market-data host), each on its ex date, a dividend at its declared amount per share of its
  day with its pay date where Alpaca gives one, a split as new / old shares (a reverse split < 1).
  A symbol Alpaca does not cover has none: nothing is guessed.
- ``boi_rate``: the Bank of Israel's interest-rate decisions (``config/boi_rate_decisions.toml``,
  from the Bank's published schedule; refreshed by hand once a year).
- ``us_macro``: the Fed's rate decisions, the CPI, the jobs report, GDP and PCE inflation
  (``config/us_macro_events.toml``, from the published schedules; refreshed by hand once a year,
  DH3, ADR 0293): a date and a time, no forecast and no result.
- ``tax_date``: 31 January and 31 July, the Ordinance's (:func:`tax_dates`).

An event without a known date is left out. **Answered from the cache**: the downloaded events
live in ``bars.db`` (``EventCache``); ``CalendarRefresher`` reads each source of each symbol (every
watchlist's, and any asked for) at most once a day on a thread of its own, never on a request.
Offline (``OFFLINE=1``) the downloaded kinds come from ``<fixtures>/calendar/events.json`` only.
"""

from __future__ import annotations

import contextlib
import itertools
import json
import logging
import math
import threading
import time
import tomllib
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, cast, get_args

from app.data.corporate_actions import MARGIN, START, RawActions
from app.data.earnings import EarningsDate, When, stored
from app.data.providers.alpaca import serves
from app.data.providers.alpaca_stream import alpaca_symbol
from app.data.providers.yahoo import Report
from app.data.trading_calendar import (
    NYSE_FROM,
    DayOff,
    days_off_until,
    nyse_days_off,
    tase_days_off,
)
from app.models.symbols import SymbolInfo
from app.pulse import Pulse
from app.storage.documents import DocumentStore

if TYPE_CHECKING:
    from app.data.cache.event_cache import EventCache

logger = logging.getLogger(__name__)

EventKind = Literal[
    "holiday", "early_close", "earnings", "dividend", "split", "boi_rate", "us_macro", "tax_date"
]
EventSource = Literal["nyse", "tase", "user", "yahoo", "alpaca", "boi", "fed", "bls", "bea", "law"]
KINDS: tuple[EventKind, ...] = get_args(EventKind)
MARKET_KINDS = frozenset({"holiday", "early_close", "boi_rate", "us_macro", "tax_date"})

CONFIG = Path(__file__).resolve().parents[2] / "config"
BOI_FILE = CONFIG / "boi_rate_decisions.toml"
MACRO_FILE = CONFIG / "us_macro_events.toml"
AHEAD = timedelta(days=400)
"""Asked of Alpaca past today: the dividends and splits already declared."""
RETRY_S = 3600.0
"""A source that failed is asked again after this long, not at every pass."""
SOON_S = 300.0
"""The first time none answers: the computer woke, or signed in, before its network did."""
#: The symbols a source fails before it is the source.
MANY = 3
POLL_S = 60.0


@dataclass(frozen=True, slots=True)
class CalendarEvent:
    day: date
    kind: EventKind
    source: EventSource
    symbol: str | None
    title: str
    amount: float | None = None  # a dividend's, per share of its day
    pay_date: date | None = None  # a dividend's
    ratio: float | None = None  # a split's new / old shares
    time: str | None = None  # 'HH:MM' local: an early close's, a decision's or a release's
    when: When | None = None  # an earnings report's time of day
    estimated: bool = False  # Yahoo calls the date an estimate
    read_on: date | None = None  # the day a published schedule was read


@dataclass(frozen=True, slots=True)
class Schedule:
    """The events of a published schedule kept in a file, and the days it covers (a file with no
    event covers none)."""

    events: tuple[CalendarEvent, ...]
    first: date
    until: date


def to_json(event: CalendarEvent) -> dict[str, Any]:
    out: dict[str, Any] = {k: getattr(event, k) for k in CalendarEvent.__slots__}
    out["day"] = event.day.isoformat()
    out["pay_date"] = None if event.pay_date is None else event.pay_date.isoformat()
    del out["read_on"]  # a file's, never stored
    return out


def from_json(doc: Mapping[str, Any]) -> CalendarEvent:
    pay = doc.get("pay_date")
    return CalendarEvent(
        day=date.fromisoformat(str(doc["day"])),
        kind=doc["kind"],
        source=doc["source"],
        symbol=doc.get("symbol"),
        title=str(doc["title"]),
        amount=doc.get("amount"),
        pay_date=None if pay is None else date.fromisoformat(str(pay)),
        ratio=doc.get("ratio"),
        time=doc.get("time"),
        when=doc.get("when"),
        estimated=bool(doc.get("estimated", False)),
    )


def _dates(path: Path, doc: Mapping[str, Any]) -> list[date]:
    """The ``dates`` of ``doc``; ValueError unless every one is real and they are sorted, each
    once."""
    days = [date.fromisoformat(str(d)) for d in doc["dates"]]
    if any(b <= a for a, b in itertools.pairwise(days)):
        raise ValueError(f"{path.name}: the dates must be sorted, each once")
    return days


def boi_decisions(path: Path) -> Schedule:
    """The Bank of Israel's decision days of ``path`` (ValueError: ``_dates``)."""
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    at, read = str(doc.get("time", "16:00")), doc.get("read_on")
    read_on = None if read is None else date.fromisoformat(str(read))
    title = "Bank of Israel rate decision"
    days = _dates(path, doc)
    return Schedule(
        tuple(
            CalendarEvent(d, "boi_rate", "boi", None, title, time=at, read_on=read_on) for d in days
        ),
        date(days[0].year, 1, 1),
        days[-1],
    )


def macro_events(path: Path) -> Schedule:
    """The United States' releases of ``path`` (ValueError: ``_dates``, or one outside its days)."""
    doc = tomllib.loads(path.read_text(encoding="utf-8"))
    first, until, read_on = (date.fromisoformat(str(doc[k])) for k in ("from", "until", "read_on"))
    out = [
        CalendarEvent(
            d, "us_macro", r["source"], None, str(r["title"]), time=str(r["time"]), read_on=read_on
        )
        for r in doc["release"]
        for d in _dates(path, r)
    ]
    if any(not first <= e.day <= until for e in out):
        raise ValueError(f"{path.name}: a date outside {first} to {until}")
    return Schedule(tuple(out), first, until)


def tax_dates(start: date, end: date) -> list[CalendarEvent]:
    """31 January and 31 July from ``start`` to ``end``: the Income Tax Ordinance's days
    (section 91(d)) for reporting the last half-year's sales of securities no tax was withheld
    from. The same for everyone: whether the user has such sales is the ledger's to know, and
    Claude reads the calendar, not the ledger (RM3, ADR 0225)."""
    days = [date(y, m, 31) for y in range(start.year, end.year + 1) for m in (1, 7)]
    title = "Half-year tax report on sales with no tax withheld"
    return [CalendarEvent(d, "tax_date", "law", None, title) for d in days if start <= d <= end]


def _day(value: object) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _positive(value: object) -> float | None:
    try:
        x = float(value)  # pyright: ignore[reportArgumentType]
    except (TypeError, ValueError):
        return None
    return x if x > 0 and math.isfinite(x) else None


def alpaca_calendar(raw: RawActions, alpaca_name: str, symbol: str) -> list[CalendarEvent]:
    """``symbol``'s dividends and splits in Alpaca's answer (``alpaca_name``: its spelling there),
    oldest first; a row without an ex date, or a split without both rates positive, is left out."""
    out: list[CalendarEvent] = []
    for row in raw.get("cash_dividends", ()):
        day = _day(row.get("ex_date"))
        if row.get("symbol") == alpaca_name and day is not None and row.get("rate") is not None:
            pay = _day(row.get("payable_date"))
            out.append(CalendarEvent(day, "dividend", "alpaca", symbol, "Dividend",
                                     amount=float(row["rate"]), pay_date=pay))  # fmt: skip
    for kind in ("forward_splits", "reverse_splits"):
        for row in raw.get(kind, ()):
            day = _day(row.get("ex_date"))
            new, old = _positive(row.get("new_rate")), _positive(row.get("old_rate"))
            if row.get("symbol") != alpaca_name or day is None or new is None or old is None:
                continue
            ratio = new / old
            title = "Split" if ratio >= 1 else "Reverse split"
            out.append(CalendarEvent(day, "split", "alpaca", symbol, title, ratio=ratio))
    return sorted(out, key=lambda e: (e.day, e.kind))


def _quarter(d: date) -> tuple[int, int]:
    return d.year, (d.month - 1) // 3


def merge_earnings(
    user: Mapping[str, EarningsDate], yahoo: Iterable[CalendarEvent]
) -> list[CalendarEvent]:
    """Yahoo's reports with the user's dates in place of Yahoo's of the same symbol and quarter,
    oldest first."""
    mine = {
        s: CalendarEvent(date.fromisoformat(d.date), "earnings", "user", s, "Earnings", when=d.when)
        for s, d in user.items()
    }
    out = [
        e for e in yahoo if e.symbol not in mine or _quarter(e.day) != _quarter(mine[e.symbol].day)
    ]
    return sorted([*out, *mine.values()], key=lambda e: (e.day, e.symbol or ""))


def _yahoo_event(symbol: str, report: Report) -> CalendarEvent:
    return CalendarEvent(report.day, "earnings", "yahoo", symbol, "Earnings",
                         when=report.when, estimated=report.estimated)  # fmt: skip


class CalendarStore:
    """The events of a window, from what is held: no provider is read here."""

    def __init__(
        self,
        cache: EventCache,
        earnings: DocumentStore,
        boi: Schedule,
        macro: Schedule,
        *,
        offline: Sequence[CalendarEvent] | None = None,
    ) -> None:
        self._cache, self._earnings, self._offline = cache, earnings, offline
        self._boi, self._macro = boi, macro

    def known(self) -> dict[EventKind, tuple[date, date]]:
        """The first and the last day each kind that comes from a calendar or a schedule is known
        for: outside them an empty day says nothing."""
        return {
            "holiday": (NYSE_FROM, days_off_until()),
            "boi_rate": (self._boi.first, self._boi.until),
            "us_macro": (self._macro.first, self._macro.until),
        }

    def events(
        self, start: date, end: date, symbols: Sequence[str], kinds: Iterable[str]
    ) -> list[CalendarEvent]:
        """Every event of ``kinds`` from ``start`` to ``end`` (inclusive): the market's, and
        ``symbols``' own; oldest first."""
        wanted = set(kinds)
        out: list[CalendarEvent] = []
        if wanted & {"holiday", "early_close"}:
            closed: dict[EventSource, list[DayOff]] = {
                "nyse": nyse_days_off(start, end),
                "tase": tase_days_off(start, end),
            }
            out += [
                CalendarEvent(d.day, d.kind, source, None, d.name, time=d.close)
                for source, days in closed.items()
                for d in days
            ]
        out += [*self._boi.events, *self._macro.events]
        out += tax_dates(start, end)
        if wanted - MARKET_KINDS and symbols:
            # A quarter either side: the user's date replaces Yahoo's of its quarter.
            lo, hi = start - timedelta(days=92), end + timedelta(days=92)
            if self._offline is None:
                held = self._cache.read(symbols, lo, hi)
            else:
                names = set(symbols)
                held = [e for e in self._offline if e.symbol in names and lo <= e.day <= hi]
            user = {s: d for s in symbols if (d := stored(self._earnings, s)) is not None}
            yahoo = [e for e in held if e.kind == "earnings"]
            out += [e for e in held if e.kind != "earnings"] + merge_earnings(user, yahoo)
        return sorted(
            (e for e in out if e.kind in wanted and start <= e.day <= end),
            key=lambda e: (e.day, e.symbol or "", e.kind),
        )


def offline_events(path: Path) -> list[CalendarEvent]:
    """The committed events of ``path`` (``<fixtures>/calendar/events.json``), none without it."""
    if not path.exists():
        return []
    return [from_json(e) for e in json.loads(path.read_text(encoding="utf-8"))]


AlpacaActions = Callable[[SymbolInfo, date, date], RawActions]
YahooEarnings = Callable[[SymbolInfo], list[Report]]
Source = Literal["alpaca", "yahoo"]


def _utc_today() -> date:
    return datetime.now(UTC).date()


class CalendarRefresher:
    """Reads each source of each symbol at most once a day (UTC), on a thread of its own: every
    watchlist's symbols (``symbols``, read at each pass) and those a request asked for (``ask``).
    A failed source is not marked read and is asked again after ``RETRY_S``."""

    def __init__(
        self,
        cache: EventCache,
        symbols: Callable[[], Sequence[SymbolInfo]],
        *,
        alpaca: AlpacaActions | None,
        yahoo: YahooEarnings | None,
        background: Callable[[], AbstractContextManager[object]] = contextlib.nullcontext,
        today: Callable[[], date] = _utc_today,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._cache, self._symbols = cache, symbols
        self._alpaca, self._yahoo = alpaca, yahoo
        self._background, self._today, self._clock = background, today, clock
        self._lock = threading.Lock()
        self._asked: dict[str, SymbolInfo] = {}
        self._failed: dict[tuple[str, Source], float] = {}
        self._wake = threading.Event()
        self._stop = threading.Event()
        self.pulse = Pulse()
        self.failing = 0  # the symbols with a source that failed and waits for its retry
        self._error: Exception | None = None  # the last one's
        self._thread = threading.Thread(target=self._run, name="calendar-refresh", daemon=True)

    def _sources(self, info: SymbolInfo) -> list[Source]:
        out: list[Source] = []
        if self._alpaca is not None and serves(info):
            out.append("alpaca")
        if self._yahoo is not None and info.type == "stock":
            out.append("yahoo")
        return out

    def _waiting(self, symbol: str, source: Source, today: date) -> bool:
        """Not read today, and not failed within ``RETRY_S`` (then it waits for its retry)."""
        failed = self._failed.get((symbol, source))
        recent = failed is not None and self._clock() - failed < RETRY_S
        return not recent and self._cache.fetched(symbol, source) != today

    def pending(self, infos: Iterable[SymbolInfo]) -> list[str]:
        """The symbols of ``infos`` with a source to read now: one that failed is not pending
        until its retry (the page stops asking)."""
        today = self._today()
        return [
            i.symbol
            for i in infos
            if any(self._waiting(i.symbol, s, today) for s in self._sources(i))
        ]

    def ask(self, infos: Iterable[SymbolInfo]) -> None:
        """Read these too (a chart's symbol in no watchlist), at the next pass, which starts now."""
        with self._lock:
            self._asked.update({i.symbol: i for i in infos})
        self._wake.set()

    def refresh(self) -> None:
        """One pass: every source not read today and not failed within ``RETRY_S``."""
        with self._lock:
            asked = list(self._asked.values())
        seen: dict[str, SymbolInfo] = {i.symbol: i for i in [*self._symbols(), *asked]}
        today = self._today()
        for info in seen.values():
            for source in self._sources(info):
                if self._stop.is_set():
                    return
                if not self._waiting(info.symbol, source, today):
                    continue
                try:
                    with self._background():
                        self._read(info, source, today)
                except Exception as exc:  # a provider's failure: asked again later
                    self._error = exc
                    logger.warning("Calendar: %s of %s failed", source, info.symbol, exc_info=True)
                    self._failed[(info.symbol, source)] = self._clock()
                else:
                    self._failed.pop((info.symbol, source), None)
                    self._cache.mark(info.symbol, source, today)
        # A few symbols' failures are their own. All of them, or most of a source's from
        # ``MANY`` on, are the source's or the network's.
        asked_of: list[tuple[str, Source]] = [
            (i.symbol, source) for i in seen.values() for source in self._sources(i)
        ]
        failed = [pair for pair in asked_of if pair in self._failed]
        self.failing = len({symbol for symbol, _ in failed})
        every, bad = (Counter(source for _, source in pairs) for pairs in (asked_of, failed))
        down = len(failed) == len(asked_of) or any(
            n >= MANY and 2 * n > every[source] for source, n in bad.items()
        )
        if failed and down and self.pulse.error is None:
            for pair in failed:
                self._failed[pair] -= RETRY_S - SOON_S
        self.pulse.end(self._error if failed and down else None)

    def _read(self, info: SymbolInfo, source: Source, today: date) -> None:
        if source == "alpaca":
            fetch = cast("AlpacaActions", self._alpaca)
            raw = fetch(info, START - MARGIN, today + AHEAD)
            events = alpaca_calendar(raw, alpaca_symbol(info.symbol), info.symbol)
            self._cache.replace(info.symbol, "alpaca", events)
        else:
            reports = cast("YahooEarnings", self._yahoo)(info)
            if reports:  # its list replaces what is held from its first report on (a date that
                # moved, past or coming, goes); older reports stay
                events = [_yahoo_event(info.symbol, r) for r in reports]
                self._cache.replace(info.symbol, "yahoo", events, keep_before=reports[0].day)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        self._thread.join(timeout=5.0)

    def _run(self) -> None:
        self.pulse.begin()
        while not self._stop.is_set():
            try:
                self.refresh()
            except Exception as exc:  # a pass that failed is retried at the next one
                logger.warning("The calendar refresh failed", exc_info=True)
                self.pulse.end(exc)
            self._wake.wait(POLL_S)
            self._wake.clear()
