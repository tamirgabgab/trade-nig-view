"""``/api/planner/mortgage/history`` (MG3, ADR 0302) on the synthetic E2E data: AAPL since 2001 in
dollars whose shekel rate starts in 2015, so the starts run from 2015."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.planner.study import effective_samples

TODAY = date(2026, 12, 20)
#: Five years left.
TRACK: dict[str, Any] = {"amount": 333_000, "months": 108, "rate_pct": 4.8}
BODY: dict[str, Any] = {
    "start": "2022-12-20",
    "tracks": [TRACK],
    "amount": 100_000,
    "market": {"assets": [{"symbol": "AAPL"}], "fees": {"management_pct": 0.5}},
}


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("app.api.mortgage.israel_today", lambda: TODAY)
    return e2e_client


def sweep(client: TestClient, **changes: Any) -> dict[str, Any]:
    got = client.post("/api/planner/mortgage/history", json={**BODY, **changes})
    assert got.status_code == 200, got.text
    return got.json()


def refused(client: TestClient, **changes: Any) -> tuple[str, str | None]:
    got = client.post("/api/planner/mortgage/history", json={**BODY, **changes})
    assert got.status_code == 422, got.text
    return got.json()["detail"], got.json().get("field")


def test_a_sweep_for_each_length(client: TestClient) -> None:
    got = sweep(client)
    assert got["own"] == 60
    assert [s["months"] for s in got["sweeps"]] == [60, 120, 180, 240]
    five, ten, *none = got["sweeps"]
    days = [w["start"] for w in five["windows"]]
    # Every month from the dollar's first rate to the last loan that the index covers.
    assert (days[0], days[-1], len(days)) == ("2015-01-20", "2021-08-20", 80)
    assert five["separate"] == pytest.approx(effective_samples(79, 60))
    assert "exchange rate" in five["before"]
    assert "last published consumer price index" in five["after"]
    assert (ten["windows"][0]["start"], ten["windows"][-1]["start"]) == ("2015-01-20", "2016-08-20")
    for s in none:
        assert (s["windows"], s["separate"], s["after"]) == ([], None, None)
        assert "exchange rate" in s["before"]
    # Another time left is a sweep of its own, among the others.
    other = sweep(client, tracks=[{**TRACK, "months": 48 + 84}], step_months=12)
    assert (other["own"], [s["months"] for s in other["sweeps"]]) == (84, [60, 84, 120, 180, 240])


def test_todays_rates_are_the_tabs_fee(client: TestClient) -> None:
    """With the rates left as they are, the fee of every start is the one the tab shows."""
    tab = {k: v for k, v in BODY.items() if k != "market"}
    options = client.post("/api/planner/mortgage", json=tab).json()["options"]
    for window in sweep(client, follow_rates=False)["sweeps"][0]["windows"]:
        for way, option in zip(window["ways"], options, strict=True):
            assert way["after"] == option["after"]
            assert way["fee"] == pytest.approx(option["fee"]["total"], rel=1e-9)
    # A loan of 2011 at 4% repaid at 0.25%: far dearer.
    assert sweep(client)["sweeps"][0]["windows"][0]["ways"][0]["fee"] > 2_000


def test_the_starts_asked_for(client: TestClient) -> None:
    whole = sweep(client)["sweeps"][0]["windows"]
    some = sweep(client, step_months=6, first_start="2016-02-01", last_start="2018-12-31")
    five = some["sweeps"][0]
    days = [w["start"] for w in five["windows"]]
    assert days[0] >= "2016-02-01"
    assert days[-1] <= "2018-12-31"
    assert five["windows"] == [w for w in whole if w["start"] in days]
    # The steps are from today's repayment, and nothing ran out: no reason.
    assert {d[5:7] for d in days} == {"06", "12"}
    assert (five["before"], five["after"]) == (None, None)
    detail, field = refused(client, first_start="2018-01-01", last_start="2017-01-01")
    assert (detail, field) == ("The last start is before the first", "mortgage_last_start")
    assert refused(client, first_start="1995-01-01", last_start="1996-01-01")[0].startswith(
        "No start can run: "
    )


def test_no_start_says_why_of_the_shortest_loan_it_can_be(client: TestClient) -> None:
    """The mix is too young for five years, which can be changed; for the loan's own 25 it would
    be the Bank of Israel's data. A grace longer than five years is no reason."""
    young = {"market": {"assets": [{"symbol": "ESLT.TA"}]}}
    assert "ESLT.TA has no data" in refused(client, tracks=[{**TRACK, "months": 348}], **young)[0]
    grace = {**TRACK, "months": 288, "repayment": "grace", "grace_months": 280}
    detail, _ = refused(client, tracks=[grace])
    assert detail.startswith("No start can run: ")
    assert "grace" not in detail


def test_a_job_gives_the_same_answer(client: TestClient) -> None:
    body = {**BODY, "step_months": 12}
    job = client.post("/api/planner/mortgage/history/job", json=body).json()
    while client.get(f"/api/planner/jobs/{job['id']}").json()["state"] == "running":
        pass
    done = client.get(f"/api/planner/mortgage/history/jobs/{job['id']}")
    assert done.status_code == 200, done.text
    assert done.json() == sweep(client, step_months=12)


def test_what_it_says_it_assumes(client: TestClient) -> None:
    def said(**changes: Any) -> str:
        return " ".join(sweep(client, step_months=12, **changes)["assumptions"])

    assert "moves with the Bank of Israel rate of the day it was set" in said()
    assert "starts at today's rates" in said(follow_rates=False)
    assert "used for every length" not in said()
    assert "used for every length" in said(average_pct=4)


def test_the_seed_of_the_markets_fills_is_read(client: TestClient) -> None:
    def ran(seed: int | None) -> list[Any]:
        fill = {"mode": "linear", "seed": seed}
        got = sweep(client, step_months=12, market={**BODY["market"], "fill": fill})
        return got["sweeps"][0]["windows"]

    assert ran(7) == ran(7)
    assert ran(7) != ran(8)
    assert ran(7) != ran(None)
