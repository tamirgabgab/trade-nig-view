"""TY8 and TY9 (the fan, the scatter, the waterfall, the breakeven map): Compare's existing numbers
do not move.

``fixtures/ty8_compare_before.json`` was recorded on the code before TY8 (``TY8_RECORD=1``, commit
``597c1b14``): Compare's run, history study and simulation with two options, with three options on
a pair other than A and B, and with an objective other than the end value. Every field recorded
then is equal now, floats within the golden tolerance; the fields TY8 and TY9 add are not compared.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_scenario import BASE, HISTORICAL, HOME, MARKET
from tests.api.test_ty6_unchanged import _close  # pyright: ignore[reportPrivateUsage]

FIXTURE = Path(__file__).parents[1] / "fixtures" / "ty8_compare_before.json"
RICH = {"market": {**MARKET, "deposits": [{"date": "2012-01-02", "amount": 100_000}]}}
WORLD_X = {"home": {**HOME, **HISTORICAL}}
THREE = {"more": [RICH], "pair": [2, 0]}
REQUESTS: dict[str, tuple[str, dict[str, Any]]] = {
    "run_two": ("run", BASE),
    "run_three": ("run", {**BASE, **THREE}),
    "run_average": ("run", {**BASE, "objective": {"kind": "average"}}),
    "study_two": ("study", {**BASE, "step_months": 6, "horizons_years": [5, 10]}),
    "study_three": ("study", {**BASE, **THREE, "step_months": 12, "horizons_years": [5]}),
    "study_drawdown": (
        "study",
        {**BASE, "objective": {"kind": "drawdown"}, "step_months": 12, "horizons_years": [5]},
    ),
    "simulate_two": ("simulate", {**BASE, "x": WORLD_X, "runs": 30}),
    "simulate_three": (
        "simulate",
        {**BASE, "x": WORLD_X, "more": [RICH], "pair": [1, 2], "runs": 20},
    ),
    "simulate_average": (
        "simulate",
        {**BASE, "method": "monte_carlo", "objective": {"kind": "average"}, "runs": 20},
    ),
}


def _before(name: str, got: Any) -> Any:
    """The recorded result (``TY8_RECORD=1`` writes it, once per name, on the code before TY8)."""
    recorded: dict[str, Any] = json.loads(FIXTURE.read_text()) if FIXTURE.exists() else {}
    if os.environ.get("TY8_RECORD") == "1" and name not in recorded:
        recorded[name] = got
        FIXTURE.write_text(json.dumps(recorded, sort_keys=True, separators=(",", ":")))
    return recorded[name]


@pytest.mark.parametrize("name", list(REQUESTS))
def test_compare_is_unchanged(e2e_client: TestClient, name: str) -> None:
    path, body = REQUESTS[name]
    response = e2e_client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    got = response.json()
    _close(got, _before(name, got), name)
