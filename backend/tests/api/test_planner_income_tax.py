"""ES2's income-tax line (ADR 0107): the endpoint is ES1's engine, unchanged."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.planner.income_tax import YEARS, added_tax, year_tax


def post(client: TestClient, **body: float) -> dict[str, float]:
    response = client.post("/api/planner/income-tax", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_year_is_the_engines(client: TestClient) -> None:
    out = post(client, salary=300_000, year=2026)
    tax = year_tax(300_000.0, YEARS[2026])
    assert out["income"] == pytest.approx(50_778.0)
    assert out["insurance"] == pytest.approx(tax.insurance)
    assert out["total"] == pytest.approx(tax.total)
    assert out["net"] == pytest.approx(300_000.0 - tax.total)
    assert out["verified"] is False
    assert out["assumed"] is False
    assert out["table_year"] == 2026


def test_the_marginal_rate_is_a_months_extra_1000(client: TestClient) -> None:
    # 300,000 is in the 31% bracket; 1,000 more in one month also pays the full insurance rate.
    out = post(client, salary=300_000, year=2026, points=2.75)
    more = added_tax(300_000.0, YEARS[2026], one_time=1_000.0, points=2.75)
    assert out["marginal"] == pytest.approx(more.total / 1_000.0)
    assert out["marginal"] == pytest.approx(0.31 + 0.1217)


def test_early_and_late_years(client: TestClient) -> None:
    early = post(client, salary=100_000, year=2019)
    assert (early["year"], early["table_year"], early["assumed"]) == (2019, 2022, False)
    late = post(client, salary=100_000, year=2029)
    assert late["assumed"] is True


@pytest.mark.parametrize(
    "body",
    [
        {"salary": -1, "year": 2026},
        {"salary": 1, "year": 1900},
        {"salary": 1, "year": 2026, "points": -1},
    ],
)
def test_bad_input_is_a_problem(client: TestClient, body: dict[str, float]) -> None:
    response = client.post("/api/planner/income-tax", json=body)
    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
