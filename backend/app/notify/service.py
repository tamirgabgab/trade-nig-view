"""The Telegram outbox and its sender (NT1, ADR 0162).

* **The outbox** (``notify_outbox`` in ``app.db``): one row per alert firing, keyed ``alert:<seq>``
  (an alert's ``seq`` is never reused, a cleared log included), so a firing handed twice (a
  restart's reconciliation) is stored once. The text is composed when the row is sent, so one
  sender makes a check's single message, the quiet hours' summary and the late batch after a gap.
  Rows go in order (by row id); a row not sent within Settings' stale hours (quiet hours not
  counted) is marked ``stale`` and kept, never dropped silently.
* **Handing over.** The alerts call :meth:`Notifier.enqueue` after a check stored its firings
  (``app.data.alerts``). The handover writes the last ``seq`` it saw in the same transaction as
  the rows, so a crash between the alerts' save and the handover leaves firings newer than that
  ``seq`` in the alerts' log: :meth:`Notifier.reconcile` hands them over at the start, marked late.
  A firing is stored once and sent at most once.
* **An unknown outcome** (the request left and no answer came) marks its rows ``unconfirmed``: they
  may have arrived, so they are never resent, and Settings > Notifications shows them.
* **Sending:** one message a second (the client's bucket); a 429 waits Telegram's ``retry_after``;
  no connection retries with exponential backoff and jitter, and three failures in a row open the
  circuit breaker for five minutes; a refused token or chat holds the whole queue for 15 minutes
  (the setup has to run again) while its rows age toward stale; a message Telegram refuses (400) is
  marked ``failed`` and the next goes.
* **Quiet hours** (Settings > Dates' time zone): nothing is sent; what rang meanwhile waits and goes
  as one summary when they end, or is stored ``dropped`` (Settings' choice).
* **The daily cap** counts the alert messages sent since midnight; past it a day's alert rows are
  ``capped`` and one message says so. System messages are not counted, except the research
  agent's nightly proposals (NT7).
* **A gap**: a heartbeat in ``app.db`` every minute; a start or a wake (a sleeping computer suspends
  the process) finding it older than Settings' minutes sends "back up after a gap", after
  :data:`SETTLE_S` so it can count the alerts the first checks found. And a daily "alive" message.

Nothing is sent with ``OFFLINE=1``, without the bot in ``.env`` or with Telegram off in Settings;
the firings of such a time are not queued for later.
"""

from __future__ import annotations

import json
import logging
import random
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal, cast
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from app.data.alerts import Alert, Fired
from app.data.ratelimit import CircuitBreaker
from app.display import fmt
from app.errors import ChartLabError
from app.models.settings import AppSettings, Channels, Dates, Notifications
from app.notify.telegram import MAX_TEXT, Telegram, TelegramError
from app.pulse import Pulse
from app.storage.documents import connect

logger = logging.getLogger(__name__)

MINUTE, HOUR, DAY = 60, 3600, 86400
HEARTBEAT_S = 60.0
SETTLE_S = 75.0  # a gap's message waits this long for the first checks' late alerts
HOLD_S = 15 * 60.0  # a refused token or chat holds the queue this long
BACKOFF_MAX_S = 300.0
KEEP_S = 7 * 86400.0  # sent, stale and refused rows are kept a week
FOOTER = "Condition met, not a recommendation; paper only."

State = Literal["pending", "sent", "stale", "dropped", "capped", "failed", "unconfirmed"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS notify_outbox (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    key      TEXT NOT NULL UNIQUE,
    batch    TEXT NOT NULL,
    created  REAL NOT NULL,
    body     TEXT NOT NULL,
    state    TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    error    TEXT,
    sent_at  REAL
);
CREATE TABLE IF NOT EXISTS notify_meta (name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class NotifyError(ChartLabError):
    status = 422
    code = "notify_unavailable"


class TelegramRefusedError(ChartLabError):
    status = 502
    code = "telegram_refused"


class NotifyStatus(BaseModel):
    """Settings > Notifications' Telegram state (never a token or a chat id)."""

    configured: bool = Field(description="The bot's token and chat id are in .env")
    offline: bool
    state: Literal["offline", "not_set_up", "off", "error", "quiet", "ok"]
    last_sent: float | None = Field(default=None, description="UTC epoch seconds")
    last_error: str | None = None
    pending: int = 0
    stale: int = 0
    unconfirmed: int = 0
    failed: int = 0
    sent_today: int = 0


@dataclass(frozen=True)
class Row:
    id: int
    key: str
    batch: str
    created: float
    body: dict[str, object]
    attempts: int


class Outbox:
    """The rows and the sender's few values (``notify_meta``) in ``app.db``; thread-safe."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def add(
        self,
        rows: Sequence[tuple[str, float, dict[str, object], State]],
        batch: str,
        handed: int | None = None,
    ) -> None:
        """Store ``rows`` (key, created, body, state) unless their key is stored; and the last
        handed ``seq``, in the same transaction."""
        with self._lock, self._conn:
            self._conn.executemany(
                "INSERT OR IGNORE INTO notify_outbox (key, batch, created, body, state) "
                "VALUES (?, ?, ?, ?, ?)",
                [(k, batch, c, json.dumps(b), s) for k, c, b, s in rows],
            )
            if handed is not None:
                self._put("handed_seq", str(max(handed, int(self._get("handed_seq") or 0))))

    def pending(self) -> list[Row]:
        with self._lock:
            found = self._conn.execute(
                "SELECT id, key, batch, created, body, attempts FROM notify_outbox "
                "WHERE state = 'pending' ORDER BY id"
            ).fetchall()
        return [
            Row(i, k, b, c, cast(dict[str, object], json.loads(d)), a) for i, k, b, c, d, a in found
        ]

    def mark(
        self,
        ids: Sequence[int],
        state: State | None = None,
        *,
        error: str | None = None,
        sent_at: float | None = None,
        tried: bool = False,
    ) -> None:
        """Set the rows' state (or only count an attempt) and their error."""
        with self._lock, self._conn:
            self._conn.executemany(
                "UPDATE notify_outbox SET state = COALESCE(?, state), error = ?, "
                "sent_at = COALESCE(?, sent_at), attempts = attempts + ? WHERE id = ?",
                [(state, error, sent_at, int(tried), i) for i in ids],
            )

    def counts(self) -> dict[str, int]:
        with self._lock:
            return dict(
                self._conn.execute(
                    "SELECT state, COUNT(*) FROM notify_outbox GROUP BY state"
                ).fetchall()
            )

    def prune(self, before: float) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "DELETE FROM notify_outbox WHERE state != 'pending' AND created < ?", (before,)
            )

    def meta(self, name: str) -> str | None:
        with self._lock:
            return self._get(name)

    def put(self, **values: str) -> None:
        with self._lock, self._conn:
            for name, value in values.items():
                self._put(name, value)

    def close(self) -> None:
        self._conn.close()

    def _get(self, name: str) -> str | None:
        row = self._conn.execute("SELECT value FROM notify_meta WHERE name = ?", (name,)).fetchone()
        return None if row is None else str(row[0])

    def _put(self, name: str, value: str) -> None:
        self._conn.execute(
            "INSERT INTO notify_meta (name, value) VALUES (?, ?) "
            "ON CONFLICT(name) DO UPDATE SET value = excluded.value",
            (name, value),
        )


# ---------------------------------------------------------------------------- times and words


def zone_of(dates: Dates) -> ZoneInfo:
    """Settings > Dates' zone; "exchange" names no zone (no symbol here): UTC, as the meter."""
    return ZoneInfo(dates.time_zone if dates.time_zone != "exchange" else "UTC")


def _hhmm(text: str) -> tuple[int, int]:
    hours, minutes = text.split(":")
    return int(hours), int(minutes)


def quiet_end(t: float, n: Notifications, zone: ZoneInfo) -> float | None:
    """The end of the quiet window ``t`` is in (UTC s); None when it is in none."""
    if not n.quiet or n.quiet_from == n.quiet_to:
        return None
    local = datetime.fromtimestamp(t, zone)
    start, end = _hhmm(n.quiet_from), _hhmm(n.quiet_to)
    now = (local.hour, local.minute)
    if start < end:
        inside, day = start <= now < end, local.date()
    else:  # over midnight
        inside = now >= start or now < end
        day = local.date() + timedelta(days=1) if now >= start else local.date()
    if not inside:
        return None
    return datetime(day.year, day.month, day.day, *end, tzinfo=zone).timestamp()


def awake(start: float, end: float, n: Notifications, zone: ZoneInfo) -> float:
    """The seconds of ``[start, end]`` outside the quiet hours."""
    if not n.quiet or n.quiet_from == n.quiet_to:
        return end - start
    total, t = 0.0, start
    while t < end:
        quiet = quiet_end(t, n, zone)
        if quiet is not None:
            t = quiet
            continue
        local = datetime.fromtimestamp(t, zone)
        begins = datetime(local.year, local.month, local.day, *_hhmm(n.quiet_from), tzinfo=zone)
        if begins.timestamp() <= t:
            begins += timedelta(days=1)
        total += min(begins.timestamp(), end) - t
        t = begins.timestamp()
    return total


def clock_text(t: float, dates: Dates, now: float) -> str:
    """A time of day as Settings > Dates writes it, with its date when not today's."""
    zone = zone_of(dates)
    local = datetime.fromtimestamp(t, zone)
    text = local.strftime("%H:%M" if dates.clock == "24h" else "%I:%M %p")
    if local.date() != datetime.fromtimestamp(now, zone).date():
        day = {"dmy": "%d/%m/%Y", "iso": "%Y-%m-%d", "mdy": "%m/%d/%Y", "named": "%d %b %Y"}
        text = f"{local.strftime(day[dates.format])} {text}"
    return text


def duration(seconds: float) -> str:
    """``12 s``, ``5 min``, ``2 h 10 min``, ``3 d 4 h``."""
    s = max(0, round(seconds))
    if s < MINUTE:
        return f"{fmt(s, 'count')} s"
    if s < HOUR:
        return f"{fmt(s // MINUTE, 'count')} min"
    if s < DAY:
        return f"{fmt(s // HOUR, 'count')} h {fmt(s % HOUR // MINUTE, 'count')} min"
    return f"{fmt(s // DAY, 'count')} d {fmt(s % DAY // HOUR, 'count')} h"


def alert_line(body: Mapping[str, object], dates: Dates, now: float) -> str:
    """One firing in words: its title, the price, its time and age, late when it was."""
    fired = Fired.model_validate(body)
    parts = [fired.title]
    if fired.price is not None:
        decimals = body.get("decimals")
        tick = decimals if isinstance(decimals, int) else None
        parts.append(f"price {fmt(fired.price, 'price', decimals=tick)}")
    parts.append(f"at {clock_text(fired.time, dates, now)}")
    if now - fired.time >= MINUTE:
        parts.append(f"({duration(now - fired.time)} ago)")
    if fired.late or body.get("handed_late"):
        due = f", due {clock_text(fired.due, dates, now)}" if fired.due is not None else ""
        parts.append(f"late: ChartLab was not running{due}")
    if fired.earlier:
        parts.append(f"after {fmt(fired.earlier, 'count')} earlier bars")
    return " · ".join(parts)


def compose(head: str, lines: Sequence[str]) -> str:
    """A message: the head, the lines while they fit under Telegram's limit, the footer."""
    room = MAX_TEXT - len(head) - len(FOOTER) - 40
    shown: list[str] = []
    for line in lines:
        if sum(len(x) + 1 for x in shown) + len(line) + 1 > room:
            break
        shown.append(line)
    more = len(lines) - len(shown)
    tail = [f"… and {fmt(more, 'count')} more in ChartLab"] if more else []
    return "\n".join([head, *shown, *tail, "", FOOTER])


def _alert_row(row: Row) -> bool:
    """An alert's firing (not a system message, not a follow-up's line)."""
    return row.body.get("system") is None and "follow_up" not in row.body


# ---------------------------------------------------------------------------- the sender


class Notifier:
    """The outbox's sender and the alerts' handover (module docstring); thread-safe."""

    def __init__(
        self,
        outbox: Outbox,
        client: Telegram | None,
        *,
        settings: Callable[[], AppSettings],
        offline: Callable[[], bool] = lambda: False,
        active: Callable[[], int] = lambda: 0,
        decimals: Callable[[str], int | None] = lambda _: None,
        name: Callable[[str], str] = lambda symbol: symbol,
        clock: Callable[[], float] = time.time,
        rng: random.Random | None = None,
    ) -> None:
        self._outbox, self._client, self._settings = outbox, client, settings
        self._offline, self._active, self._clock = offline, active, clock
        self._decimals, self._name = decimals, name
        self._rng = rng or random.Random()  # noqa: S311 - jitter, not cryptography
        handed = outbox.meta("handed_seq")
        self._handed_at_start = None if handed is None else int(handed)
        self._breaker = CircuitBreaker(threshold=3, cooldown_s=BACKOFF_MAX_S, clock=clock)
        self._retry_at = 0.0
        self._beat_at = self._pruned_at = 0.0
        self._error: str | None = outbox.meta("last_error")
        self._wake, self._stop = threading.Event(), threading.Event()
        self._thread: threading.Thread | None = None
        self.pulse = Pulse()
        self.refused = False  # the last error is the bot's or the chat's: nothing can be sent
        self.stuck = False  # the last try failed, and its message is tried again

    # ------------------------------------------------------------ the alerts' side

    def enqueue(self, rang: Sequence[tuple[Fired, Alert]], *, late: bool = False) -> None:
        """Queue a check's firings that ring Telegram as one batch (module docstring)."""
        if not rang:
            return
        settings = self._settings()
        n = settings.notifications
        rows: list[tuple[str, float, dict[str, object], State]] = []
        if self._channel(settings):
            zone = zone_of(settings.dates)
            for fired, alert in rang:
                if fired.symbol in alert.muted_symbols:  # muted on the live board (NT6)
                    continue
                kind = fired.kind or ("plan" if alert.plan else alert.rule.kind)
                rings = n.channels.get(kind, Channels()).telegram
                if alert.telegram if alert.telegram is not None else rings:
                    body: dict[str, object] = fired.model_dump(mode="json")
                    body["decimals"] = self._decimals(fired.symbol)  # the symbol's tick
                    body["name"] = self._name(fired.symbol)  # its short name (FL1, ADR 0245)
                    if late:
                        body["handed_late"] = True
                    drop = n.quiet_drop and quiet_end(fired.time, n, zone) is not None
                    rows.append(
                        (f"alert:{fired.seq}", fired.time, body, "dropped" if drop else "pending")
                    )
        first = min(f.seq for f, _ in rang)
        self._outbox.add(
            rows, f"{'late' if late else 'check'}:{first}", max(f.seq for f, _ in rang)
        )
        self._wake.set()

    def enqueue_follow_ups(self, lines: Sequence[tuple[str, float, str, str]]) -> None:
        """Queue the follow-ups' check-ins and exits (NT4): (key, when, text, symbol) each, one
        batch, when the Follow-up channel rings Telegram (a muted board row's lines never reach
        here, NT8); counted toward the daily cap and held through the quiet hours as an alert is."""
        settings = self._settings()
        n = settings.notifications
        if not lines or not self._channel(settings):
            return
        if not n.channels.get("follow_up", Channels()).telegram:
            return
        zone = zone_of(settings.dates)
        rows: list[tuple[str, float, dict[str, object], State]] = [
            (
                key,
                at,
                {"follow_up": text, "symbol": symbol, "name": self._name(symbol)},
                "dropped" if n.quiet_drop and quiet_end(at, n, zone) is not None else "pending",
            )
            for key, at, text, symbol in lines
        ]
        self._outbox.add(rows, f"follow:{min(at for _, at, _, _ in lines)}")
        self._wake.set()

    def enqueue_text(self, key: str, text: str) -> None:
        """Queue ``text`` as one message of its own: the research agent's new nightly proposals
        (NT7), the portfolio's rules (RM4)."""
        if not self._channel(self._settings()):
            return
        self._outbox.add([(key, self._clock(), {"system": "agent", "text": text}, "pending")], key)
        self._wake.set()

    def reconcile(self, log: Sequence[Fired], alerts: Mapping[str, Alert]) -> None:
        """At the start: hand over the firings the alerts stored but never handed (a crash
        between the two writes), marked late; the first start hands over none (history)."""
        newest = max((f.seq for f in log), default=0)
        since = self._handed_at_start
        if since is None:
            self._outbox.add([], "start", newest)
            return
        missed = [
            (f, alerts[f.alert_id]) for f in reversed(log) if f.seq > since and f.alert_id in alerts
        ]
        self.enqueue(missed, late=True)

    # ------------------------------------------------------------ the thread

    def start(self) -> None:
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="notify")
            self._thread.start()

    def stop(self, timeout: float = 20.0) -> None:
        """Stop the thread; it closes the outbox after its turn, so a message being sent is
        still marked sent (a send can take the client's 15 s timeouts)."""
        self._stop.set()
        self._wake.set()
        if self._thread is None:
            self._close()
        else:
            self._thread.join(timeout)

    def _close(self) -> None:
        self._outbox.close()
        if self._client is not None:
            self._client.close()

    def _run(self) -> None:
        self.pulse.begin()
        try:
            while not self._stop.is_set():
                try:
                    busy = self.step()
                except Exception as exc:  # the thread outlives anything (a locked app.db, a bug)
                    logger.exception("Sending the notifications failed")
                    busy = False
                    self.pulse.end(exc)
                else:
                    self.pulse.end()
                self._wake.wait(0.2 if busy else 5.0)
                self._wake.clear()
        finally:
            self._close()

    def step(self) -> bool:
        """One turn: the heartbeat (a gap), the alive message, then at most one message sent.
        Whether there is more to do now."""
        now, settings = self._clock(), self._settings()
        self._beat(now, settings)
        if now - self._pruned_at > HOUR:
            self._pruned_at = now
            self._outbox.prune(now - KEEP_S)
        if not self._channel(settings):
            return False
        self._alive(now, settings)
        return self._send(now, settings)

    def _channel(self, settings: AppSettings) -> bool:
        return self._client is not None and not self._offline() and settings.notifications.telegram

    def _beat(self, now: float, settings: AppSettings) -> None:
        if now - self._beat_at < HEARTBEAT_S:
            return
        n = settings.notifications
        last = self._outbox.meta("heartbeat")
        gap = last is not None and now - float(last) >= n.gap_minutes * MINUTE
        if gap and last is not None and n.gap_message and self._channel(settings):
            body: dict[str, object] = {"system": "gap", "from": float(last), "to": now}
            self._outbox.add([(f"gap:{int(now)}", now, body, "pending")], f"gap:{int(now)}")
        self._beat_at = now
        self._outbox.put(heartbeat=str(now))

    def _alive(self, now: float, settings: AppSettings) -> None:
        n = settings.notifications
        local = datetime.fromtimestamp(now, zone_of(settings.dates))
        day = local.date().isoformat()
        if not n.alive or (local.hour, local.minute) < _hhmm(n.alive_at):
            return
        if self._outbox.meta("alive_day") != day:
            self._outbox.add(
                [(f"alive:{day}", now, {"system": "alive"}, "pending")], f"alive:{day}"
            )
            self._outbox.put(alive_day=day)

    def _send(self, now: float, settings: AppSettings) -> bool:
        n, zone = settings.notifications, zone_of(settings.dates)
        rows = self._outbox.pending()
        while rows:
            head = rows[0]
            ends = quiet_end(head.created, n, zone)
            if awake(head.created, now, n, zone) > n.stale_hours * HOUR:
                self._outbox.mark([head.id], "stale", error="Not sent in time")
                rows.pop(0)
                continue
            quiet = quiet_end(now, n, zone) is not None
            self.stuck = self.stuck and not quiet  # then it waits for the hours, not for Telegram
            if quiet or now < self._retry_at:
                return False
            if not self._breaker.allow():
                return False
            if head.body.get("system") == "gap" and now < cast(float, head.body["to"]) + SETTLE_S:
                return False
            batch = self._batch(rows, ends, n, zone)
            # The agent's proposals count toward the cap (NT7's answer); the other system lines not.
            system = head.body.get("system") not in (None, "agent")
            day = datetime.fromtimestamp(now, zone).date().isoformat()
            sent_today = int(self._outbox.meta(f"sent:{day}") or 0)
            if not system and sent_today >= n.daily_cap:
                self._outbox.mark([r.id for r in batch], "capped", error="Over the daily cap")
                self._outbox.add([(f"cap:{day}", now, {"system": "cap"}, "pending")], f"cap:{day}")
                return True
            text = self._text(batch, rows, ends, now, settings)
            return self._deliver(batch, text, now, None if system else day, sent_today)
        return False

    def _batch(
        self, rows: list[Row], ends: float | None, n: Notifications, zone: ZoneInfo
    ) -> list[Row]:
        """The rows of the head's message: its quiet window's alerts, its check's, or itself."""
        head = rows[0]
        if head.body.get("system") is not None:
            return [head]
        batch: list[Row] = []
        for row in rows:
            if row.body.get("system") is not None:
                break
            same = quiet_end(row.created, n, zone) == ends if ends else row.batch == head.batch
            if not same:
                break
            batch.append(row)
        return batch

    def _text(
        self, batch: list[Row], rows: list[Row], ends: float | None, now: float, s: AppSettings
    ) -> str:
        head = batch[0].body
        system = head.get("system")
        if system == "gap":
            since = cast(float, head["from"])
            back = cast(float, head["to"])
            after = sum(1 for r in rows if _alert_row(r) and r.created >= since)
            return (
                f"ChartLab is back up after a gap: it was not running (or the computer slept) "
                f"from {clock_text(since, s.dates, now)} to {clock_text(back, s.dates, now)} "
                f"({duration(back - since)}); alerts were not checked meanwhile. "
                f"Alerts that rang since it came back: {fmt(after, 'count')}."
            )
        if system == "alive":
            last = self._outbox.meta("last_sent")
            sent = f"; last message {clock_text(float(last), s.dates, now)}" if last else ""
            return (
                f"ChartLab is running: {fmt(self._active(), 'count')} active alerts{sent}. "
                "Paper only."
            )
        if system == "agent":
            return str(head["text"])
        if system == "cap":
            return (
                f"ChartLab: the daily cap of {fmt(s.notifications.daily_cap, 'count')} Telegram "
                "messages is reached. Today's other alerts stay in ChartLab's Alerts."
            )
        lines = [
            alert_line(r.body, s.dates, now) if _alert_row(r) else str(r.body["follow_up"])
            for r in batch
        ]
        follow = not any(_alert_row(r) for r in batch)  # NT4's check-ins and exits only
        what = "follow-ups" if follow else "alerts"
        if ends is not None:
            n = s.notifications
            quiet = f"{n.quiet_from} to {n.quiet_to}"
            title = f"ChartLab: {fmt(len(batch), 'count')} {what} while quiet ({quiet})"
        elif len(batch) == 1:
            name = head.get("name") or head["symbol"]  # none in a row queued before FL1
            title = f"ChartLab {'follow-up' if follow else 'alert'}: {name}"
        else:
            title = f"ChartLab: {fmt(len(batch), 'count')} {what}"
        return compose(title, lines)

    def _deliver(
        self, batch: list[Row], text: str, now: float, day: str | None, sent_today: int
    ) -> bool:
        ids = [r.id for r in batch]
        if self._client is None:  # Settings' channel checked it: set up
            return False
        try:
            self._client.send(text)
        except TelegramError as e:
            return self._failed(e, ids, batch[0].attempts, now)
        self._outbox.mark(ids, "sent", sent_at=now)
        values = {"last_sent": str(now), "last_error": ""}
        if day is not None:
            values[f"sent:{day}"] = str(sent_today + 1)
        self._outbox.put(**values)
        self._breaker.record_success()
        self._error = None
        self.refused = self.stuck = False
        return True

    def _failed(self, e: TelegramError, ids: list[int], attempts: int, now: float) -> bool:
        message = str(e)
        self._error = message
        self.refused = e.kind in ("auth", "chat")
        self.stuck = e.kind not in ("bad", "unknown")
        self._outbox.put(last_error=message)
        logger.warning("Telegram: %s", message)
        if e.kind == "bad":
            self._outbox.mark(ids, "failed", error=message)
            return True
        if e.kind == "unknown":
            self._outbox.mark(ids, "unconfirmed", error=message)
            return True
        self._outbox.mark(ids, error=message, tried=True)
        if e.kind == "rate":
            self._retry_at = now + (e.retry_after or 5.0)
        elif e.kind in ("auth", "chat"):
            self._retry_at = now + HOLD_S
        else:  # no connection: backoff with full jitter, and the breaker
            self._breaker.record_failure()
            self._retry_at = now + self._rng.uniform(0.0, min(BACKOFF_MAX_S, 2.0 ** (attempts + 1)))
        return False

    # ------------------------------------------------------------ Settings > Notifications

    def status(self) -> NotifyStatus:
        now, settings = self._clock(), self._settings()
        n, zone = settings.notifications, zone_of(settings.dates)
        counts = self._outbox.counts()
        last = self._outbox.meta("last_sent")
        day = datetime.fromtimestamp(now, zone).date().isoformat()
        offline, configured = self._offline(), self._client is not None
        if offline:
            state = "offline"
        elif not configured:
            state = "not_set_up"
        elif not n.telegram:
            state = "off"
        elif self._error:
            state = "error"
        elif quiet_end(now, n, zone) is not None:
            state = "quiet"
        else:
            state = "ok"
        return NotifyStatus(
            configured=configured,
            offline=offline,
            state=state,
            last_sent=float(last) if last else None,
            last_error=self._error or None,
            pending=counts.get("pending", 0),
            stale=counts.get("stale", 0),
            unconfirmed=counts.get("unconfirmed", 0),
            failed=counts.get("failed", 0),
            sent_today=int(self._outbox.meta(f"sent:{day}") or 0),
        )

    def test(self) -> None:
        """Send a test message now (not queued: no quiet hours, no cap)."""
        if self._offline():
            raise NotifyError("OFFLINE=1: nothing leaves this computer")
        if self._client is None:
            raise NotifyError("Telegram is not set up: run scripts/telegram-setup")
        try:
            self._client.send("ChartLab test message: Telegram works. Paper only.")
        except TelegramError as e:
            self._error = str(e)
            self.refused = e.kind in ("auth", "chat")
            self._outbox.put(last_error=self._error)
            raise TelegramRefusedError(str(e)) from None
        self._error = None
        self.refused = self.stuck = False
        self._outbox.put(last_sent=str(self._clock()), last_error="")
