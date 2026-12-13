"""``/api/journal`` (DT13, ADR 0133) on the synthetic e2e universe, offline, on a set clock."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.api import agents as agents_api
from app.api import journal as journal_api
from app.data.bar_service import BarService
from app.errors import PairNotPositiveError
from app.models.bars import Interval

#: 10:00 in New York on the e2e data's last day, and its close (16:00 is 21:00 UTC).
MORNING = datetime(2026, 11, 20, 15, 0, 0, tzinfo=UTC)
NOW = datetime(2026, 11, 20, 21, 30, 0, tzinfo=UTC)
LATE = {"window_start": "09:45", "window_end": "16:00"}


@pytest.fixture
def api(e2e_client: TestClient) -> TestClient:
    service = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    service.history(service.resolve("AAPL"), Interval.MIN1)
    return e2e_client


def at(api: TestClient, when: datetime) -> None:
    cast(FastAPI, api.app).dependency_overrides[agents_api.clock] = lambda: when


def record(
    api: TestClient, status: int = 200, size: dict[str, Any] | None = None, **body: Any
) -> Any:
    request = {
        "size": {"symbol": "AAPL", "entry": 23.0, "stop": 22.5, "target": 24.0,
                 "immediate": True, "check": LATE, **(size or {})},
        "interval": "1m", "h": 60, "entered": True, "confidence": 60, **body,
    }  # fmt: skip
    r = api.post("/api/journal", json=request)
    assert r.status_code == status, r.text
    return r.json()


def journal(api: TestClient, **query: Any) -> Any:
    r = api.get("/api/journal", params=query)
    assert r.status_code == 200, r.text
    return r.json()


def test_a_decision_is_frozen_with_its_inputs(api: TestClient) -> None:
    at(api, MORNING)
    odds = {"p": 0.41, "origin_time": 1795186740, "beats_constant": False, "brier": 0.24}
    got = record(api, odds=odds, note="first", setup={"kind": "orb", "minutes": 15})
    assert got["time"] == int(MORNING.timestamp())
    assert (got["side"], got["entered"], got["confidence"], got["note"]) == (
        "long",
        True,
        60,
        "first",
    )
    assert got["odds"]["p"] == 0.41
    assert got["odds_missing"] is None
    assert got["size"]["units"] == 50
    assert got["units"] == 50
    assert got["size"]["level"] == "thin"
    assert got["check"] == {"passed": True, "reasons": []}
    assert got["broke"] == []
    assert got["regime"]["regime"] in (-1, 0, 1)
    assert got["session"] == {"minutes_in": 30.0, "minutes_left": 360.0, "note": None}
    assert got["setup"]["kind"] == "orb"
    plain = record(api)
    assert plain["odds"] is None
    assert plain["odds_missing"] == "not run"


def test_the_outcome_joins_once_its_window_closes_and_never_again(api: TestClient) -> None:
    at(api, MORNING)
    record(api)
    at(api, datetime(2026, 11, 20, 15, 30, tzinfo=UTC))  # 30 of its 60 minutes
    assert journal(api)["entries"][0]["outcome"] is None
    at(api, NOW)
    first = journal(api)["entries"][0]["outcome"]
    assert first is not None
    assert first["code"] in ("target", "stop", "neither")
    assert first["fill_time"] == int(MORNING.timestamp()) + 60  # the first bar opening after it
    rows = cast(FastAPI, api.app).state.decisions.rows()
    assert [r.kind for r in rows] == ["decision", "outcome"]
    assert journal(api)["entries"][0]["outcome"] == first
    assert len(cast(FastAPI, api.app).state.decisions.rows()) == 2  # joined once


def test_entering_against_a_block_or_over_the_size_breaks_the_rules(api: TestClient) -> None:
    at(api, MORNING)
    blocked = record(api, size={"check": {"window_start": "11:00", "window_end": "15:30"}})
    assert not blocked["check"]["passed"]
    assert any(r["code"] == "window" and r["block"] for r in blocked["check"]["reasons"])
    assert blocked["broke"] == ["block"]
    assert record(api, units=51)["broke"] == ["size"]
    assert record(api, units=50)["broke"] == []
    skipped = record(api, entered=False, units=500, size={"check": {"window_start": "11:00"}})
    assert skipped["broke"] == []  # a skip breaks nothing
    at(api, NOW)
    got = journal(api)
    assert (got["broke"]["decisions"], got["kept"]["decisions"]) == (2, 1)
    assert got["skipped"]["decisions"] == 1


def test_todays_entries_and_the_check_do_not_move_with_the_journal(api: TestClient) -> None:
    at(api, MORNING)
    size = {"symbol": "AAPL", "entry": 23.0, "stop": 22.5, "target": 24.0, "immediate": True,
            "check": LATE}  # fmt: skip
    before = api.post("/api/trade-plan/size", json=size).json()
    for entered in (True, False):
        record(api, entered=entered)
    record(api, size={"check": {"window_start": "11:00"}})  # against a BLOCK
    assert api.post("/api/trade-plan/size", json=size).json() == before
    assert api.get("/api/day-entries").json() == []


def test_a_resting_order_never_reached_is_not_filled(api: TestClient) -> None:
    at(api, MORNING)
    record(api, size={"entry": 20.0, "stop": 19.5, "target": 21.0, "immediate": False})
    at(api, NOW)
    entry = journal(api)["entries"][0]
    assert entry["decision"]["reference"] == 22.92  # the last close (no fresh price)
    assert entry["decision"]["decimals"] == 2
    assert entry["outcome"]["code"] == "not_filled"


def test_notes_and_a_void_are_added_never_changed(api: TestClient) -> None:
    at(api, MORNING)
    record(api)
    at(api, NOW)
    first = journal(api)["entries"][0]
    did = first["id"]
    assert api.post(f"/api/journal/{did}/note", json={"text": "held"}).status_code == 204
    assert api.post(f"/api/journal/{did}/void", json={"text": "typo"}).status_code == 204
    assert api.post(f"/api/journal/{did}/void", json={"text": "again"}).status_code == 422
    assert api.post("/api/journal/abcdefabcdef/note", json={"text": "x"}).status_code == 404
    got = journal(api, min_brier=1, min_bin=1)
    entry = got["entries"][0]
    assert entry["decision"] == first["decision"]
    assert entry["outcome"] == first["outcome"]
    assert [n["text"] for n in entry["notes"]] == ["held"]
    assert entry["void"]["text"] == "typo"
    assert got["user"]["n"] == 0  # void: out of the scores
    assert got["kept"]["decisions"] == 0


def test_odds_of_a_later_bar_are_refused(api: TestClient) -> None:
    at(api, MORNING)
    odds = {"p": 0.5, "origin_time": int(MORNING.timestamp()) + 60}
    record(api, 422, odds=odds)
    record(api, 422, confidence=0)
    record(api, 422, confidence=100)


def test_odds_of_an_older_bar_are_not_frozen(api: TestClient) -> None:
    """DT16's review (DT-D4, ADR 0140): only the Odds Run of the last closed bar is the model's p at
    the decision; an older one is left out with its reason."""
    at(api, MORNING)
    got = record(api, odds={"p": 0.41, "origin_time": 1795186740 - 60}, size={"odds_p": 0.2})
    assert (got["odds"], got["odds_missing"]) == (
        None,
        "the drawing's entry is not the last closed bar",
    )
    assert "odds" not in {r["code"] for r in got["check"]["reasons"]}  # nor the check's warning
    assert record(api, odds={"p": 0.41, "origin_time": "2001-01-02"})["odds"] is None


@settings(
    max_examples=8, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(
    bins=st.integers(2, 20),
    min_bin=st.integers(1, 50),
    min_brier=st.integers(1, 100),
    confidence=st.floats(0.8, 0.999),
)
def test_a_saved_decision_never_moves_with_the_settings(
    api: TestClient, bins: int, min_bin: int, min_brier: int, confidence: float
) -> None:
    if not cast(FastAPI, api.app).state.decisions.rows():
        at(api, MORNING)
        record(api, odds={"p": 0.3, "origin_time": 1795186740})
        record(api, entered=False, confidence=20)
        at(api, NOW)
        journal(api)
    base = journal(api)["entries"]
    got = journal(api, bins=bins, min_bin=min_bin, min_brier=min_brier, confidence=confidence)
    assert got["entries"] == base
    assert len(got["user"]["bins"]) == bins


def test_the_scores_hold_the_users_and_the_models_on_the_same_decisions(api: TestClient) -> None:
    at(api, MORNING)
    record(api, confidence=70, odds={"p": 0.4, "origin_time": 1795186740})
    record(api, confidence=30)
    at(api, NOW)
    got = journal(api, min_brier=1, min_bin=1)
    closed = [e for e in got["entries"] if e["outcome"]["code"] in ("target", "stop")]
    assert got["user"]["n"] == len(closed)
    assert got["model"]["n"] == got["paired_user"]["n"] <= got["user"]["n"]


def test_the_odds_warning_is_frozen_and_changes_no_other_field(api: TestClient) -> None:
    # DT14: the desk and the Check tab send the same request, so they freeze the same
    at(api, MORNING)
    plain = record(api)
    warned = record(api, size={"odds_p": 0.2})
    (reason,) = warned["check"]["reasons"]
    assert (reason["code"], reason["block"]) == ("odds", False)
    assert warned["check"]["passed"]
    assert warned["broke"] == []  # a warning breaks no rule
    assert {**warned, "check": plain["check"]} == plain
    again = record(api, size={"odds_p": 0.2})
    assert again == warned  # the same request, whoever sent it, is the same decision


# --- tags (LP3) ----------------------------------------------------------------------------------


def tags(api: TestClient) -> list[dict[str, Any]]:
    r = api.get("/api/journal/tags")
    assert r.status_code == 200, r.text
    return list(r.json())


def tag_id(api: TestClient, name: str) -> int:
    return next(int(t["id"]) for t in tags(api) if t["name"] == name)


def test_the_tags_start_with_three_groups_of_examples(api: TestClient) -> None:
    got = tags(api)
    assert [t["group"] for t in got] == ["setup"] * 4 + ["mistake"] * 4 + ["emotion"] * 4
    assert {t["uses"] for t in got} == {0}


def _dt13(body: dict[str, Any]) -> dict[str, Any]:
    """DT13's scores: the response without its entries and LP4's lessons (which read the tags)."""
    return {k: v for k, v in body.items() if k not in ("entries", "lessons")}


def test_a_decision_records_its_tags_and_its_numbers_do_not_change(api: TestClient) -> None:
    at(api, MORNING)
    plain = record(api)
    tagged = record(api, tags=[tag_id(api, "Breakout"), tag_id(api, "FOMO")])
    assert {k: v for k, v in tagged.items() if k != "time"} == {
        k: v for k, v in plain.items() if k != "time"
    }  # a tag is no field of the frozen decision
    at(api, NOW)
    got = journal(api)
    newest, oldest = got["entries"]
    assert newest["tags"] == sorted([tag_id(api, "Breakout"), tag_id(api, "FOMO")])
    assert oldest["tags"] == []
    before = _dt13(got)
    api.put(f"/api/journal/{oldest['id']}/tags", json={"tags": [tag_id(api, "Fear")]})
    after = journal(api)
    assert _dt13(after) == before  # DT13's scores
    assert after["entries"][1]["tags"] == [tag_id(api, "Fear")]
    assert after["entries"][1]["outcome"] == oldest["outcome"]


def test_an_unknown_tag_is_refused(api: TestClient) -> None:
    at(api, MORNING)
    record(api, status=422, tags=[999_999])
    assert journal(api)["entries"] == []


def test_create_rename_and_delete_with_its_undo(api: TestClient) -> None:
    at(api, MORNING)
    record(api)
    decision = journal(api)["entries"][0]["id"]
    r = api.post("/api/journal/tags", json={"group": "mistake", "name": "  Chased  "})
    assert r.status_code == 200, r.text
    chased = r.json()
    assert (chased["name"], chased["uses"]) == ("Chased", 0)
    same = api.post("/api/journal/tags", json={"group": "mistake", "name": "chased"})
    assert same.status_code == 409
    api.put(f"/api/journal/{decision}/tags", json={"tags": [chased["id"]]})
    r = api.patch(f"/api/journal/tags/{chased['id']}", json={"name": "Chased the move"})
    assert r.json()["uses"] == 1
    taken = api.patch(f"/api/journal/tags/{chased['id']}", json={"name": "Too large"})
    assert taken.status_code == 409
    gone = api.delete(f"/api/journal/tags/{chased['id']}").json()
    assert gone["decisions"] == [decision]
    assert journal(api)["entries"][0]["tags"] == []
    unknown = [*gone["decisions"], "0123456789ab"]  # a decision not in the journal is left out
    back = api.post("/api/journal/tags", json={**gone["tag"], "decisions": unknown})
    assert back.json()["uses"] == 1
    assert journal(api)["entries"][0]["tags"] == [back.json()["id"]]
    assert api.delete("/api/journal/tags/999999").status_code == 404
    assert api.post("/api/journal/tags", json={"group": "luck", "name": "x"}).status_code == 422
    assert api.post("/api/journal/tags", json={"group": "setup", "name": " "}).status_code == 422


def test_tags_of_an_unknown_decision_are_refused(api: TestClient) -> None:
    r = api.put("/api/journal/0123456789ab/tags", json={"tags": []})
    assert r.status_code == 404


def test_a_spread_that_later_falls_to_zero_keeps_its_outcome() -> None:
    # LP11: the outcome read positive bars only, so a spread falling to zero or below after the
    # decision turned a closed decision back to open. Its R needs no positive price.
    asked: dict[str, object] = {}

    class Bars:
        def get_bars(self, *args: object, **kwargs: object) -> object:
            asked.update(kwargs)
            raise PairNotPositiveError("a bar at or below zero")

    frozen = SimpleNamespace(symbol="SYN:AAA-BBB", interval=Interval.D1, time=0)
    outcome = journal_api._outcome  # pyright: ignore[reportPrivateUsage]
    outcome(cast("BarService", Bars()), cast("journal_api.DecisionRecord", frozen), 0.0, {})
    assert asked["positive"] is False
