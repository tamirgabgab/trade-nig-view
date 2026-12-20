"""``/api/planner/withdraw/model-risk`` (TY11): one withdrawal plan on several world methods side by
side, on the synthetic e2e data. Each row is the plan's own Run history or Simulate on that
method, so it is pinned to those endpoints rather than to numbers of its own."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.jobs import Jobs
from app.api.withdraw_risk import METHODS
from tests.api.test_planner_withdraw_study import MIX

URL = "/api/planner/withdraw/model-risk"
PLAN: dict[str, Any] = {**MIX, "runs": 40}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def risk(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post(URL, json={**PLAN, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def own(client: TestClient, path: str, **changes: Any) -> dict[str, Any]:
    response = client.post(f"/api/planner/withdraw/{path}", json={**PLAN, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def summary(out: dict[str, Any]) -> tuple[float, float, float]:
    scores = [r["objective"] for r in out["realizations"]]
    left = [r["left_real"] for r in out["realizations"]]
    return out["bounds"][1]["lasts"], float(np.percentile(scores, 50)), float(np.median(left))


def test_every_method_by_default_in_the_tables_order(client: TestClient) -> None:
    got = risk(client)

    assert [r["method"] for r in got["rows"]] == list(METHODS)
    assert [r["method"] for r in got["rows"] if r["planned"]] == ["bootstrap"]
    assert all(r["error"] is None and r["count"] > 0 for r in got["rows"]), got["rows"]


@pytest.mark.parametrize("method", ["bootstrap", "iid", "monte_carlo", "regimes"])
def test_a_row_is_the_plans_own_simulate_on_that_method(client: TestClient, method: str) -> None:
    [row] = risk(client, methods=[method])["rows"]

    assert (row["lasts"], row["p50"], row["left_real"]) == pytest.approx(
        summary(own(client, "simulate", method=method)), rel=1e-12
    )


def test_the_history_row_is_the_plans_run_history(client: TestClient) -> None:
    [row] = risk(client, methods=["windows"])["rows"]
    study = own(client, "study", runs=None)

    assert row["count"] == study["count"]
    assert (row["lasts"], row["p50"], row["left_real"]) == pytest.approx(summary(study))


def test_a_normal_family_runs_a_fat_tail_and_says_so(client: TestClient) -> None:
    [row] = risk(client, methods=["families"])["rows"]
    fat = own(client, "simulate", method="families", family={"distribution": "student_t"})

    assert row["note"] == "Student-t with 5 degrees of freedom: the form's family is normal"
    assert (row["lasts"], row["p50"]) == pytest.approx(summary(fat)[:2], rel=1e-12)
    [typed] = risk(client, methods=["families"], family={"distribution": "laplace"})["rows"]
    assert typed["note"] is None


def test_a_method_the_plan_cannot_run_on_says_why(client: TestClient) -> None:
    assumed = {"mode": "assumed", "yearly_pct": 5}
    got = risk(
        client, returns=assumed, method="monte_carlo", market_sd_pct=15,
        methods=["windows", "bootstrap", "monte_carlo", "families"],
    )  # fmt: skip

    errors = {r["method"]: r["error"] for r in got["rows"]}
    assert "the Market tab's mix" in str(errors["windows"])
    assert "assumed return" in str(errors["bootstrap"])
    assert (errors["monte_carlo"], errors["families"]) == (None, None)
    assert [r["method"] for r in got["rows"] if r["planned"]] == ["monte_carlo"]
    failed = next(r for r in got["rows"] if r["method"] == "bootstrap")
    assert (failed["count"], failed["lasts"], failed["p50"]) == (0, None, None)


def test_the_spread_is_the_largest_less_the_smallest_over_the_rows_that_ran(
    client: TestClient,
) -> None:
    got = risk(client)
    lasts = [r["lasts"] for r in got["rows"]]
    p50 = [r["p50"] for r in got["rows"]]

    assert got["spread"]["lasts"] == pytest.approx(max(lasts) - min(lasts))
    assert got["spread"]["p50"] == pytest.approx(max(p50) - min(p50))
    assert got["depends"] is (got["spread"]["lasts"] > 0.10)
    words = "depends on the assumption" if got["depends"] else "The methods agree"
    assert words in got["sentence"]


def test_a_spread_needs_two_rows(client: TestClient) -> None:
    got = risk(client, methods=["iid", "iid"])

    assert [r["method"] for r in got["rows"]] == ["iid"]
    assert got["spread"] == {"lasts": None, "p50": None, "met": None, "left_real": None}
    assert (got["depends"], got["sentence"]) == (
        False,
        "Fewer than two methods ran in the spread: there is none to read.",
    )


def test_a_rescale_moves_history_only_and_leaves_every_start_out_of_the_spread(
    client: TestClient,
) -> None:
    rescale = {"rescale_mean_pct": 6, "rescale_vol_pct": 15}
    got = risk(client, methods=["windows", "bootstrap", "monte_carlo", "regimes"], **rescale)
    rows = {r["method"]: r for r in got["rows"]}

    # A modelled market draws no history: it runs unrescaled, and says so.
    assert rows["monte_carlo"]["error"] is None
    assert rows["monte_carlo"]["note"].startswith("Not rescaled")
    plain = own(client, "simulate", method="monte_carlo")
    assert rows["monte_carlo"]["lasts"] == pytest.approx(summary(plain)[0], rel=1e-12)
    assert rows["bootstrap"]["note"] is None
    # Every start of history plays no rescale: its gap would be the rescale's, not the method's.
    assert rows["windows"]["note"] == "Plays no crisis first and no rescale: left out of the spread"
    ran = [rows[m]["lasts"] for m in ("bootstrap", "monte_carlo", "regimes")]
    assert got["spread"]["lasts"] == pytest.approx(max(ran) - min(ran))


def test_a_crisis_first_leaves_every_start_out_of_the_spread(client: TestClient) -> None:
    crises = client.post("/api/planner/withdraw/simulate/crises", json=PLAN).json()
    crisis = next(c for c in crises if c["reason"] is None)
    stress = {"start": crisis["start"], "months": crisis["months"]}
    got = risk(client, methods=["windows", "bootstrap", "iid"], stress=stress)
    rows = {r["method"]: r for r in got["rows"]}

    assert rows["windows"]["note"] == "Plays no crisis first and no rescale: left out of the spread"
    ran = [rows[m]["lasts"] for m in ("bootstrap", "iid")]
    assert got["spread"]["lasts"] == pytest.approx(max(ran) - min(ran))


def test_a_goal_reads_the_share_that_met_it(client: TestClient) -> None:
    goal = {"kind": "goal", "goal": 0}
    got = risk(client, methods=["bootstrap", "monte_carlo"], objective=goal)
    simulate = own(client, "simulate", objective=goal)

    assert got["objective"] == "goal"
    row = got["rows"][0]
    assert row["p10"] is row["p50"] is row["p90"] is None
    met = np.mean([r["objective"] >= 1 for r in simulate["realizations"]])
    assert row["met"] == pytest.approx(met)


def test_no_method_is_refused(client: TestClient) -> None:
    assert client.post(URL, json={**PLAN, "methods": []}).status_code == 422
    assert client.post(URL, json={**PLAN, "methods": ["nope"]}).status_code == 422


def test_in_the_background_it_gives_the_same_table(client: TestClient) -> None:
    body = {**PLAN, "methods": ["iid", "monte_carlo"]}
    started = client.post(f"{URL}/job", json=body)
    assert started.status_code == 200, started.text
    jobs = cast("Jobs", client.app.state.planner_jobs)  # type: ignore[attr-defined]
    for thread in jobs.threads:
        thread.join(120)
    job = client.get(f"/api/planner/jobs/{started.json()['id']}").json()
    assert job["state"] == "done"

    got = client.get(f"{URL}/jobs/{job['id']}").json()
    assert got == client.post(URL, json=body).json()
