"""Claude's review of a profile (AG7, ADR 0098): the facts sent (letters, not symbols or names; no
date or holdout), the text's numbers filled in from them, each hypothesis an Idea and a leaderboard
family walked forward and counted as the profile's trials, the walk queued behind a run going on.
Claude is the real client on a mocked transport (``test_assistant``)."""

from __future__ import annotations

import json
import threading
from datetime import date
from typing import Any, cast

import anthropic
import httpx2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.agent.accounts import FINAL_S
from app.agent.journal import Journal
from app.agent.runner import cursor_of
from app.api import leaderboard as lb_api
from app.api import trials as tr
from app.api.reviews import _reviews  # pyright: ignore[reportPrivateUsage]
from app.backtest.profiles import ProfileId
from app.storage.documents import DocumentStore
from tests.api import test_evaluation as ag5
from tests.api.test_accounts import SYMBOLS, Clock
from tests.api.test_assistant import KEY, Claude, message
from tests.api.test_leaderboard import family, finish, long_term, synthetic

clock = ag5.clock  # the fixtures
model = ag5.model

SUMMARY = "After {rec_a_sessions} sessions the account is {rec_a_status}: too short to tell."


def hypothesis(name: str, profile: str, length: int = 30) -> dict[str, Any]:
    return {"name": name, "why": "The trend held.", "rules": family(name, profile, length)["rules"]}


def review(*hypotheses: dict[str, Any], summary: str = SUMMARY) -> dict[str, Any]:
    return message(
        {"summary": summary, "observations": ["The sample is short."], "hypotheses": [*hypotheses]}
    )


def _older(*_: object) -> str:
    return '{"older": true}'


def mocked(client: TestClient) -> Claude:
    mock = Claude()
    client.app.state.claude = anthropic.Anthropic(  # type: ignore[attr-defined]
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(mock)),
    )
    return mock


def sent(claude: Claude, i: int = -1) -> dict[str, Any]:
    return cast("dict[str, Any]", json.loads(claude.body(i)["messages"][0]["content"]))


def test_a_review_reads_the_account_by_letters_and_its_hypothesis_is_an_idea_and_a_family(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account = ag5._open(api)  # pyright: ignore[reportPrivateUsage]
    records = ag5._records(api, monkeypatch, [ag5._ready(0.0005)])  # pyright: ignore[reportPrivateUsage]
    service = ag5._service(api, clock, records)  # pyright: ignore[reportPrivateUsage]
    ag5._run_to(service, clock, ag5._closes(ag5.FIRST, ag5.LAST))  # pyright: ignore[reportPrivateUsage]
    claude = mocked(api)

    claude.answer(review(hypothesis("Above the EMA", "position")))
    r = api.post("/api/reviews/position", json={})
    assert r.status_code == 200, r.text
    out = r.json()

    # Sent: the account's facts by letter, the board's symbols by letter; never a symbol, the
    # account's name, a date or the holdout.
    facts = sent(claude)["facts"]
    assert facts["rec_a_kind"] == "account"
    assert "rec_a_band" not in facts  # no state of its band before 60 sessions (BT4)
    assert facts["rec_a_sessions"] > 0
    assert any(k.startswith("sym_a_") for k in facts)
    text = json.dumps(claude.body())
    for never in (*SYMBOLS, account["name"], "2026-", "holdout", "p95"):
        assert never not in text, never
    assert out["records"] == {"a": account["name"]}
    assert set(out["symbols"].values()) <= set(SYMBOLS)
    assert out["summary"] == SUMMARY.replace(
        "{rec_a_sessions}", str(facts["rec_a_sessions"])
    ).replace("{rec_a_status}", facts["rec_a_status"])
    assert out["since"] is None

    # The hypothesis: an Idea, and a family of the leaderboard that has never run
    [h] = out["hypotheses"]
    assert (h["name"], h["status"], h["median_dsr"]) == ("Above the EMA", "needs_run", None)
    [idea] = [i for i in api.get("/api/ideas").json() if i["id"] == h["idea"]]
    assert idea["idea"]["source"] == "review"
    assert idea["idea"]["goal"] == "Review: Position"
    assert idea["idea"]["strategy"]["description"] == "The trend held."
    board = api.get("/api/leaderboard/position").json()
    assert [f["name"] for f in board["families"] if f["claude"]] == ["Above the EMA"]

    # The next review: since the first, with its hypothesis (name and rules); the same name again
    # is sent back once. A stored report of an older shape is left out, not a 500.
    monkeypatch.setattr(Journal, "report", _older)
    claude.answer(
        review(hypothesis("Above the EMA", "position"), summary="Nothing new."),
        review(hypothesis("Below the EMA", "position", 20), summary="Nothing new."),
    )
    r = api.post("/api/reviews/position", json={"model": "claude-sonnet-5-5", "effort": "low"})
    assert r.status_code == 200, r.text
    assert r.json()["since"] == out["made_at"]
    assert "already on the leaderboard" in json.dumps(claude.body(-1))
    again = sent(claude, -2)
    assert [p["name"] for p in again["previous_hypotheses"]] == ["Above the EMA"]
    assert again["facts"]["period_days"] == 0
    assert "rec_a_period_trades" in again["facts"]
    assert claude.body(-2)["model"] == "claude-sonnet-5-5"
    listed = api.get("/api/reviews", params={"profile": "position"}).json()
    assert [x["id"] for x in listed] == [r.json()["id"], out["id"]]
    assert api.get("/api/reviews", params={"profile": "swing"}).json() == []


def test_a_digit_in_the_text_or_a_name_is_sent_back_then_refused(api: TestClient) -> None:
    claude = mocked(api)
    bad = review(hypothesis("EMA 30", "position"), summary="Fine.")
    claude.answer(bad, review(hypothesis("Above", "position"), summary="Up 3 %."))
    r = api.post("/api/reviews/position", json={})
    assert r.status_code == 422
    assert "hypotheses[0].name" in json.dumps(claude.body(1))
    assert "summary: a digit" in r.json()["detail"]
    assert api.get("/api/reviews", params={"profile": "position"}).json() == []
    assert not [f for f in api.get("/api/leaderboard/position").json()["families"] if f["claude"]]


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_a_refusal_or_a_cut_off_review_keeps_nothing(api: TestClient, stop: str) -> None:
    mocked(api).answer(message({"summary": "x"}, stop=stop))
    r = api.post("/api/reviews/position", json={})
    assert r.status_code == 422
    assert api.get("/api/reviews", params={"profile": "position"}).json() == []
    assert api.get("/api/ideas").json() == []


def test_without_claude_the_reviews_still_list(api: TestClient) -> None:
    api.app.state.claude = None  # type: ignore[attr-defined]
    assert api.post("/api/reviews/position", json={}).status_code == 503
    assert api.get("/api/reviews", params={"profile": "position"}).json() == []


def test_a_hypothesis_is_walked_now_and_counted_as_the_profile_s_trials(
    client: TestClient,
) -> None:
    symbols = [synthetic(client, f"rv{k}", "reversal", k, bars=10_000) for k in (1, 2)]
    client.post("/api/leaderboard/long_term/run", json=long_term(symbols))
    assert finish(client, "long_term")["run"]["status"] == "done"
    store = cast("DocumentStore", client.app.state.trials)  # type: ignore[attr-defined]
    before = [tr.counted(store, "leaderboard:long_term", s).count for s in symbols]

    mocked(client).answer(review(hypothesis("Above the EMA", "long_term"), summary="No record."))
    r = client.post("/api/reviews/long_term", json={})
    assert r.status_code == 200, r.text
    assert r.json()["hypotheses"][0]["status"] in ("walking", "walked")
    run = finish(client, "long_term")["run"]
    assert run["status"] == "done"
    [h] = client.get("/api/reviews", params={"profile": "long_term"}).json()[0]["hypotheses"]
    assert h["status"] == "walked"
    assert h["scored"] == 2
    after = [tr.counted(store, "leaderboard:long_term", s).count for s in symbols]
    assert all(a > b for a, b in zip(after, before, strict=True))  # every row deflated by more


def test_a_walk_waits_for_the_run_going_on() -> None:
    jobs = lb_api.Jobs()
    walked: list[ProfileId] = []
    release = threading.Event()

    def resume(profile: ProfileId) -> None:
        with jobs.idle():
            jobs.start(profile, lambda _: walked.append(profile))

    jobs.resume = resume

    def day(_: object) -> None:
        release.wait(10)

    with jobs.idle():
        jobs.start(ProfileId.DAY, day)
    assert jobs.walk(ProfileId.SWING) is False
    assert jobs.queued(ProfileId.SWING)
    assert jobs.walk(ProfileId.SWING) is False  # queued once
    release.set()
    for _ in range(100):
        if walked:
            break
        threading.Event().wait(0.05)
    assert walked == [ProfileId.SWING]
    assert not jobs.queued(ProfileId.SWING)
    jobs.stop_all()


def test_a_queued_walk_starts_once_the_run_ends_in_the_gap_and_stop_drops_the_queue() -> None:
    jobs = lb_api.Jobs()
    calls: list[ProfileId] = []

    def resume(profile: ProfileId) -> None:  # busy at first, the run ending meanwhile
        calls.append(profile)
        if len(calls) == 1:
            raise lb_api.LeaderboardBusyError("busy")
        if profile == ProfileId.DAY:
            raise ValueError("broken")

    jobs.resume = resume
    assert jobs.walk(ProfileId.SWING) is False
    assert calls == [ProfileId.SWING, ProfileId.SWING]  # no run alive: started at once
    assert not jobs.queued(ProfileId.SWING)

    jobs._queued[:] = [ProfileId.DAY, ProfileId.POSITION]  # pyright: ignore[reportPrivateUsage]
    jobs._drain()  # pyright: ignore[reportPrivateUsage]  # a failed one is dropped
    assert calls[2:] == [ProfileId.DAY, ProfileId.POSITION]

    jobs._queued[:] = [ProfileId.DAY]  # pyright: ignore[reportPrivateUsage]
    jobs.stop(ProfileId.SWING)
    assert not jobs.queued(ProfileId.DAY)


def test_a_forward_agent_started_on_its_model_s_data_is_reviewed_on_its_forward_part(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its sessions to its model's last day (2026-06-01) are in-sample: the review's facts (the
    return, buy-and-hold's, the drawdown, the trades by symbol) start at the session after."""
    ag5._records(api, monkeypatch, [ag5._ready(0.0005)])  # pyright: ignore[reportPrivateUsage]
    definition = {
        "profile": "position", "strategies": [{"strategy": model, "symbols": ["AAPL", "SPY"]}],
        "start": "2026-01-02", "mode": "forward",
    }  # fmt: skip
    agent = api.post("/api/agents", json={"name": "past", "definition": definition}).json()["id"]
    clock.now = ag5._at(ag5._closes(ag5.LAST, ag5.LAST)[0] + FINAL_S)  # pyright: ignore[reportPrivateUsage]
    assert api.post(f"/api/agents/{agent}/run", json={}).status_code == 200
    claude = mocked(api)
    claude.answer(review(hypothesis("Above the EMA", "position")))
    assert api.post("/api/reviews/position", json={}).status_code == 200
    facts = sent(claude)["facts"]

    ran = api.get(f"/api/agents/{agent}/run").json()
    times, equity = np.array(ran["time"]), np.array(ran["equity"])
    held = np.array(ran["buy_and_hold_equity"])
    k = int(np.searchsorted(times, cursor_of(date(2026, 6, 1)), side="right"))
    assert 0 < k < len(times)
    e = api.get(f"/api/agents/{agent}/evaluation").json()
    assert facts["rec_a_sessions"] == e["sessions"] > 0
    assert facts["rec_a_return_pct"] == pytest.approx(100 * (equity[-1] / equity[k - 1] - 1))
    assert facts["rec_a_return_pct"] != pytest.approx(100 * ran["metrics"]["total_return"])
    assert facts["rec_a_hold_return_pct"] == pytest.approx(100 * (held[-1] / held[k - 1] - 1))
    peak = np.maximum.accumulate(np.concatenate(([equity[k - 1]], equity[k:])))
    assert facts["rec_a_max_drawdown_pct"] == pytest.approx(100 * (equity[k:] / peak[1:] - 1).min())
    closed = [t for t in ran["trades"] if not t["open"] and t["entry_time"] > "2026-06-01"]
    trades = sum(v for key, v in facts.items() if key.startswith("rec_a_sym_") and "_trades" in key)
    assert trades == len(closed) > 0


def test_two_reviews_in_one_second_list_the_later_first() -> None:
    """The store breaks a tie of seconds by the name, whose tail is random: `since` decides."""
    at = "2026-12-04T20:00:00+00:00"
    rows = [
        ("position-a", 1, at, {"review": {"made_at": at, "since": None}}),
        ("position-b", 1, at, {"review": {"made_at": at, "since": at}}),
    ]

    class Store:
        def list(self) -> list[Any]:
            return rows

    got = _reviews(cast("Any", Store()), ProfileId.POSITION)
    assert [name for name, _ in got] == ["position-b", "position-a"]
