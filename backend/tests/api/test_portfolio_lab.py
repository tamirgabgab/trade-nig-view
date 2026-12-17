"""QB2a (ADR 0143) through the API on the e2e universe: ``/sectors/portfolio`` for the sector
ETFs with SPY, a sector's members, and a set across markets on weekly returns."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis import covariance, etf_lab, frontier, optimal
from app.analysis.optimal import NAMES
from app.api import etf_lab as etf_lab_api
from app.api import optimal as optimal_api
from app.api.jobs import Jobs
from app.api.optimal import beats, in_one_currency
from app.api.sectors import TAIL
from app.data.pairs import Rate
from app.errors import DataUnavailableError
from app.models.bars import BarFrame
from app.models.symbols import SymbolInfo
from tests.api.test_residuals import series
from tests.conftest import Budget


def get(client: TestClient, **params: Any) -> dict[str, Any]:
    response = client.get("/api/sectors/portfolio", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_sector_etfs_six_portfolios(e2e_client: TestClient) -> None:
    body = get(e2e_client)
    assert [s["symbol"] for s in body["symbols"]] == ["SPY", "XLK", "XLF"]
    assert (body["grid"], body["periods"], body["survivorship"]) == ("daily", 252, False)
    assert [p["name"] for p in body["points"]] == list(NAMES)
    for p in body["points"]:
        if p["weights"] is None:
            continue
        assert sum(p["weights"]) == pytest.approx(1.0)
        for tail in (p["normal"], p["historical"]):
            assert sum(tail["component"]) == pytest.approx(tail["var"])
            assert sum(tail["component_es"]) == pytest.approx(tail["es"])
        walked = p["walked"]
        assert walked["periods"] > 0
        assert walked["beats_equal"] is (None if p["name"] == "equal" else walked["beats_equal"])
    vols = {p["name"]: p["in_sample"]["vol"] for p in body["points"] if p["in_sample"]}
    assert vols["min_variance"] <= min(vols.values()) + 1e-12
    assert min(body["frontier_vol"]) == pytest.approx(vols["min_variance"], rel=1e-9)
    assert body["sharpe_unbiased"] is None or body["sharpe_unbiased"] < body["sharpe_max"]


def test_the_weights_are_the_csv_s_own(e2e_client: TestClient) -> None:
    """Minimum variance from the e2e CSVs' adjusted closes, each read to its own last TAIL days,
    on the days all three have: the endpoint's weights."""
    days, closes = zip(*(series(s) for s in ("SPY", "XLK", "XLF")), strict=True)
    days = [d[-TAIL:] for d in days]
    closes = [c[-TAIL:] for c in closes]
    _, prices = covariance.grid(days, closes, "daily")
    r = covariance.simple_returns(prices)[-252:]
    cov = covariance.ledoit_wolf(r)[0]
    want = frontier.min_variance(frontier.scalars(cov, r.mean(axis=0)))
    body = get(e2e_client, mean="sample")
    got = next(p for p in body["points"] if p["name"] == "min_variance")["weights"]
    np.testing.assert_allclose(got, want, rtol=1e-9)


def test_a_sector_carries_the_survivorship_warning(e2e_client: TestClient) -> None:
    body = get(e2e_client, group="Information Technology", estimator="hybrid")
    assert [s["symbol"] for s in body["symbols"]] == ["XLK", "AAPL", "NVDA", "MSFT"]
    assert body["survivorship"] is True
    assert body["estimator"] == "hybrid"


def test_a_set_across_markets_is_on_weekly_returns(e2e_client: TestClient) -> None:
    body = get(e2e_client, tel_aviv=True, window=252)
    assert body["grid"] == "weekly"
    assert "TA35.TA" in [s["symbol"] for s in body["symbols"]]
    assert body["periods"] == 252 // covariance.DAYS_A_WEEK
    # As of a real day: the daily set's last common day or a few days before it, not a week index.
    daily = get(e2e_client)["as_of"]
    assert date.fromisoformat(daily) - timedelta(days=7) < date.fromisoformat(body["as_of"])
    assert body["as_of"] <= daily


def test_a_window_shorter_than_the_symbols_need_says_so(e2e_client: TestClient) -> None:
    body = get(e2e_client, tel_aviv=True, window=60)  # 12 weeks
    assert body["points"] == []
    assert body["note"] == "Too few common weekly returns: 12 in the window for 4 symbols"


def test_a_group_s_price_only_index_is_left_out(e2e_client: TestClient) -> None:
    """QB-D17: TA35 (its price only) does not stand beside shares that earn their dividends."""
    body = get(e2e_client, group="Tel Aviv 35")  # TA35.TA and TEVA.TA: TEVA.TA alone
    assert [s["symbol"] for s in body["symbols"]] == ["TEVA.TA"]
    assert body["note"] == "A portfolio needs two symbols with daily bars"


def test_a_set_across_currencies_is_in_dollars() -> None:
    """QB-D22: each shekel bar divided by the rate last published before its day."""
    day = 86_400
    usd = SymbolInfo(
        symbol="SPY", display="SPY", name="SPY", type="etf", group="g", exchange="NYSE Arca"
    )
    ils = SymbolInfo(
        symbol="TA35.TA", display="TA35", name="TA35", type="index", group="g", exchange="TASE",
        currency="ILS", timezone="Asia/Jerusalem",
    )  # fmt: skip
    close = np.array([100.0, 110.0, 121.0])
    frame = BarFrame(np.array([10, 11, 12]) * day, close, close, close, close, close, np.zeros(3))
    rate = Rate(np.array([9, 10, 11]), np.array([4.0, 5.0, 8.0]))
    got = in_one_currency([(usd, frame), (ils, frame)], lambda: rate)
    assert not isinstance(got, str)
    assert got[0][1] is frame
    np.testing.assert_allclose(got[1][1].close, [25.0, 22.0, 121.0 / 8.0], rtol=1e-12)
    assert in_one_currency([(usd, frame)], lambda: rate) == [(usd, frame)]  # one currency

    def none() -> Rate:
        raise DataUnavailableError("No USD/ILS rate")

    assert in_one_currency([(usd, frame), (ils, frame)], none) == (
        "No shekels-per-dollar rate here to put the set in dollars"
    )


def test_the_markets_set_reads_the_cached_rate_only(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The rate's bars from the cache only (never a download); none there: the note."""
    seen: list[object] = []

    def no_rate(service: object, *_: object) -> Rate:
        seen.append(service)
        raise DataUnavailableError("No USD/ILS rate")

    service = cast("FastAPI", e2e_client.app).state.bar_service
    assert len(get(e2e_client, tel_aviv=True, window=252)["points"]) == len(NAMES)
    monkeypatch.setattr(optimal_api, "usd_ils", no_rate)
    body = get(e2e_client, tel_aviv=True, window=252)
    assert body["note"] == "No shekels-per-dollar rate here to put the set in dollars"
    assert seen
    assert seen[0] is not service  # the cache-only reader, not the service itself


@pytest.mark.parametrize(
    "params",
    [{"estimator": "median"}, {"window": 10}, {"risk_aversion": 0}, {"level": 1}, {"mean": "x"}],
)
def test_bad_settings_are_422(e2e_client: TestClient, params: dict[str, Any]) -> None:
    assert e2e_client.get("/api/sectors/portfolio", params=params).status_code == 422


def test_the_screen_s_request_is_inside_its_budget(budget: Budget, e2e_client: TestClient) -> None:
    """Performance rule 3: the tab's request under 200 ms (after the bars are read once)."""
    get(e2e_client, group="Information Technology")  # the same group: its bars are read here
    start = time.perf_counter()
    get(e2e_client, group="Information Technology")
    budget(time.perf_counter() - start, 0.2)


def test_a_symbol_flat_over_a_walk_window_is_a_note_not_a_500(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """QB9's review: a symbol that did not move over an earlier window makes its covariance
    singular there; the screens say so instead of failing."""

    def singular(*_: object, **__: object) -> None:
        raise np.linalg.LinAlgError("Singular matrix")

    monkeypatch.setattr(optimal, "walk_forward", singular)
    body = get(e2e_client)
    assert body["points"] == []
    assert body["note"].startswith("A window of the walk has a singular covariance")
    monkeypatch.setattr(etf_lab, "walk", singular)
    lab = e2e_client.get("/api/sectors/etf-lab")
    assert lab.status_code == 200, lab.text
    assert lab.json()["note"].startswith("A window of the walk has a singular covariance")


def test_a_singular_window_in_every_setting_is_a_problem_not_a_500(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """QB9's code review: the same singular window in Every setting's job (each setting walked in
    the worker process; a thread pool here, so the patched walk is the one run) ends the job with
    the note as its problem, not a 500."""

    def singular(*_: object, **__: object) -> None:
        raise np.linalg.LinAlgError("Singular matrix")

    class Threads(ThreadPoolExecutor):
        def __init__(self, max_workers: int, mp_context: object) -> None:
            super().__init__(max_workers)

    monkeypatch.setattr(etf_lab, "walk_one", singular)
    monkeypatch.setattr(etf_lab_api, "ProcessPoolExecutor", Threads)
    job = e2e_client.post("/api/sectors/etf-lab/grid/job", json={"set": "sectors"}).json()
    jobs = cast("Jobs", cast("FastAPI", e2e_client.app).state.planner_jobs)
    for thread in jobs.threads:
        thread.join(120)
    assert e2e_client.get(f"/api/planner/jobs/{job['id']}").json()["state"] == "failed"
    answer = e2e_client.get(f"/api/sectors/etf-lab/grid/jobs/{job['id']}")
    assert answer.status_code == 422, answer.text
    assert answer.json()["detail"].startswith("A window of the walk has a singular covariance")


def test_a_nan_sharpe_beats_nothing_and_fails_nothing() -> None:
    """QB-D24: no number on either side reads "Not enough data" (None), not "Does not beat"."""
    assert beats(0.5, 0.4) is True
    assert beats(0.3, 0.4) is False
    assert beats(float("nan"), 0.4) is None
    assert beats(0.5, float("nan")) is None
