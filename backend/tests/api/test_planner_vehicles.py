"""The savings vehicles (M5, ADR 0096) through the Market tab's API: the presets, the three on the
same money, the ceilings of a plan that does not reach 2026, and the notes. On the e2e data."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import planner as planner_api
from app.api.planner import STUDY_GAIN


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


MARKET: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}, {"symbol": "NVDA", "weight": 0.5}],
    "use_fx": False,
    "deposits": [
        {"date": "2016-03-01", "amount": 100_000},
        {"date": "2018-06-01", "amount": 10_000},
        {"date": "2020-01-06", "amount": 30_000},
    ],
    "end": "2021-01-15",
    "inflation": {"mean_pct": 0},
}


def market(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/market", json={**MARKET, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_the_presets_are_2026s(client: TestClient) -> None:
    # The request's defaults, in the OpenAPI document the frontend's form is checked against.
    schemas = client.get("/api/openapi.json").json()["components"]["schemas"]
    fields = schemas["VehiclesIn"]["properties"]
    got = {k: fields[k]["default"] for k in ("study_fund", "provident_fund")}
    assert got["study_fund"] == pytest.approx(
        {"ceiling": 18_854.0, "management_pct": 0.55, "deposit_pct": 0.0, "gains_pct": 25.0}
    )
    assert got["provident_fund"]["ceiling"] == 81_711.0
    assert got["provident_fund"]["management_pct"] == pytest.approx(0.64)


def test_without_tax_and_fees_the_three_are_the_same_money(client: TestClient) -> None:
    free = {"management_pct": 0, "gains_pct": 0}
    body = market(
        client,
        # A dollar asset at the exchange rate, the default of the form.
        use_fx=True,
        taxes={"gains_pct": 0, "dividend_pct": 0, "timing": "yearly", "rebalance": True},
        vehicles={
            "study_fund": {"ceiling": 18_854, **free},
            "provident_fund": {"ceiling": 50_000, **free},
        },
    )
    study, provident = body["vehicles"]
    assert (study["kind"], provident["kind"]) == ("study_fund", "provident_fund")
    assert study["above"] > 0
    assert provident["above"] > 0
    net = body["summary"]["net_value"]
    for got in (study, provident):
        assert got["net_value"] == pytest.approx(net, rel=1e-9)
        assert got["xirr_net"] == pytest.approx(body["summary"]["xirr_net"], rel=1e-6)


def test_a_plan_before_2026_moves_its_ceilings_by_its_own_cpi(client: TestClient) -> None:
    # One deposit in 2016 at 2 % a year: 2026's ceiling held since 2024 (the freeze), and moved
    # back from there by every 1 January's CPI, the plan's index reaching 1 January 2016.
    body = market(
        client,
        deposits=[{"date": "2016-03-01", "amount": 100_000}],
        inflation={"mean_pct": 2},
        vehicles={},
    )
    study = body["vehicles"][0]
    assert study["above"] == pytest.approx(100_000 - 18_854 / 1.02**8, rel=1e-9)
    # Less than 6 years: the study fund is locked.
    assert study["locked_until"] == "2022-03-01"


def test_a_scenario_moves_the_ceilings_of_a_plan_before_2026(client: TestClient) -> None:
    # The scenario's index is drawn from the plan's first day to 2026, past the plan's end.
    steps = [{"month": 0, "rate_pct": 4, "inflation_pct": 3}]
    flat = market(client, vehicles={}, inflation={"scenario": {"steps": steps}})
    study = flat["vehicles"][0]
    assert study["deposited"] == pytest.approx(flat["summary"]["deposited"])
    assert 0 < study["above"] < study["deposited"]
    # A higher inflation shrinks the earlier years' ceilings: more is above them.
    steps[0]["inflation_pct"] = 6
    high = market(client, vehicles={}, inflation={"scenario": {"steps": steps}})
    assert high["vehicles"][0]["above"] > study["above"]


def test_the_vehicles_are_asked_for_and_say_which_gain_is_taxed(client: TestClient) -> None:
    plain = market(client)
    assert plain["vehicles"] == []
    assert not any("Savings vehicles" in w for w in plain["assumptions"])
    body = market(client, vehicles={})
    assert [v["kind"] for v in body["vehicles"]] == ["study_fund", "provident_fund"]
    warnings = " ".join(body["assumptions"])
    assert "Savings vehicles" in warnings
    assert STUDY_GAIN[False] in body["assumptions"]
    # The market account's own numbers do not move.
    assert body["summary"] == plain["summary"]


def test_the_study_fund_is_taxed_on_its_real_gain_unless_settings_are_strict(
    client: TestClient,
) -> None:
    def study(**vehicles: Any) -> dict[str, Any]:
        body = market(client, vehicles=vehicles, inflation={"mean_pct": 3})
        return body["vehicles"][0] | {"assumptions": body["assumptions"]}

    real, strict = study(), study(study_nominal=True)
    assert real["tax"] < strict["tax"]
    assert STUDY_GAIN[True] in strict["assumptions"]
    # Settings > Tax's choice is a new plan's; one that says its own keeps it.
    settings = client.get("/api/settings").json()
    settings["settings"]["planner"]["study_nominal"] = True
    put = client.put(
        "/api/settings", json={"revision": settings["revision"], "settings": settings["settings"]}
    )
    assert put.status_code == 200, put.text
    assert study()["tax"] == strict["tax"]
    assert study(study_nominal=False)["tax"] == real["tax"]


def test_a_random_inflation_path_moves_the_ceilings_by_its_own_draws(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A seeded path from mid-2016: the ceilings' index is the plan's own from its first day,
    # not a second path drawn from 1 January.
    seen: dict[str, Any] = {}
    real = planner_api.run_vehicles

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(planner_api, "run_vehicles", spy)
    market(
        client,
        deposits=[{"date": "2016-06-01", "amount": 100_000}],
        inflation={"mean_pct": 2, "sd_pct": 3, "seed": 7},
        vehicles={},
    )
    cpi, ceiling = seen["cpi"], seen["ceiling_cpi"]
    ratio = ceiling.at(cpi.days) / cpi.at(cpi.days)
    assert ratio == pytest.approx(ratio[0], rel=1e-12)
    assert ceiling.days[0] < cpi.days[0]
