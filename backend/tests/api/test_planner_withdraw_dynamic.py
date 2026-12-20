"""The rules that move with the market (TY2) and the needs (TY3) through the API: one plan, its
windows and worlds. The engine's numbers are ``tests/unit/planner/test_withdraw_dynamic.py``'s
and ``test_withdraw_needs.py``'s."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_withdraw import FLAT
from tests.api.test_planner_withdraw import run as single
from tests.api.test_planner_withdraw_study import study


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def test_guardrails_start_at_the_rate(client: TestClient) -> None:
    body = single(client, months=12, rule={"kind": "guardrails", "rate": 6, "indexed": False})
    assert [r["net"] for r in body["rows"][1:]] == pytest.approx([5_000] * 12)
    assert [r["due"] for r in body["rows"][1:]] == pytest.approx([5_000] * 12)


def test_vpw_leaves_the_bequest_on_a_world_at_its_return(client: TestClient) -> None:
    rule = {"kind": "vpw", "real_return": 0, "bequest": 400_000}
    body = single(client, months=24, rule=rule)
    assert [r["net"] for r in body["rows"][1:]] == pytest.approx([25_000] * 24)
    assert body["summary"]["balance"] == pytest.approx(400_000)


def test_a_floor_and_a_ceiling_hold_a_percent(client: TestClient) -> None:
    rule = {"kind": "dynamic", "percent": 12, "rise": 0, "fall": 0}
    body = single(client, months=12, rule=rule)
    # No growth and no fall allowed: the first month's 10,000 every month.
    assert [r["net"] for r in body["rows"][1:]] == pytest.approx([10_000] * 12)


def test_needs_events_and_a_pension_on_the_plans_months(client: TestClient) -> None:
    needs = {
        "birth": "1963-03-01",
        "pension": 4_000,
        "pension_age": 67,
        "events": [
            {"kind": "spend", "amount": 50_000, "on": "2030-03-01"},
            {"kind": "inflow", "amount": 200_000, "on": "2031-06-15", "label": "Inheritance"},
            {"kind": "spend", "amount": 10_000, "on": "2029-12-01", "every_years": 1},
        ],
    }
    body = single(client, months=36, needs=needs)
    rows = body["rows"]
    spent = {r["month"]: r["spent"] for r in rows if r["spent"]}
    # 2030-03-01 falls on the month date 2030-03-15 (2); the yearly 10,000 starts before the
    # first day, so its next times are 2030-12-01 and 2031-12-01 (months 11 and 23).
    assert spent == pytest.approx({2: 50_000, 11: 10_000, 23: 10_000, 35: 10_000})
    assert rows[17]["invested"] == pytest.approx(200_000)
    # 67 on 2030-03-01: the pension pays the 10,000 owed in part from month 2.
    assert rows[1]["sold"] == pytest.approx(10_000)
    assert rows[3]["sold"] == pytest.approx(6_000)
    assert body["summary"]["spent"] == pytest.approx(80_000)
    assert body["summary"]["spent_real"] == pytest.approx(80_000)


def test_a_pension_needs_a_birth_date(client: TestClient) -> None:
    response = client.post("/api/planner/withdraw", json={**FLAT, "needs": {"pension": 1_000}})
    assert response.status_code == 422
    assert "date of birth" in response.text


def test_the_windows_report_the_horizon_and_the_capital_needed(client: TestClient) -> None:
    body = study(client, sustain_pct=90, solve_capital=True)
    assert 0 < body["horizon"] <= body["months"]
    found = body["capital"]
    assert found["target_pct"] == 90
    assert found["amount"] is not None

    def lasts(capital: float) -> float:
        return float(study(client, capital=capital)["bounds"][1]["lasts"])

    assert lasts(found["amount"]) >= 0.9
    assert lasts(found["amount"] * 0.98) < 0.9


def test_no_capital_to_look_for_under_a_share(client: TestClient) -> None:
    response = client.post(
        "/api/planner/withdraw/study",
        json={
            **FLAT,
            "start": "2010-01-15",
            "months": 120,
            "returns": {"mode": "mix"},
            "rule": {"kind": "vpw"},
            "solve_capital": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["capital"] is None
    assert any("not looked for" in w for w in response.json()["warnings"])
