"""DEF8 (ADR 0138): Settings > Planner fills what a Planner request leaves out (the worlds, the
seed, the block and the inflation), every run answers with the values it used, and a saved
version-3 document from before DEF8 reads today's defaults."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.planner import RETIRE_WORLDS, WORLDS
from app.models.settings import SCHEMA_VERSION, AppSettings
from tests.api.test_planner_defaults import COMPARE, RETIREMENT, plain
from tests.api.test_planner_scenario import HOME
from tests.api.test_planner_withdraw_retire import RETIRE
from tests.api.test_planner_withdraw_study import MIX

#: Not one of them a default.
MINE: dict[str, Any] = {
    "worlds": 20,
    "retire_worlds": 12,
    "seed": 7,
    "block_months": 6,
    "inflation_mode": "assumed",
    "inflation_mean_pct": 3.5,
    "inflation_sd_pct": 1.0,
    "inflation_persistence": 0.5,
}
INFLATION = {"mode": "assumed", "mean_pct": 3.5, "sd_pct": 1.0, "persistence": 0.5}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _save(client: TestClient, **planner: Any) -> Any:
    got = client.get("/api/settings").json()
    settings = got["settings"]
    settings["planner"] |= planner
    return client.put("/api/settings", json={"revision": got["revision"], "settings": settings})


def _used(client: TestClient, path: str, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()["used"]


def _inflation(used: dict[str, Any]) -> dict[str, Any]:
    return {k: used["inflation"][k] for k in INFLATION}


#: Every Planner route that reads Settings, a body that names none of its values, and the worlds
#: it should run (null: none).
ROUTES: list[tuple[str, dict[str, Any], int | None]] = [
    ("simulate", COMPARE, 20),
    ("run", COMPARE, None),
    ("withdraw/simulate", plain(MIX), 20),
    ("withdraw/study", plain(MIX), None),
    ("withdraw", plain(MIX), None),
    ("withdraw/retire/simulate", RETIREMENT, 12),
    ("withdraw/retire/study", RETIREMENT, None),
    ("market", {**plain(RETIRE["plan"]), "vehicles": {}}, None),
    ("home", {**HOME, "end": "2020-01-15"}, None),
]


@pytest.mark.parametrize(("path", "body", "runs"), ROUTES, ids=[r[0] for r in ROUTES])
def test_a_request_takes_what_it_leaves_out_from_settings(
    client: TestClient, path: str, body: dict[str, Any], runs: int | None
) -> None:
    assert _save(client, **MINE).status_code == 200
    used = _used(client, path, body)
    assert _inflation(used) == INFLATION
    # A run with no worlds (the starts of history) names none (review of DEF8).
    want = (None, None, None) if runs is None else (runs, 7, 6)
    assert (used["runs"], used["seed"], used["block_months"]) == want


def test_with_no_settings_a_run_uses_the_values_before_def8(client: TestClient) -> None:
    used = _used(client, "simulate", COMPARE)
    assert (used["runs"], used["seed"], used["block_months"]) == (WORLDS, 1, 12)
    assert _inflation(used) == {"mode": "assumed", "mean_pct": 2.5, "sd_pct": 0, "persistence": 0}
    assert _used(client, "withdraw/retire/simulate", RETIREMENT)["runs"] == RETIRE_WORLDS


def test_a_request_keeps_the_values_it_names(client: TestClient) -> None:
    assert _save(client, **MINE).status_code == 200
    body = {**COMPARE, "runs": 15, "seed": 3, "block_months": 24, "inflation": {"mean_pct": 1.0}}
    response = client.post("/api/planner/simulate", json=body).json()
    assert response["runs"] == 15
    used = response["used"]
    assert (used["runs"], used["seed"], used["block_months"]) == (15, 3, 24)
    assert _inflation(used) == {**INFLATION, "mean_pct": 1.0}


def test_settings_moves_the_numbers_of_a_new_run(client: TestClient) -> None:
    before = client.post("/api/planner/simulate", json=COMPARE).json()
    assert _save(client, seed=7).status_code == 200
    after = client.post("/api/planner/simulate", json=COMPARE).json()
    assert after["used"]["seed"] == 7
    assert after["median_difference"] != before["median_difference"]


@pytest.mark.parametrize(
    "bad",
    [
        {"worlds": 9},
        {"worlds": 5_001},
        {"retire_worlds": 5_001},
        {"seed": -1},
        {"block_months": 0},
        {"block_months": 121},
        {"background_from_worlds": 10_001},
        {"inflation_mode": "cpi"},
        {"inflation_mean_pct": 101},
        {"inflation_sd_pct": -1},
        {"inflation_persistence": 1},
        {"gains_tax_pct": 101},
        {"retirement_age": 59},
        {"retirement_age": 76},
        {"provident": "both"},
        {"early_study_tax_pct": 100},
        {"study_fund": {"ceiling": -1, "management_pct": 0.5, "deposit_pct": 0}},
    ],
)
def test_out_of_range_planner_settings_are_refused(client: TestClient, bad: dict[str, Any]) -> None:
    assert _save(client, **bad).status_code == 422


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("simulate", {**COMPARE, "block_months": 121}),
        ("simulate", {**COMPARE, "runs": 10_001}),
        ("withdraw/simulate", {**plain(MIX), "runs": 5_001}),
        ("withdraw/retire/simulate", {**RETIREMENT, "runs": 9}),
    ],
)
def test_out_of_range_request_values_are_refused(
    client: TestClient, path: str, body: dict[str, Any]
) -> None:
    assert client.post(f"/api/planner/{path}", json=body).status_code == 422


def test_a_version_3_document_from_before_def8_reads_todays_defaults(client: TestClient) -> None:
    """No migration: the sections and fields DEF8 adds read today's values."""
    assert SCHEMA_VERSION == 7  # v4 moved a blue accent, v5 a rate of 0, v6 a start tab, v7 inbox
    saved = {
        "day_trading": {"alerts": {"move_pct": 5.0}, "news": {"days_back": 3}},
        "appearance": {"density": "comfortable"},
    }
    response = client.put("/api/settings", json={"revision": 0, "settings": saved})
    assert response.status_code == 200, response.text
    got = client.get("/api/settings").json()["settings"]
    today = AppSettings().model_dump(mode="json")
    assert got["planner"] == today["planner"]
    assert got["day_trading"]["alerts"] == {**today["day_trading"]["alerts"], "move_pct": 5.0}
    assert got["day_trading"]["news"] == {**today["day_trading"]["news"], "days_back": 3}


def test_the_planner_defaults_are_todays() -> None:
    planner = AppSettings().planner
    assert (planner.worlds, planner.retire_worlds, planner.seed, planner.block_months) == (
        1_000,
        500,
        1,
        12,
    )
    assert planner.background_from_worlds == 0
    assert (planner.inflation_mode, planner.inflation_mean_pct) == ("assumed", 2.5)
    assert (planner.gains_tax_pct, planner.dividend_tax_pct) == (25.0, 25.0)
    assert (planner.retirement_age, planner.provident, planner.early_study_tax_pct) == (
        67,
        "lump_sum",
        47.0,
    )
