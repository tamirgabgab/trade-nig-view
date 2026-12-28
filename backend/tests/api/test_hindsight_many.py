"""A whole index in the Hindsight plan (ADR 0287): a stock with no prices, or with a hole in them,
is left out and said, and the run is the one of the rest; what cannot be read now is refused."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import hindsight
from app.api.hindsight import MOST_STOCKS, NAMED
from app.config import REPO_ROOT
from app.data.bar_service import BarService, CachedBars
from app.data.research import ResearchUniverse
from app.data.universe import Universe
from app.errors import DataUnavailableError, NoDataError
from app.hindsight import table
from app.hindsight.compare import heavy
from app.hindsight.search import MANY_STOCKS
from app.hindsight.spec import Rhythm
from app.planner.data import AssetRequest, LoadedAsset, load_asset
from app.planner.deposits import day_number
from tests.unit.hindsight.test_known import sparse

PLAN: dict[str, Any] = {
    "deposits": [{"date": "2021-03-01", "amount": 50_000}],
    "recurring": [{"start": "2021-06-01", "amount": 1000, "every": 6}],
    "buy": {"every_months": 6},
    "switch": {"every_months": 6},
}
STOCKS = [f"S{k}" for k in range(MANY_STOCKS + 5)]
LATE = STOCKS[: NAMED + 1]
HOLES = {"HOLE": date(2025, 3, 3), "EARLY": date(2019, 6, 3), "ROUND": date(2021, 2, 25)}


def listed(symbols: list[str]) -> list[dict[str, str]]:
    return [{"symbol": s} for s in symbols]


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Invented stocks made of the E2E data's AAPL. GONE*: nobody has prices of it. DOWN*: the
    provider failed. OLD*: its refresh failed, and it has the bars of three weeks ago. HOLE*: two
    weeks with no bars, in 2025; EARLY*: in 2019; ROUND*: around the first deposit. What was asked
    for, in order."""
    seen: list[str] = []

    def invented(
        service: Any, universe: Any, request: AssetRequest, fx: Any, after: int | None = None
    ) -> LoadedAsset:
        name = request.symbol
        if name == "SPY":
            return load_asset(service, universe, request, fx, after)
        assert after is not None  # an index is not read again on each run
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
        for kind, day in HOLES.items():
            if name.startswith(kind):
                keep[(a.days >= day_number(day)) & (a.days < day_number(day) + 14)] = False
        if name.startswith("OLD"):
            keep[-15:] = False
        cut = {k: getattr(a, k)[keep] for k in ("days", "open", "high", "low", "factor", "fx")}
        data = replace(a, symbol=name, close=(a.close * path)[keep], **cut)
        info = got.info.model_copy(update={"symbol": name})
        return replace(got, info=info, data=data, stale=name.startswith("OLD"))

    monkeypatch.setattr(hindsight, "load_asset", invented)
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
    whole = run(e2e_client, ["GONE1", *STOCKS, "HOLE1", "GONE2", "ROUND1"])
    rest = run(e2e_client, STOCKS)
    assert whole["route"] == rest["route"]
    assert whole["even"] == rest["even"]
    assert whole["actions"] == rest["actions"]
    said = set(whole["warnings"]) - set(rest["warnings"])
    assert said == {
        "Left out, no prices: GONE1, GONE2",
        "Left out, a week or more without prices: HOLE1, ROUND1",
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
    names = ["DOWN1", *STOCKS, "OLD1", "DOWN2"]
    got = e2e_client.post("/api/planner/hindsight", json={**PLAN, "assets": listed(names)})
    assert got.status_code == 503
    # Old bars would read as a stock that stopped trading.
    assert "3 of the 68 stocks could not be read now (DOWN1, DOWN2, OLD1)" in got.json()["detail"]
    assert asked == names


def test_a_typed_list_refuses_a_stock_with_no_prices(e2e_client: TestClient) -> None:
    body = {**PLAN, "assets": listed(["AAPL", "GONE1"])}
    got = e2e_client.post("/api/planner/hindsight", json=body)
    assert got.status_code == 503
    assert "GONE1" in got.json()["detail"]


def test_no_stock_of_the_list_has_prices(e2e_client: TestClient, asked: list[str]) -> None:
    body = {**PLAN, "assets": listed([f"GONE{k}" for k in range(MANY_STOCKS + 1)])}
    got = e2e_client.post("/api/planner/hindsight", json=body)
    assert got.status_code == 422
    assert got.json()["detail"] == "No stock of the list has prices"


def test_a_stock_kept_from_2016_on_is_read_from_its_first_year(e2e_client: TestClient) -> None:
    """The research universe keeps its members' bars from 2016 (ADR 0148): a plan that starts
    before must not read that as the stock's first day. And it is read once."""
    service = cast("FastAPI", e2e_client.app).state.bar_service
    info = service.resolve("AAPL")
    kept = int(service.research_daily(info, date(2023, 1, 1)).frame.time[0])
    assert kept >= 86_400 * day_number(date(2023, 1, 1))
    got = e2e_client.post("/api/planner/hindsight", json={**PLAN, "assets": listed(["AAPL"])})
    assert got.status_code == 200, got.text
    assert not [w for w in got.json()["warnings"] if "joins on" in w]
    assert service.daily(info).frame.time[0] < kept


def test_a_stock_that_yahoo_no_longer_lists_stopped_trading(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The research universe keeps such a member's bars from Alpaca, and nobody has newer ones: it
    is sold on its last day, and does not stop a whole index from running."""
    service = cast("BarService", cast("FastAPI", e2e_client.app).state.bar_service)
    frame = service.daily(service.resolve("AAPL")).frame
    kept = frame.take(frame.time <= 86_400 * day_number(date(2024, 6, 28)))

    read = service.research_daily

    def research(info: Any, *args: Any, **more: Any) -> CachedBars:
        if info.symbol != "AAPL":
            return read(info, *args, **more)
        return CachedBars(kept, "alpaca", stale=True, fetched_at=0.0)

    monkeypatch.setattr(service, "research_daily", research)
    # Such a list asks who is behind the others: this one is not "could not be read now".
    monkeypatch.setattr(hindsight, "MANY_STOCKS", 0)
    got = run(e2e_client, ["AAPL", "SPY"], end="2025-06-30")
    assert "AAPL has no prices after 2024-06-28: it is sold by then" in got["warnings"]
    sold = {a["date"] for a in got["actions"] if a["kind"] == "sell" and "AAPL" in a["symbols"]}
    assert max(sold) == "2024-06-28"


@pytest.mark.parametrize("split", ["range", "fixed", "best"])
def test_no_weights_for_a_whole_index(e2e_client: TestClient, asked: list[str], split: str) -> None:
    body = {**PLAN, "assets": listed(STOCKS), "limits": {"split": split, "most_pct": 5}}
    got = e2e_client.post("/api/planner/hindsight", json=body)
    assert got.status_code == 422
    assert "Weights are for at most 60 stocks" in got.json()["detail"]


def test_each_other_period_leaves_out_its_own_holes(
    e2e_client: TestClient, asked: list[str]
) -> None:
    """A hole before the plan's own days is one of the periods that start earlier alone."""

    def cells(names: list[str]) -> dict[str, Any]:
        body = {**PLAN, "assets": listed(names), "of": "map", "end": "2023-03-01"}
        got = e2e_client.post("/api/planner/hindsight/periods", json=body)
        assert got.status_code == 200, got.text
        return got.json()

    got, rest = cells([*STOCKS, "GONE1", "EARLY1"]), cells(STOCKS)
    assert got["stocks"] == len(STOCKS) + 1
    pairs = [
        (x, y) for x, y in zip(got["periods"], rest["periods"], strict=True)
        if x["start"] < "2019-06-01" and x["end"] > "2019-07-01"
    ]  # fmt: skip
    assert pairs
    assert all(x == y for x, y in pairs)
    # In a period after it the stock is there.
    assert any(x["trading"] == y["trading"] + 1
               for x, y in zip(got["periods"], rest["periods"], strict=True))  # fmt: skip


def test_how_many_there_may_be(e2e_client: TestClient) -> None:
    """Both indexes together fit, and one more than the most does not."""
    body = {**PLAN, "assets": listed([f"A{k}" for k in range(MOST_STOCKS + 1)])}
    assert e2e_client.post("/api/planner/hindsight", json=body).status_code == 422
    research = ResearchUniverse.load(
        REPO_ROOT / "backend/config/research",
        Universe.load(REPO_ROOT / "backend/config/universe.toml"),
    )
    both = {s.symbol for s in (*research.today(), *research.nasdaq)}
    assert MANY_STOCKS < len(both) <= MOST_STOCKS


def test_more_legs_than_the_memory_holds_are_refused(
    e2e_client: TestClient, asked: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    body = {**PLAN, "assets": listed(STOCKS), "limits": {"switches": 2}}
    assert e2e_client.post("/api/planner/hindsight", json=body).status_code == 200
    monkeypatch.setattr(table, "MOST_LEGS", 1000)
    got = e2e_client.post("/api/planner/hindsight", json=body)
    assert got.status_code == 422
    assert "Too many decisions for 65 stocks" in got.json()["detail"]


def test_an_account_of_a_whole_index_is_slow() -> None:
    plan, _ = sparse(0, Rhythm(6, 1))
    assert not heavy(plan)
    assert heavy(replace(plan, assets=[*plan.assets] * MANY_STOCKS))
