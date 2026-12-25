"""NT7's research agent through the app (ADR 0170) on the end-to-end data, offline: a run as a
job, every candidate counted, the holdout's ledger, the search handed no bar of the holdout,
Claude's narrowing from the goal alone, Approve and Dismiss, the flag, no rule proposed twice,
the nightly run, Stop, and the screen that does not wait (a timing budget). The stages run in
this thread here (``_Inline``) except in the tests of the real worker process."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from types import SimpleNamespace
from typing import Any, ClassVar, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.analysis import agent_search as ag
from app.analysis.agent_space import ATOMS, Candidate, atoms
from app.analysis.expr_eval import Context, Values, compile_expression
from app.analysis.watch import FALSE, TRUE, verdicts
from app.api import agent
from app.api.trials import counted
from app.assistant.agent_goal import DraftSpace
from app.assistant.claude import Usage
from app.backtest.signals import IndicatorSource
from app.data.alerts import AlertIn, AlertService, WatcherRule, WatchScope
from app.data.bar_service import BarService
from app.data.follow_ups import FollowUpService
from app.data.trading_calendar import calendar_for
from app.models.agent import (
    Family,
    FollowUpView,
    Proposal,
    ProposalDecision,
    ProposalEvidence,
    Sample,
)
from app.models.bars import Interval
from app.models.event_research import StudySet
from app.models.follow_ups import Bounds
from app.storage.documents import DocumentStore

#: The most an API request may take while a run is in the worker process: the run never holds
#: the screen's path (the timing budget of NT7's rule; a request takes milliseconds alone).
SCREEN_BUDGET_S = 1.0
UNIVERSE = {"kind": "universe"}


class _Inline:
    """``ProcessPoolExecutor`` run in this thread: each stage's arguments are kept."""

    calls: ClassVar[list[tuple[Callable[..., Any], tuple[Any, ...]]]] = []

    def __init__(self, **_: Any) -> None:
        return None

    def __enter__(self) -> _Inline:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def submit(self, fn: Callable[..., Any], *args: Any) -> Future[Any]:
        _Inline.calls.append((fn, args))
        out: Future[Any] = Future()
        try:
            out.set_result(fn(*args))
        except BaseException as e:
            out.set_exception(e)
        return out

    def shutdown(self, **_: object) -> None:
        return None


@pytest.fixture
def inline(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Callable[..., Any], Any]]:
    monkeypatch.setattr(agent, "ProcessPoolExecutor", _Inline)
    _Inline.calls = []
    return _Inline.calls


def _wait(client: TestClient, job: str, deadline_s: float = 240) -> dict[str, Any]:
    deadline = time.monotonic() + deadline_s
    while (state := client.get(f"/api/planner/jobs/{job}").json())["state"] == "running":
        assert time.monotonic() < deadline
        time.sleep(0.1)
    return state


def _run(client: TestClient, status: int = 200, /, **body: Any) -> dict[str, Any]:
    started = client.post("/api/research/agent", json=body)
    assert started.status_code == 202, started.text
    _wait(client, started.json()["id"])
    got = client.get(f"/api/research/agent/jobs/{started.json()['id']}")
    assert got.status_code == status, got.text
    return got.json()


def _service(client: TestClient) -> agent.ResearchAgent:
    return cast("agent.ResearchAgent", client.app.state.research_agent)  # type: ignore[attr-defined]


def _quant(client: TestClient, **values: Any) -> None:
    got = client.get("/api/settings").json()
    settings = got["settings"]
    settings["quant"].update(values)
    r = client.put("/api/settings", json={"revision": got["revision"], "settings": settings})
    assert r.status_code == 200, r.text


def test_a_run_counts_every_candidate_and_each_look_at_the_holdout(
    e2e_client: TestClient, inline: list[Any]
) -> None:
    first = _run(e2e_client, set=UNIVERSE, budget=120)
    assert first["error"] is None
    # The end-to-end universe's 12 symbols (AB4 added a Tel Aviv fund, ADR 0178).
    assert first["studied"] == first["set_size"] == 12
    assert first["seeded"].startswith("The plain space")
    family = first["family"]
    assert (family["candidates"], family["tried"], family["holdout_runs"]) == (120, 120, 1)
    assert family["finalists"] == family["holdout_family"] <= 20
    trials = cast("DocumentStore", e2e_client.app.state.trials)  # type: ignore[attr-defined]
    assert counted(trials, agent.TRIALS, "universe|long|10").count == 120
    # A second run: the singles again (stored once), other pairs and triples (counted).
    second = _run(e2e_client, set=UNIVERSE, budget=120)
    tried = counted(trials, agent.TRIALS, "universe|long|10").count
    assert 120 < tried <= 2 * 120 - 80
    assert second["family"]["tried"] == tried
    assert second["family"]["holdout_runs"] == 2
    # Another horizon is another family.
    third = _run(e2e_client, set=UNIVERSE, budget=50, horizon=5)
    assert (third["family"]["tried"], third["family"]["holdout_runs"]) == (50, 1)
    log = e2e_client.get("/api/research/agent/log").json()
    assert [r["id"] for r in log["runs"]] == [third["id"], second["id"], first["id"]]
    assert log["runs"][1]["finalists"] == []  # the newest run's only


def test_the_search_is_handed_no_bar_of_the_holdout(
    e2e_client: TestClient, inline: list[Any]
) -> None:
    run = _run(e2e_client, set=UNIVERSE, budget=50)
    cut = run["holdout_from"]
    (discover, args), (judge, whole) = inline
    assert discover is agent.discover_stage
    assert judge is agent.judge_stage
    early, late = cast("list[ag.Symbol]", args[0]), cast("list[ag.Symbol]", whole[0])
    assert early
    assert all(int(s.frame.time[-1]) < cut for s in early)
    assert max(int(s.frame.time[-1]) for s in late) >= cut  # the holdout's stage only
    # The cut leaves about 70% of the pooled bars to the search (Settings > Quant's 30%).
    share = sum(len(s.frame) for s in early) / sum(len(s.frame) for s in late)
    assert share == pytest.approx(0.7, abs=0.02)


def test_claude_narrows_the_space_from_the_goal_alone(
    e2e_client: TestClient, inline: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    goal = "Short-term mean reversion after a sharp drop"
    refused = e2e_client.post("/api/research/agent", json={"set": UNIVERSE, "goal": goal})
    assert refused.status_code == 503, refused.text  # Claude is off: said at once
    sent: list[Any] = []

    def checked(*args: Any, **_: Any) -> tuple[DraftSpace, str, Usage]:
        sent.append(args)
        draft = DraftSpace(templates=["level"], groups=["rsi14", "stoch"], reason="Oversold")
        return draft, "", cast("Usage", None)

    monkeypatch.setattr(agent, "checked", checked)
    state = e2e_client.app.state  # type: ignore[attr-defined]
    state.claude = object()
    try:
        run = _run(e2e_client, set=UNIVERSE, goal=goal)
    finally:
        state.claude = None  # the app's shutdown closes a real client
    (call,) = sent
    blocks, turns = call[2], call[3]
    assert turns[0].text == json.dumps({"goal": goal})  # the goal only: no symbol, date or bar
    assert "AAPL" not in blocks[0]["text"]
    space = atoms(["level"], ["rsi14", "stoch"])
    assert run["seeded"] == (
        f"Claude narrowed the space toward the goal: Oversold ({len(space)} atoms)"
    )
    assert run["family"]["candidates"] >= len(space)


def _sample(n: int = 40, mean: float = 0.004) -> Sample:
    return Sample(n=n, mean_net=mean, mean_ci=Bounds(low=0.001, high=0.007), dates=n)


def _proposal(pid: str, study_set: StudySet, expression: str = "rsi(14) < 30") -> Proposal:
    ev = ProposalEvidence(
        discovery=_sample(), holdout=_sample(), double_cost_net=0.002, folds=4, folds_positive=4,
        years=[], regimes=[], symbols=5, symbols_positive=0.8, q=0.02, stepm=True, spa_p=0.01,
        dsr=0.97, follow_up=FollowUpView(trades=30, wins=20), survived=True,
    )  # fmt: skip
    return Proposal(
        id=pid, run="r", created=f"2026-12-14T10:00:0{pid[-1]}Z", title="RSI 14 below 30",
        expression=expression, filters=Candidate((0,)).filters([*atoms(["level"], ["rsi14"])]),
        set=study_set, side="long", horizon=10, holdout_from=0, evidence=ev,
        family=Family(candidates=100, finalists=20, tried=100, holdout_family=20, holdout_runs=1),
        luck=["chosen from many"],
    )  # fmt: skip


NO = {"state": "dismissed", "reason": "one good year only"}


def _store(client: TestClient, *proposals: Proposal) -> None:
    store = cast("DocumentStore", client.app.state.agent_runs)  # type: ignore[attr-defined]
    for p in proposals:
        store.put(agent.PROPOSAL + p.id, 0, {"proposal": p.model_dump(mode="json")})


def test_approve_makes_a_watcher_linked_to_the_holdout_and_dismiss_keeps_the_proposal(
    e2e_client: TestClient,
) -> None:
    two = StudySet(kind="symbols", symbols=["AAPL", "MSFT"])
    _store(
        e2e_client,
        _proposal("p1", StudySet(kind="universe")),
        _proposal("p2", StudySet(kind="universe")),
        _proposal("p3", two),
    )
    url = "/api/research/agent/proposals/"
    approved = e2e_client.put(url + "p1", json={"state": "approved"})
    assert approved.status_code == 200, approved.text
    watcher = approved.json()["watcher"]
    alerts = e2e_client.get("/api/alerts").json()["alerts"]
    (alert,) = [a for a in alerts if a["id"] == watcher]
    try:
        assert alert["trigger"] == "every"
        assert alert["rule"]["scope"]["universe"] == "trading"
        rsi = atoms(["level"], ["rsi14"])[0].expr
        assert alert["rule"]["filters"]["groups"][0]["rows"][0]["left"]["expr"] == rsi
        assert alert["follow_up"] == {**alert["follow_up"], "side": "long", "horizon": 10}
        link = alert["research"]
        assert (link["n"], link["low"], link["high"]) == (40, 0.001, 0.007)
        again = e2e_client.put(url + "p1", json=NO)
        assert again.status_code == 422  # decided once
        assert "already approved" in again.json()["detail"]
        for nothing in ({}, {"reason": " "}):  # why is asked (BT4)
            silent = e2e_client.put(url + "p2", json={"state": "dismissed", **nothing})
            assert silent.status_code == 422
        dismissed = e2e_client.put(url + "p2", json=NO).json()
        assert (dismissed["state"], dismissed["reason"]) == ("dismissed", NO["reason"])
        (line,) = e2e_client.get("/api/lifecycle").json()["failures"]
        assert (line["board"], line["stage"]) == ("research", "dismissed")
        assert (line["name"], line["why"]) == (dismissed["title"], NO["reason"])
        refused = e2e_client.put(url + "p3", json={"state": "approved"})
        assert refused.status_code == 422
        assert "watchlist" in refused.json()["detail"]
        assert e2e_client.put(url + "nope", json={"state": "approved"}).status_code == 404
        log = e2e_client.get("/api/research/agent/log").json()
        states = {p["id"]: p["state"] for p in log["proposals"]}
        assert states == {"p1": "approved", "p2": "dismissed", "p3": "proposed"}
    finally:
        e2e_client.delete(f"/api/alerts/{watcher}")


def test_an_approved_rule_whose_live_record_left_the_holdout_is_flagged(
    e2e_client: TestClient,
) -> None:
    p = _proposal("p1", StudySet(kind="universe")).model_copy(
        update={"state": "approved", "watcher": "w1"}
    )
    _store(e2e_client, p, _proposal("p2", StudySet(kind="universe")))
    seen: list[Any] = []

    class _FollowUps:
        def records(self, links: dict[str, Any]) -> list[Any]:
            seen.append(links)
            research = type("R", (), {"decayed": True})()
            return [type("Rec", (), {"alert_id": "w1", "research": research})()]

    log = _service(e2e_client).log(cast("FollowUpService", _FollowUps()))
    flags = {x.id: x.flagged for x in log.proposals}
    assert flags == {"p1": True, "p2": False}
    assert list(seen[0]) == ["w1"]
    assert seen[0]["w1"].low == 0.001  # the holdout's interval


def test_a_rule_already_proposed_is_not_proposed_again(e2e_client: TestClient) -> None:
    service = _service(e2e_client)
    space = atoms(["level"], ["rsi14"])
    finalists = [Candidate((0,))]
    run = agent.AgentRun(
        id="r1", started="", request=agent.AgentRequest(set=StudySet(kind="universe")),
        horizon=10, holdout_pct=30, seeded="",
    )  # fmt: skip
    family = Family(candidates=1, finalists=1, tried=1, holdout_family=1, holdout_runs=1)
    ev = _proposal("p1", StudySet(kind="universe")).evidence

    def judged() -> ag.Judged:
        return ag.Judged([ev], [0], [0.01])

    out, others = service._propose(run, space, finalists, judged(), family, 0)  # pyright: ignore[reportPrivateUsage]
    assert ([p.expression for p in out], others) == ([space[0].expr], [])
    again, others = service._propose(run, space, finalists, judged(), family, 0)  # pyright: ignore[reportPrivateUsage]
    assert again == []
    assert "already proposed" in str(others[0].evidence.why_not)


def test_the_nightly_run_starts_once_a_session(e2e_client: TestClient, inline: list[Any]) -> None:
    service = _service(e2e_client)
    got = e2e_client.get("/api/bars", params={"symbol": "SPY", "interval": "1D"})
    assert got.status_code == 200, got.text  # the market's bars in the cache
    assert service.due() is None  # off by default
    _quant(e2e_client, agent_nightly=True, agent_nightly_set="universe", agent_budget=50)
    day = service.due()
    assert day is not None
    job = service.nightly()
    assert job is not None
    _wait(e2e_client, job.id)
    assert service.due() is None  # this session's run is done
    (run,) = e2e_client.get("/api/research/agent/log").json()["runs"]
    assert run["nightly"] is True
    assert run["request"]["set"]["kind"] == "universe"


def test_every_atom_is_a_watchers_condition_on_every_scope() -> None:
    for scope in (WatchScope(), WatchScope(universe="trading"), WatchScope(watchlist="Tech")):
        for a in ATOMS:
            filters = Candidate((0,)).filters([a])
            rule = WatcherRule(kind="watcher", interval=Interval.D1, filters=filters, scope=scope)
            AlertIn(symbol="AAPL", title=a.words, trigger="every", rule=rule)


def test_the_atoms_verdicts_are_the_watchers(e2e_client: TestClient) -> None:
    """A candidate's verdict (its atoms' minimum) is the verdict of the watcher Approve makes."""
    service = cast("BarService", e2e_client.app.state.bar_service)  # type: ignore[attr-defined]
    got = service.get_bars("AAPL", Interval.D1, limit=2000, positive=False)
    frame, info = got.frame, got.symbol
    space = [*ATOMS]
    rows = agent.atom_rows(frame, info, [a.expr for a in space])
    source = IndicatorSource(frame, Interval.D1, agent._no_context, [], info)  # pyright: ignore[reportPrivateUsage]

    def own(spec_id: str, p: Any) -> dict[str, Any]:
        return dict(source(spec_id, None, p))

    rng = np.random.default_rng(1)
    picks = [Candidate((i,)) for i in range(0, len(space), 7)]
    picks += [Candidate(tuple(sorted(rng.choice(len(space), 2, replace=False)))) for _ in range(8)]
    for c in picks:
        exprs = [space[i].expr for i in c.atoms]
        compiled = {e: compile_expression(e, Interval.D1) for e in exprs}
        fields = Values({}, compiled, Context(frame, own, calendar_for(info)))
        v = verdicts(c.filters(space).groups, frame, [fields])
        theirs = np.select([v == TRUE, v == FALSE], [ag.T, ag.F], ag.U)
        assert np.array_equal(rows[list(c.atoms)].min(axis=0), theirs), c.key(space)


def test_the_screen_does_not_wait_for_the_worker_and_stop_ends_the_run(
    e2e_client: TestClient,
) -> None:
    """The real worker process (spawned): requests stay within SCREEN_BUDGET_S meanwhile, and
    a Stop ends the run, recorded in the log."""
    started = e2e_client.post("/api/research/agent", json={"set": UNIVERSE, "budget": 1000})
    job = started.json()["id"]
    slowest = 0.0
    deadline = time.monotonic() + 240
    while (state := e2e_client.get(f"/api/planner/jobs/{job}").json())["state"] == "running":
        for path in ("/api/health", "/api/alerts"):
            t0 = time.monotonic()
            assert e2e_client.get(path).status_code == 200
            slowest = max(slowest, time.monotonic() - t0)
        assert time.monotonic() < deadline
        time.sleep(0.05)
    assert state["state"] == "done", state
    assert slowest < SCREEN_BUDGET_S
    run = e2e_client.get(f"/api/research/agent/jobs/{job}").json()
    assert run["family"]["candidates"] == 1000
    # Stop, once the worker searches.
    job = e2e_client.post("/api/research/agent", json={"set": UNIVERSE, "budget": 1000}).json()
    while e2e_client.get(f"/api/planner/jobs/{job['id']}").json()["done_pct"] < 30:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    assert e2e_client.delete(f"/api/planner/jobs/{job['id']}").status_code == 204
    assert _wait(e2e_client, job["id"])["state"] == "cancelled"
    newest = e2e_client.get("/api/research/agent/log").json()["runs"][0]
    assert newest["error"] == "Stopped"


# --- the code review's findings (each failed first) ---------------------------------------------


def test_a_run_of_qb8s_features_alone(e2e_client: TestClient, inline: list[Any]) -> None:
    run = _run(e2e_client, set=UNIVERSE, budget=50, templates=[], qb8=True)
    assert run["error"] is None
    assert "QB8's features" in run["seeded"]


def test_the_holdout_keeps_its_first_day_on_a_set_side_and_horizon(
    e2e_client: TestClient, inline: list[Any]
) -> None:
    first = _run(e2e_client, set=UNIVERSE, budget=50)
    _quant(e2e_client, agent_holdout_pct=10)
    second = _run(e2e_client, set=UNIVERSE, budget=50)
    assert second["holdout_from"] == first["holdout_from"]  # its judged bars never searched
    assert second["holdout_pct"] == first["holdout_pct"] == 30  # the share it really is
    other = _run(e2e_client, set=UNIVERSE, budget=50, horizon=5)  # a new ledger: today's share
    assert other["holdout_pct"] == 10
    assert other["holdout_from"] > first["holdout_from"]


def test_claude_keeps_to_the_templates_checked(
    e2e_client: TestClient, inline: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def checked(*_: Any, **__: Any) -> tuple[DraftSpace, str, Usage]:
        draft = DraftSpace(templates=["level", "time"], groups=["rsi14", "weekday"], reason="R")
        return draft, "", cast("Usage", None)

    monkeypatch.setattr(agent, "checked", checked)
    state = e2e_client.app.state  # type: ignore[attr-defined]
    state.claude = object()
    try:
        run = _run(e2e_client, set=UNIVERSE, goal="x", templates=["level", "cross"])
    finally:
        state.claude = None
    want = len(atoms(["level"], ["rsi14", "weekday"]))
    assert run["seeded"].endswith(f"({want} atoms)")


def test_a_failed_run_keeps_its_space_in_the_log(e2e_client: TestClient, inline: list[Any]) -> None:
    started = e2e_client.post(
        "/api/research/agent", json={"set": {"kind": "watchlist", "watchlist": "No such list"}}
    )
    assert _wait(e2e_client, started.json()["id"])["state"] == "failed"
    newest = e2e_client.get("/api/research/agent/log").json()["runs"][0]
    assert newest["error"]
    assert newest["seeded"].startswith("The plain space")


def test_pruning_keeps_the_approved_proposals(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    u = StudySet(kind="universe")
    approved = _proposal("p1", u).model_copy(update={"state": "approved", "watcher": "w1"})
    _store(e2e_client, approved, _proposal("p2", u), _proposal("p3", u))
    monkeypatch.setattr(agent, "MAX_PROPOSALS", 1)
    _service(e2e_client)._prune()  # pyright: ignore[reportPrivateUsage]
    log = e2e_client.get("/api/research/agent/log").json()
    assert sorted(p["id"] for p in log["proposals"]) == ["p1", "p3"]


def test_a_proposal_approved_while_the_prune_runs_keeps_its_watcher(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review (NT8): an Approve between the prune's listing and its delete left a watcher with
    no proposal; the prune now reads the proposal again under the decision's lock."""
    u = StudySet(kind="universe")
    _store(e2e_client, _proposal("p2", u), _proposal("p3", u))
    monkeypatch.setattr(agent, "MAX_PROPOSALS", 1)
    research = _service(e2e_client)
    alerts = cast("AlertService", e2e_client.app.state.alerts)  # type: ignore[attr-defined]
    store = research._store  # pyright: ignore[reportPrivateUsage]
    listed = store.list
    made: list[str] = []

    def stale() -> Any:
        rows = listed()  # p2 still proposed here
        monkeypatch.setattr(store, "list", listed)  # once: the log reads the store too
        made.append(
            cast("str", research.decide("p2", ProposalDecision(state="approved"), alerts).watcher)
        )
        return rows

    monkeypatch.setattr(store, "list", stale)
    try:
        research._prune()  # pyright: ignore[reportPrivateUsage]
        log = e2e_client.get("/api/research/agent/log").json()
        kept = {p["id"]: p for p in log["proposals"]}
        assert sorted(kept) == ["p2", "p3"]
        assert kept["p2"]["watcher"] == made[0]
    finally:
        for watcher in made:
            e2e_client.delete(f"/api/alerts/{watcher}")


def test_the_worker_keeps_no_state_of_its_own(monkeypatch: pytest.MonkeyPatch) -> None:
    """Review: the failed symbols' notes were a module list (CLAUDE.md §5); a stage's notes are
    its own."""
    assert not hasattr(agent, "_notes")
    assert not hasattr(agent, "_progress")

    def fails(*_: Any) -> Any:
        raise ValueError("boom")

    monkeypatch.setattr(agent, "atom_rows", fails)
    notes: list[str] = []
    info = cast("Any", type("I", (), {"symbol": "BAD"})())
    frame = cast("Any", np.zeros(3))
    rows = agent._verdicts([info], ["close > 1"], notes)(0, frame, [0])  # pyright: ignore[reportPrivateUsage]
    assert notes == ["BAD: boom"]
    assert rows.shape == (1, 3)
    assert (rows == ag.U).all()


def test_a_goal_whose_templates_are_all_unchecked_says_so(
    e2e_client: TestClient, inline: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    def checked(*_: Any, **__: Any) -> tuple[DraftSpace, str, Usage]:
        return (
            DraftSpace(templates=["time"], groups=["weekday", "month"], reason="R"),
            "",
            cast("Usage", None),
        )

    monkeypatch.setattr(agent, "checked", checked)
    state = e2e_client.app.state  # type: ignore[attr-defined]
    state.claude = object()
    try:
        started = e2e_client.post(
            "/api/research/agent", json={"set": UNIVERSE, "goal": "x", "templates": ["level"]}
        )
        _wait(e2e_client, started.json()["id"])
    finally:
        state.claude = None
    newest = e2e_client.get("/api/research/agent/log").json()["runs"][0]
    assert "Claude's templates for this goal are all unchecked" in newest["error"]


def test_two_approvals_at_once_make_one_watcher(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A double click (two requests in the server's thread pool): the second is refused, not a
    second watcher."""
    _store(e2e_client, _proposal("p8", StudySet(kind="universe")))
    alerts = cast("AlertService", e2e_client.app.state.alerts)  # type: ignore[attr-defined]
    research = cast("agent.ResearchAgent", e2e_client.app.state.research_agent)  # type: ignore[attr-defined]
    create = alerts.create

    created: list[str] = []

    def slow(body: AlertIn) -> Any:
        time.sleep(0.3)  # both requests read "proposed" before either saves
        alert = create(body)
        created.append(alert.id)
        return alert

    monkeypatch.setattr(alerts, "create", slow)
    made: list[str] = []
    refused: list[str] = []

    def approve() -> None:
        try:
            p = research.decide("p8", ProposalDecision(state="approved"), alerts)
            made.append(cast("str", p.watcher))
        except agent.AgentError as e:
            refused.append(str(e))

    threads = [threading.Thread(target=approve) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    try:
        assert len(created) == 1, created
        assert made == created
        assert refused == ["This proposal is already approved"]
    finally:
        for watcher in created:
            e2e_client.delete(f"/api/alerts/{watcher}")


def test_an_approved_proposal_outlives_its_deleted_watcher_as_history(
    e2e_client: TestClient,
) -> None:
    """NT8's review: deleting the watcher leaves the proposal approved in the log, unflagged
    (its trades went with it), and Approve is not offered again."""
    _store(e2e_client, _proposal("p9", StudySet(kind="universe")))
    put = e2e_client.put("/api/research/agent/proposals/p9", json={"state": "approved"})
    assert put.status_code == 200, put.text
    watcher = put.json()["watcher"]
    assert e2e_client.delete(f"/api/alerts/{watcher}").status_code == 204
    log = e2e_client.get("/api/research/agent/log").json()
    (p,) = [p for p in log["proposals"] if p["id"] == "p9"]
    assert (p["state"], p["watcher"], p["flagged"]) == ("approved", watcher, False)
    again = e2e_client.put("/api/research/agent/proposals/p9", json={"state": "approved"})
    assert again.status_code == 422, again.text


def test_the_nightly_message_counts_one_proposal_in_the_singular() -> None:
    run = cast("agent.AgentRun", SimpleNamespace(request=SimpleNamespace(side="long"), horizon=10))
    one = agent.telegram_text(run, [_proposal("p1", StudySet(kind="universe"))])
    assert one.startswith("ChartLab research agent: 1 new proposal (long, 10 bars)\n"), one
    two = [_proposal(f"p{i}", StudySet(kind="universe")) for i in (1, 2)]
    assert "2 new proposals (long, 10 bars)" in agent.telegram_text(run, two)


def test_the_luck_lines_count_one_run_in_the_singular() -> None:
    p = _proposal("p1", StudySet(kind="universe"))
    assert "1 run has looked at this holdout" in agent.luck(p.evidence, p.family)[1]


def test_undo_sets_an_approved_proposal_back_and_deletes_its_watcher(
    e2e_client: TestClient,
) -> None:
    """XY11 (ADR 0185): the chat's Undo of an approved proposal sets it back to proposed and
    deletes its watcher; it stays counted (the log keeps it), and a Redo approves it again. Only
    an approved one goes back."""
    _store(
        e2e_client,
        _proposal("u1", StudySet(kind="universe")),
        _proposal("u2", StudySet(kind="universe")),
    )
    url = "/api/research/agent/proposals/"
    watcher = e2e_client.put(url + "u1", json={"state": "approved"}).json()["watcher"]
    again: str | None = None
    try:
        back = e2e_client.put(url + "u1", json={"state": "proposed"})
        assert back.status_code == 200, back.text
        assert (back.json()["state"], back.json()["watcher"]) == ("proposed", None)
        ids = {a["id"] for a in e2e_client.get("/api/alerts").json()["alerts"]}
        assert watcher not in ids
        log = e2e_client.get("/api/research/agent/log").json()
        assert {p["id"]: p["state"] for p in log["proposals"]}["u1"] == "proposed"
        again = e2e_client.put(url + "u1", json={"state": "approved"}).json()["watcher"]
        assert again is not None
        assert again != watcher
        refused = e2e_client.put(url + "u2", json={"state": "proposed"})  # nothing to undo
        assert refused.status_code == 422
        assert "Only an approved proposal" in refused.json()["detail"]
        e2e_client.put(url + "u2", json=NO)
        assert e2e_client.put(url + "u2", json={"state": "proposed"}).status_code == 422
    finally:
        for w in (watcher, again):
            if w is not None:
                e2e_client.delete(f"/api/alerts/{w}")


def test_undo_of_a_proposal_whose_watcher_was_deleted_by_hand_still_goes_back(
    e2e_client: TestClient,
) -> None:
    _store(e2e_client, _proposal("u3", StudySet(kind="universe")))
    url = "/api/research/agent/proposals/u3"
    watcher = e2e_client.put(url, json={"state": "approved"}).json()["watcher"]
    assert e2e_client.delete(f"/api/alerts/{watcher}").status_code == 204
    back = e2e_client.put(url, json={"state": "proposed"})
    assert back.status_code == 200, back.text
    assert back.json()["state"] == "proposed"


def test_a_run_started_with_an_id_from_the_chat_is_counted_today(
    e2e_client: TestClient, inline: list[Any]
) -> None:
    """XY11: the chat's card knows the run's id before it starts, and the run is marked as the
    chat's (its daily limit); a run of the screen is not."""
    research = _service(e2e_client)
    before = research.chat_runs_today()
    run_id = research.new_id()
    job = research.start(
        agent.AgentRequest(set=StudySet(kind="symbols", symbols=["AAPL"]), budget=50),
        run_id=run_id,
        chat=True,
    )
    _wait(e2e_client, job.id)
    store = cast("DocumentStore", e2e_client.app.state.agent_runs)  # type: ignore[attr-defined]
    found = store.get(agent.RUN + run_id)
    assert found is not None
    assert cast("dict[str, Any]", found[1]["run"])["chat"] is True
    assert research.chat_runs_today() == before + 1
    plain = _run(e2e_client, set={"kind": "symbols", "symbols": ["AAPL"]}, budget=50)
    stored = store.get(agent.RUN + plain["id"])
    assert stored is not None
    assert cast("dict[str, Any]", stored[1]["run"])["chat"] is False
    assert research.chat_runs_today() == before + 1
