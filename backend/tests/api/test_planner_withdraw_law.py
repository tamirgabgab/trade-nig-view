"""Withdraw by the law and the capital's purchase date (CR4, ADR 0278): every way to run a plan
links the capital's cost from the day it was bought, by what was published until the first day."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

BASE: dict[str, Any] = {
    "start": "2015-01-15",
    "months": 24,
    "capital": 1_000_000,
    "cost_share_pct": 60,
    "rule": {"kind": "fixed", "amount": 5_000},
    "market": {"assets": [{"symbol": "AAPL"}], "use_fx": False, "taxes": {"base": "real"}},
    "inflation": {"mode": "assumed", "mean_pct": 2},
}
#: A dollar asset with the exchange rate (the E2E data has it from 2022).
DOLLAR: dict[str, Any] = {
    "start": "2023-06-15",
    "market": {"assets": [{"symbol": "AAPL"}], "taxes": {"base": "law"}},
}
OLD = "2003-01-15"


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def post(client: TestClient, path: str, **changes: Any) -> dict[str, Any]:
    response = client.post(f"/api/planner/{path}", json=BASE | changes)
    assert response.status_code == 200, response.text
    return response.json()


def taxed(base: str) -> dict[str, Any]:
    return {**BASE["market"], "taxes": {"base": base}}


def test_the_purchase_date_links_the_cost(client: TestClient) -> None:
    without = post(client, "withdraw")
    since = post(client, "withdraw", bought=OLD)
    # The CPI rose, so the cost is higher and less of every sale is gain.
    assert since["summary"]["tax"] < without["summary"]["tax"]
    assert since["summary"]["balance"] > without["summary"]["balance"]
    assert any(OLD in w and "CPI" in w for w in since["warnings"])
    # Bought on the first day is no date at all.
    today = post(client, "withdraw", bought=BASE["start"])
    assert today["summary"] == without["summary"]


def test_the_first_sales_tax_is_the_published_rise(client: TestClient) -> None:
    # On an assumed return of 0 % and no inflation nothing moves after the first day, so a month's
    # tax is a quarter of the share of its sale above the linked cost.
    flat = {
        "returns": {"mode": "assumed", "yearly_pct": 0},
        "inflation": {"mode": "assumed", "mean_pct": 0},
    }
    without = post(client, "withdraw", **flat)["rows"][1]
    since = post(client, "withdraw", bought=OLD, **flat)["rows"][1]
    assert without["tax"] / without["sold"] == pytest.approx(0.25 * 0.4)
    cost = 1 - since["tax"] / since["sold"] / 0.25
    said = post(client, "withdraw", bought=OLD, **flat)["warnings"]
    note = next(w for w in said if OLD in w)
    percent = float(note.split("the CPI by ")[1].split("%")[0])
    assert cost / 0.6 == pytest.approx(1 + percent / 100, abs=1e-4)
    assert percent > 10


def test_with_no_index_the_date_changes_nothing_and_says_so(client: TestClient) -> None:
    # The nominal base, and a dollar asset without its rate.
    for base in ("nominal", "law", "currency"):
        without = post(client, "withdraw", market=taxed(base))
        since = post(client, "withdraw", market=taxed(base), bought=OLD)
        assert since["summary"] == without["summary"]
        assert any("no index moves the cost" in w for w in since["warnings"])
    # A dollar asset with its rate, too, and any date: it is not read.
    dollar = {**DOLLAR, "market": {**DOLLAR["market"], "taxes": {"base": "nominal"}}}
    without = post(client, "withdraw", **dollar)
    for bought in ("2022-06-15", "2024-01-01"):
        since = post(client, "withdraw", **dollar, bought=bought)
        assert since["summary"] == without["summary"]
        assert any("no index moves the cost" in w for w in since["warnings"])


def test_a_dollar_assets_cost_follows_the_rate(client: TestClient) -> None:
    since = post(client, "withdraw", **DOLLAR, bought="2022-06-15")
    assert any("the dollar by" in w and "CPI" not in w for w in since["warnings"])
    refused = client.post("/api/planner/withdraw", json=BASE | DOLLAR | {"bought": "1950-01-01"})
    assert refused.status_code == 422
    assert "exchange rate starts on" in refused.json()["detail"]


def test_a_date_after_the_first_day_or_before_the_cpi_is_refused(client: TestClient) -> None:
    for bought, why in (("2015-02-01", "on or before the first day"), ("1900-01-01", "CPI starts")):
        response = client.post("/api/planner/withdraw", json=BASE | {"bought": bought})
        assert response.status_code == 422
        assert why in response.json()["detail"]


@pytest.mark.parametrize("base", ["real", "law"])
def test_history_and_worlds_link_it_too(client: TestClient, base: str) -> None:
    # By the law a shekel asset's cost follows the CPI (the E2E data has TEVA from 2022).
    shekel = {"assets": [{"symbol": "TEVA.TA"}], "taxes": {"base": "law"}}
    plan = {"market": taxed(base)}
    if base == "law":
        plan = {"market": shekel, "start": "2023-06-15", "months": 12}
    for path, more in (
        ("withdraw/study", {}),
        ("withdraw/simulate", {}),
        ("withdraw/simulate", {"method": "monte_carlo"}),  # one modelled market, not the mix
        (
            "withdraw/simulate",
            {"returns": {"mode": "assumed"}, "method": "monte_carlo", "market_sd_pct": 15},
        ),
    ):
        body = {**plan, **more} | ({"runs": 20} if "simulate" in path else {})
        without, since = (post(client, path, **body, **b) for b in ({}, {"bought": OLD}))
        taxes = [sum(r["tax"] for r in answer["realizations"]) for answer in (without, since)]
        assert taxes[1] < taxes[0], (path, more)
        assert any(OLD in w for w in since["warnings"])


@pytest.mark.parametrize("method", ["bootstrap", "monte_carlo"])
def test_two_phases_link_the_first_days_capital(client: TestClient, method: str) -> None:
    plan = {
        "assets": BASE["market"]["assets"],
        "use_fx": False,
        "taxes": {"base": "real"},
        "deposits": [{"date": "2010-01-15", "amount": 10_000}],
        "end": BASE["start"],
        "inflation": BASE["inflation"],
    }
    body = {
        "plan": plan,
        "capital": 500_000,
        "runs": 20,
        "method": method,
        "retire": {"birth": "1950-01-01"},
    }
    without, since = (
        post(client, "withdraw/retire/simulate", **body, **more) for more in ({}, {"bought": OLD})
    )
    # The deposit years pay no tax here: what the switch hands over is the same, its tax is not.
    assert sum(r["tax"] for r in since["realizations"]) < sum(
        r["tax"] for r in without["realizations"]
    )
    late = client.post(
        "/api/planner/withdraw/retire/simulate", json=BASE | body | {"bought": "2011-01-01"}
    )
    assert late.status_code == 422
    assert "2010-01-15" in late.json()["detail"]
    # No capital, no purchase: a date left in the form refuses nothing and says nothing.
    none = post(client, "withdraw/retire/simulate", **{**body, "capital": 0}, bought="2011-01-01")
    assert not any("2011-01-01" in w for w in none["warnings"])


def test_the_laws_caps_say_what_they_assume(client: TestClient) -> None:
    law = post(client, "withdraw", market=taxed("law"))
    assert any("one purchase at its average cost" in n for n in law["assumptions"])
    assert not any("lot by lot" in n for n in law["assumptions"])
    # With the Market tab's plan the lots are known: nothing is assumed of them.
    plan = {
        **taxed("law"),
        "deposits": [{"date": "2010-01-15", "amount": 100_000}],
        "end": BASE["start"],
        "inflation": BASE["inflation"],
    }
    lots = post(client, "withdraw", plan=plan, rule={"kind": "fixed", "amount": 1_000}, bought=OLD)
    assert not any("average cost" in n for n in lots["assumptions"])
    assert not any(OLD in w for w in lots["warnings"])
    study = post(client, "withdraw/study", plan=plan, rule={"kind": "fixed", "amount": 1_000})
    assert any("counted against the gain on the first day" in n for n in study["assumptions"])
