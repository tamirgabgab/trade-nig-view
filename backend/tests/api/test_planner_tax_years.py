"""The tax by year (M4, ADR 0096) through the API: the Market tab's row a year, the notes its
choices add, and the plan handed to the Withdraw tab and Compare. On the synthetic e2e data."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.planner import filled
from app.api.scenario import ScenarioRequest
from app.models.planner import LossSettings
from app.models.settings import Planner
from tests.api.test_planner_scenario import BASE


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


#: Two assets rebalanced every year (sales before the end), handed over on 2021-01-15.
MARKET: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}, {"symbol": "NVDA"}],
    "use_fx": False,
    "deposits": [
        {"date": "2016-03-01", "amount": 100_000},
        {"date": "2018-06-01", "amount": 50_000},
        {"date": "2020-01-06", "amount": 80_000},
    ],
    "end": "2021-01-15",
    "inflation": {"mean_pct": 0},
}
YEARLY = {"timing": "yearly", "rebalance": True}
#: Settings > Tax: a loss only within its own year, and only against gains.
NO_CARRY = {
    "set_off": True,
    "foreign_first": True,
    "dividends": False,
    "funds": False,
    "carry": False,
}


def save_losses(client: TestClient, losses: dict[str, bool]) -> None:
    doc = client.get("/api/settings").json()
    doc["settings"]["planner"]["losses"] = losses
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200


def market(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/market", json={**MARKET, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_a_plan_taxed_every_year_has_a_row_a_year(client: TestClient) -> None:
    body = market(client, taxes=YEARLY)
    years = body["years"]
    assert [y["year"] for y in years] == list(range(2016, 2022))
    assert sum(y["tax"] for y in years) == pytest.approx(body["summary"]["tax"])
    # Rebalancing sells: some year before the last is taxed.
    assert any(y["gains"] > 0 for y in years[:-1])
    assert any("Taxed every year" in w for w in body["assumptions"])
    assert not any("Taxed every year" in w for w in body["warnings"])  # UT7: split, not copied
    # Taxed at the sale: no rows, and no note.
    once = market(client)
    assert once["years"] == []
    assert not any("Taxed every year" in w for w in once["assumptions"])


def test_without_sales_before_the_end_every_year_is_the_end_tax(client: TestClient) -> None:
    for base in ("nominal", "law"):
        yearly = market(client, taxes={"timing": "yearly", "base": base})["summary"]
        once = market(client, taxes={"base": base})["summary"]
        assert yearly["net_value"] == pytest.approx(once["net_value"], rel=1e-9)
        assert yearly["tax"] == pytest.approx(once["tax"], rel=1e-9)


def test_rebalancing_needs_the_tax_by_year(client: TestClient) -> None:
    response = client.post("/api/planner/market", json={**MARKET, "taxes": {"rebalance": True}})
    assert response.status_code == 422, response.text
    assert "tax by year" in response.json()["detail"]


def test_each_choice_says_what_it_simplifies(client: TestClient) -> None:
    assets = [{"symbol": "AAPL", "withheld_abroad_pct": 25}]
    body = market(client, assets=assets, taxes={"base": "law", "shield": True})
    warnings = " ".join(body["assumptions"])
    assert "By the law" in warnings
    assert "not the law" in warnings
    assert "withheld abroad" in warnings


def test_a_plan_takes_the_loss_rules_of_settings_and_says_them(client: TestClient) -> None:
    """RM0: a plan taxed every year reads Settings > Tax; a request may carry its own."""

    def said(**taxes: object) -> str:
        body = market(client, taxes={**YEARLY, **taxes})
        return next(w for w in body["assumptions"] if "Taxed every year" in w)

    assert "one from abroad first" in said()
    save_losses(client, {**NO_CARRY, "set_off": False})
    assert "no loss is counted" in said()
    pool = {"set_off": True, "foreign_first": False, "dividends": True, "funds": True}
    own = said(losses={**pool, "carry": True})
    assert "from abroad" not in own
    assert "an Israeli fund's payouts" in own


def test_a_plan_takes_the_issuer_the_page_sends_and_says_it(client: TestClient) -> None:
    """The user's own classification travels in the request; without one nothing changes, and no
    Planner endpoint reads the ledger's table."""

    def run(**asset: object) -> Any:
        return market(client, assets=[{"symbol": "AAPL", **asset}], taxes=YEARLY)

    plain = run()
    saved = client.put("/api/ledger/securities", json={"AAPL": {"kind": "fund", "country": "IL"}})
    assert saved.status_code == 204, saved.text
    assert run() == plain
    mine = client.get("/api/ledger/securities").json()
    assert mine == {"AAPL": {"kind": "fund", "country": "IL"}}
    said = " ".join(run(issuer=mine["AAPL"])["assumptions"])
    assert "By your table in Income & tax: AAPL an Israeli fund" in said
    assert "your table" not in " ".join(plain["assumptions"])


def test_every_option_of_a_comparison_takes_the_loss_rules_of_settings(client: TestClient) -> None:
    """Options C and D too: they are a list in the request."""
    strict = {**NO_CARRY, "set_off": False}
    save_losses(client, strict)
    option = {"market": {**MARKET, "taxes": YEARLY}}
    body = ScenarioRequest.model_validate({**BASE, "x": option, "y": option, "more": [option]})
    planner = Planner.model_validate(client.get("/api/settings").json()["settings"]["planner"])
    got = filled(body, planner)
    for each in (got.x, got.y, *got.more):
        assert each.market is not None
        assert each.market.taxes.losses == LossSettings.model_validate(strict)


def test_the_tax_shield_of_a_year_that_keeps_no_loss_says_it_changes_nothing(
    client: TestClient,
) -> None:
    def shield(**losses: bool) -> str:
        body = market(client, taxes={**YEARLY, "shield": True, "losses": losses})
        return " ".join(body["assumptions"])

    assert "counts as worth its tax" in shield()
    assert "The tax shield changes nothing" in shield(carry=False)
    assert "counts as worth its tax" not in shield(set_off=False)


def test_the_withdrawals_pay_no_tax_twice(client: TestClient) -> None:
    # The plan is handed over after the year's tax is paid; selling everything a month later
    # pays what the Market tab's plan ending that day leaves for its last year.
    plan = {**MARKET, "taxes": YEARLY}
    response = client.post(
        "/api/planner/withdraw",
        json={
            "start": "2021-01-15",
            "months": 1,
            "capital": 0,
            "rule": {"kind": "percent", "percent": 1200},
            "returns": {"mode": "mix"},
            "inflation": {"mean_pct": 0},
            "plan": plan,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    later = market(client, taxes=YEARLY, end="2021-02-15")
    assert body["summary"]["taken"] == pytest.approx(later["summary"]["net_value"])
    assert body["summary"]["tax"] == pytest.approx(later["years"][-1]["tax"])


def test_compare_takes_the_tax_by_year(client: TestClient) -> None:
    # Its run, its windows of history and its simulated worlds.
    option = {k: MARKET[k] for k in ("assets", "use_fx", "deposits")}
    body = {
        "x": {"market": option},
        "y": {"market": {**option, "taxes": YEARLY}},
        "end": MARKET["end"],
        "inflation": {"mean_pct": 0},
    }
    run = client.post("/api/planner/run", json=body)
    assert run.status_code == 200, run.text
    got = run.json()
    assert any("Taxed every year" in w for w in got["assumptions"])
    assert got["x"]["wealth"] != pytest.approx(got["y"]["wealth"])
    study = {"step_months": 12, "horizons_years": [1, 3]}
    response = client.post("/api/planner/study", json={**body, **study})
    assert response.status_code == 200, response.text
    worlds = client.post("/api/planner/simulate", json={**body, "runs": 10})
    assert worlds.status_code == 200, worlds.text
