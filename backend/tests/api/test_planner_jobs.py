"""Long Planner runs in the background (M8): the same result as the synchronous endpoints, their
progress, a stop, and errors as the endpoints give them."""

from __future__ import annotations

import threading
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api.jobs import Cancelled, JobNotFoundError, Jobs, Tick
from tests.api.test_planner_simulate import BASE
from tests.api.test_planner_withdraw_retire import LATE, LATE_MARKET


class Done(BaseModel):
    pass


FIXED: dict[str, Any] = {**LATE, "rule": {"kind": "fixed", "amount": 2_000, "indexed": True}}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def ended(client: TestClient, started: Any) -> dict[str, Any]:
    """The job's state once its thread ended (no polling: the thread is joined)."""
    assert started.status_code == 200, started.text
    job = started.json()
    jobs = cast("Jobs", client.app.state.planner_jobs)  # type: ignore[attr-defined]
    for thread in jobs.threads:
        thread.join(60)
    return {**job, **client.get(f"/api/planner/jobs/{job['id']}").json()}


def timeless(body: dict[str, Any]) -> dict[str, Any]:
    """A report without its running time, which no two runs share."""
    warnings = [w for w in body["warnings"] if not w.startswith("This run took")]
    return {**body, "seconds": None, "warnings": warnings}


@pytest.mark.parametrize("kind", ["study", "simulate"])
def test_a_background_run_is_the_synchronous_one(client: TestClient, kind: str) -> None:
    body: dict[str, Any] = {**FIXED, "plan": {**LATE_MARKET, "vehicles": {}}, "runs": 12}
    job = ended(client, client.post(f"/api/planner/withdraw/retire/{kind}/job", json=body))
    assert (job["state"], job["done_pct"], job["left_seconds"]) == ("done", 100, None)
    got = client.get(f"/api/planner/withdraw/jobs/{job['id']}")
    assert got.status_code == 200, got.text
    want = client.post(f"/api/planner/withdraw/retire/{kind}", json=body).json()
    assert timeless(got.json()) == timeless(want)


def test_a_comparison_in_the_background_is_the_synchronous_one(client: TestClient) -> None:
    body: dict[str, Any] = {**BASE, "runs": 12}
    job = ended(client, client.post("/api/planner/simulate/job", json=body))
    assert job["state"] == "done"
    got = client.get(f"/api/planner/simulate/jobs/{job['id']}").json()
    assert got == client.post("/api/planner/simulate", json=body).json()
    # Its result is not a withdrawal's.
    assert client.get(f"/api/planner/withdraw/jobs/{job['id']}").status_code == 404


def test_a_failing_run_gives_the_endpoints_problem(client: TestClient) -> None:
    body = {**FIXED, "retire": {"birth": "2030-01-01"}}
    job = ended(client, client.post("/api/planner/withdraw/retire/simulate/job", json=body))
    assert job["state"] == "failed"
    got = client.get(f"/api/planner/withdraw/jobs/{job['id']}")
    want = client.post("/api/planner/withdraw/retire/simulate", json=body)
    assert got.status_code == want.status_code == 422
    # The same problem, but for the address it was read from.
    assert {**got.json(), "instance": None} == {**want.json(), "instance": None}


def test_a_stopped_run_ends_at_its_next_step(client: TestClient) -> None:
    started = client.post("/api/planner/withdraw/retire/simulate/job", json={**FIXED, "runs": 2000})
    job_id = started.json()["id"]
    assert client.delete(f"/api/planner/jobs/{job_id}").status_code == 204
    job = ended(client, started)
    assert job["state"] == "cancelled"
    assert job["done_pct"] < 100
    stopped = client.get(f"/api/planner/withdraw/jobs/{job_id}")
    assert (stopped.status_code, stopped.json()["code"]) == (409, "job_cancelled")
    assert client.get("/api/planner/jobs/nothing").status_code == 404


def test_progress_only_grows_and_a_new_job_stops_the_last() -> None:
    jobs = Jobs()
    release, seen = threading.Event(), threading.Event()

    def work(tick: Tick) -> BaseModel:
        tick(0.5)
        tick(0.25)  # an estimate that overshot: the share stays
        seen.set()
        release.wait(10)
        tick(0.75)  # raises once stopped
        raise AssertionError("not stopped")

    first = jobs.start("withdraw", work)
    seen.wait(10)
    assert first.done == 0.5
    second = jobs.start("withdraw", lambda tick: Done())
    # Compare's job does not stop Withdraw's.
    other = jobs.start("compare", lambda tick: Done())
    release.set()
    assert first.thread is not None
    assert second.thread is not None
    first.thread.join(10)
    second.thread.join(10)
    assert other.thread is not None
    other.thread.join(10)
    assert isinstance(first.error, Cancelled)
    assert (first.state, second.state, other.state) == ("cancelled", "done", "done")
    # Only the last job is kept.
    with pytest.raises(JobNotFoundError):
        jobs.result(first.id, Done)
    assert isinstance(jobs.result(second.id, Done), Done)
