"""The surtax and the study fund of the Hindsight tab (MX9, ADR 0288) on the E2E bars."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.planner.equity_rules import SURTAX_THRESHOLD

PLAN: dict[str, Any] = {
    "assets": [{"symbol": x} for x in ("AAPL", "MSFT", "TEVA.TA")],
    "deposits": [{"date": "2021-03-01", "amount": 50_000}],
    "recurring": [{"start": "2021-06-01", "amount": 1000}],
}
RICH = {**PLAN, "deposits": [{"date": "2021-03-01", "amount": 3_000_000}]}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def ask(client: TestClient, path: str = "", /, **body: Any) -> dict[str, Any]:
    response = client.post(f"/api/planner/hindsight{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def step(got: dict[str, Any], key: str) -> float:
    return next(s["amount"] for s in got["steps"] if s["key"] == key)


# ---------------------------------------------------------------- the surtax


def test_the_surtax_is_off_until_it_is_asked_for(client: TestClient) -> None:
    got = ask(client, **RICH)
    assert step(got, "surtax") == 0.0
    assert got["answer"] == "exact"
    assert not [w for w in got["warnings"] if "urtax" in w]


def test_the_surtax_is_a_step_of_its_own_and_the_answer_a_range(client: TestClient) -> None:
    off, on = ask(client, **RICH), ask(client, **RICH, taxes={"surtax": True})
    assert step(on, "surtax") < 0.0
    assert on["answer"] == "range"
    assert on["route"]["final"] < off["route"]["final"] <= on["bound"] * (1 + 1e-9)
    route = on["route"]
    assert route["final"] == pytest.approx(
        route["deposited"] + sum(s["amount"] for s in on["steps"])
    )
    assert sum(s["total"] for s in on["stocks"]) == pytest.approx(route["profit"])
    assert route["taxes"] == pytest.approx(
        -sum(step(on, k) for k in ("dividend_tax", "gains_tax", "set_off", "surtax"))
    )
    assert any(w.startswith("The surtax took ₪") for w in on["warnings"])
    # The plain ways pay it too.
    for way in ("even", "index"):
        assert on[way]["taxes"] > off[way]["taxes"]


def test_a_small_plan_pays_none_until_an_income_is_typed(client: TestClient) -> None:
    alone = ask(client, **PLAN, taxes={"surtax": True})
    assert step(alone, "surtax") == 0.0
    assert alone["answer"] == "exact"
    earns = ask(client, **PLAN, taxes={"surtax": True, "other_income": 1_000_000})
    # All of its income is above the threshold, and none of it passes it by itself: 3% of what
    # is taxed at 25%.
    taxed = step(earns, "gains_tax") + step(earns, "set_off")
    assert step(earns, "surtax") == pytest.approx(0.12 * taxed, rel=0.05)


def test_an_earlier_year_has_a_lower_threshold(client: TestClient) -> None:
    """An income just under 2026's threshold is as far under every year's: both move by the CPI."""
    under = {"surtax": True, "other_income": SURTAX_THRESHOLD}
    at_it = ask(client, **PLAN, taxes=under)
    above = ask(client, **PLAN, taxes={**under, "other_income": 2 * SURTAX_THRESHOLD})
    assert step(at_it, "surtax") == pytest.approx(step(above, "surtax"))


def test_the_other_screens_count_it(client: TestClient) -> None:
    rich = {**RICH, "taxes": {"surtax": True}}
    own = ask(client, **rich)["route"]["final"]
    rows = {
        r["key"]: r["side"]["final"] for r in ask(client, "/compare", **rich, of="costs")["rows"]
    }
    assert rows["plan"] == pytest.approx(own)
    assert rows["surtax"] > own
    assert ask(client, "/known", **rich)["ways"]


# ---------------------------------------------------------------- the study fund


def test_the_fund_first_and_the_account_beside_it(client: TestClient) -> None:
    got = ask(client, "/fund", **PLAN, end="2026-11-20")
    run = ask(client, **PLAN, end="2026-11-20")
    assert got["account"] == run["route"]
    fund, rest, both = got["fund"], got["rest"], got["both"]
    assert both["final"] == pytest.approx(fund["final"] + rest["final"])
    assert both["deposited"] == pytest.approx(run["route"]["deposited"])
    # Six years' ceilings at most, each under 2026's; nothing of it is taxed.
    assert 0 < fund["deposited"] < 6 * 18_854
    assert fund["taxes"] == 0.0
    assert fund["costs"] > 0.0
    assert both["final"] > got["account"]["final"]
    assert (got["exempt_from"], got["locked"]) == ("2027-03-01", True)
    line = got["line"]
    assert len(line["dates"]) == len(line["account"]) == len(line["both"])
    assert line["account"][-1] == pytest.approx(got["account"]["final"])
    assert line["both"][-1] == pytest.approx(both["final"])
    rows = got["actions"]
    assert sum(r["amount"] for r in rows if r["kind"] == "deposit") == pytest.approx(
        fund["deposited"]
    )
    assert all(r["tax"] == 0.0 for r in rows)


def test_the_six_years_start_with_the_first_shekel(client: TestClient) -> None:
    late = {"start": "2021-03-01", "amount": 5000, "unit": "years", "amounts": [0, 0, 5000]}
    got = ask(client, "/fund", **{**PLAN, "deposits": [], "recurring": [late]})
    assert got["exempt_from"] == "2029-03-01"
    assert got["locked"]


def test_a_ceiling_over_everything_leaves_no_account(client: TestClient) -> None:
    def with_fee(management: float) -> dict[str, Any]:
        fund = {"ceiling": 1_000_000, "management_pct": management}
        return ask(client, "/fund", **PLAN, fund=fund)

    got = with_fee(0)
    assert got["rest"] is None
    assert got["both"] == got["fund"]
    assert with_fee(1)["fund"]["final"] < got["fund"]["final"]


def test_the_surtax_is_the_account_s_alone(client: TestClient) -> None:
    got = ask(client, "/fund", **RICH, taxes={"surtax": True})
    assert got["fund"]["taxes"] == 0.0
    assert got["rest"]["taxes"] > 0.0


def test_in_the_background_and_a_refusal(client: TestClient) -> None:
    job = client.post("/api/planner/hindsight/fund/job", json=PLAN).json()["id"]
    while client.get(f"/api/planner/jobs/{job}").json()["state"] == "running":
        pass
    got = client.get(f"/api/planner/hindsight/fund/jobs/{job}").json()
    assert got == ask(client, "/fund", **PLAN)
    none = {**PLAN, "fund": {"ceiling": 0, "management_pct": 0.5}}
    refused = client.post("/api/planner/hindsight/fund", json=none)
    assert refused.status_code == 422
    assert "no room for a deposit" in refused.json()["detail"]
