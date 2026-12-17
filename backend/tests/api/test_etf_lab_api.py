"""QB2b (ADR 0145) through the API on the e2e universe: ``/sectors/etf-lab`` (SPY against the
sector ETFs, a sector's ETF against its stocks), its Every setting run, synchronous and as a
Planner job, and the screen's budget."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import display
from app.analysis import etf_lab
from app.api.etf_lab import (
    LAMBDAS,
    WINDOWS,
    LabGrid,
    LabParams,
    configs,
    labs,
    screen_variance,
)
from app.api.jobs import Jobs
from app.data.universe import Universe
from app.models.settings import AppSettings
from tests.conftest import Budget

SECTOR = "Information Technology"


def get(client: TestClient, **params: Any) -> dict[str, Any]:
    response = client.get("/api/sectors/etf-lab", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_no_lab_measures_against_a_price_only_index() -> None:
    """QB-D17: TA35 (its price only) is no yardstick for shares that earn their dividends."""
    universe = Universe.load(Path(__file__).parents[2] / "config" / "universe.toml")
    ids = [lab.id for lab in labs(universe)]
    assert "Tel Aviv 35" not in ids
    assert SECTOR in ids


def test_the_sets_and_every_method_against_the_etf(e2e_client: TestClient) -> None:
    body = get(e2e_client)  # no set: the first
    assert [s["id"] for s in body["sets"]] == ["sectors", SECTOR]
    assert body["set"] == "sectors"
    assert body["etf"]["symbol"] == "SPY"
    assert [m["symbol"] for m in body["members"]] == ["XLK", "XLF"]
    assert body["survivorship"] is False  # the sector ETFs have no survivorship bias
    assert body["cost"] == pytest.approx(0.0005)
    assert [r["method"] for r in body["rows"]] == list(etf_lab.AGAINST)
    rows = {r["method"]: r for r in body["rows"]}
    assert rows["mad"]["walked"] is False
    assert rows["mad"]["sharpe"] is None
    assert rows["mad"]["weights"] is not None  # estimated, not walked
    assert rows["equal"]["beats_equal"] is None
    for name, row in rows.items():
        if name == "mad":
            continue
        assert row["walked"]
        assert row["tracking_error"] > 0
        assert abs(sum(row["weights"]) - 1) < 1e-9
        assert row["beats_etf"] == (row["sharpe"] > body["etf_record"]["sharpe"])
        if name != "equal":
            assert row["beats_equal"] == (row["sharpe"] > rows["equal"]["sharpe"])
    assert rows["style"]["active_share"] == pytest.approx(0, abs=1e-12)  # itself
    style = body["style"]
    assert abs(sum(style["weights"]) - 1) < 1e-12
    assert min(style["weights"]) >= 0
    assert len(style["implied"]) == len(style["mean"]) == 2
    assert sum(style["implied"]) == pytest.approx(sum(style["mean"]))  # centred on the mean
    assert body["trials"] == 0
    assert body["saved"] is None
    assert body["saved_matches"] is False


def test_a_sector_against_its_stocks(e2e_client: TestClient) -> None:
    body = get(e2e_client, set=SECTOR, cap=0.4)
    assert body["etf"]["symbol"] == "XLK"
    assert {m["symbol"] for m in body["members"]} == {"AAPL", "NVDA", "MSFT"}
    assert body["survivorship"] is True  # today's members of the sector
    capped = next(r for r in body["rows"] if r["method"] == "capped")
    assert max(capped["weights"]) <= 0.4 + 1e-9


def test_an_unknown_set_is_404(e2e_client: TestClient) -> None:
    response = e2e_client.get("/api/sectors/etf-lab", params={"set": "Nowhere"})
    assert response.status_code == 404
    assert response.json()["code"] == "unknown_etf_set"


def test_the_grid_has_every_setting() -> None:
    grid = configs(3.0)
    with_lambda = len(etf_lab.WITH_LAMBDA)
    without = len(etf_lab.AGAINST) - 1 - with_lambda  # 1/N once
    # The optimum's infinite lambda is the minimum variance: walked once.
    assert len(grid) == 1 + len(WINDOWS) * (without + with_lambda * len(LAMBDAS) - 1)
    assert len(set(grid)) == len(grid)


def test_every_setting_is_a_trial_and_is_kept(e2e_client: TestClient) -> None:
    response = e2e_client.post("/api/sectors/etf-lab/grid", json={"set": "sectors"})
    assert response.status_code == 200, response.text
    grid = response.json()
    assert len(grid["rows"]) == len(configs(3.0))
    assert grid["trials"] == len(configs(3.0))
    assert all(r["deflated"] is None or 0 <= r["deflated"] <= 1 for r in grid["rows"])
    # QB3 (ADR 0147): every setting against the ETF, and against 1/N (itself not tested there).
    vs_etf, vs_equal = grid["vs_etf"], grid["vs_equal"]
    assert vs_etf["benchmark"] == "etf"
    assert vs_equal["benchmark"] == "equal"
    assert len(vs_etf["rows"]) == len(vs_equal["rows"]) == len(configs(3.0))
    assert vs_equal["rows"][0] is None
    assert all(r is not None for r in vs_etf["rows"])
    assert all(r is not None for r in vs_equal["rows"][1:])
    for f in (vs_etf, vs_equal):
        assert f["survivors"] <= f["tested"]
        assert f["spa_lower"] <= f["spa_consistent"] <= f["spa_upper"]
    body = get(e2e_client)
    assert body["saved"] == grid
    assert body["saved_matches"] is True
    assert body["trials"] == grid["trials"]
    assert any(r["deflated"] is not None for r in body["rows"])
    # The same settings again are the same trials; another cap is new ones only for the
    # methods that read the cap.
    again = e2e_client.post("/api/sectors/etf-lab/grid", json={"set": "sectors"}).json()
    assert again["trials"] == grid["trials"]
    other = e2e_client.post("/api/sectors/etf-lab/grid", json={"set": "sectors", "cap": 0.6})
    reads_cap = [c for c in configs(3.0) if c.method in {"capped", "turnover", "mad"}]
    assert other.json()["trials"] == grid["trials"] + len(reads_cap)
    assert get(e2e_client, cap=0.6)["saved_matches"] is True
    assert get(e2e_client)["saved_matches"] is False  # the saved run is the 0.6 one


def test_the_job_gives_the_same_rows(e2e_client: TestClient) -> None:
    job = e2e_client.post("/api/sectors/etf-lab/grid/job", json={"set": SECTOR}).json()
    state = "running"
    for _ in range(600):
        state = e2e_client.get(f"/api/planner/jobs/{job['id']}").json()["state"]
        if state != "running":
            break
        time.sleep(0.05)
    assert state == "done"
    result = e2e_client.get(f"/api/sectors/etf-lab/grid/jobs/{job['id']}")
    assert result.status_code == 200, result.text
    assert result.json()["rows"] == get(e2e_client, set=SECTOR)["saved"]["rows"]


def test_the_screen_s_request_is_inside_its_budget(budget: Budget, e2e_client: TestClient) -> None:
    get(e2e_client)  # the same set: its bars are read here
    start = time.perf_counter()
    get(e2e_client)
    budget(time.perf_counter() - start, 0.2)


def test_a_trial_s_key_reads_only_what_its_method_reads() -> None:
    p, other = LabParams(), LabParams(l2=5.0, ewma_lambda=0.9, cap=0.5)
    assert p.trial_key("min_variance", 252, 3.0, 0.0005) == other.trial_key(
        "min_variance", 252, 3.0, 0.0005
    )  # no L2, no cap, and the EWMA's lambda only with the EWMA
    assert p.trial_key("l2", 252, 3.0, 0.0005) != other.trial_key("l2", 252, 3.0, 0.0005)
    assert p.trial_key("capped", 252, math.inf, 0.0005) == LabParams(mean="sample").trial_key(
        "capped", 252, math.inf, 0.0005
    )  # q = mu / lambda = 0: no mean read
    assert p.trial_key("style", 126, 3.0, 0.0005) != p.trial_key("style", 252, 3.0, 0.0005)


@pytest.mark.parametrize("midway", [False, True])
def test_a_stopped_grid_job_records_and_keeps_nothing(e2e_client: TestClient, midway: bool) -> None:
    """QB9's review: Cancel on Every setting's job (``run_grid``), at once (before the worker
    process) or midway (once a setting is walked: the pool's other settings are dropped). The
    run ends cancelled, its result is the 409 of a stopped run, and no trial is counted and no
    grid is kept for the screen (the trials and the store are written only after every
    setting)."""
    started = e2e_client.post("/api/sectors/etf-lab/grid/job", json={"set": "sectors"})
    assert started.status_code == 200, started.text
    job_id = started.json()["id"]
    for _ in range(2400 if midway else 0):  # until the first setting is walked
        state = e2e_client.get(f"/api/planner/jobs/{job_id}").json()
        assert state["state"] == "running", state
        if state["done_pct"] > 5:
            break
        time.sleep(0.01)
    assert e2e_client.delete(f"/api/planner/jobs/{job_id}").status_code == 204
    jobs = cast("Jobs", cast("FastAPI", e2e_client.app).state.planner_jobs)
    for thread in jobs.threads:
        thread.join(120)
    job = e2e_client.get(f"/api/planner/jobs/{job_id}").json()
    assert job["state"] == "cancelled"
    assert job["done_pct"] < 100
    stopped = e2e_client.get(f"/api/sectors/etf-lab/grid/jobs/{job_id}")
    assert (stopped.status_code, stopped.json()["code"]) == (409, "job_cancelled")
    body = get(e2e_client)
    assert body["trials"] == 0
    assert body["saved"] is None
    assert body["saved_matches"] is False


def put_backtests(client: TestClient, **change: float) -> None:
    document = client.get("/api/settings").json()
    settings = document["settings"]
    settings["backtests"] = {**settings["backtests"], **change}
    response = client.put(
        "/api/settings", json={"revision": document["revision"], "settings": settings}
    )
    assert response.status_code == 200, response.text


def test_the_labs_pay_settings_backtests_costs_and_a_borrow(e2e_client: TestClient) -> None:
    """QB-D21: Settings > Backtests' commission and slippage a side, 1% a year on the shorts;
    another cost is another settings key (a saved grid no longer matches)."""
    before = get(e2e_client)
    assert before["borrow"] == pytest.approx(0.01)
    put_backtests(e2e_client, cost_pct=0.1, slippage_bps=5)
    body = get(e2e_client)
    assert body["cost"] == pytest.approx(0.001 + 0.0005)
    portfolio = e2e_client.get("/api/sectors/portfolio").json()
    assert portfolio["cost"] == pytest.approx(0.0015)
    assert portfolio["borrow"] == pytest.approx(0.01)
    rows = {r["method"]: r for r in body["rows"]}
    old = {r["method"]: r for r in before["rows"]}
    assert rows["min_variance"]["cost"] > old["min_variance"]["cost"]
    display.use_settings(AppSettings())  # the backend's text: back to the defaults


def test_the_screens_deflated_sharpe_waits_for_a_matching_grid(e2e_client: TestClient) -> None:
    """QB-D19: no grid with these settings, no deflated Sharpe (and a note why); after one, its
    Sharpes over the screen's span give the variance."""
    body = get(e2e_client)
    assert all(r["deflated"] is None for r in body["rows"])
    assert body["deflated_note"] is not None
    grid = e2e_client.post("/api/sectors/etf-lab/grid", json={"set": "sectors"}).json()
    assert all(r["screen_sharpe"] is not None for r in grid["rows"])
    after = get(e2e_client)
    assert after["deflated_note"] is None
    assert any(r["deflated"] is not None for r in after["rows"])


def test_screen_variance_reads_every_rows_screen_sharpe() -> None:
    row = {"method": "equal", "window": 252, "risk_aversion": None, "mean": 0.1, "vol": 0.2,
           "sharpe": 0.5, "deflated": None, "beats_equal": None, "beats_etf": None}  # fmt: skip
    grid = {"computed_at": "2026-12-13T00:00:00Z", "as_of": None, "start": None, "trials": 2,
            "settings": "k", "etf": {"mean": None, "vol": None, "sharpe": None}}  # fmt: skip
    kept = LabGrid.model_validate({**grid, "rows": [row, row]})
    assert screen_variance(kept) is None  # kept before QB10: ask for a recompute
    rows = [{**row, "screen_sharpe": 0.2}, {**row, "screen_sharpe": 0.6}]
    assert screen_variance(LabGrid.model_validate({**grid, "rows": rows})) == pytest.approx(0.04)
    ruined = {**row, "screen_sharpe": None}  # flat over the span: no Sharpe, left out
    with_ruined = LabGrid.model_validate({**grid, "rows": [*rows, ruined]})
    assert screen_variance(with_ruined) == pytest.approx(0.04)
