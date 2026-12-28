"""``/api/planner/hindsight/periods`` and ``/period`` (MX6) on the E2E bars: a period is the run of
its own dates, and the deposits go with it."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.hindsight import periods
from tests.api.test_planner_hindsight import PLAN, run


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def ask(client: TestClient, path: str, **changes: Any) -> dict[str, Any]:
    response = client.post(f"/api/planner/hindsight/{path}", json={**PLAN, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_a_map_of_starts_and_lengths(client: TestClient) -> None:
    got = ask(client, "periods", of="map")
    assert (got["of"], got["stocks"], got["separate"]) == ("map", len(PLAN["assets"]), None)
    cells = {(x["start"], x["years"]): x for x in got["periods"]}
    assert ("2021-03-01", 1) in cells
    mine = cells["2021-03-01", 3]
    there = run(client, end="2024-03-01")
    assert mine["route"]["final"] == pytest.approx(there["route"]["final"])
    assert mine["route"]["yearly_real"] == pytest.approx(there["route"]["yearly_real"])
    assert mine["even"]["final"] == pytest.approx(there["even"]["final"])
    # Another start: the same deposits, two years later.
    later = cells["2023-03-01", 2]
    moved = run(
        client, deposits=[{"date": "2023-03-01", "amount": 50_000}],
        recurring=[{"start": "2023-06-01", "amount": 1000}], end="2025-03-01",
    )  # fmt: skip
    assert later["route"]["final"] == pytest.approx(moved["route"]["final"])


def test_a_period_that_cannot_run_says_why(client: TestClient) -> None:
    daily = [{"start": "2021-06-01", "amount": 10, "every": 1, "unit": "days"}]
    got = ask(client, "periods", of="map", end="2022-06-01", recurring=daily,
              assets=[{"symbol": "AAPL"}])  # fmt: skip
    long = [x for x in got["left_out"] if x["years"] >= 7]
    assert long
    assert all("At most 2,000 deposits" in x["why"] for x in long)
    assert {x["years"] for x in got["periods"]} >= {1, 5}


def test_every_start_of_the_plans_own_length(client: TestClient) -> None:
    got = ask(client, "periods", of="starts", end="2024-03-01")
    starts = [x["start"] for x in got["periods"]]
    assert starts == sorted(starts)
    assert {x["years"] for x in got["periods"]} == {None}
    (mine,) = [x for x in got["periods"] if x["shift"] == 0]
    assert mine["route"]["final"] == pytest.approx(
        run(client, end="2024-03-01")["route"]["final"]
    )  # fmt: skip
    assert got["step"] == 1
    shifts = [x["shift"] for x in got["periods"]]
    assert shifts == [*range(shifts[0], shifts[-1] + 1)]
    span = got["periods"][-1]["shift"] - got["periods"][0]["shift"]
    assert got["separate"] == pytest.approx((span + 36) / 36)
    assert got["separate"] < len(starts)


def test_one_period_by_itself(client: TestClient) -> None:
    got = ask(client, "period", shift=12, until="2024-03-01")
    there = {
        "deposits": [{"date": "2022-03-01", "amount": 50_000}],
        "recurring": [{"start": "2022-06-01", "amount": 1000}],
        "end": "2024-03-01",
    }
    same = run(client, **there)
    assert (got["start"], got["end"]) == ("2022-03-01", "2024-03-01")
    for side in ("route", "even", "index"):
        assert got[side]["final"] == pytest.approx(same[side]["final"])
    assert got["actions"] == same["actions"]
    timing = {r["key"]: r for r in got["timing"]}
    assert [*timing] == ["yours", "on_the_day", "each_best", "one_best"]
    assert timing["yours"]["side"]["final"] == pytest.approx(got["route"]["final"])
    assert len(timing["one_best"]["days"]) == 1
    assert "2022-03-01" <= timing["one_best"]["days"][0] < "2024-03-01"
    assert timing["yours"]["days"][0] == "2022-03-01"
    # The comparison of the run itself says the same of its own days.
    alone = client.post("/api/planner/hindsight/compare", json={**PLAN, **there, "of": "timing"})
    assert [r["side"] for r in alone.json()["rows"]] == [r["side"] for r in got["timing"]]


def test_dollars_typed_are_the_same_dollars_on_the_new_day(client: TestClient) -> None:
    dollars: dict[str, Any] = {"deposit_currency": "USD", "recurring": [], "end": "2024-03-01"}
    got = ask(client, "period", shift=0, until="2024-03-01", **dollars)
    one = got["timing"][-1]
    there = [{"date": one["days"][0], "amount": 50_000}]
    same = run(client, **{**dollars, "deposits": there}, buy={"every_months": 12, "deposits": True})
    assert one["side"]["deposited"] == pytest.approx(same["route"]["deposited"])
    assert one["side"]["final"] == pytest.approx(same["route"]["final"])


def test_periods_in_the_background_and_refusals(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(periods, "MOST_STARTS", 8)
    for path, more in (
        ("periods", {"of": "starts", "end": "2025-06-01", "assets": [{"symbol": "AAPL"}]}),
        ("period", {"shift": 0, "until": "2023-03-01"}),
    ):
        body = {**PLAN, **more}
        job = client.post(f"/api/planner/hindsight/{path}/job", json=body).json()
        while client.get(f"/api/planner/jobs/{job['id']}").json()["state"] == "running":
            pass
        done = client.get(f"/api/planner/hindsight/{path}/jobs/{job['id']}")
        assert done.status_code == 200, done.text
    early = {**PLAN, "shift": 0, "until": "2020-01-01"}
    refused = client.post("/api/planner/hindsight/period", json=early)
    assert (refused.status_code, refused.json()["field"]) == (422, "hindsight_end")
