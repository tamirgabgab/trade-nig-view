"""XY11 (ADR 0185): the chat proposes watchers and paper-agent variants through their gates. A
watcher Claude wrote is untested; a researched one comes only from NT7's run, which the tool
starts as a job (the job writes what every run writes, the tool nothing else); an agent variant
is a card only with both records' walk-forward and holdout, on paper (a live account is never
changed); the limits; what the next question says of a run. No socket opens."""

from __future__ import annotations

import dataclasses
import json
import re
import threading
import time
from datetime import date
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent import variant
from app.agent.definition import AgentDefinition
from app.agent.record import ModelRecord, RecordState
from app.api import agent as agent_api
from app.assistant import chat, proposals
from app.models.agent import AgentRun
from app.models.settings import CHAT_RESEARCH_A_DAY
from app.storage.documents import DocumentStore
from app.tools import catalog
from app.tools.mcp_server import tools as mcp_tools
from tests.api.claude_sse import Claude, events, text
from tests.api.test_agent import _Inline  # pyright: ignore[reportPrivateUsage]
from tests.tools.conftest import MODEL, tables
from tests.tools.test_chat import ask, parse
from tests.tools.test_proposals import ROW, WHY, app_with_claude, checks, claude, propose

__all__ = ["app_with_claude", "claude"]  # the fixtures

OTHER = "Position — v2 · long+short"
EPOCH = date(1970, 1, 1).toordinal()
GROUPS = {"groups": [{"rows": [ROW]}]}


def _days(n: int, first: str = "2025-01-02") -> list[int]:
    start = date.fromisoformat(first).toordinal() - EPOCH
    return list(range(start, start + n))


def _record(returns: list[float], holdout_from: str, first: str = "2025-01-02") -> RecordState:
    record = ModelRecord(
        days=_days(len(returns), first),
        returns=returns,
        holdout_from=date.fromisoformat(holdout_from),
        exact=True,
    )
    return RecordState(status="ready", record=record)


def _account(api: TestClient) -> str:
    store = cast(DocumentStore, cast(FastAPI, api.app).state.agents)
    (agent_id,) = [
        n for n, _, _, d in store.list() if cast(dict[str, Any], d["definition"]).get("account")
    ]
    return agent_id


def _other_model(api: TestClient) -> None:
    store = cast(DocumentStore, cast(FastAPI, api.app).state.strategies)
    found = store.get(MODEL)
    assert found is not None
    store.put(OTHER, 0, found[1])


RNG = np.random.default_rng(7)
A = (RNG.normal(0.0005, 0.01, 200)).tolist()
B = (RNG.normal(0.0008, 0.01, 200)).tolist()
RECORDS = {MODEL: _record(A, "2025-05-01"), OTHER: _record(B, "2025-06-01")}


def agent_checks(api: TestClient, records: dict[str, RecordState] | None = None) -> Any:
    got = records if records is not None else RECORDS

    def records_of(name: str) -> RecordState:
        return got[name]

    return dataclasses.replace(checks(api), records=records_of)


def agent_card(api: TestClient, args: dict[str, Any], **kw: Any) -> proposals.ChatProposal:
    return proposals.check(
        "propose_agent_change", {**WHY, **args}, "toolu_a", agent_checks(api, **kw), {}
    )


# --- the untested watcher ------------------------------------------------------------------------


def test_a_watcher_claude_wrote_is_marked_untested_and_checked_as_the_screen_does(
    api: TestClient, app_db: Path
) -> None:
    before = tables(app_db)
    args = {**WHY, "symbol": "aapl", "title": "Up 2% today", "filters": GROUPS}
    got = proposals.check("propose_watcher", args, "toolu_w", checks(api), {})
    assert got.state == "proposed", got.error
    body = cast(dict[str, Any], got.body)
    assert body["title"] == "Untested: Up 2% today"
    assert body["rule"]["kind"] == "watcher"
    assert "research" not in body  # no ResearchLink: no run tested it
    assert body["symbol"] == "AAPL"
    assert tables(app_db) == before
    # The screen's own checks: no rows, an unknown watchlist, a symbol outside the universe.
    cases: list[tuple[dict[str, Any], str]] = [
        ({**args, "filters": {"groups": []}}, "filters"),
        ({**args, "scope": {"watchlist": "Nope"}}, "Nope"),
        ({**args, "symbol": "ZZZZ"}, "ZZZZ"),
    ]
    for bad, why in cases:
        refused = proposals.check("propose_watcher", bad, "toolu_w", checks(api), {})
        assert refused.state == "refused"
        assert why in (refused.error or ""), refused.error
    # Applying it is the alerts' own create (the frontend's Apply): it reads as the card says.
    made = api.post("/api/alerts", json=body)
    assert made.status_code == 201, made.text
    assert made.json()["title"].startswith("Untested: ")
    api.delete(f"/api/alerts/{made.json()['id']}")


# --- the agent variant -----------------------------------------------------------------------


def test_an_agent_variant_shows_both_records_and_is_paper_only(
    api: TestClient, app_db: Path
) -> None:
    _other_model(api)
    account = _account(api)
    before = tables(app_db)
    got = agent_card(api, {"agent": account, "models": [{"strategy": OTHER}]})
    assert got.state == "proposed", got.error
    body = cast(dict[str, Any], got.body)
    assert tables(app_db) == before  # a check writes nothing
    assert body["live"] is True
    definition = AgentDefinition.model_validate(body["definition"])
    # Paper only: a live account is never changed, the variant is a forward paper agent.
    assert definition.account is None
    assert not definition.stop_below_band  # the account's own rule (on by default, BT4)
    assert definition.mode == "forward"
    assert [s.strategy for s in definition.strategies] == [OTHER]
    assert definition.strategies[0].symbols == ["AAPL", "SPY", "MSFT"]
    assert body["origin"] == {"agent": account, "proposal": "toolu_a", "sharpe": pytest.approx(
        body["compared"]["sharpe"])}  # fmt: skip
    compared = variant.Compared.model_validate(body["compared"])
    assert compared.holdout_from == date(2025, 6, 1)  # the later holdout of both
    assert compared.variants == 1
    assert compared.dsr is not None


def test_no_record_no_card_and_its_computing_starts(api: TestClient) -> None:
    _other_model(api)
    asked: list[str] = []

    def computing(name: str) -> RecordState:
        asked.append(name)
        return RecordState(status="computing")

    failing = dataclasses.replace(agent_checks(api), records=computing)
    got = proposals.check(
        "propose_agent_change",
        {**WHY, "agent": _account(api), "models": [{"strategy": OTHER}]},
        "toolu_a",
        failing,
        {},
    )
    assert got.state == "refused"
    assert "Computing the record" in (got.error or "")
    assert "ask again in a few minutes" in (got.error or "")
    assert asked == [MODEL]  # the current's record first: its computing started


def test_an_invalid_variant_is_refused_with_its_reason(api: TestClient) -> None:
    _other_model(api)
    account = _account(api)
    cases: list[tuple[dict[str, Any], str]] = [
        ({"agent": "nope", "models": [{"strategy": OTHER}]}, "no paper agent"),
        ({"agent": account, "models": [{"strategy": MODEL}]}, "the agent as it is"),
        ({"agent": account, "models": [{"strategy": "Missing"}]}, "not a saved model"),
        (
            {
                "agent": account,
                "weighting": "fixed",
                "models": [{"strategy": MODEL, "weight": 70}, {"strategy": OTHER, "weight": 70}],
            },
            "more than 100%",
        ),
        ({"agent": account, "models": [{"strategy": OTHER}], "limits": {}}, "limits"),
    ]
    for args, why in cases:
        got = agent_card(api, args)
        assert got.state == "refused", args
        assert why in (got.error or ""), (args, got.error)


def test_variant_compare_matches_a_hand_computation() -> None:
    """The comparison's numbers against a direct loop: the common days, the cut at the later
    holdout, each part's total return and deepest drawdown, the thinned curve."""
    base = AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [{"strategy": MODEL, "symbols": ["AAPL"]}],
            "start": "2025-01-02",
            "mode": "forward",
        }
    )
    other = base.model_copy(
        update={"strategies": [base.strategies[0].model_copy(update={"strategy": OTHER})]}
    )
    records = {MODEL: _record(A[:150], "2025-03-01"), OTHER: _record(B, "2025-04-01", "2025-01-12")}
    got = variant.compare(base, other, lambda n: records[n], {"k0": 0.5}, "k1")
    common = sorted(set(_days(150)) & set(_days(200, "2025-01-12")))
    cut = date(2025, 4, 1).toordinal() - EPOCH
    a = dict(zip(_days(150), A[:150], strict=True))
    b = dict(zip(_days(200, "2025-01-12"), B, strict=True))

    def hand(rs: list[float]) -> tuple[float, float]:
        e, peak, deep = 1.0, 1.0, 0.0
        for r in rs:
            e *= 1 + r
            peak = max(peak, e)
            deep = min(deep, e / peak - 1)
        return e - 1, deep

    for side, src in ((got.current, a), (got.proposed, b)):
        early = [src[d] for d in common if d < cut]
        late = [src[d] for d in common if d >= cut]
        assert side.out_of_sample.days == len(early)
        assert side.holdout.days == len(late)
        total, deep = hand(early)
        assert side.out_of_sample.total_return == pytest.approx(total, rel=1e-12)
        assert side.out_of_sample.max_drawdown == pytest.approx(deep, rel=1e-12, abs=1e-15)
        total, deep = hand(late)
        assert side.holdout.total_return == pytest.approx(total, rel=1e-12)
    assert got.days[0] == common[0]
    assert got.days[-1] == common[-1]
    assert len(got.days) <= variant.POINTS
    assert got.variants == 2
    assert got.proposed_curve[-1] == pytest.approx(np.prod([1 + b[d] for d in common]), rel=1e-12)


# --- the research run --------------------------------------------------------------------------


def _wait_run(api: TestClient, run_id: str, deadline_s: float = 240) -> dict[str, Any]:
    store = cast(DocumentStore, cast(FastAPI, api.app).state.agent_runs)
    deadline = time.monotonic() + deadline_s
    while True:
        found = store.get(agent_api.RUN + run_id)
        run = None if found is None else cast(dict[str, Any], found[1]["run"])
        if run is not None and run.get("finished"):
            return run
        assert time.monotonic() < deadline
        time.sleep(0.1)


REQUEST = {"set": {"kind": "symbols", "symbols": ["AAPL"]}, "budget": 50}


def test_a_research_run_starts_as_a_job_and_writes_only_what_a_run_writes(
    api: TestClient, app_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agent_api, "ProcessPoolExecutor", _Inline)
    before = tables(app_db)
    got = proposals.check(
        "propose_research_run", {**WHY, "request": REQUEST}, "toolu_r", checks(api), {}
    )
    assert got.state == "proposed", got.error
    body = cast(dict[str, Any], got.body)
    run = AgentRun.model_validate(_wait_run(api, body["run"]))
    assert run.chat is True
    assert run.error is None
    after = tables(app_db)
    changed = {k for k in after if after[k] != before.get(k)}
    assert changed <= {"agent_runs", "trials"}  # the job's, as every run's (ADR 0185)
    # One job at a time: another run while it runs is refused with NT7's reason.
    research = cast(agent_api.ResearchAgent, cast(FastAPI, api.app).state.research_agent)
    monkeypatch.setattr(research, "running", lambda: True)
    busy = proposals.check(
        "propose_research_run", {**WHY, "request": REQUEST}, "toolu_r2", checks(api), {}
    )
    assert busy.state == "refused"
    assert "already running" in (busy.error or "")
    monkeypatch.setattr(research, "running", lambda: False)
    monkeypatch.setattr(research, "chat_runs_today", lambda: CHAT_RESEARCH_A_DAY)
    day = proposals.check(
        "propose_research_run", {**WHY, "request": REQUEST}, "toolu_r3", checks(api), {}
    )
    assert day.state == "refused"
    assert "10 research runs today" in (day.error or "")
    bad = proposals.check(
        "propose_research_run",
        {**WHY, "request": {"set": {"kind": "symbols", "symbols": []}}},
        "toolu_r4",
        checks(api),
        {},
    )
    assert bad.state == "refused"


def test_the_chat_starts_one_run_an_answer_and_reports_it_with_the_next_question(
    app_with_claude: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agent_api, "ProcessPoolExecutor", _Inline)
    claude.answer(
        events(
            [
                propose("propose_research_run", {"request": REQUEST}, 1),
                propose("propose_research_run", {"request": REQUEST}, 2),
            ],
            "tool_use",
        ),
        events([text("Started.")]),
    )
    got = ask(app_with_claude, "Find me a condition for AAPL")
    cards = [d for n, d in got if n == "proposal"]
    assert [c["state"] for c in cards] == ["proposed", "refused"]
    assert cards[1]["error"] == chat.OVER_KIND["research"]
    told = claude.bodies[1]["messages"][-1]["content"]
    run_id = cards[0]["body"]["run"]
    assert told[0]["content"] == chat.STARTED.format(run=run_id)
    assert "explain the rest in words" in told[1]["content"]
    _wait_run(app_with_claude, run_id)
    cid = got[0][1]["conversation_id"]
    claude.answer(events([text("It found nothing.")]))
    ask(app_with_claude, "What did it find?", conversation_id=cid)
    turn = claude.bodies[2]["messages"][-1]["content"][0]["text"]
    assert f"<research>\n{cards[0]['id']} run {run_id}: finished" in turn
    assert "(research)" not in turn  # not among the cards' states


def test_a_stop_while_the_research_is_proposed_keeps_its_card(
    app_with_claude: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Stop does not end the worker thread that starts the run (XY18): the check finishes,
    its card and its result are kept, then the answer stops, also on a second Stop; the next
    question reports it."""
    monkeypatch.setattr(agent_api, "ProcessPoolExecutor", _Inline)
    started, real = threading.Event(), proposals.check

    def slow(name: str, *rest: Any) -> proposals.ChatProposal:
        if name == "propose_research_run":
            started.set()
            time.sleep(0.5)  # the Stop comes in here
        return real(name, *rest)

    monkeypatch.setattr(proposals, "check", slow)
    claude.answer(events([propose("propose_research_run", {"request": REQUEST}, 1)], "tool_use"))
    with app_with_claude.stream("POST", "/api/assistant/chat", json={"text": "Find one"}) as r:
        chunks = r.iter_text()
        buffer = ""
        while "event: start" not in buffer:
            buffer += next(chunks)
        cid = json.loads(re.search(r"data: (.*)", buffer).group(1))["conversation_id"]  # type: ignore[union-attr]

        def stop() -> None:  # twice: a double click, or Stop then the panel closed
            started.wait(10)
            app_with_claude.post(f"/api/assistant/chat/{cid}/stop")
            app_with_claude.post(f"/api/assistant/chat/{cid}/stop")

        stopper = threading.Thread(target=stop)
        stopper.start()
        got = parse([buffer, *chunks])
        stopper.join()
    assert got[-1][1]["message"]["stopped"] is True
    (card,) = [d for n, d in got if n == "proposal"]
    run_id = card["body"]["run"]
    kept = app_with_claude.get(f"/api/assistant/conversations/{cid}").json()["messages"][-1]
    assert [p["proposal"]["id"] for p in kept["parts"] if p["kind"] == "proposal"] == [card["id"]]
    _wait_run(app_with_claude, run_id)
    claude.answer(events([text("It found nothing.")]))
    ask(app_with_claude, "What did it find?", conversation_id=cid)
    history = claude.bodies[-1]["messages"]
    results = [b for m in history if m["role"] == "user" for b in m["content"]]
    told = [b["content"] for b in results if b.get("tool_use_id") == card["id"]]
    assert told == [chat.STARTED.format(run=run_id)]
    assert f"{card['id']} run {run_id}: finished" in history[-1]["content"][0]["text"]


def test_a_research_check_that_hangs_does_not_hold_the_stop_forever(
    app_with_claude: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Stop waits for the research check at most ``STOP_WAIT_S``: a check that hangs past it
    ends the answer anyway, so the conversation takes questions again."""
    monkeypatch.setattr(chat, "STOP_WAIT_S", 0.2)
    started, release = threading.Event(), threading.Event()

    def hang(name: str, *rest: Any) -> proposals.ChatProposal:
        started.set()
        release.wait(10)
        return proposals.refused(rest[1], "research", "", "released")

    monkeypatch.setattr(proposals, "check", hang)
    claude.answer(events([propose("propose_research_run", {"request": REQUEST}, 1)], "tool_use"))
    began = time.monotonic()
    with app_with_claude.stream("POST", "/api/assistant/chat", json={"text": "Find one"}) as r:
        chunks = r.iter_text()
        buffer = ""
        while "event: start" not in buffer:
            buffer += next(chunks)
        cid = json.loads(re.search(r"data: (.*)", buffer).group(1))["conversation_id"]  # type: ignore[union-attr]

        def stop() -> None:
            started.wait(10)
            app_with_claude.post(f"/api/assistant/chat/{cid}/stop")

        stopper = threading.Thread(target=stop)
        stopper.start()
        got = parse([buffer, *chunks])
        stopper.join()
    release.set()
    assert got[-1][1]["message"]["stopped"] is True
    assert time.monotonic() - began < 5
    assert not [d for n, d in got if n == "proposal"]


def test_past_three_agent_variants_each_is_refused(
    app_with_claude: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three cards shown an answer; refused ones do not count (they may be fixed once)."""

    def shown(name: str, args: Any, call_id: str, *_: Any) -> proposals.ChatProposal:
        del name, args
        return proposals.ChatProposal(
            id=call_id, kind="agent", state="proposed", reason="", body={}
        )

    monkeypatch.setattr(proposals, "check", shown)
    uses = [propose("propose_agent_change", {"agent": "x", "models": [{"strategy": MODEL}]}, i)
            for i in range(4)]  # fmt: skip
    claude.answer(events(uses, "tool_use"), events([text("Three.")]))
    cards = [d for n, d in ask(app_with_claude, "Variants?") if n == "proposal"]
    assert [c["state"] for c in cards] == ["proposed"] * 3 + ["refused"]
    assert cards[-1]["error"] == chat.OVER_KIND["agent"]


def test_the_new_tools_are_the_chats_only() -> None:
    new = {"propose_research_run", "propose_watcher", "propose_agent_change"}
    assert new <= set(proposals.TOOLS)
    assert not new & set(catalog.TOOLS)
    assert not new & {t.name for t in mcp_tools()}


def test_fixed_weights_under_100_leave_the_rest_in_cash() -> None:
    """Review: 20/20 is not 50/50; the comparison scales the fixed weights' returns by the share
    invested (the rest cash at 0)."""
    base = AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [
                {"strategy": MODEL, "symbols": ["AAPL"], "weight": 50},
                {"strategy": OTHER, "symbols": ["MSFT"], "weight": 50},
            ],
            "weighting": "fixed",
            "start": "2025-01-02",
            "mode": "forward",
        }
    )
    small = base.model_copy(
        update={"strategies": [s.model_copy(update={"weight": 20}) for s in base.strategies]}
    )
    got = variant.compare(base, small, lambda n: RECORDS[n], {}, "k")
    days = sorted(set(_days(200)))
    a = dict(zip(_days(200), A, strict=True))
    b = dict(zip(_days(200), B, strict=True))
    mean = [(a[d] + b[d]) / 2 for d in days]
    cut = date(2025, 6, 1).toordinal() - EPOCH
    early = [r for d, r in zip(days, mean, strict=True) if d < cut]
    full = float(np.prod([1 + r for r in early]) - 1)
    scaled = float(np.prod([1 + 0.4 * r for r in early]) - 1)
    assert got.current.out_of_sample.total_return == pytest.approx(full, rel=1e-12)
    assert got.proposed.out_of_sample.total_return == pytest.approx(scaled, rel=1e-12)


def test_a_refused_research_run_may_be_fixed_once_in_the_answer(
    app_with_claude: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review: a refused card does not use up its kind's limit (one run an answer)."""
    monkeypatch.setattr(agent_api, "ProcessPoolExecutor", _Inline)
    bad: dict[str, Any] = {"request": {"set": {"kind": "symbols", "symbols": []}}}
    claude.answer(
        events(
            [
                propose("propose_research_run", bad, 1),
                propose("propose_research_run", {"request": REQUEST}, 2),
            ],
            "tool_use",
        ),
        events([text("Started.")]),
    )
    cards = [d for n, d in ask(app_with_claude, "Find one") if n == "proposal"]
    assert [c["state"] for c in cards] == ["refused", "proposed"]
    _wait_run(app_with_claude, cards[1]["body"]["run"])


def test_fixed_weights_on_a_day_one_model_has_no_return_count_its_share_only() -> None:
    """Second review: 20/20 with B's record starting later; on A's days alone the record is
    0.2 r_A, not the mean scaled by 0.4."""
    base = AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [{"strategy": MODEL, "symbols": ["AAPL"]}],
            "start": "2025-01-02",
            "mode": "forward",
        }
    )
    fixed = base.model_copy(
        update={
            "weighting": "fixed",
            "strategies": [
                base.strategies[0].model_copy(update={"weight": 20}),
                base.strategies[0].model_copy(update={"strategy": OTHER, "weight": 20}),
            ],
        }
    )
    records = {MODEL: _record(A, "2025-06-01"), OTHER: _record(B[:100], "2025-06-01", "2025-03-01")}
    got = variant.compare(base, fixed, lambda n: records[n], {}, "k")
    a = dict(zip(_days(200), A, strict=True))
    b = dict(zip(_days(100, "2025-03-01"), B[:100], strict=True))
    cut = date(2025, 6, 1).toordinal() - EPOCH
    early = [d for d in _days(200) if d < cut]
    expected = np.prod([1 + 0.2 * a[d] + 0.2 * b.get(d, 0.0) for d in early]) - 1
    assert got.proposed.out_of_sample.total_return == pytest.approx(expected, rel=1e-12)


def test_the_interest_is_paid_once_beside_a_model_from_before_it() -> None:
    """Review (BT1): 40% on a model whose record earned nothing, 40% on one at 2% a year, and the
    fifth no model holds: only that fifth earns beside them."""
    a = 0.02 / 365.25
    old, new = _record(A, "2025-06-01"), _record(B, "2025-06-01")
    assert new.record is not None
    paid = new.record.model_copy(update={"interest": [a] * len(B)})
    records = {MODEL: old, OTHER: RecordState(status="ready", record=paid)}
    definition = AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [
                {"strategy": MODEL, "symbols": ["AAPL"], "weight": 40},
                {"strategy": OTHER, "symbols": ["MSFT"], "weight": 40},
            ],
            "weighting": "fixed",
            "start": "2025-01-02",
            "mode": "forward",
        }
    )
    got = variant.compare(definition, definition, lambda n: records[n], {}, "k")
    cut = date(2025, 6, 1).toordinal() - EPOCH
    early = [k for k, d in enumerate(_days(200)) if d < cut]
    want = np.prod([1 + 0.4 * A[k] + 0.4 * B[k] + 0.2 * a for k in early]) - 1
    assert got.current.out_of_sample.total_return == pytest.approx(want, rel=1e-12)
