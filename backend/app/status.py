# ruff: noqa: RUF001 - the page names as they are on screen
"""The background services' state (DH8, ADR 0298): what each does, whether it works, when it last
did, when it does next, and what to do when it does not. ``GET /api/status`` reads it now; the
monitor's thread looks once a minute, so the top bar's dot (``attention`` in ``/api/health``) and
the notification centre know with no page open.

A service is **late** by its own pace, and only once it had the time: counted from the later of its
last turn, its thread's start and the computer's waking (a gap in the monitor's own looks). A
service that is off (a setting, a missing key, OFFLINE) and one that nothing asks for are no fault.

One message a fault: it is written once the fault has held ``HOLD_S`` (a short loss of the network
is only on the dot), names every fault of that moment, and a service is named again only after it
worked as long. Which were told is kept in ``status.json``, so a restart does not tell them again.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Literal, cast

from pydantic import BaseModel, Field

from app.agent.service import AgentService
from app.data.alerts import AlertService
from app.data.backfill import BackfillQueue
from app.data.board import BoardService
from app.data.calendar_events import CalendarRefresher
from app.data.halt_feed import HaltFeed
from app.data.live import LiveFeeds
from app.data.news_service import NewsPoller
from app.data.spread_profile import SpreadProfiles
from app.data.trading_calendar import nyse_hours, nyse_last_close
from app.display import fmt, plural
from app.ledger.guard import GIVE_UP_S, GRACE_S, GuardService
from app.notify.service import Notifier
from app.pulse import Pulse, words
from app.settings_live import LiveSettings
from app.storage.backup import POLL_S as BACKUP_POLL_S
from app.storage.backup import BackupService
from app.storage.inbox import Link, NewMessage

logger = logging.getLogger(__name__)

LOOK_S = 60.0
HOLD_S = 900.0
#: Looks further apart than this: the computer slept, and every service starts over.
ASLEEP_S = 300.0
#: How long a service that turns every few seconds may take over one turn.
TURN_S = 600.0
#: An accounts' step walks models, the calendar's first pass reads every watchlist symbol.
LONG_S = 2 * 3600.0
#: The symbols whose history fails one after the other before it is the provider or the network.
MANY = 3

ServiceId = Literal[
    "history",
    "news",
    "calendar",
    "halts",
    "alerts",
    "telegram",
    "accounts",
    "guard",
    "backups",
    "prices",
    "board",
    "spreads",
    "runs",
]
State = Literal["working", "waiting", "off", "late", "failed"]
FAULTS = ("late", "failed")

OFFLINE = "Offline: only the saved data is read"
NO_KEYS = "It needs Alpaca's keys in .env (scripts/alpaca-keys)"


@dataclass(frozen=True)
class Found:
    """What a look at one service found."""

    state: State
    detail: str = ""
    last: float | None = None
    next: float | None = None
    error: str | None = None


class ServiceOut(BaseModel):
    """One background service, now."""

    id: ServiceId
    name: str
    about: str = Field(description="What it does")
    always: bool = Field(description="It runs all the time; else only while something asks")
    state: State
    detail: str = Field(description="What it does now, or why it is off")
    last: float | None = Field(description="When it last worked (UTC epoch seconds)")
    next: float | None = Field(description="When it does next, if it has a time")
    error: str | None = Field(description="The last failure's own words")
    help: str | None = Field(description="What to do, while it is late or failed")
    since: float | None = Field(description="Since when it is late or failed, as far as seen")


class ServicesOut(BaseModel):
    checked: float = Field(description="UTC epoch seconds")
    attention: int = Field(description="How many services are late or failed")
    services: list[ServiceOut]


@dataclass(frozen=True)
class Parts:
    """The services the monitor reads."""

    settings: LiveSettings
    offline: bool
    history: BackfillQueue
    news: NewsPoller | None
    calendar: CalendarRefresher | None
    halts: HaltFeed | None
    alerts: AlertService
    telegram: Notifier
    accounts: AgentService
    guard: GuardService
    backups: BackupService
    prices: LiveFeeds | None
    board: BoardService
    spreads: SpreadProfiles
    runs: Callable[[], list[str]]  # the names of the long runs going on


def beat(pulse: Pulse, now: float, awake: float, allow: float, detail: str = "") -> Found:
    """A loop by its ``pulse``: failed, late (no turn ended for ``allow`` seconds since its last,
    its start or the computer's waking ``awake``), working, or not yet through its first turn."""
    if pulse.started is None:
        return Found("waiting", "Not started")
    if now - max(pulse.turned or 0.0, pulse.started, awake) > allow:
        return Found("late", detail, pulse.worked, error=pulse.error)
    if pulse.error is not None:
        return Found("failed", detail, pulse.worked, error=pulse.error)
    if pulse.worked is None:
        return Found("waiting", "Its first turn has not ended yet")
    return Found("working", detail, pulse.worked)


def _stream(state: str, detail: str, now: float, told: str) -> Found:
    if state == "live":
        return Found("working", told, now)
    if detail:  # a connection that failed, tried again
        return Found("failed", error=detail)
    return Found("waiting", "Connecting")


def _history(p: Parts, now: float, awake: float) -> Found:  # noqa: PLR0911 - a state a line
    if p.offline:
        return Found("off", OFFLINE)
    s, pulse = p.history.status(), p.history.pulse
    if pulse.error is not None:  # the queue's own: a full disk, a locked app.db
        return Found("failed", "", pulse.worked, error=pulse.error)
    states = Counter(r.state for r in s.rows)
    # A provider that does not answer is asked no more for a while, so the others only wait.
    held = states["queued"] and s.failing_since is not None and now - s.failing_since > TURN_S
    if s.failing >= MANY or held:
        detail = f"{plural(s.failing, 'symbol')} failed, and none was read since"
        return Found("failed", detail, None, s.retry_at, s.last_error)
    bad = states["error"]
    beside = f"; {plural(bad, 'symbol')} could not be read" if bad else ""
    if s.current is not None:
        what = f"Downloading {s.current.symbol}{beside}"
        if now - max(s.current_since or 0.0, awake) > LONG_S:
            return Found("late", what, s.current_since)
        return Found("working", what, now)
    if s.blocked:
        return Found("waiting", "Another process downloads (scripts/backfill)")
    if states["queued"]:
        return Found(
            "waiting", f"{plural(states['queued'], 'symbol')} to go{beside}", None, s.retry_at
        )
    if states["idle"]:
        return Found(
            "working", f"The daily bars are here; the intraday ones are paused{beside}", now
        )
    return Found("working", f"Everything asked for is here{beside}", now)


def _telegram(p: Parts, now: float, awake: float) -> Found:
    s = p.telegram.status()
    if s.state in ("offline", "not_set_up", "off"):
        why = {
            "offline": OFFLINE,
            "not_set_up": "The bot is not set up (scripts/telegram-setup)",
            "off": "Off in Settings › Notifications",
        }
        return Found("off", why[s.state], s.last_sent)
    waits = f"{plural(s.pending, 'message')} to send" if s.pending else "Nothing waits to be sent"
    if s.state == "quiet":
        waits += ", in the quiet hours"
    turn = beat(p.telegram.pulse, now, awake, TURN_S, waits)
    if turn.state in ("working", "waiting") and s.state == "error":
        # One message lost is told, and is no fault: nothing waits, and the next one may go.
        if p.telegram.refused or (s.pending and p.telegram.stuck):
            return Found("failed", waits, s.last_sent, error=s.last_error)
        return Found(turn.state, f"The last message was lost: {s.last_error}", s.last_sent)
    return Found(turn.state, turn.detail, s.last_sent, error=turn.error)


def _guard(p: Parts, now: float, awake: float) -> Found:
    pulse, checked = p.guard.pulse, p.guard.state().checked
    close = nyse_last_close(now)
    done = checked is not None and checked >= datetime.fromtimestamp(close, UTC).date()
    last = None if checked is None else float(_close_of(checked))
    if pulse.started is None:
        return Found("waiting", "Not started", last)
    closes = nyse_hours()[2]
    due = float(closes[min(closes.searchsorted(now, side="right"), len(closes) - 1)]) + GRACE_S
    if pulse.error is not None:
        return Found("failed", "", last, error=pulse.error)
    if done:
        return Found("working", "The last session's closes were checked", last, due)
    if now - max(close + GIVE_UP_S, pulse.started, awake) > LONG_S:
        return Found("late", "The last session's closes were not checked", last)
    return Found("working", "Waits for the last session's closes", last)


def _close_of(day: date) -> int:
    """The New York close of session ``day`` (UTC seconds)."""
    return nyse_last_close(
        datetime.combine(day + timedelta(days=1), datetime.min.time(), UTC).timestamp()
    )


def _backups(p: Parts, now: float, awake: float) -> Found:
    s = p.backups.status()
    last, due = p.backups.last_and_next()
    at = None if last is None else last.timestamp()
    if s.stale and now - awake <= BACKUP_POLL_S + TURN_S:  # its thread looks once an hour
        return Found("waiting", "The daily copy is due, and is made within the hour", at)
    if s.stale:
        return Found("late", s.warning or "", at, due.timestamp())
    if s.warning is not None:
        return Found("failed", "", at, due.timestamp(), s.warning)
    if last is None:
        return Found("waiting", "No backup yet", None, due.timestamp())
    where = "In ChartLab's folder"
    if s.mirror is not None:
        where = (
            "Here and in the second folder" if s.copied else "Here, and next in the second folder"
        )
    return Found("working", where, at, due.timestamp())


def _news(p: Parts, now: float, awake: float) -> Found:
    if p.news is None:
        return Found("off", _keys(p))
    every, turned = p.settings.news_poll_s(), p.news.pulse.turned
    found = beat(p.news.pulse, now, awake, 2 * every + TURN_S)
    return replace(found, next=None if turned is None else turned + every)


def _calendar(p: Parts, now: float, awake: float) -> Found:
    if p.calendar is None:
        return Found("off", OFFLINE if p.offline else "No provider has the events")
    left = p.calendar.failing
    detail = f"{plural(left, 'symbol')} could not be read today" if left else ""
    return beat(p.calendar.pulse, now, awake, LONG_S, detail)


def _halts(p: Parts, now: float, awake: float) -> Found:
    del awake
    return Found("off", _keys(p)) if p.halts is None else _stream(*p.halts.status, now, "Connected")


def _alerts(p: Parts, now: float, awake: float) -> Found:
    active = sum(a.active for a in p.alerts.snapshot().alerts)
    if active == 0:
        return Found("waiting", "No alert is active")
    return beat(p.alerts.pulse, now, awake, TURN_S, plural(active, "active alert"))


def _accounts(p: Parts, now: float, awake: float) -> Found:
    return beat(p.accounts.pulse, now, awake, LONG_S)


def _prices(p: Parts, now: float, awake: float) -> Found:
    del awake
    if p.prices is None:
        return Found("off", _keys(p))
    s = p.prices.health()
    if s is None:
        return Found("waiting", "Nothing on screen has a live price")
    return _stream(s.state, s.detail, now, plural(len(s.streamed) + len(s.polled), "symbol"))


def _board(p: Parts, now: float, awake: float) -> Found:
    if not p.board.watched():
        return Found("waiting", "The Watch board is closed")
    return beat(p.board.pulse, now, awake, TURN_S)


def _spreads(p: Parts, now: float, awake: float) -> Found:
    del awake
    symbol, queued = p.spreads.busy()
    if symbol is None:
        return Found("waiting", "No table is asked for")
    after = f", {fmt(queued, 'count')} more after it" if queued else ""
    return Found("working", f"{symbol}{after}", now)


def _runs(p: Parts, now: float, awake: float) -> Found:
    del awake
    names = p.runs()
    if not names:
        return Found("waiting", "No run is going on")
    return Found("working", f"Running: {', '.join(names)}", now)


def _keys(p: Parts) -> str:
    return OFFLINE if p.offline else NO_KEYS


@dataclass(frozen=True)
class Service:
    id: ServiceId
    name: str
    look: Callable[[Parts, float, float], Found]  # at now, awake since
    about: str
    help: str = ""
    always: bool = True


SERVICES = (
    Service(
        "history",
        "History",
        _history,
        "Downloads the bars, the dividends and the headlines of every symbol, back to the first",
        "It tries again by itself. If it goes on, check the internet connection and the provider's"
        " keys, then the symbols' errors in Settings › Market data",
    ),
    Service(
        "news",
        "News",
        _news,
        "Reads the newest headlines of the stocks and ETFs",
        "It tries again by itself. If it goes on, check the internet connection and Alpaca's keys",
    ),
    Service(
        "calendar",
        "Calendar",
        _calendar,
        "Reads the coming earnings, dividends and splits of the watchlists, once a day",
        "It tries again within the hour. If it goes on, check the internet connection",
    ),
    Service(
        "halts",
        "Trading halts",
        _halts,
        "Records the halts of the stocks and ETFs as they happen",
        "It connects again by itself. Close a second ChartLab, or check Alpaca's keys, if it says"
        " so",
    ),
    Service(
        "alerts",
        "Alerts",
        _alerts,
        "Checks the alerts and the watchers",
        "Restart ChartLab. Alerts that crossed meanwhile ring late, marked so",
    ),
    Service(
        "telegram",
        "Telegram",
        _telegram,
        "Sends what rang to your phone",
        "It tries again by itself. Send a test from Settings › Notifications to see it work",
    ),
    Service(
        "accounts",
        "Paper accounts",
        _accounts,
        "Runs the paper accounts and the recommendation boards on each closed bar",
        "Open Agents › Accounts: the account named here says more. The others go on",
    ),
    Service(
        "guard",
        "Portfolio rules",
        _guard,
        "Checks your portfolio's rules after each New York close",
        "It tries again within 15 minutes. Check now is in Portfolio › Risk",
    ),
    Service(
        "backups",
        "Backups",
        _backups,
        "Copies app.db every day, to the second folder too when there is one",
        "Back up now is in Settings › Storage. Check that the folder is there and has room",
    ),
    Service(
        "prices",
        "Live prices",
        _prices,
        "Streams the prices of what the pages and the alerts watch",
        "It connects again by itself. Close a second ChartLab, or check Alpaca's keys, if it says"
        " so",
        always=False,
    ),
    Service(
        "board",
        "Watch board",
        _board,
        "Refreshes the open board's prices",
        "Close the Watch board and open it again",
        always=False,
    ),
    Service(
        "spreads",
        "Spread tables",
        _spreads,
        "Fills a symbol's table of bid-ask spreads by the time of day",
        always=False,
    ),
    Service(
        "runs",
        "Long runs",
        _runs,
        "The research, the boards and the planner's runs, each started from its page or by night",
        always=False,
    ),
)


class Monitor:
    """The looks (module docstring); thread-safe."""

    def __init__(
        self,
        parts: Parts,
        path: Path,
        say: Callable[[Sequence[NewMessage]], None],
        *,
        secrets: Callable[[], Sequence[str]] = tuple,
        clock: Callable[[], float] = time.time,
        thread: bool = True,
    ) -> None:
        self._parts, self._path, self._say = parts, path, say
        self._secrets, self._clock = secrets, clock
        self._lock = threading.Lock()
        self._since: dict[ServiceId, float] = {}  # each fault, since when
        self._well: dict[ServiceId, float] = {}  # each that works or is off, since when
        self._told = self._read_told()
        self._awake = self._looked = clock()
        self.attention = 0  # the last look's, for the dot
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        if thread:
            self._thread = threading.Thread(target=self._loop, name="status", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    def look(self) -> ServicesOut:
        """Every service now; a fault that has held long enough is told, once."""
        with self._lock:
            now = self._clock()
            if now - self._looked > ASLEEP_S:
                self._awake = now
                # Nor did a fault hold while it slept.
                self._since = dict.fromkeys(self._since, now)
            self._looked = now
            services = [self._one(s, now) for s in SERVICES]
            self.attention = sum(s.state in FAULTS for s in services)
            self._tell(services, now)
            return ServicesOut(checked=now, attention=self.attention, services=services)

    def _one(self, service: Service, now: float) -> ServiceOut:
        try:
            found = service.look(self._parts, now, self._awake)
        except Exception as exc:  # a service that cannot be read is a fault, not a broken page
            logger.exception("Reading the state of %s failed", service.id)
            found = Found("failed", "Its state could not be read", error=words(exc))
        fault = found.state in FAULTS
        if fault:
            self._since.setdefault(service.id, now)
        else:
            self._since.pop(service.id, None)
        return ServiceOut(
            id=service.id,
            name=service.name,
            about=service.about,
            always=service.always,
            state=found.state,
            detail=found.detail,
            last=found.last,
            next=found.next,
            error=None if found.error is None else self._scrub(found.error),
            help=(service.help or None) if fault else None,
            since=self._since.get(service.id),
        )

    def _scrub(self, text: str) -> str:
        """``text`` with no key in it: an error can carry the address it asked."""
        for secret in self._secrets():
            text = text.replace(secret, "***")
        return text[:500]

    # ------------------------------------------------------------------ the messages

    def _tell(self, services: Sequence[ServiceOut], now: float) -> None:
        for s in services:
            if s.state in ("working", "off"):
                self._well.setdefault(s.id, now)
            elif s.state in FAULTS:
                self._well.pop(s.id, None)
        # A restarted service "works" until its first turn fails: only what lasts ends a fault.
        told: set[ServiceId] = {i for i in self._told if now - self._well.get(i, now) < HOLD_S}
        # A failed backup writes its own message, at once.
        faults = [
            s
            for s in services
            if s.since is not None
            and s.id not in told
            and not (s.id == "backups" and s.state == "failed")
        ]
        if any(now - cast("float", s.since) >= HOLD_S for s in faults):
            self._say([message(faults, now)])
            told |= {s.id for s in faults}
        if told != self._told:
            self._told = told
            try:
                self._path.write_text(json.dumps(sorted(told)), encoding="utf-8")
            except OSError:
                logger.exception("Keeping what the status told failed")

    def _read_told(self) -> set[ServiceId]:
        try:
            kept: object = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):  # none yet, or a write cut short
            return set()
        return {s.id for s in SERVICES if isinstance(kept, list) and s.id in kept}

    def _loop(self) -> None:
        while not self._stop.wait(LOOK_S):
            try:
                self.look()
            except Exception:
                logger.exception("The look at the background services failed")


def message(faults: Sequence[ServiceOut], now: float) -> NewMessage:
    """The notification centre's message of these faults."""
    say = {"late": "late", "failed": "not working"}
    lines = [f"{s.name}: {say[s.state]}" for s in faults]
    if len(faults) == 1:
        [title], body = lines, [faults[0].error, faults[0].help]
    else:
        title = f"{plural(len(faults), 'background service')} need attention"
        body = [
            line + (f" ({s.error})" if s.error else "")
            for line, s in zip(lines, faults, strict=True)
        ]
    return NewMessage(
        kind="service",
        title=title,
        body="\n".join(line for line in body if line)[:2000],
        link=Link(view="status"),
        key=f"service:{faults[0].id}:{int(now)}",
    )
