"""DH8 (ADR 0298): the background services' state, and one message a fault."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.data.live import LiveFeed, Status
from app.data.news_service import NewsPoller
from app.data.trading_calendar import nyse_last_close
from app.pulse import Pulse
from app.status import (
    ASLEEP_S,
    HOLD_S,
    LONG_S,
    NO_KEYS,
    OFFLINE,
    SERVICES,
    TURN_S,
    Monitor,
    Parts,
    ServiceOut,
    State,
    ServicesOut,
)
from app.storage.inbox import NewMessage

NOW = datetime(2026, 12, 30, 15, 0, tzinfo=UTC).timestamp()  # a Wednesday, NYSE open
WEEK = 7 * 86400.0


def pulse(turned: float = NOW, error: str | None = None, started: float = NOW - WEEK) -> Pulse:
    at = [started]
    made = Pulse(lambda: at[0])
    made.begin()
    at[0] = turned
    made.end(error)
    return made


class Bench:
    """Every service working; a test breaks one and looks."""

    def __init__(self, tmp_path: Path) -> None:
        self.now = NOW
        self.said: list[NewMessage] = []
        self.path = tmp_path / "status.json"
        history = SimpleNamespace(rows=[], streak=0, last_error=None, current=None, blocked=False)
        telegram = SimpleNamespace(state="ok", last_sent=NOW - 60, last_error=None, pending=0)
        backups = SimpleNamespace(warning=None, stale=False, mirror=None)
        self.p = SimpleNamespace(
            settings=SimpleNamespace(news_poll_s=lambda: 300.0),
            offline=False,
            history=SimpleNamespace(now=history, status=lambda: history),
            news=SimpleNamespace(pulse=pulse()),
            calendar=SimpleNamespace(pulse=pulse(), failing=0),
            halts=SimpleNamespace(status=("live", "")),
            alerts=SimpleNamespace(
                pulse=pulse(),
                snapshot=lambda: SimpleNamespace(alerts=[SimpleNamespace(active=True)]),
            ),
            telegram=SimpleNamespace(now=telegram, pulse=pulse(), status=lambda: telegram),
            accounts=SimpleNamespace(pulse=pulse()),
            guard=SimpleNamespace(
                pulse=pulse(), state=lambda: SimpleNamespace(checked=date(2026, 12, 29))
            ),
            backups=SimpleNamespace(
                now=backups,
                status=lambda: backups,
                last_and_next=lambda: (
                    datetime.fromtimestamp(NOW - 3600, UTC),
                    datetime.fromtimestamp(NOW + 82800, UTC),
                ),
            ),
            prices=SimpleNamespace(health=lambda: Status("live", "", ("AAPL", "MSFT"))),
            board=SimpleNamespace(pulse=pulse(), watched=lambda: True),
            spreads=SimpleNamespace(busy=lambda: (None, 0)),
            runs=list[str],
        )
        self.monitor = self.restart()

    def restart(self) -> Monitor:
        self.monitor = Monitor(
            cast("Parts", self.p),
            self.path,
            self.said.extend,
            secrets=lambda: ("s3cret",),
            clock=lambda: self.now,
            thread=False,
        )
        return self.monitor

    def alive(self) -> None:
        """Every loop turns now, those that fail go on failing."""
        for service in vars(self.p).values():
            beat = getattr(service, "pulse", None)
            if beat is not None:
                service.pulse = pulse(self.now, beat.error)

    def pass_time(self, seconds: float) -> ServicesOut:
        """The monitor's looks, a minute apart, over ``seconds``, with the loops turning."""
        out = self.monitor.look()
        until = self.now + seconds
        while self.now < until:
            self.now = min(self.now + 60, until)
            self.alive()
            out = self.monitor.look()
        return out

    def look(self, which: str) -> ServiceOut:
        return next(s for s in self.monitor.look().services if s.id == which)


@pytest.fixture
def bench(tmp_path: Path) -> Bench:
    return Bench(tmp_path)


def test_every_service_works_or_waits_and_none_needs_attention(bench: Bench) -> None:
    out = bench.monitor.look()
    assert [s.id for s in out.services] == [s.id for s in SERVICES]
    states = {s.id: s.state for s in out.services}
    waiting = {"spreads", "runs"}
    assert {k for k, v in states.items() if v == "waiting"} == waiting
    assert {v for k, v in states.items() if k not in waiting} == {"working"}
    assert (out.attention, bench.monitor.attention) == (0, 0)
    assert all(s.help is None and s.since is None for s in out.services)
    assert bench.said == []


def test_a_service_that_needs_a_key_is_off_and_no_fault(bench: Bench) -> None:
    for name in ("news", "halts", "prices"):
        setattr(bench.p, name, None)
    assert [bench.look(n).detail for n in ("news", "halts", "prices")] == [NO_KEYS] * 3
    bench.p.offline, bench.p.calendar = True, None
    offline = {s.id: s for s in bench.monitor.look().services if s.detail == OFFLINE}
    assert set(offline) == {"history", "news", "calendar", "halts", "prices"}
    assert {s.state for s in offline.values()} == {"off"}
    assert bench.monitor.attention == 0


@pytest.mark.parametrize(
    ("which", "allow"),
    [
        ("news", 600 + TURN_S),
        ("calendar", LONG_S),
        ("alerts", TURN_S),
        ("telegram", TURN_S),
        ("accounts", LONG_S),
        ("board", TURN_S),
    ],
)
def test_a_loop_that_stopped_turning_is_late_by_its_own_pace(
    bench: Bench, which: str, allow: float
) -> None:
    bench.monitor._awake = NOW - WEEK  # pyright: ignore[reportPrivateUsage]
    getattr(bench.p, which).pulse = pulse(NOW - allow)
    assert bench.look(which).state == "working"
    getattr(bench.p, which).pulse = pulse(NOW - allow - 1)
    late = bench.look(which)
    assert (late.state, late.since) == ("late", NOW)
    assert late.help
    assert bench.monitor.attention == 1


def test_nothing_is_late_after_the_computer_slept(bench: Bench) -> None:
    bench.monitor.look()
    bench.now += 10 * 3600  # asleep: no loop turned, no look
    assert bench.monitor.look().attention == 0
    # Awake, and still nothing turns: the looks a minute apart find it.
    for _ in range(int(TURN_S / 60) + 1):
        bench.now += 60
        bench.monitor.look()
    assert bench.look("alerts").state == "late"
    assert bench.look("accounts").state == "working"  # it has two hours
    assert ASLEEP_S < TURN_S


def test_a_failed_turn_says_why_without_a_key(bench: Bench) -> None:
    bench.p.news.pulse = pulse(NOW, "GET https://x/news?key=s3cret: refused")
    news = bench.look("news")
    assert (news.state, news.error) == ("failed", "GET https://x/news?key=***: refused")
    bench.p.news.pulse.end()
    assert (bench.look("news").state, bench.look("news").error) == ("working", None)


def test_the_history_fails_after_jobs_in_a_row_not_for_one_symbol(bench: Bench) -> None:
    now = bench.p.history.now
    now.rows = [SimpleNamespace(error="No data for OLD"), SimpleNamespace(error=None)]
    now.streak = 2
    row = bench.look("history")
    assert (row.state, row.detail) == (
        "working",
        "Everything asked for is here; 1 symbol could not be read",
    )
    now.streak, now.last_error = 3, "Read timed out"
    row = bench.look("history")
    assert (row.state, row.error) == ("failed", "Read timed out")


def test_the_alerts_wait_while_none_is_active(bench: Bench) -> None:
    bench.p.alerts.pulse = Pulse()
    assert bench.look("alerts").state == "waiting"  # started, no turn yet
    bench.p.alerts.snapshot = lambda: SimpleNamespace(alerts=[SimpleNamespace(active=False)])
    assert bench.look("alerts").detail == "No alert is active"


@pytest.mark.parametrize(
    ("state", "shown"),
    [
        ("offline", "off"),
        ("not_set_up", "off"),
        ("off", "off"),
        ("error", "failed"),
        ("quiet", "working"),
        ("ok", "working"),
    ],
)
def test_telegrams_state_is_the_settings_pages(bench: Bench, state: str, shown: State) -> None:
    now = bench.p.telegram.now
    now.state, now.last_error, now.pending = state, "The bot was blocked", 2
    row = bench.look("telegram")
    assert row.state == shown
    assert row.error == ("The bot was blocked" if shown == "failed" else None)
    assert ("2 messages to send" in row.detail) == (shown != "off")


def test_the_portfolio_rules_are_late_when_a_session_was_not_checked(bench: Bench) -> None:
    row = bench.look("guard")
    close = nyse_last_close(NOW)
    assert (row.state, row.last) == ("working", close)
    assert row.next == close + 86400 + 1800  # half an hour after the next close
    bench.p.guard.state = lambda: SimpleNamespace(checked=date(2026, 12, 28))
    bench.monitor._awake = NOW - WEEK  # pyright: ignore[reportPrivateUsage]
    row = bench.look("guard")
    assert (row.state, row.last) == ("late", close - 86400)
    # Just after the close, or just after the start, it only waits.
    bench.p.guard.pulse = pulse(NOW, started=NOW - 600)
    assert bench.look("guard").state == "working"


def test_the_backups_are_late_or_failed_as_settings_says(bench: Bench) -> None:
    now = bench.p.backups.now
    now.warning, now.stale = "The last backup of app.db is 3 days old", True
    row = bench.look("backups")
    assert (row.state, row.detail, row.error) == ("late", now.warning, None)
    now.warning, now.stale = "The second copy, to D:\\x, failed: gone", False
    row = bench.look("backups")
    assert (row.state, row.error) == ("failed", now.warning)


def test_a_stream_that_retries_has_failed_and_one_just_asked_connects(bench: Bench) -> None:
    bench.p.halts.status = ("connecting", "")
    assert bench.look("halts").state == "waiting"
    bench.p.halts.status = ("connecting", "timed out")
    assert (bench.look("halts").state, bench.look("halts").error) == ("failed", "timed out")
    bench.p.prices.health = lambda: None
    assert bench.look("prices").state == "waiting"


def test_a_live_feed_has_no_state_while_nobody_watches() -> None:
    feed = LiveFeed("k", "s", None, connect=cast("Any", None))
    assert feed.health() is None
    feed._stop.set()  # pyright: ignore[reportPrivateUsage] - no thread starts
    with feed.subscribe(["AAPL", "MSFT"], lambda: None):
        assert feed.health() == Status("connecting", "", ("AAPL", "MSFT"))
    assert feed.health() is None


def test_a_service_that_cannot_be_read_is_a_fault_and_the_page_holds(bench: Bench) -> None:
    def broken() -> None:
        raise OSError("disk I/O error")

    bench.p.backups.status = broken
    row = bench.look("backups")
    assert (row.state, row.error) == ("failed", "disk I/O error")
    assert bench.monitor.attention == 1


# -------------------------------------------------------------------- the messages


def test_a_fault_is_told_once_it_held_and_again_only_after_it_worked(bench: Bench) -> None:
    bench.p.news.pulse = pulse(NOW, "timed out")
    assert bench.pass_time(HOLD_S - 60).attention == 1
    assert bench.said == []  # a short loss of the network
    bench.pass_time(3 * HOLD_S)
    [told] = bench.said
    assert (told.kind, told.title) == ("service", "News: not working")
    assert told.body.startswith("timed out\nIt tries again by itself.")
    assert told.link is not None
    assert told.link.view == "status"
    bench.p.news.pulse = pulse(bench.now)  # it works
    bench.pass_time(HOLD_S)
    bench.p.news.pulse = pulse(bench.now, "timed out")
    bench.pass_time(2 * HOLD_S)
    assert [m.title for m in bench.said] == ["News: not working"] * 2
    assert len({m.key for m in bench.said}) == 2


def test_faults_of_one_moment_are_one_message(bench: Bench) -> None:
    bench.p.news.pulse = pulse(NOW, "timed out")
    bench.pass_time(300)
    bench.p.calendar.pulse = pulse(bench.now, "no route")
    bench.pass_time(2 * HOLD_S)
    [told] = bench.said
    assert told.title == "2 background services need attention"
    assert told.body == "News: not working (timed out)\nCalendar: not working (no route)"


def test_a_restart_does_not_tell_the_same_fault_again(bench: Bench) -> None:
    bench.p.news.pulse = pulse(NOW, "timed out")
    bench.pass_time(2 * HOLD_S)
    assert len(bench.said) == 1
    bench.p.news.pulse = Pulse()  # the new process: its loop has not turned yet
    bench.restart()
    bench.monitor.look()
    bench.p.news.pulse = pulse(bench.now, "timed out")
    bench.pass_time(2 * HOLD_S)
    assert len(bench.said) == 1
    bench.path.write_text("[", encoding="utf-8")  # cut short: told again, never a crash
    bench.restart()
    bench.pass_time(2 * HOLD_S)
    assert len(bench.said) == 2


def test_a_failed_backup_writes_its_own_message_and_an_old_one_is_told_here(bench: Bench) -> None:
    now = bench.p.backups.now
    now.warning = "The last backup failed: disk full"
    bench.pass_time(2 * HOLD_S)
    assert bench.said == []  # `inbox_feed.backup` said it at once
    now.warning, now.stale = "The last backup of app.db is 2 days old", True
    bench.pass_time(2 * HOLD_S)
    assert [m.title for m in bench.said] == ["Backups: late"]


# -------------------------------------------------------------------- the loops


def test_the_news_poll_leaves_its_pulse() -> None:
    answers: list[Exception | int] = [RuntimeError("no route"), 3]
    poller: NewsPoller

    def poll(symbols: object) -> int:
        answer = answers.pop(0)
        if not answers:
            poller._stop.set()  # pyright: ignore[reportPrivateUsage]
        if isinstance(answer, Exception):
            raise answer
        return answer

    seen: list[str | None] = []

    def every() -> float:
        seen.append(poller.pulse.error)
        return 0.0

    poller = NewsPoller(cast("Any", SimpleNamespace(poll=poll)), [], every)
    poller._run()  # pyright: ignore[reportPrivateUsage]
    assert seen[:2] == [None, "no route"]
    assert poller.pulse.error is None
    assert poller.pulse.worked is not None


def test_the_last_and_next_backup_follow_the_backup_hour(tmp_path: Path) -> None:
    from app.storage.backup import BackupService, Policy  # noqa: PLC0415

    now = [datetime(2026, 12, 30, 9, 0).astimezone()]
    policy = Policy(mirror=None)
    service = BackupService(
        tmp_path, None, clock=lambda: now[0], thread=False, policy=lambda: policy
    )
    assert service.last_and_next() == (None, now[0])
    folder = tmp_path / "backups"
    folder.mkdir()
    taken = now[0] - timedelta(hours=5)
    (folder / f"app-{taken.astimezone(UTC):%Y%m%dT%H%M%SZ}.db").write_bytes(b"")
    assert service.last_and_next() == (taken, taken + timedelta(days=1))
    policy = Policy(mirror=None, hour=22)
    assert service.last_and_next()[1] == now[0].replace(hour=22)
    policy = Policy(mirror=None, hour=3)
    assert service.last_and_next()[1] == now[0].replace(hour=3) + timedelta(days=1)
