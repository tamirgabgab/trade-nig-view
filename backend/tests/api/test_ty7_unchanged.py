"""TY7 (ADR 0206): two options give the numbers they gave before options C and D existed.

``fixtures/ty7_two_options_before.json`` was recorded on the code before TY7 (commit
``9865cc9c``): Compare's run (the same money, an option's own deposits, an apartment sold early, a
goal), its history study and its simulation (resampled and modelled). Every field recorded then is
equal now, floats within the golden tolerance; the fields TY7 adds (``options``, ``ranking``,
``objectives``, ``best``, ``all``) are not compared.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_scenario import BASE, HISTORICAL, HOME, MARKET
from tests.api.test_ty6_unchanged import _close  # pyright: ignore[reportPrivateUsage]

BEFORE = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "ty7_two_options_before.json").read_text()
)
OWN = {"recurring": [{"start": "2011-01-01", "amount": 1_000, "count": 60}]}
REQUESTS: dict[str, tuple[str, dict[str, Any]]] = {
    "run_mirror": ("run", BASE),
    "run_own_deposits": (
        "run",
        {"x": {"home": HOME, "market": {**MARKET, **OWN}}, "y": {}, "end": "2020-01-15"},
    ),
    "run_sold_early": (
        "run",
        {
            "x": {"market": MARKET},
            "y": {"home": HOME, "sold_on": "2016-06-01"},
            "end": "2020-01-15",
        },
    ),
    "run_goal": ("run", {**BASE, "objective": {"kind": "goal", "goal": 1_000_000}}),
    "study": ("study", {**BASE, "step_months": 6, "horizons_years": [5, 10]}),
    "simulate": ("simulate", {**BASE, "x": {"home": {**HOME, **HISTORICAL}}, "runs": 40}),
    "simulate_mc": ("simulate", {**BASE, "method": "monte_carlo", "runs": 30}),
}


@pytest.mark.parametrize("name", list(REQUESTS))
def test_two_options_are_unchanged(e2e_client: TestClient, name: str) -> None:
    path, body = REQUESTS[name]
    response = e2e_client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    _close(response.json(), BEFORE[name], name)
