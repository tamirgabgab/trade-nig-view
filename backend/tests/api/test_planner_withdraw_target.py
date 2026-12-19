"""The target-balance rule (TY1) through the API: one plan, its windows and worlds, and both
phases. The engine's numbers are ``tests/unit/planner/test_withdraw_target.py``'s."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_withdraw import FLAT
from tests.api.test_planner_withdraw import run as single
from tests.api.test_planner_withdraw_retire import LATE, LATE_MARKET
from tests.api.test_planner_withdraw_retire import simulate as retire
from tests.api.test_planner_withdraw_study import study

#: 1,000,000 that does not grow against a target of 2,200,000: 100,000 a month asked.
BELOW: dict[str, Any] = {
    "kind": "target",
    "target": 2_200_000,
    "least": -1_000_000,
    "cap": 100_000,
    "indexed": False,
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def test_above_the_target_the_excess_is_withdrawn_in_twelve_instalments(
    client: TestClient,
) -> None:
    rule = {"kind": "target", "target": 400_000, "indexed": False}
    body = single(client, months=24, rule=rule)
    rows, summary = body["rows"], body["summary"]
    assert [r["net"] for r in rows[1:13]] == pytest.approx([50_000] * 12)
    assert [r["due"] for r in rows[13:]] == pytest.approx([0] * 12)
    assert summary["balance"] == pytest.approx(400_000)
    assert (summary["injected"], summary["months_injecting"]) == (0, 0)


def test_the_target_is_the_capital_when_left_out(client: TestClient) -> None:
    body = single(client, months=12, rule={"kind": "target"})
    assert body["summary"]["taken"] == 0
    assert body["summary"]["balance"] == pytest.approx(1_000_000)


def test_injections_their_totals_and_the_net_flow(client: TestClient) -> None:
    body = single(client, months=3, rule=BELOW)
    summary = body["summary"]
    assert [r["injected"] for r in body["rows"]] == pytest.approx([0, 1e5, 1e5, 1e5])
    assert summary["injected"] == pytest.approx(300_000)
    assert summary["injected_real"] == pytest.approx(300_000)  # no inflation
    assert summary["largest_injection"] == pytest.approx(100_000)
    assert summary["months_injecting"] == 3
    assert summary["flow_real"] == pytest.approx(-300_000)
    # Discounted at the objective's 2 % a year from the first day.
    assert summary["injected_pv"] == pytest.approx(sum(1e5 / 1.02 ** (k / 12) for k in (1, 2, 3)))
    assert summary["balance"] == pytest.approx(1_300_000)
    assert summary["depleted_month"] is None


def test_a_month_that_asks_more_than_the_cap_fails(client: TestClient) -> None:
    body = single(client, months=3, rule={**BELOW, "cap": 40_000})
    assert body["summary"]["depleted_month"] == 1
    assert body["summary"]["short_months"] == 3


def test_a_target_rule_that_cannot_run(client: TestClient) -> None:
    response = client.post(
        "/api/planner/withdraw", json={**FLAT, "rule": {**BELOW, "least": 10, "most": 5}}
    )
    assert response.status_code == 422
    assert "least a month cannot be above its most" in response.text


def test_the_windows_report_the_targets_that_last_and_the_injections(client: TestClient) -> None:
    # Too low a target empties the account, too high asks more than the cap: a window between.
    rule = {"kind": "target", "least": -20_000, "cap": 10_000, "indexed": False}
    body = study(client, rule=rule, sustain_pct=50)
    found = body["targets"]
    assert body["sustainable"] is None
    assert found["target_pct"] == 50
    assert found["smallest"] is not None
    assert found["largest"] is not None
    assert found["smallest"] < found["largest"]

    def lasts(target: float) -> float:
        return float(study(client, rule={**rule, "target": target})["bounds"][1]["lasts"])

    assert lasts(found["smallest"]) >= 0.5
    assert lasts(found["largest"]) >= 0.5
    assert lasts(found["largest"] * 1.05) < 0.5
    injections = body["injections"]
    assert 0 <= injections["share"] <= 1
    assert injections["median"] <= injections["p95"]
    assert len(body["realizations"]) == body["count"]
    assert all(r["injected_real"] >= 0 for r in body["realizations"])


def test_without_a_binding_cap_every_larger_target_lasts(client: TestClient) -> None:
    body = study(client, rule={"kind": "target", "indexed": False})
    assert body["targets"]["largest"] is None
    assert body["injections"]["share"] == 0


def test_a_fixed_rule_has_no_targets_and_no_injections(client: TestClient) -> None:
    body = study(client)
    assert (body["targets"], body["injections"]) == (None, None)
    assert all(r["injected_real"] == 0 for r in body["realizations"])


def test_both_phases_report_the_accounts_targets(client: TestClient) -> None:
    rule = {"kind": "target", "least": -2_000, "cap": 500}
    body = retire(client, {**LATE, "plan": LATE_MARKET, "rule": rule})
    assert body["targets"] == body["vehicles"][0]["targets"]
    assert body["vehicles"][0]["sustainable"] is None
    assert body["injections"] is not None
