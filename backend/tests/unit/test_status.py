"""DH8 (ADR 0298): the background services' state, and one message a fault."""

from __future__ import annotations

import threading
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
    ServicesOut,
    State,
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
        history = SimpleNamespace(
            rows=[],
            failing=0,
            failing_since=None,
            last_error=None,
            current=None,
            current_since=None,
            retry_at=None,
            blocked=False,
        )
        telegram = SimpleNamespace(state="ok", last_sent=NOW - 60, last_error=None, pending=0)
        backups = SimpleNamespace(warning=None, stale=False, mirror=None, copied=False)
        self.p = SimpleNamespace(
            settings=SimpleNamespace(news_poll_s=lambda: 300.0),
            offline=False,
            history=SimpleNamespace(now=history, pulse=pulse(), status=lambda: history),
            news=SimpleNamespace(pulse=pulse()),
            calendar=SimpleNamespace(pulse=pulse(), failing=0),
            halts=SimpleNamespace(status=("live", "")),
            alerts=SimpleNamespace(
                pulse=pulse(),
                snapshot=lambda: SimpleNamespace(alerts=[SimpleNamespace(active=True)]),
            ),
            telegram=SimpleNamespace(
                now=telegram, pulse=pulse(), refused=False, stuck=False, status=lambda: telegram
            ),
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


def _rows(**states: int) -> list[Any]:
    return [
        SimpleNamespace(state=state, error="No data" if state == "error" else None)
        for state, n in states.items()
        for _ in range(n)
    ]


def test_the_history_fails_for_symbols_in_a_row_not_for_one(bench: Bench) -> None:
    now = bench.p.history.now
    now.rows, now.failing = _rows(error=2, done=9), 2
    row = bench.look("history")
    assert (row.state, row.detail) == (
        "working",
        "Everything asked for is here; 2 symbols could not be read",
    )
    now.failing, now.last_error, now.retry_at = 3, "Read timed out", NOW + 60
    row = bench.look("history")
    assert (row.state, row.error, row.next) == ("failed", "Read timed out", NOW + 60)


def test_the_history_says_what_waits_and_what_is_paused(bench: Bench) -> None:
    now = bench.p.history.now
    now.rows, now.retry_at = _rows(queued=200, done=3), NOW + 300
    row = bench.look("history")
    assert (row.state, row.detail, row.next) == ("waiting", "200 symbols to go", NOW + 300)
    # One failed and the provider is asked no more: past ten minutes it is a fault.
    now.failing, now.failing_since = 1, NOW - TURN_S
    assert bench.look("history").state == "waiting"
    now.failing_since -= 1
    assert bench.look("history").state == "failed"
    now.failing, now.failing_since = 0, None
    now.rows = _rows(idle=5, done=3)
    assert bench.look("history").detail == "The daily bars are here; the intraday ones are paused"


def test_the_history_that_hangs_or_crashes_is_a_fault(bench: Bench) -> None:
    now = bench.p.history.now
    now.current, now.current_since = SimpleNamespace(symbol="AAPL"), NOW - 60
    assert bench.look("history").state == "working"
    now.current_since = NOW - LONG_S - 1
    bench.monitor._awake = NOW - WEEK  # pyright: ignore[reportPrivateUsage]
    assert (bench.look("history").state, bench.look("history").last) == ("late", NOW - LONG_S - 1)
    now.current = None
    bench.p.history.pulse = pulse(NOW, "database is locked")
    assert (bench.look("history").state, bench.look("history").error) == (
        "failed",
        "database is locked",
    )


def test_one_message_telegram_lost_is_no_fault(bench: Bench) -> None:
    now = bench.p.telegram.now
    now.state, now.last_error = "error", "Telegram did not answer"
    row = bench.look("telegram")
    assert (row.state, row.detail) == (
        "working",
        "The last message was lost: Telegram did not answer",
    )
    bench.p.telegram.refused = True  # the token or the chat: no message can go
    assert bench.look("telegram").state == "failed"
    bench.p.telegram.refused, now.pending = False, 1
    # What waits now did not fail itself: it was not tried, or waits for the quiet hours' end.
    assert bench.look("telegram").state == "working"
    bench.p.telegram.stuck = True
    assert bench.look("telegram").state == "failed"


def test_a_fault_from_before_the_sleep_is_not_told_on_waking(bench: Bench) -> None:
    bench.p.news.pulse = pulse(NOW, "no route")
    bench.monitor.look()
    bench.now += 8 * 3600
    assert bench.look("news").since == bench.now
    assert bench.said == []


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
    bench.p.telegram.stuck = True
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
    # Just awake, or just started: its thread looks once an hour.
    assert bench.look("backups").state == "waiting"
    bench.monitor._awake = NOW - WEEK  # pyright: ignore[reportPrivateUsage]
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


def test_restarts_do_not_repeat_a_fault_of_a_service_that_starts_as_working(bench: Bench) -> None:
    """DH9: the guard "waits for the closes" until its first step, and that was taken for well."""
    bench.p.guard.pulse = pulse(NOW, "database is locked")
    bench.pass_time(2 * HOLD_S)
    for _ in range(3):
        bench.p.guard.pulse = pulse(bench.now)
        bench.restart()
        assert bench.look("guard").state == "working"
        bench.p.guard.pulse = pulse(bench.now, "database is locked")
        bench.pass_time(2 * HOLD_S)
    assert [m.title for m in bench.said] == ["Portfolio rules: not working"]


def test_a_service_that_mostly_waits_is_told_of_again_after_it_worked(bench: Bench) -> None:
    def live(state: str, detail: str = "") -> None:
        bench.p.prices.health = lambda: Status(cast("Any", state), detail, ("AAPL",))

    live("connecting", "timed out")
    bench.pass_time(2 * HOLD_S)
    live("live")
    bench.pass_time(120)
    bench.p.prices.health = lambda: None  # nothing on screen has a price
    bench.pass_time(HOLD_S)
    live("connecting", "timed out")
    bench.pass_time(2 * HOLD_S)
    assert [m.title for m in bench.said] == ["Live prices: not working"] * 2


def test_a_failed_backup_writes_its_own_message_and_an_old_one_is_told_here(bench: Bench) -> None:
    now = bench.p.backups.now
    now.warning = "The last backup failed: disk full"
    bench.pass_time(2 * HOLD_S)
    assert bench.said == []  # `inbox_feed.backup` said it at once
    now.warning, now.stale = "The last backup of app.db is 2 days old", True
    bench.pass_time(6 * HOLD_S)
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


def test_the_news_wait_follows_a_shorter_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    """DH9: from an hour to five minutes, the poll does not end the old hour first."""
    monkeypatch.setattr("app.data.news_service.LOOK_S", 0.01)
    waits, polled = [3600.0, 3600.0], threading.Event()

    def poll(_: object) -> None:
        polled.set()

    poller = NewsPoller(
        cast("Any", SimpleNamespace(poll=poll)),
        [],
        lambda: waits.pop() if waits else 0.05,
    )
    poller.start()
    assert polled.wait(5.0)
    poller.stop()
