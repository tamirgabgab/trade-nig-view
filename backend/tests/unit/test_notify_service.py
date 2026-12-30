"""The Telegram outbox and sender (NT1, ADR 0162): one message a check, in order, never twice, never
lost silently (stale, unconfirmed), the 429, backoff and a refused token, quiet hours, the daily
cap, the gap and alive messages, and the start's reconciliation."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest

from app.data.alerts import Alert, Fired, PriceRule
from app.models.settings import AppSettings, Channels
from app.notify.service import (
    HOLD_S,
    SETTLE_S,
    Notifier,
    NotifyError,
    Outbox,
    TelegramRefusedError,
    duration,
)
from tests.conftest import Budget
from tests.fake_telegram import CHAT, TOKEN, FakeTelegram

# Monday 14 December 2026, 10:00 in Israel (UTC+2): outside the default quiet hours.
T0 = datetime(2026, 12, 14, 8, 0, tzinfo=UTC).timestamp()
H = 3600.0


class World:
    """A notifier on a clock the test moves, with Telegram's recorded answers."""

    def __init__(self, tmp_path: Path, *answers: str, **notifications: Any) -> None:
        self.now = T0
        self.fake = FakeTelegram(*(answers or ("send_ok",)))
        self.settings = AppSettings.model_validate(
            {"notifications": {"alive": False, "gap_message": False, **notifications}}
        )
        self.offline = False
        self.names: dict[str, str] = {}
        self.db = tmp_path / "app.db"
        self.notifier = self.make()
        self.seq = 0

    def make(self) -> Notifier:
        return Notifier(
            Outbox(self.db),
            self.fake.client(),
            settings=lambda: self.settings,
            offline=lambda: self.offline,
            active=lambda: 4,
            decimals=lambda symbol: 4 if symbol == "AAPL" else None,
            name=lambda symbol: self.names.get(symbol, symbol),
            clock=lambda: self.now,
        )

    def fire(self, *titles: str, telegram: bool | None = None, kind: str = "price") -> list[Fired]:
        """One check's firings, handed over as the alerts do."""
        rang: list[tuple[Fired, Alert]] = []
        for title in titles:
            self.seq += 1
            alert = Alert(
                id=f"a{self.seq}", created_at=0, symbol="AAPL", title=title, telegram=telegram,
                rule=PriceRule(kind="price", level=200),
            )  # fmt: skip
            fired = Fired(
                seq=self.seq, alert_id=alert.id, symbol="AAPL", title=title, time=self.now,
                price=201.5, kind=kind,  # type: ignore[arg-type]
            )  # fmt: skip
            rang.append((fired, alert))
        self.notifier.enqueue(rang)
        return [f for f, _ in rang]

    def run(self, turns: int = 10) -> list[str]:
        """Step until idle; the texts sent meanwhile."""
        before = len(self.fake.delivered)
        for _ in range(turns):
            if not self.notifier.step():
                break
        return self.fake.delivered[before:]

    def states(self) -> dict[str, int]:
        return Outbox(self.db).counts()


def test_one_check_is_one_message_in_order_and_never_twice(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.fire("AAPL crossed 200", "AAPL stop 195")
    w.fire("AAPL target 210")
    sent = w.run()
    assert len(sent) == 2
    # the price at the symbol's tick (4 here)
    assert sent[0].startswith("ChartLab: 2 alerts\nAAPL crossed 200 · price 201.5000 · at 10:00")
    assert "AAPL stop 195" in sent[0]
    assert sent[0].endswith("Condition met, not a recommendation; paper only.")
    assert sent[1].startswith("ChartLab alert: AAPL\nAAPL target 210")
    # the same firings again (a restart's reconciliation): stored once, not resent
    w.seq = 0
    w.fire("AAPL crossed 200")
    assert w.run() == []
    assert w.states() == {"sent": 3}


def test_the_alerts_switch_wins_over_its_kinds(tmp_path: Path) -> None:
    w = World(tmp_path, channels={"price": Channels(telegram=False).model_dump()})
    w.fire("by kind: off")
    w.fire("mine: on", telegram=True)
    w.fire("indicator, mine off", telegram=False, kind="indicator")
    w.fire("indicator by kind", kind="indicator")
    assert [t.split("\n")[1].split(" · ")[0] for t in w.run()] == ["mine: on", "indicator by kind"]


@pytest.mark.parametrize("why", ["off", "offline", "not set up"])
def test_nothing_is_queued_while_telegram_cannot_send(tmp_path: Path, why: str) -> None:
    w = World(tmp_path, telegram=why != "off")
    w.offline = why == "offline"
    if why == "not set up":
        w.notifier = Notifier(Outbox(w.db), None, settings=lambda: w.settings, clock=lambda: w.now)
    w.fire("missed")
    w.settings = AppSettings.model_validate(
        {"notifications": {"alive": False, "gap_message": False}}
    )
    w.offline = False
    assert w.run() == []
    assert w.states() == {}


def test_a_429_waits_telegrams_retry_after(tmp_path: Path) -> None:
    w = World(tmp_path, "rate_limited", "send_ok")
    w.fire("AAPL crossed 200")
    assert w.run() == []
    w.now += 6
    assert w.run() == []
    w.now += 1.5
    assert len(w.run()) == 1  # retried after 7 s, the same message
    assert w.states() == {"sent": 1}


def test_no_connection_backs_off_and_three_failures_open_the_breaker(tmp_path: Path) -> None:
    def down(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down", request=request)

    w = World(tmp_path)
    w.fake.steps = [down, down, down, "send_ok"]
    w.fire("AAPL crossed 200")
    for _ in range(3):
        w.run()
        w.now += 30  # past each backoff (at most 2, 4, 8 s)
    assert w.run() == []  # the breaker is open for 5 minutes
    w.now += 300
    assert len(w.run()) == 1
    assert w.notifier.status().last_error is None


def test_a_revoked_token_holds_the_queue_and_never_shows_the_secret(tmp_path: Path) -> None:
    w = World(tmp_path, "revoked", "send_ok")
    w.fire("AAPL crossed 200")
    w.run()
    status = w.notifier.status()
    assert status.state == "error"
    assert status.last_error is not None
    assert "refused" in status.last_error
    assert TOKEN not in status.model_dump_json()
    assert CHAT not in status.model_dump_json()
    assert status.pending == 1
    assert w.notifier.refused  # no message can go: a fault on the Status page (DH8)
    w.now += HOLD_S - 1
    assert w.run() == []
    w.now += 2
    assert len(w.run()) == 1
    assert not w.notifier.refused


def test_a_refused_message_fails_and_the_next_goes(tmp_path: Path) -> None:
    w = World(tmp_path, "too_long", "send_ok")
    w.fire("first")
    w.fire("second")
    sent = w.run()
    assert len(sent) == 1
    assert "second" in sent[0]
    assert w.states() == {"failed": 1, "sent": 1}


def test_a_lost_answer_is_unconfirmed_and_never_resent(tmp_path: Path) -> None:
    def lost(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("lost", request=request)

    w = World(tmp_path)
    w.fake.steps = [lost, "send_ok"]
    w.fire("maybe delivered")
    w.run()
    w.now += 3600
    w.run()
    assert w.states() == {"unconfirmed": 1}
    assert w.notifier.status().unconfirmed == 1
    assert len(w.fake.calls) == 1


def test_an_unsent_message_turns_stale_after_six_hours(tmp_path: Path) -> None:
    w = World(tmp_path, "revoked")
    w.fire("old")
    w.run()
    w.now += 6 * H + 1
    w.run()
    assert w.states() == {"stale": 1}


def test_quiet_hours_hold_the_alerts_for_one_summary_and_are_not_counted_as_age(
    tmp_path: Path,
) -> None:
    w = World(tmp_path, "revoked", "send_ok")
    w.now = T0 + 15 * H  # 01:00 in Israel
    w.fire("night one")
    w.now += H
    w.fire("night two")
    assert w.run() == []  # quiet
    w.now = T0 + 21 * H  # 07:00: quiet ends, the token is refused once
    w.run()
    w.now += 5 * H  # 12:00: 11 hours after the first firing, 5 after the quiet end
    sent = w.run()
    assert len(sent) == 1
    assert sent[0].startswith("ChartLab: 2 alerts while quiet (00:00 to 07:00)")
    assert "night one" in sent[0]
    assert "night two" in sent[0]


def test_quiet_hours_may_drop_instead(tmp_path: Path) -> None:
    w = World(tmp_path, quiet_drop=True)
    w.now = T0 + 15 * H
    w.fire("dropped")
    w.now = T0 + 22 * H
    w.fire("day")
    assert ["day" in t for t in w.run()] == [True]
    assert w.states() == {"dropped": 1, "sent": 1}


def test_the_daily_cap_sends_one_notice_and_resets_at_midnight(tmp_path: Path) -> None:
    w = World(tmp_path, daily_cap=2)
    for title in ("one", "two", "three", "four"):
        w.fire(title)
    sent = w.run()
    assert len(sent) == 3
    assert "daily cap of 2" in sent[2]
    assert w.states() == {"sent": 3, "capped": 2}
    w.now += 15 * H  # the next day, 01:00, quiet; then 08:00
    w.now += 7 * H
    w.fire("tomorrow")
    assert len(w.run()) == 1


def test_a_gap_says_how_long_and_counts_the_alerts_that_follow(tmp_path: Path) -> None:
    w = World(tmp_path, gap_message=True)
    w.notifier.step()  # a heartbeat at 10:00
    w.now += 2 * H + 10 * 60  # the computer slept
    w.notifier.step()
    w.fire("late one")
    assert w.run() == []  # the gap's message waits for the first checks
    w.now += SETTLE_S
    sent = w.run()
    assert len(sent) == 2
    assert "from 10:00 to 12:10 (2 h 10 min)" in sent[0]
    assert "Alerts that rang since it came back: 1" in sent[0]
    assert "late one" in sent[1]


def test_alive_once_a_day_at_its_time(tmp_path: Path) -> None:
    w = World(tmp_path, alive=True, alive_at="10:30")
    assert w.run() == []
    w.now += H
    sent = w.run()
    assert len(sent) == 1
    assert sent[0].startswith("ChartLab is running: 4 active alerts")
    w.now += H
    assert w.run() == []


def test_the_start_hands_over_what_a_crash_left_marked_late(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.notifier.reconcile([], {})  # the first start: history is not sent
    fired = w.fire("handed")
    w.run()
    alert = Alert(
        id="lost", created_at=0, symbol="AAPL", title="lost", rule=PriceRule(kind="price", level=1)
    )
    lost = Fired(
        seq=fired[0].seq + 1, alert_id="lost", symbol="AAPL", title="lost in a crash", time=w.now
    )
    w.notifier = w.make()  # a restart
    w.notifier.reconcile([lost, *fired], {"lost": alert, fired[0].alert_id: alert})
    sent = w.run()
    assert len(sent) == 1
    assert "lost in a crash" in sent[0]
    assert "late: ChartLab was not running" in sent[0]


def test_a_restart_sends_what_was_pending_once(tmp_path: Path) -> None:
    w = World(tmp_path, "revoked", "send_ok")
    w.fire("before the restart")
    w.run()
    w.now += HOLD_S + 1
    w.notifier = w.make()
    assert len(w.run()) == 1
    w.notifier = w.make()
    assert w.run() == []


def test_the_test_message(tmp_path: Path) -> None:
    w = World(tmp_path, "send_ok", "blocked")
    w.notifier.test()
    assert "test message" in w.fake.delivered[0]
    with pytest.raises(TelegramRefusedError, match="may not write"):
        w.notifier.test()
    w.offline = True
    with pytest.raises(NotifyError, match="OFFLINE"):
        w.notifier.test()
    bare = Notifier(Outbox(w.db), None, settings=AppSettings)
    with pytest.raises(NotifyError, match="not set up"):
        bare.test()
    assert bare.status().state == "not_set_up"


def test_a_long_check_is_cut_under_telegrams_limit_quickly(budget: Budget, tmp_path: Path) -> None:
    w = World(tmp_path)
    start = time.perf_counter()
    w.fire(*(f"AAPL alert number {i} crossed its level" for i in range(500)))
    sent = w.run()
    budget(time.perf_counter() - start, 1.0)
    assert len(sent) == 1
    assert len(sent[0]) < 4096
    assert "more in ChartLab" in sent[0]


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(12, "12 s"), (300, "5 min"), (7800, "2 h 10 min"), (273600, "3 d 4 h")],
)
def test_duration(seconds: float, text: str) -> None:
    assert duration(seconds) == text


def test_a_message_held_through_quiet_hours_does_not_count_them_toward_stale(
    tmp_path: Path,
) -> None:
    w = World(tmp_path, "server_error", "send_ok", stale_hours=6)
    w.now = datetime(2026, 12, 14, 21, 59, tzinfo=UTC).timestamp()  # 23:59 in Israel
    w.fire("AAPL late at night")
    assert w.run() == []  # Telegram is down; then quiet from 00:00 to 07:00
    w.now += 6 * H  # 05:59: six hours old, one of them awake
    assert w.run() == []
    w.now += 1.5 * H  # 07:29: 1.5 h awake
    assert len(w.run()) == 1
    assert w.states() == {"sent": 1}


def test_the_exchange_time_zone_reads_as_utc(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.settings = w.settings.model_copy(
        update={"dates": w.settings.dates.model_copy(update={"time_zone": "exchange"})}
    )
    w.fire("AAPL crossed 200")
    assert "at 08:00" in w.run()[0]  # UTC
    assert w.notifier.status().state == "ok"


def test_stop_lets_a_message_being_sent_be_marked_sent(tmp_path: Path) -> None:
    def slow(request: httpx2.Request) -> httpx2.Response:
        time.sleep(0.3)
        return httpx2.Response(200, json={"ok": True, "result": {}})

    w = World(tmp_path)
    w.fake.steps[:] = [slow, slow]
    w.notifier.start()
    w.fire("AAPL crossed 200")
    time.sleep(0.1)  # the thread is inside the send
    w.notifier.stop()
    assert w.states() == {"sent": 1}


# ------------------------------------------------------------------ NT4's follow-ups


def test_a_follow_up_line_is_its_own_message_through_the_outbox(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.fire("AAPL crossed 200")
    w.notifier.enqueue_follow_ups([("follow:t1:1h", w.now, "AAPL, Mine: entry 1.00", "AAPL")])
    sent = w.run()
    assert len(sent) == 2
    assert sent[0].startswith("ChartLab alert: AAPL\nAAPL crossed 200")
    assert sent[1] == (
        "ChartLab follow-up: AAPL\nAAPL, Mine: entry 1.00\n\n"
        "Condition met, not a recommendation; paper only."
    )
    w.notifier.enqueue_follow_ups([("follow:t1:1h", w.now, "again", "AAPL")])
    assert w.run() == []  # a key is sent once


def test_a_title_has_the_short_name_and_a_row_queued_before_it_the_ticker(tmp_path: Path) -> None:
    """FL1 (ADR 0245): the name is stored with the row, as its tick is."""
    w = World(tmp_path)
    w.names["AAPL"] = "Apple"
    (fired,) = w.fire("one")
    w.notifier.enqueue_follow_ups([("follow:t1:1h", w.now, "two", "AAPL")])
    before: dict[str, dict[str, object]] = {  # as queued before FL1: no name
        "alert:9": fired.model_dump(mode="json"),
        "follow:t2:1h": {"follow_up": "four", "symbol": "AAPL"},
    }
    for key, body in before.items():
        Outbox(w.db).add([(key, w.now, body, "pending")], key)
    assert [text.split("\n")[0] for text in w.run()] == [
        "ChartLab alert: Apple",
        "ChartLab follow-up: Apple",
        "ChartLab alert: AAPL",
        "ChartLab follow-up: AAPL",
    ]


def test_a_quiet_summary_mixes_alerts_and_follow_ups(tmp_path: Path) -> None:
    w = World(tmp_path)
    w.now = T0 + 15 * H  # 01:00 in Israel
    w.fire("night one")
    w.notifier.enqueue_follow_ups([("follow:t1:exit", w.now, "AAPL, Mine: closed", "AAPL")])
    assert w.run() == []
    w.now = T0 + 21 * H
    (sent,) = w.run()
    assert sent.startswith("ChartLab: 2 alerts while quiet (00:00 to 07:00)")
    assert "night one" in sent
    assert "AAPL, Mine: closed" in sent


def test_the_follow_up_channel_off_queues_nothing(tmp_path: Path) -> None:
    w = World(tmp_path, channels={"follow_up": Channels(telegram=False).model_dump()})
    w.notifier.enqueue_follow_ups([("follow:t1:1h", w.now, "AAPL, Mine", "AAPL")])
    assert w.run() == []
    assert w.states() == {}


def test_the_research_agents_nightly_proposals_are_one_message_of_their_own(
    tmp_path: Path,
) -> None:
    w = World(tmp_path)
    w.notifier.enqueue_text("agent:r1", "ChartLab research agent: 1 new proposals\n- a rule")
    w.notifier.enqueue_text("agent:r1", "the same run again")  # stored once
    assert w.run() == ["ChartLab research agent: 1 new proposals\n- a rule"]
    w.offline = True  # no channel: nothing is queued
    w.notifier.enqueue_text("agent:r2", "offline")
    assert w.states() == {"sent": 1}


def test_the_research_agents_message_counts_toward_the_daily_cap(tmp_path: Path) -> None:
    """NT_PLAN's answer before NT7: the nightly proposals are counted toward the daily cap."""
    w = World(tmp_path, daily_cap=1)
    w.notifier.enqueue_text("agent:r1", "ChartLab research agent: 1 new proposals")
    w.fire("one")
    sent = w.run()
    assert sent[0].startswith("ChartLab research agent")
    assert "daily cap of 1" in sent[1]
    assert w.states() == {"sent": 2, "capped": 1}


def test_a_text_of_its_own_waits_for_the_morning_and_goes_once(tmp_path: Path) -> None:
    """RM4's line after New York's close is inside the quiet hours: held, then sent once, its key
    written once."""
    w = World(tmp_path, quiet_from="23:00")
    w.now = datetime(2026, 12, 14, 21, 30, tzinfo=UTC).timestamp()  # 23:30 in Israel
    for _ in range(2):
        w.notifier.enqueue_text("guard:2026-12-14:x", "ChartLab: a portfolio rule was crossed.")
    w.notifier.step()
    assert w.fake.texts() == []
    w.now += 10 * H
    for _ in range(3):
        w.notifier.step()
    assert w.fake.texts() == ["ChartLab: a portfolio rule was crossed."]


def test_what_waits_for_the_quiet_hours_is_not_stuck(tmp_path: Path) -> None:
    """DH9: the Status page took an alert of the night for one Telegram did not take."""
    w = World(tmp_path, "server_error", "send_ok")
    w.now = T0 + 13.5 * H  # 23:30
    w.fire("AAPL crossed 200")
    w.run()
    assert (w.notifier.stuck, w.notifier.status().state) == (True, "error")
    w.now = T0 + 15 * H  # 01:00
    w.run()
    assert (w.notifier.stuck, w.notifier.status().pending) == (False, 1)
    w.now = T0 + 21 * H
    assert len(w.run()) == 1
    assert (w.notifier.stuck, w.notifier.status().state) == (False, "ok")
