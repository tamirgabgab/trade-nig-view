"""``/api/relations`` (QB5, ADR 0149) on the end-to-end data: nothing before a run, the run as a
Planner job (in a process of its own), the screen's reads from the stored result within 200 ms,
the stale flag, the factor exposure's missing ETFs, and the break alert on a watchlist."""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.jobs import Jobs
from app.api.relations_run import ARRAYS, Relations
from app.data.backfill import BackfillQueue
from app.models.symbols import SymbolInfo
from tests.conftest import Budget


def ran(client: TestClient) -> dict[str, Any]:
    job = client.post("/api/relations/run").json()
    assert client.post("/api/relations/run").json()["id"] == job["id"]  # one run at a time
    for _ in range(1200):
        state = client.get(f"/api/planner/jobs/{job['id']}").json()["state"]
        if state not in ("queued", "running"):
            break
        time.sleep(0.05)
    response = client.get(f"/api/relations/jobs/{job['id']}")
    assert response.status_code == 200, response.text
    return response.json()


def timed(budget: Budget, client: TestClient, url: str, **params: Any) -> dict[str, Any]:
    client.get(url, params=params)  # the first read loads the arrays
    started_at = time.perf_counter()
    response = client.get(url, params=params)
    budget(time.perf_counter() - started_at, 0.2)  # from the stored run
    assert response.status_code == 200, response.text
    return response.json()


def test_the_lab_before_and_after_a_run(budget: Budget, e2e_client: TestClient) -> None:
    empty = e2e_client.get("/api/relations").json()
    assert (empty["result"], empty["job"], empty["groups"]) == (None, None, [])
    assert e2e_client.get("/api/relations/map", params={"group": "trading"}).status_code == 404

    result = ran(e2e_client)
    assert (result["stocks"], result["members"], result["left_out"]) == (4, 4, [])
    assert result["source"] == "returns"
    assert sum(c["size"] for c in result["clusters"]) == 4
    assert {r["symbol"]: r["etf"] for r in result["breaks"]} == {
        "AAPL": "XLK",
        "MSFT": "XLK",
        "NVDA": "XLK",
        "JPM": "XLF",
    }
    for row in result["breaks"]:
        assert row["state"] in ("break", "outside", "inside", "no_range")
        assert row["calibration"] <= 756

    lab = timed(budget, e2e_client, "/api/relations")
    assert lab["result"]["computed_at"] == result["computed_at"]
    assert lab["stale"] is False
    groups = {g["id"]: g["size"] for g in lab["groups"]}
    assert groups["trading"] == 4
    assert groups["sector:Information Technology"] == 3

    tree = timed(budget, e2e_client, "/api/relations/map", group="trading")
    assert len(tree["nodes"]) == 4
    assert len(tree["edges"]) == 3  # a tree spans its nodes
    series = timed(budget, e2e_client, "/api/relations/series", symbol="AAPL")
    assert series["etf"] == "XLK"
    assert len(series["time"]) == len(series["rho"]) == len(series["lower"])

    unknown = e2e_client.get("/api/relations/map", params={"group": "cluster:99"})
    assert unknown.status_code == 404
    assert unknown.json()["code"] == "unknown_relations_group"


def test_a_settings_change_marks_the_run_stale(e2e_client: TestClient) -> None:
    ran(e2e_client)
    got = e2e_client.get("/api/settings").json()
    settings = got["settings"]
    settings["quant"]["break_window"] = 42
    saved = e2e_client.put(
        "/api/settings", json={"revision": got["revision"], "settings": settings}
    )
    assert saved.status_code == 200, saved.text
    assert e2e_client.get("/api/relations").json()["stale"] is True


def test_factor_exposure_names_the_missing_etfs(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/relations/factors", params={"symbol": "AAPL"}).json()
    assert body["rows"] == []
    assert "MTUM" in body["missing"]
    assert "tilts" in body["note"]
    bad = e2e_client.post("/api/factors", json={"days": [1, 2], "equity": [1.0]})
    assert bad.status_code == 422


@pytest.mark.parametrize(("watchlist", "status"), [("Default", 201), ("Nope", 404)])
def test_a_break_alert_on_a_watchlist(e2e_client: TestClient, watchlist: str, status: int) -> None:
    body = {
        "symbol": "*",
        "title": f"Correlation break in {watchlist}",
        "trigger": "every",
        "rule": {"kind": "break", "watchlist": watchlist},
    }
    response = e2e_client.post("/api/alerts", json=body)
    assert response.status_code == status, response.text
    if status == 201:
        assert response.json()["symbol"] == "*"


def test_an_unknown_accounts_factors_are_404(e2e_client: TestClient) -> None:
    assert e2e_client.get("/api/accounts/nope/factors").status_code == 404


def test_the_thread_starts_once_per_session_and_settings(e2e_client: TestClient) -> None:
    lab = cast("Relations", cast("FastAPI", e2e_client.app).state.relations)
    attempt = lab.due()
    assert attempt is not None  # never computed, and the stocks' bars have the newest session
    lab._tried = attempt  # pyright: ignore[reportPrivateUsage]  # the thread's attempt failed
    assert lab.due() is None  # waits for a new session or new settings
    lab._tried = None  # pyright: ignore[reportPrivateUsage]
    ran(e2e_client)
    assert lab.due() is None  # computed on the newest session with these settings


class LiveQueue:
    """A live backfill queue over the fixtures' frames: some stale (a bar short), some absent."""

    live = True

    def __init__(self, lab: Relations, stale: set[str], absent: set[str]) -> None:
        self._service = lab._service  # pyright: ignore[reportPrivateUsage]
        self._stale, self._absent = stale, absent

    def daily(self, info: SymbolInfo, tail: int | None = None) -> SimpleNamespace | None:
        if info.symbol in self._absent:
            return None
        frame = self._service.daily(info).frame
        frame = frame.take(slice(0, -1)) if info.symbol in self._stale else frame
        return SimpleNamespace(frame=frame.take(slice(-(tail or len(frame)), None)))

    def research_missing(self) -> dict[str, str]:
        return {}


@pytest.mark.parametrize(
    ("stale", "absent", "starts"),
    [
        (set[str](), set[str](), True),
        ({"AAPL"}, set[str](), False),  # 3 of 4 stocks have the newest session: under 95%
        (set[str](), {"AAPL", "JPM"}, True),  # stocks with no bars (before Load) do not count
    ],
)
def test_the_thread_waits_for_the_newest_bars(
    e2e_client: TestClient, stale: set[str], absent: set[str], starts: bool
) -> None:
    lab = cast("Relations", cast("FastAPI", e2e_client.app).state.relations)
    lab._queue = cast("BackfillQueue", LiveQueue(lab, stale, absent))  # pyright: ignore[reportPrivateUsage]
    assert (lab.due() is not None) is starts


def _ended(client: TestClient, job_id: str) -> dict[str, Any]:
    """The job's state once every Planner thread ended (joined, no polling)."""
    jobs = cast("Jobs", cast("FastAPI", client.app).state.planner_jobs)
    for thread in jobs.threads:
        thread.join(120)
    return client.get(f"/api/planner/jobs/{job_id}").json()


def _nothing_stored(client: TestClient, lab: Relations) -> None:
    assert client.get("/api/relations").json()["result"] is None
    assert lab.summary() is None
    folder = lab._folder  # pyright: ignore[reportPrivateUsage]
    assert not (folder / ARRAYS).exists()


def test_a_run_over_the_memory_limit_is_refused(e2e_client: TestClient) -> None:
    """QB9's review: a run whose memory would pass Settings > Storage's limit is refused before
    the worker process: the job fails with the ``relations_unavailable`` problem naming the
    limit, and nothing is stored. (The setting's least, 0.5 GB, is far over the e2e panel's
    need, so the limit is replaced by 1 byte here.)"""
    lab = cast("Relations", cast("FastAPI", e2e_client.app).state.relations)
    lab._memory = lambda: 1.0  # pyright: ignore[reportPrivateUsage]
    job = e2e_client.post("/api/relations/run").json()
    assert _ended(e2e_client, job["id"])["state"] == "failed"
    response = e2e_client.get(f"/api/relations/jobs/{job['id']}")
    assert response.status_code == 422, response.text
    problem = response.json()
    assert problem["code"] == "relations_unavailable"
    assert "Settings > Storage" in problem["detail"]
    _nothing_stored(e2e_client, lab)


def test_a_stopped_run_stores_nothing(e2e_client: TestClient) -> None:
    """QB9's review: Cancel on the relationships run. The run ends cancelled, its result is the
    409 of a stopped run, and neither the summary nor the arrays are stored."""
    lab = cast("Relations", cast("FastAPI", e2e_client.app).state.relations)
    job = e2e_client.post("/api/relations/run").json()
    assert e2e_client.delete(f"/api/planner/jobs/{job['id']}").status_code == 204
    state = _ended(e2e_client, job["id"])
    assert state["state"] == "cancelled"
    assert state["done_pct"] < 100
    stopped = e2e_client.get(f"/api/relations/jobs/{job['id']}")
    assert (stopped.status_code, stopped.json()["code"]) == (409, "job_cancelled")
    _nothing_stored(e2e_client, lab)


def test_a_research_only_stocks_factors_resolve(e2e_client: TestClient) -> None:
    """QB-D9: GONE (a past member, in the research universe only) is not a 404: its bars are
    asked for like any other stock's."""
    response = e2e_client.get("/api/relations/factors", params={"symbol": "GONE"})
    assert response.status_code != 404, response.text
    assert e2e_client.get("/api/relations/factors", params={"symbol": "NOPE"}).status_code == 404
