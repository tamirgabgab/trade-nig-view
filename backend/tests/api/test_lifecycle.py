"""The failure log, ``/api/lifecycle`` and Test as a strategy (BT4, ADR 0266)."""

from __future__ import annotations

from datetime import date
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.analysis.agent_space import ATOMS
from app.api import agent, failures, leaderboard, lifecycle
from app.api.failures import Fall, Seen, fold
from app.backtest.passport import Passport
from app.backtest.profiles import ProfileId
from app.models.event_research import StudySet
from tests.api import test_accounts as live
from tests.api import test_agent as research
from tests.api import test_leaderboard as boards
from tests.api import test_trend_accounts as trend
from tests.api.test_accounts import WHY, Clock
from tests.api.test_leaderboard import Claude
from tests.api.test_trend_portfolio import URL as PORTFOLIO

clock = live.clock  # the fixtures
claude = boards.claude
run = trend.run
model = live.model
_state = live._state  # pyright: ignore[reportPrivateUsage]
_proposal = research._proposal  # pyright: ignore[reportPrivateUsage]
_store = research._store  # pyright: ignore[reportPrivateUsage]
_start = trend._start  # pyright: ignore[reportPrivateUsage]
_board = trend._board  # pyright: ignore[reportPrivateUsage]


def seen(stage: failures.FallStage | None, at: str, why: str = "", tried: int = 1) -> Seen:
    return Seen(
        key="k", board="position", name="R", side="long", role="risk", stage=stage, why=why, at=at,
        tried=tried,
    )  # fmt: skip


def folded(*what: Seen) -> Fall:
    lines: dict[str, Fall] = {}
    for s in what:  # one at a time and at once: the same
        lines = fold(lines, [s])
    assert lines == fold({}, what)
    return lines["k"]


def test_a_line_counts_every_run_and_keeps_the_newest_fall() -> None:
    first = folded(seen("out_of_sample", "2026-01-01", "a"))
    assert (first.stage, first.why, first.tries, first.passed) == ("out_of_sample", "a", 1, None)
    again = folded(seen("out_of_sample", "2026-01-01", "a"), seen("holdout", "2026-02-01", "b"))
    assert (again.stage, again.why, again.at, again.tries) == ("holdout", "b", "2026-02-01", 2)


def test_a_rule_that_never_fell_is_counted_until_it_does() -> None:
    passed = folded(seen(None, "2026-01-01"), seen(None, "2026-02-01"))
    assert (passed.stage, passed.tries) == (None, 2)
    fell = folded(seen(None, "2026-01-01"), seen("robustness", "2026-02-01", "b"))
    assert (fell.stage, fell.tries) == ("robustness", 2)


def test_a_rule_that_passes_later_keeps_its_line_with_the_first_day_it_did() -> None:
    line = folded(
        seen("out_of_sample", "2026-01-01", "a"), seen(None, "2026-02-01"), seen(None, "2026-03-01")
    )
    assert (line.why, line.at, line.passed, line.tries) == ("a", "2026-01-01", "2026-02-01", 3)
    down = folded(seen("holdout", "2026-01-01"), seen(None, "2026-02-01"), seen("paper", "2026-03"))
    assert (down.stage, down.passed) == ("paper", None)


def test_a_run_read_after_a_later_decision_only_counts() -> None:
    """The board's last run is folded when the next one starts: an account retired meanwhile is
    the newer word."""
    for stage in (None, "holdout"):
        line = folded(seen("paper", "2026-05-01", "mine", tried=0), seen(stage, "2026-01-01", "b"))
        assert (line.stage, line.why, line.passed, line.tries) == ("paper", "mine", None, 1)


# --- The boards -------------------------------------------------------------------------------


def _life(client: TestClient) -> dict[str, Any]:
    out = client.get("/api/lifecycle")
    assert out.status_code == 200, out.text
    return cast(dict[str, Any], out.json())


def _bots(client: TestClient, stage: str) -> list[dict[str, Any]]:
    return [b for b in _life(client)["bots"] if b["stage"] == stage]


def test_a_run_counts_once_however_often_it_is_read_and_the_next_board_says_who_fell(
    api: TestClient, run: dict[str, Any]
) -> None:
    fell = {r["name"] for r in run["rows"] if not r["passes"]}
    assert fell  # the fixture's data: something fails
    assert api.get(PORTFOLIO).json()["fallen"] == {}  # this run's falls are on its own rows
    for _ in range(2):
        lines = _life(api)["failures"]
        assert {(x["name"], x["stage"], x["tries"], x["board"]) for x in lines} == {
            (n, "out_of_sample", 1, "portfolio") for n in fell
        }
        assert all("holding" in x["why"] for x in lines)
    again = _board(api)
    fallen = api.get(PORTFOLIO).json()["fallen"]
    assert set(fallen) == {r["way"] for r in again["rows"] if not r["passes"]}
    assert {x["tries"] for x in fallen.values()} == {1}
    assert {x["tries"] for x in _life(api)["failures"]} == {2}
    # Judged by the other role, another line.
    _board(api, role="beat")
    roles = [(x["name"], x["role"]) for x in _life(api)["failures"]]
    assert len(set(roles)) == len(roles)
    assert {r for _, r in roles} >= {"risk"}


PASSED = Passport(made=date(2026, 11, 20), keep_pct=50, sharpe=1, tests=[]).model_dump(
    mode="json"
) | {"tests": [{"id": "costs", "passed": True, "kept": 0.9}]}


def _robust(client: TestClient, way: str) -> None:
    """The last portfolio run's ``way`` as one that passed its robustness check."""
    store = _state(client).leaderboard
    revision, document = store.get("portfolio")[:2]
    document["rows"][way]["passport"] = PASSED
    store.put("portfolio", revision, document)


def _passing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every row of the last portfolio run as one that passed."""
    store = _state(client).leaderboard
    found = store.get("portfolio")
    for row in found[1]["rows"].values():
        row["passes"] = True
        if row["holdout"]:
            row["holdout"]["passes"] = True
    store.put("portfolio", found[0], found[1])


def test_a_row_goes_from_tested_to_an_account_to_retired(
    api: TestClient, clock: Clock, run: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _passing(api, monkeypatch)
    tested = _bots(api, "tested")
    assert [(b["id"], b["needs"]) for b in tested] == [
        (w, ["Run the robustness check", "Open a paper account"])
        for w in ("fixed", "search", "average")
    ]
    assert _life(api)["failures"] == []
    assert not any(b["waiting"] for b in tested)
    account = _start(api, "fixed", stop_below_band=False)
    assert [b["id"] for b in _bots(api, "tested")] == ["search", "average"]
    (paper,) = _bots(api, "paper")
    assert (paper["id"], paper["board"], paper["role"]) == (account["id"], "portfolio", "risk")
    assert paper["needs"] == [
        "60 more sessions before its record can be judged",
        "Add the stop rule",
        "Its rule has not passed a robustness check",
    ]
    api.post(f"/api/accounts/{account['id']}/pause")
    (paused,) = _bots(api, "paper")
    assert paused["needs"][-1] == "Paused by you: resume it or retire it"
    assert (paused["waiting"], paused["left"]) == (False, 60)  # the user's own pause: no surprise
    clock.now = live._at(live._closes(date(2026, 11, 2), date(2026, 11, 2))[0] + 3600)  # pyright: ignore[reportPrivateUsage]
    api.post(f"/api/accounts/{account['id']}/retire", json=WHY)
    assert _bots(api, "paper") == []
    (retired,) = _bots(api, "retired")
    assert (retired["why"], retired["needs"]) == (WHY["reason"], [])
    # Its rule fell, at the paper stage: in the log, said on its board's row, no more a candidate.
    (line,) = _life(api)["failures"]
    assert (line["stage"], line["why"], line["board"]) == ("paper", WHY["reason"], "portfolio")
    assert line["tries"] == 1
    assert set(api.get(PORTFOLIO).json()["fallen"]) == {"fixed"}
    assert [b["id"] for b in _bots(api, "tested")] == ["search", "average"]


def test_a_rule_waits_for_the_user_once_all_it_lacks_is_an_account(
    api: TestClient, run: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    _passing(api, monkeypatch)
    _robust(api, "fixed")
    assert [(b["id"], b["waiting"]) for b in _bots(api, "tested")] == [
        ("fixed", True),
        ("search", False),
        ("average", False),
    ]
    _start(api, "fixed")
    assert not any(b["waiting"] for b in _life(api)["bots"])


def test_a_live_rule_is_no_candidate_by_another_role(
    api: TestClient, run: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same rule on the same assets: its account runs, whatever the board judges now (BT6)."""
    _start(api, "fixed")
    _board(api, role="beat")
    _passing(api, monkeypatch)
    assert {(b["id"], b["role"]) for b in _bots(api, "tested")} == {
        ("search", "beat"),
        ("average", "beat"),
    }


def test_an_account_s_robustness_line_goes_once_its_row_passes(
    api: TestClient, run: dict[str, Any]
) -> None:
    """It opened before the check was run (BT6); a run on other assets says nothing of it."""
    lacks = "Its rule has not passed a robustness check"
    account = _start(api, "fixed")
    assert account["trend"]["robust"] is None
    assert lacks in _bots(api, "paper")[0]["needs"]
    _robust(api, "fixed")
    assert lacks not in _bots(api, "paper")[0]["needs"]
    store = _state(api).leaderboard
    revision, document = store.get("portfolio")[:2]
    document["loaded"] = document["loaded"][:2]
    store.put("portfolio", revision, document)
    assert lacks in _bots(api, "paper")[0]["needs"]


def test_a_proposal_waits_until_it_is_decided(client: TestClient) -> None:
    where = StudySet(kind="universe")
    _store(client, _proposal("p1", where), _proposal("p2", where))
    assert [b["waiting"] for b in _bots(client, "idea")] == [True, True]
    client.put("/api/research/agent/proposals/p1", json={"state": "approved"})
    assert {b["id"]: b["waiting"] for b in _bots(client, "idea")} == {"p1": False, "p2": True}


def test_an_account_on_a_saved_model_without_its_row_has_a_line_of_its_own(
    api: TestClient, clock: Clock, model: str
) -> None:
    (saved,) = _bots(api, "tested")
    assert (saved["kind"], saved["id"], saved["board"]) == ("model", model, "position")
    account = live._open(api)  # pyright: ignore[reportPrivateUsage]
    assert _bots(api, "tested") == []  # it runs: no more waiting for an account
    api.post(f"/api/accounts/{account['id']}/retire", json=WHY)
    (line,) = _life(api)["failures"]
    assert (line["board"], line["name"], line["stage"]) == ("account", account["name"], "paper")


def test_a_rule_is_told_to_open_an_account_only_when_its_profile_may(
    api: TestClient, model: str, run: dict[str, Any]
) -> None:
    """A profile has one account (ADR 0090), a paused one too; a portfolio's is not its."""

    def needs() -> str:
        return next(b["needs"][-1] for b in _bots(api, "tested") if b["id"] == other)

    other = model.replace("v1", "v2")
    store = _state(api).strategies
    store.put(other, 0, store.get(model)[1])
    _start(api)  # a trend portfolio's, on the same profile
    assert needs() == "Open a paper account"
    account = live._open(api)["id"]  # pyright: ignore[reportPrivateUsage]
    assert api.post(f"/api/accounts/{account}/pause").status_code == 200
    assert needs() == "Retire its profile's paper account, then open one on it"
    body = {"profile": "position", "model": other, "capital": 100_000}
    assert api.post("/api/accounts", json=body).status_code == 409


# --- Test as a strategy -----------------------------------------------------------------------


@pytest.fixture
def own_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Position board with no family of its own: the agent's only."""

    def none(_: ProfileId) -> list[Any]:
        return []

    monkeypatch.setattr(leaderboard, "families_of", none)


@pytest.mark.usefixtures("own_only")
@pytest.mark.parametrize("side", ["long", "short"])
def test_a_proposal_is_tested_as_a_rule_of_the_position_board(api: TestClient, side: str) -> None:
    where = StudySet(kind="universe")
    proposal = _proposal("p1", where, "rsi(14) < 45 and close > sma(200)")
    _store(api, proposal.model_copy(update={"side": side}), _proposal("p2", where))
    (one, _) = _bots(api, "idea")
    assert one["needs"] == ["Test it as a strategy"]
    url = "/api/research/agent/proposals/p1/test"
    done = api.post(url).json()
    assert (done["state"], done["tested"]) == ("proposed", "research_p1")  # Approve is its own
    assert api.post(url).status_code == 422  # once
    waiting = next(b for b in _bots(api, "idea") if b["kind"] == "rule")
    assert (waiting["side"], waiting["needs"]) == (side, ["Run the Position leaderboard"])
    assert "p1" not in {b["id"] for b in _bots(api, "idea")}

    board = api.get("/api/leaderboard/position").json()
    (family,) = [f for f in board["families"] if f["research"]]
    assert not family["claude"]
    assert family["axes"][0]["values"] == [5, 8, 10, 12, 15]
    assert "one of 100 it tried on data to 2026-12-14" in family["description"]
    symbols = [boards.synthetic(api, f"r{side}", "random_walk", 3)]
    api.post("/api/leaderboard/position/run", json=boards.config(symbols))
    rows = boards.finish(api)["run"]["rows"]
    assert [(r["family"], r["side"]) for r in rows] == [("research_p1", side)]  # its own side only
    assert rows[0]["trades"] > 0
    # Its account does its role on too few trades to be ranked: that is what it lacks.
    store = _state(api).leaderboard
    revision, document = store.get("position")[:2]
    (row,) = document["rows"].values()
    row["passes"], row["holdout"], row["note"] = True, None, "Not enough trades: 4 out of sample"
    store.put("position", revision, document)
    (tested,) = _bots(api, "tested")
    assert tested["needs"] == ["Not enough trades: 4 out of sample"]
    saved = api.post(
        "/api/leaderboard/position/save", json={"family": "research_p1", "side": side}
    ).json()
    text = api.get(f"/api/strategies/{saved['name']}").json()["strategy"]["description"]
    assert "found its rule on these same days" in text


@pytest.mark.usefixtures("own_only")
def test_a_rule_ready_for_an_account_is_its_saved_model_and_an_idea_again_once_removed(
    api: TestClient,
) -> None:
    where = StudySet(kind="universe")
    _store(api, _proposal("p1", where, "rsi(14) < 45 and close > sma(200)"), _proposal("p2", where))
    url = "/api/research/agent/proposals/p1/test"
    api.post(url)
    symbols = [boards.synthetic(api, "ready", "random_walk", 3)]
    api.post("/api/leaderboard/position/run", json=boards.config(symbols))
    (walked,) = boards.finish(api)["run"]["rows"]
    choice = {"family": walked["family"], "side": walked["side"]}
    api.post("/api/leaderboard/position/save", json=choice)  # its holdout is run
    store = _state(api).leaderboard
    # Checked, passed on the holdout and saved: only an account is left, and a saved model is where
    # it opens (BT6). Another run of the board, on other settings, is another walk.
    revision, document = store.get("position")[:2]
    (row,) = document["rows"].values()
    row["passes"] = row["holdout"]["passes"] = True
    row["note"], row["passport"] = None, PASSED
    revision = store.put("position", revision, document)[0]
    (tested,) = _bots(api, "tested")
    assert (tested["kind"], tested["needs"]) == (
        "rule",
        [lifecycle.SAVE, "Open a paper account"],
    )
    good = api.post("/api/leaderboard/position/save", json=choice).json()["name"]
    (tested,) = _bots(api, "tested")
    assert (tested["kind"], tested["id"], tested["waiting"]) == ("model", good, True)
    assert tested["role"] == "beat"
    document["config"]["settings"]["cost_pct"] = 0.5
    store.put("position", revision, document)
    (tested,) = _bots(api, "tested")
    assert (tested["kind"], tested["needs"][0]) == ("rule", lifecycle.SAVE)

    # Removed from the board: an idea again, to test once more (BT6).
    gone = f"/api/leaderboard/position/families/research_p1?reason={WHY['reason']}"
    assert api.delete(gone).status_code == 204
    assert {b["id"] for b in _bots(api, "idea")} == {"p1", "p2"}
    assert api.post(url).json()["tested"] == "research_p1"


def test_a_dismissed_proposal_is_not_tested_and_none_while_a_board_runs(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _store(client, _proposal("p1", StudySet(kind="universe")))
    url = "/api/research/agent/proposals/"
    assert client.post(url + "nope/test").status_code == 404
    jobs = cast("leaderboard.Jobs", _state(client).leaderboard_jobs)
    with jobs.idle():
        jobs.start(ProfileId.DAY, lambda job: cast(None, job.stop.wait(10)))
    try:
        assert client.post(url + "p1/test").status_code == 409
    finally:
        jobs.stop_all()
    client.put(url + "p1", json=research.NO)
    assert client.post(url + "p1/test").status_code == 422
    assert client.get("/api/leaderboard/position").json()["families"][-1]["research"] is False


def test_every_condition_of_the_agent_is_a_rule_a_board_can_run() -> None:
    where = StudySet(kind="universe")
    four = " and ".join(a.expr for a in ATOMS[:4])
    for k, expression in enumerate([*(a.expr for a in ATOMS), four]):
        for horizon in (1, 2, 252):
            p = _proposal(f"p{k}", where, expression).model_copy(update={"horizon": horizon})
            rule = agent.strategy_of(p)
            (axis,) = rule.axes
            assert len(axis.values) > 1
            assert all(s.exits.time_stop_bars == v for (v,), s in rule.points("long"))


def test_claude_is_not_told_of_the_agent_s_rules(client: TestClient, claude: Claude) -> None:
    """They are on the board because a holdout kept them (ADR 0043)."""
    _store(client, _proposal("p1", StudySet(kind="universe")))
    client.post("/api/research/agent/proposals/p1/test")
    claude.answer(boards.message({"families": [boards.family("Above the EMA", "position")]}))
    r = client.post("/api/leaderboard/position/propose", json={"count": 1, "goal": ""})
    assert r.status_code == 200, r.text
    assert "research agent" not in str(claude.body())
