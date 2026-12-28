"""A whole index in the Hindsight plan (ADR 0287): a stock with no prices, or with a hole in them,
is left out and said, and the run is the one of the rest; what cannot be read now is refused."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import planner
from app.api.hindsight import MOST_STOCKS, NAMED, TYPED
from app.config import REPO_ROOT
from app.data.research import ResearchUniverse
from app.data.universe import Universe
from app.errors import DataUnavailableError, NoDataError
from app.hindsight.compare import heavy
from app.hindsight.spec import Rhythm
from app.planner.data import AssetRequest, LoadedAsset, load_asset
from tests.unit.hindsight.test_known import sparse

PLAN: dict[str, Any] = {
    "deposits": [{"date": "2021-03-01", "amount": 50_000}],
    "recurring": [{"start": "2021-06-01", "amount": 1000, "every": 6}],
    "buy": {"every_months": 6},
    "switch": {"every_months": 6},
}
STOCKS = [f"S{k}" for k in range(TYPED + 5)]
LATE = STOCKS[: NAMED + 1]


def listed(symbols: list[str]) -> list[dict[str, str]]:
    return [{"symbol": s} for s in symbols]


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Invented stocks made of the E2E data's AAPL. GONE*: nobody has prices of it. DOWN*: the
    provider failed. HOLE*: two weeks with no bars. What was asked for, in order."""
    seen: list[str] = []

    def invented(service: Any, universe: Any, request: AssetRequest, fx: Any) -> LoadedAsset:
        name = request.symbol
        seen.append(name)
        if name.startswith("GONE"):
            raise NoDataError(f"No 1d data for {name}")
        if name.startswith("DOWN"):
            raise DataUnavailableError(f"No 1d data for {name}: yahoo: timed out")
        got = load_asset(service, universe, replace(request, symbol="AAPL"), fx)
        a, n = got.data, len(got.data.days)
        rng = np.random.default_rng(sum(name.encode()) * 31 + len(name))
        path = np.exp(np.cumsum(rng.normal(0.0, 0.01, n)))
        keep = np.ones(n, dtype=bool)
        if name in LATE:
            keep[:-400] = False
        if name.startswith("HOLE"):
            keep[-300:-290] = False
        cut = {k: getattr(a, k)[keep] for k in ("days", "open", "high", "low", "factor", "fx")}
        data = replace(a, symbol=name, close=(a.close * path)[keep], **cut)
        return replace(got, info=got.info.model_copy(update={"symbol": name}), data=data)

    monkeypatch.setattr(planner, "load_asset", invented)
    return seen


def run(client: TestClient, symbols: list[str], **changes: Any) -> dict[str, Any]:
    response = client.post(
        "/api/planner/hindsight", json={**PLAN, "assets": listed(symbols), **changes}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_a_stock_that_cannot_be_used_is_left_out_of_a_whole_index(
    e2e_client: TestClient, asked: list[str]
) -> None:
    whole = run(e2e_client, ["GONE1", *STOCKS, "HOLE1", "GONE2"])
    rest = run(e2e_client, STOCKS)
    assert whole["route"] == rest["route"]
    assert whole["even"] == rest["even"]
    assert whole["actions"] == rest["actions"]
    said = set(whole["warnings"]) - set(rest["warnings"])
    assert said == {
        "Left out, no prices: GONE1, GONE2",
        "Left out, a week or more without prices: HOLE1",
    }
    # Those that join later are one line and not one each.
    late = [w for w in rest["warnings"] if "first day with prices" in w]
    assert late == [
        f"{len(LATE)} stocks join later, each on its first day with prices: "
        f"{', '.join(LATE[:NAMED])} and 1 more"
    ]


def test_what_cannot_be_read_now_is_refused_after_the_rest_was_read(
    e2e_client: TestClient, asked: list[str]
) -> None:
    body = {**PLAN, "assets": listed(["DOWN1", *STOCKS, "DOWN2"])}
    got = e2e_client.post("/api/planner/hindsight", json=body)
    assert got.status_code == 503
    assert "2 of the 67 stocks could not be read now (DOWN1, DOWN2)" in got.json()["detail"]
    assert asked == ["DOWN1", *STOCKS, "DOWN2"]


def test_a_typed_list_refuses_a_stock_with_no_prices(
    e2e_client: TestClient, asked: list[str]
) -> None:
    body = {**PLAN, "assets": listed(["S10", "GONE1"])}
    got = e2e_client.post("/api/planner/hindsight", json=body)
    assert got.status_code == 503
    assert "GONE1" in got.json()["detail"]


def test_no_stock_of_the_list_has_prices(e2e_client: TestClient, asked: list[str]) -> None:
    body = {**PLAN, "assets": listed([f"GONE{k}" for k in range(TYPED + 1)])}
    got = e2e_client.post("/api/planner/hindsight", json=body)
    assert got.status_code == 422
    assert got.json()["detail"] == "No stock of the list has prices"


def test_the_weight_of_a_stock_left_out_stays_in_cash(
    e2e_client: TestClient, asked: list[str]
) -> None:
    names = [*STOCKS, "GONE1"]
    shares = [{"symbol": s, "weight_pct": 1} for s in STOCKS] + [
        {"symbol": "GONE1", "weight_pct": 35}
    ]
    got = run(e2e_client, names, limits={"split": "fixed", "shares": shares})
    weights = {w["name"]: w["share"] for w in got["weights"]}
    assert weights["Cash"] == pytest.approx(0.35)
    assert "GONE1" not in weights
    assert len(weights) == len(STOCKS) + 1


def test_the_other_periods_count_the_stocks_that_run(
    e2e_client: TestClient, asked: list[str]
) -> None:
    body = {**PLAN, "assets": listed([*STOCKS, "GONE1"]), "of": "map"}
    got = e2e_client.post("/api/planner/hindsight/periods", json=body)
    assert got.status_code == 200, got.text
    assert got.json()["stocks"] == len(STOCKS)


def test_how_many_there_may_be(e2e_client: TestClient) -> None:
    """Both indexes together fit, and one more than the most does not."""
    body = {**PLAN, "assets": listed([f"A{k}" for k in range(MOST_STOCKS + 1)])}
    assert e2e_client.post("/api/planner/hindsight", json=body).status_code == 422
    research = ResearchUniverse.load(
        REPO_ROOT / "backend/config/research",
        Universe.load(REPO_ROOT / "backend/config/universe.toml"),
    )
    both = {s.symbol for s in (*research.today(), *research.nasdaq)}
    assert TYPED < len(both) <= MOST_STOCKS


def test_an_account_of_a_whole_index_is_slow() -> None:
    plan, _ = sparse(0, Rhythm(6, 1))
    assert not heavy(plan)
    assert heavy(replace(plan, assets=[*plan.assets] * TYPED))
