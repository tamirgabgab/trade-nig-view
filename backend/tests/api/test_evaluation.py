"""``/api/agents/{id}/evaluation``, ``/api/recommendations/{profile}/calibration`` and the
service's band notes (AG5, ADR 0095), on AG2's live account harness: a fake clock, the bars
served by it."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.agent import accounts as acc
from app.agent.record import ModelRecord, Records, RecordState
from app.agent.service import AgentService
from app.api.agents import Desk
from tests.api import test_accounts as live
from tests.api.test_accounts import Clock

_at = live._at  # pyright: ignore[reportPrivateUsage]
_closes = live._closes  # pyright: ignore[reportPrivateUsage]
_open = live._open  # pyright: ignore[reportPrivateUsage]
_state = live._state  # pyright: ignore[reportPrivateUsage]
clock = live.clock  # the fixtures
model = live.model

FIRST, LAST = date(2026, 11, 2), date(2026, 11, 13)


def _ready(daily: float, n: int = 300) -> RecordState:
    """A record of ``n`` days of ``daily`` each, a little noise around it."""
    r = daily + np.random.default_rng(0).normal(0, 0.002, n)
    record = ModelRecord(
        days=list(range(n)), returns=r.tolist(), holdout_from=date(2026, 1, 2), exact=True
    )
    return RecordState(status="ready", record=record)


def _records(api: TestClient, monkeypatch: pytest.MonkeyPatch, state: list[RecordState]) -> Records:
    """The app's records, each model's the first of ``state`` (changed by the test)."""
    records: Records = _state(api).records

    def get(_name: str) -> RecordState:
        return state[0]

    monkeypatch.setattr(records, "get", get)
    return records


def _service(api: TestClient, clock: Clock, records: Records) -> AgentService:
    s = _state(api)
    desk = Desk(
        s.agents, s.agent_journal, s.strategies, s.bar_service, s.python_strategies,
        s.spread_profiles, None, records,
    )  # fmt: skip
    return AgentService(desk, s.agent_notes, s.agent_boards, clock=clock, thread=False)


def _run_to(service: AgentService, clock: Clock, closes: list[int]) -> list[Any]:
    """Each session: its step, then its reconciliation once final; the notes of the band."""
    notes: list[Any] = []
    for close in closes:
        clock.now = _at(close + acc.FINAL_S)
        service.step()
        service.reconcile_due()
        notes += [n for n in service.notes().log if "band" in n.title and n not in notes]
    return notes


def test_an_account_s_evaluation_says_what_it_needs(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account = _open(api)["id"]
    records = _records(api, monkeypatch, [_ready(0.0005)])
    closes = _closes(FIRST, LAST)
    _run_to(_service(api, clock, records), clock, closes)
    r = api.get(f"/api/agents/{account}/evaluation")
    assert r.status_code == 200, r.text
    e = r.json()
    assert (e["currency"], e["sessions"]) == ("ILS", len(closes))
    band = e["band"]
    assert band["status"] == "ready"
    assert band["exact"]
    assert band["returns"] == 300
    curve = api.get(f"/api/accounts/{account}").json()["curve"]
    assert len(band["p50"]) == len(band["lower"]) == len(curve)
    assert band["state"] in ("inside", "above", "below")
    # Ten sessions: none of the statistics yet, each with what it needs
    assert e["forward"]["enough"] == {"have": len(closes), "need": 60, "ok": False}
    assert e["forward"]["annual"] is None
    assert e["excess"]["psr"] is None
    assert e["trades"]["enough"]["need"] == 20
    assert e["calibration"]["enough"]["need"] == 100
    assert e["practice"]["enough"] == {"have": 0, "need": 5, "ok": False}
    assert e["rolling"] == []
    # The models' out-of-sample Sharpe says how long a record must be
    track = e["track"]
    assert track["out_of_sample"] > 0
    assert track["months_left"] == pytest.approx(max(0, track["needed"] - len(closes)) / 21)
    assert track["own"] is None
    assert e["candidates"] == []
    assert e["compare"] is None
    bad = api.get(f"/api/agents/{account}/evaluation", params={"compare": "nobody"})
    assert bad.status_code == 422


def test_a_record_still_computing_has_no_band_yet(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account = _open(api)["id"]
    records = _records(api, monkeypatch, [RecordState(status="computing")])
    _run_to(_service(api, clock, records), clock, _closes(FIRST, FIRST))
    e = api.get(f"/api/agents/{account}/evaluation").json()
    assert e["band"]["status"] == "computing"
    assert e["band"]["p50"] == []
    assert e["track"]["needed"] is None


def test_a_note_when_the_record_goes_below_its_band_and_one_when_it_is_back(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    account = _open(api)
    state = [_ready(0.05)]  # 5 % a day expected: any record is far below
    records = _records(api, monkeypatch, state)
    service = _service(api, clock, records)
    closes = _closes(FIRST, LAST)
    notes = _run_to(service, clock, closes[:3])
    assert [n.title for n in notes] == [f"{account['name']}: below its band"]
    assert notes[0].account == account["id"]
    notes = _run_to(service, clock, closes[3:5])
    assert len(notes) == 1  # below still: once only
    state[0] = _ready(-0.05)  # now far above what is expected
    notes = _run_to(service, clock, closes[5:7])
    assert [n.title for n in notes][1:] == [f"{account['name']}: back in its band"]
    # A restart reads the state kept: nothing twice
    notes = _run_to(_service(api, clock, records), clock, closes[7:])
    assert len(notes) == 2


def test_a_replay_has_no_forward_record_and_another_record_compares(
    api: TestClient, clock: Clock, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    definition: dict[str, Any] = {
        "profile": "position", "strategies": [{"strategy": model, "symbols": ["AAPL"]}],
        "start": "2026-11-02", "end": "2026-11-13", "mode": "replay",
    }  # fmt: skip
    body = {"name": "replay", "definition": definition}
    account = _open(api)["id"]
    records = _records(api, monkeypatch, [_ready(0.0005)])
    _run_to(_service(api, clock, records), clock, _closes(FIRST, LAST))
    replay = api.post("/api/agents", json=body).json()["id"]
    assert api.post(f"/api/agents/{replay}/run", json={}).status_code == 200
    r = api.get(f"/api/agents/{replay}/evaluation")
    assert (r.status_code, r.json()["code"]) == (422, "invalid_agent")
    forward = {"name": "forward", "definition": {**definition, "mode": "forward", "end": None}}
    agent = api.post("/api/agents", json=forward).json()["id"]
    assert api.post(f"/api/agents/{agent}/run", json={}).status_code == 200
    e = api.get(f"/api/agents/{account}/evaluation", params={"compare": agent}).json()
    assert {"id": agent, "name": "forward"} in e["candidates"]
    assert all(c["id"] != replay for c in e["candidates"])
    c = e["compare"]
    assert c["id"] == agent
    assert c["enough"]["need"] == 60
    assert c["psr"] is None  # ten common sessions: not enough yet
    usd = api.get(f"/api/agents/{agent}/evaluation").json()
    assert usd["currency"] == "USD"


def test_the_board_s_calibration_line(api: TestClient, clock: Clock, model: str) -> None:
    r = api.get("/api/recommendations/position/calibration")
    assert r.status_code == 200, r.text
    c = r.json()
    assert (c["model"], c["since"], c["horizon"]) == (model, None, 5)
    assert c["symbols"] == live.SYMBOLS
    assert c["forward"]["enough"]["have"] == 0  # no account: before it only
    assert c["history"]["n"] > 0
    _open(api)
    c = api.get("/api/recommendations/position/calibration").json()
    assert c["since"] == "2026-11-02"
    assert api.get("/api/recommendations/swing/calibration").json()["model"] is None
