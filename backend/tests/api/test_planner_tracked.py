"""``/api/planner/tracked`` (TY10): a Simulate plan saved with its fan, the balances put down month
by month, and the plan again from today, on the synthetic e2e data (AAPL's bars from 2001-12-24 to
2026-11-20; the CPI from 1994-01 to 2026-08)."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.planner import filled
from app.api.tracked import _linked  # pyright: ignore[reportPrivateUsage]
from app.api.withdraw_study import WithdrawSimulateRequest, simulated
from app.planner.data import MacroMemo
from app.planner.market import TaxBase
from app.planner.withdraw import Grid
from app.storage.documents import DocumentStore
from tests.api.test_planner_withdraw_study import HOME, MIX

URL = "/api/planner/tracked"
PLAN: dict[str, Any] = {**MIX, "runs": 40}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def track(client: TestClient, name: str = "Mine", **changes: Any) -> dict[str, Any]:
    response = client.post(f"{URL}/{name}", json={"plan": {**PLAN, **changes}})
    assert response.status_code == 201, response.text
    return response.json()


def put(client: TestClient, name: str, month: int, balance: float, revision: int) -> Any:
    return client.put(
        f"{URL}/{name}/balances/{month}", json={"revision": revision, "balance": balance}
    )


def today(client: TestClient, name: str = "Mine") -> dict[str, Any]:
    response = client.post(f"{URL}/{name}/today")
    assert response.status_code == 200, response.text
    return response.json()


def test_a_tracked_plan_keeps_its_fan_and_its_worlds_share(client: TestClient) -> None:
    saved = track(client)
    simulated = client.post("/api/planner/withdraw/simulate", json=PLAN).json()
    assert saved["survival"] == simulated["bounds"][1]["lasts"]
    assert (saved["start"], saved["months"], saved["entries"]) == ("2010-01-15", 120, 0)
    assert len(saved["days"]) == 121
    assert saved["days"][12] == "2011-01-15"
    bands = saved["bands"]
    assert all(len(bands[b]) == 121 for b in ("p5", "p25", "p50", "p75", "p95"))
    assert bands["p50"][0] == 1_000_000
    assert all(lo <= hi for lo, hi in zip(bands["p5"], bands["p95"], strict=True))
    # Saved as it ran: Settings' seed, block and inflation are in it.
    assert saved["plan"]["seed"] is not None
    assert saved["plan"]["inflation"]["mode"] is not None
    listed = client.get(URL).json()["plans"]
    assert [p["name"] for p in listed] == ["Mine"]
    assert client.post(f"{URL}/Mine", json={"plan": PLAN}).status_code == 409


def test_the_list_is_by_the_save_not_by_the_last_balance(client: TestClient) -> None:
    track(client, "Older")
    store = cast("DocumentStore", client.app.state.tracked_plans)  # type: ignore[attr-defined]
    found = store.get("Older")
    assert found is not None
    early = {**found[1], "saved_at": "2026-01-01T00:00:00+00:00"}
    revision, _ = store.put("Older", found[0], early)
    track(client, "Newer")
    assert put(client, "Older", 12, 1_000_000, revision).status_code == 200
    assert [p["name"] for p in client.get(URL).json()["plans"]] == ["Newer", "Older"]


def test_a_balance_reads_its_percentile_on_the_saved_fan(client: TestClient) -> None:
    saved = track(client)
    median = saved["bands"]["p50"][12]
    response = put(client, "Mine", 12, median, saved["revision"])
    assert response.status_code == 200, response.text
    after = response.json()
    assert after["entries"] == 1
    [entry] = after["balances"]
    assert (entry["month"], entry["day"], entry["source"]) == (12, "2011-01-15", "typed")
    assert entry["percentile"] == pytest.approx(50, abs=0.5)
    # A stale revision, a month past the plan, a negative balance.
    assert put(client, "Mine", 13, 1.0, saved["revision"]).status_code == 409
    assert put(client, "Mine", 121, 1.0, after["revision"]).status_code == 422
    assert put(client, "Mine", 13, -1.0, after["revision"]).status_code == 422
    gone = client.delete(f"{URL}/Mine/balances/12", params={"revision": after["revision"]})
    assert gone.json()["balances"] == []


def test_from_today_with_nothing_put_down_is_the_plan_as_saved(client: TestClient) -> None:
    saved = track(client)
    out = today(client)
    assert (out["month"], out["percentile"], out["rule"]) == (0, None, None)
    assert out["survival_now"] == saved["survival"] == out["survival_then"]
    assert out["months_left"] == 120


def test_a_plan_by_the_law_saved_before_the_purchase_date_runs_from_today(
    client: TestClient,
) -> None:
    # CR4: a plan already tracked has no `bought`; it opens, takes a balance and runs from today.
    saved = track(client, market={**PLAN.get("market", {}), "taxes": {"base": "law"}})
    app: Any = client.app
    store: DocumentStore = app.state.tracked_plans
    found = store.get("Mine")
    assert found is not None
    document = cast("dict[str, Any]", found[1])
    del document["plan"]["bought"]
    revision, _ = store.put("Mine", saved["revision"], document)
    middle = saved["bands"]["p50"][12]
    assert put(client, "Mine", 12, middle, revision).status_code == 200
    out = today(client)
    assert (out["month"], out["survival_then"]) == (12, saved["survival"])
    assert out["percentile"] == pytest.approx(50, abs=0.5)


def test_from_today_after_the_median_path(client: TestClient) -> None:
    saved = track(client)
    revision = saved["revision"]
    for month in (6, 12, 18, 24):
        revision = put(client, "Mine", month, saved["bands"]["p50"][month], revision).json()[
            "revision"
        ]
    out = today(client)
    assert (out["month"], out["day"], out["months_left"]) == (24, "2012-01-15", 96)
    assert out["percentile"] == pytest.approx(50, abs=0.5)
    assert 0 <= out["survival_now"] <= 1
    rule = out["rule"]
    # A fixed 6,000 a month, not indexed: what the rule owes and paid.
    assert rule["due"] == pytest.approx(6_000)
    assert rule["net"] == pytest.approx(6_000)
    assert (rule["rate"], rule["rails"], rule["decides"]) == (None, None, None)
    assert any("assumed kept" in a for a in out["assumptions"])


def test_guardrails_say_their_rate_against_the_rails(client: TestClient) -> None:
    rule = {"kind": "guardrails", "rate": 6, "rail": 20, "step": 10}
    saved = track(client, rule=rule)
    put(client, "Mine", 14, saved["bands"]["p25"][14], saved["revision"])
    said = today(client)["rule"]
    assert said["rails"] == pytest.approx([0.048, 0.072])
    assert said["rate"] > 0
    assert said["decides"] == "2012-02-15"  # month 25


def test_the_cpi_after_its_last_publication_is_said(client: TestClient) -> None:
    saved = track(
        client,
        start="2025-06-15",
        months=60,
        returns={"mode": "assumed", "yearly_pct": 4},
        method="monte_carlo",
        market_sd_pct=10,
    )
    put(client, "Mine", 16, saved["bands"]["p50"][16], saved["revision"])  # 2026-10-15
    out = today(client)
    assert any("published to August 2026" in w for w in out["warnings"])


def test_a_balance_the_market_cannot_make_is_refused(client: TestClient) -> None:
    saved = track(client)
    put(client, "Mine", 1, 1e11, saved["revision"])
    response = client.post(f"{URL}/Mine/today")
    assert response.status_code == 422
    assert "month 1 cannot come from the market" in response.json()["detail"]


@pytest.mark.parametrize(
    ("changes", "words"),
    [
        ({"home": HOME}, "apartment"),
        ({"rule": {"kind": "target", "monthly": True, "most": 9000}}, "every month"),
    ],
)
def test_one_account_only(client: TestClient, changes: dict[str, Any], words: str) -> None:
    response = client.post(f"{URL}/Mine", json={"plan": {**PLAN, **changes}})
    assert response.status_code == 422
    assert words in response.json()["detail"]


def test_a_plan_from_the_market_tab_is_refused(client: TestClient) -> None:
    from tests.api.test_planner_withdraw_plan import PLAN as HANDED  # noqa: PLC0415

    response = client.post(f"{URL}/Mine", json={"plan": {**HANDED, "runs": 40}})
    assert response.status_code == 422
    assert "Market tab" in response.json()["detail"]


def test_a_tracked_plan_is_deleted_by_its_revision(client: TestClient) -> None:
    saved = track(client)
    assert client.delete(f"{URL}/Mine", params={"revision": 9}).status_code == 409
    assert client.delete(f"{URL}/Mine", params={"revision": saved["revision"]}).status_code == 204
    assert client.get(f"{URL}/Mine").status_code == 404
    assert client.post(f"{URL}/Mine/today").status_code == 404


FLAT_CPI = np.ones((2, 4))
RISING = np.array([[1.0, 1.01, 1.02, 1.03]] * 2)


def grid(cpi: Any, *levels: Any) -> Grid:
    level = np.stack([np.broadcast_to(np.asarray(v, dtype=float), cpi.shape) for v in levels], -1)
    return Grid(np.ones_like(level), np.zeros_like(level), level, cpi)


@pytest.mark.parametrize(
    ("cpi", "levels", "base", "linked"),
    [
        # The CPI moving: the worlds tell, whatever the base.
        (RISING, (RISING, 1.0), TaxBase.NOMINAL, [True, False]),
        (RISING, (1.0,), TaxBase.REAL, [False]),
        # Flat at an assumed 0 %: a flat level is linked by the real base or the law's only.
        (FLAT_CPI, (1.0,), TaxBase.NOMINAL, [False]),
        (FLAT_CPI, (1.0,), TaxBase.CURRENCY, [False]),
        (FLAT_CPI, (1.0,), TaxBase.REAL, [True]),
        (FLAT_CPI, (np.array([1.0, 1.1, 0.9, 1.2]), 1.0), TaxBase.LAW, [False, True]),
    ],
)
def test_the_cost_follows_the_actual_cpi_as_in_the_plans_worlds(
    cpi: Any, levels: tuple[Any, ...], base: TaxBase, linked: list[bool]
) -> None:
    assert _linked(grid(cpi, *levels), base).tolist() == linked


@pytest.mark.parametrize(
    ("method", "base", "linked"),
    [
        ("stationary", "law", [False, True]),  # AAPL by the rate, TEVA.TA by the CPI
        ("regimes", "law", [True]),  # the mix as one modelled market
        ("iid", "nominal", [False, False]),
    ],
)
def test_the_tracked_worlds_link_each_asset_of_the_grid(
    client: TestClient, method: str, base: str, linked: list[bool]
) -> None:
    body = {
        **PLAN,
        "method": method,
        "market_sd_pct": 10,
        "market": {
            "assets": [{"symbol": "AAPL", "weight": 2}, {"symbol": "TEVA.TA", "weight": 1}],
            "use_fx": True,
            "taxes": {"base": base},
        },
    }
    app: Any = client.app
    request = filled(WithdrawSimulateRequest.model_validate(body), app.state.live.get().planner)
    made = simulated(
        request,
        app.state.bar_service,
        MacroMemo(app.state.macro_service),
        app.state.universe,
        app.state.live.memory(),
    )
    assert _linked(made.grid, made.account.taxes.base).tolist() == linked
