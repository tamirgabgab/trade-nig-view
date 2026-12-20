"""TY9's waterfall on ``/api/planner/run``: for every kind of option the steps add up to its end
value, and their real values to its real end value; a step zero in every option is left out."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_scenario import BASE, HOME, MARKET

COSTLY_HOME: dict[str, Any] = {
    **HOME,
    "tracks": [
        {"months": 240, "rate_pct": 5},
        {"months": 120, "rate_pct": 3, "linked": True, "repayment": "equal_principal"},
    ],
    "purchase": {
        "tax_brackets": [{"up_to": 1_000_000, "rate_pct": 0}, {"rate_pct": 8}],
        "lawyer_pct": 0.5,
        "broker_pct": 2,
        "renovation": 50_000,
    },
    "owner": {"maintenance_pct": 0.5, "insurance": 1_200},
    "sale": {"costs_pct": 2, "early_repayment_pct": 1},
}
COSTLY_MARKET: dict[str, Any] = {
    **MARKET,
    "fees": {"deposit_pct": 0.1, "buy_pct": 0.2, "sell_pct": 0.3, "management_pct": 0.5},
}
YEARLY = {**COSTLY_MARKET, "taxes": {"timing": "yearly", "rebalance": True}}
OWN = {"recurring": [{"start": "2011-01-01", "amount": 1_000, "count": 60}]}
RENTED = {**COSTLY_HOME, "rent": {"mode": "rent_out", "monthly": 12_000, "tax_pct": 10}}
RISING = {**COSTLY_HOME, "value": {"mode": "assumed", "mean_pct": 12}}
FALLING = {**HOME, "equity": 300_000, "value": {"mode": "assumed", "mean_pct": -15}}
CASES: dict[str, dict[str, Any]] = {
    "home_against_market": {"x": {"home": COSTLY_HOME}, "y": {"market": COSTLY_MARKET}},
    "own_deposits": {"x": {"home": COSTLY_HOME, "market": {**COSTLY_MARKET, **OWN}}, "y": {}},
    "sold_early": {
        "x": {"market": COSTLY_MARKET},
        "y": {"home": COSTLY_HOME, "sold_on": "2016-06-01"},
    },
    "sold_early_in_debt": {
        "x": {"market": MARKET},
        "y": {"home": FALLING, "sold_on": "2014-06-01"},
    },
    "surplus_months": {"x": {"home": RENTED, "market": COSTLY_MARKET}, "y": {"market": MARKET}},
    "yearly_tax": {"x": {"home": COSTLY_HOME}, "y": {"market": YEARLY}},
    "betterment": {"x": {"home": RISING}, "y": {"market": COSTLY_MARKET}},
    "three_options": {
        "x": {"home": COSTLY_HOME},
        "y": {"market": COSTLY_MARKET},
        "more": [{"home": {**COSTLY_HOME, "start": "2013-01-15"}, "market": YEARLY}],
        "pair": [2, 0],
    },
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def run(client: TestClient, case: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/api/planner/run", json={**case, "end": BASE["end"]})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("name", list(CASES))
def test_the_steps_add_up_to_the_end_value(client: TestClient, name: str) -> None:
    body = run(client, CASES[name])
    steps = body["waterfall"]["steps"]
    for k, option in enumerate(body["options"]):
        nominal = sum(s["nominal"][k] for s in steps)
        real = sum(s["real"][k] for s in steps)
        assert nominal == pytest.approx(option["wealth"], rel=1e-9, abs=1e-6), name
        assert real == pytest.approx(option["wealth_real"], rel=1e-9, abs=1e-6), name
        # Own money and the top-ups are what each option put in before the end.
        put_in = sum(s["nominal"][k] for s in steps if s["key"] in ("own", "top_up"))
        assert put_in == pytest.approx(body["spent"], rel=1e-9)
    assert all(any(s["nominal"]) or any(s["real"]) for s in steps)
    assert next(s for s in steps if s["key"] == "inflation")["nominal"] == [0.0] * len(
        body["options"]
    )


def test_the_steps_are_the_engines_quantities(client: TestClient) -> None:
    body = run(client, CASES["home_against_market"])
    steps = {s["key"]: s for s in body["waterfall"]["steps"]}
    home = body["options"][0]["home"]
    # The betterment tax (none here: the step is left out) and the gains tax are the engine's.
    assert "betterment" not in steps
    assert home["betterment_tax"] == 0
    rising = run(client, CASES["betterment"])
    taxed = next(s for s in rising["waterfall"]["steps"] if s["key"] == "betterment")
    assert taxed["nominal"][0] == pytest.approx(-rising["options"][0]["home"]["betterment_tax"])
    assert taxed["nominal"][0] < 0
    # A linked track's indexation is a cost; the principal repaid is none.
    assert steps["indexation"]["nominal"][0] < 0
    assert "principal" not in steps
    assert steps["gains_tax"]["nominal"][1] == pytest.approx(-body["options"][1]["account"]["tax"])
    assert steps["appreciation"]["nominal"][0] == pytest.approx(home["value"] - HOME["price"])
    assert steps["selling"]["nominal"][0] == pytest.approx(-0.02 * home["value"])
    assert steps["early_fee"]["nominal"][0] == pytest.approx(-0.01 * home["balance"])
    # Option A holds no account until the budget tops it up: its labels are grouped.
    assert {s["group"] for s in steps.values()} <= {
        "Own money",
        "Top-ups",
        "Interest and indexation",
        "Costs and fees",
        "Taxes",
        "Rent",
        "Growth",
        "Inflation",
    }


def test_a_step_zero_everywhere_is_left_out(client: TestClient) -> None:
    keys = {s["key"] for s in run(client, BASE)["waterfall"]["steps"]}
    # No purchase costs, no selling costs, no fees typed.
    assert not keys & {"purchase_costs", "selling", "early_fee", "deposit_fees", "commissions"}
    assert {"own", "interest", "appreciation", "growth"} <= keys
