"""DEF9 (ADR 0137): Settings > Equity fills what an Equity request leaves out (the worlds, the
seed, the block and the assumed CPI), every run answers with the values it used, a value out of
range is refused, and a saved version-3 document from before DEF9 reads today's defaults."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.equity_plan import EquityPlanRequest, salary_of
from app.models import equity as eq
from app.models.layouts import EquityCompareSettings, EquitySweepSettings, SweepAxisSettings
from app.models.planner import BLOCK_MONTHS, WORLDS, WORLDS_SEED
from app.models.settings import SCHEMA_VERSION, AppSettings
from app.planner.equity_rules import CAPITAL_RATE, TOP_RATE
from app.planner.income_tax import assumed_index
from tests.api.test_equity_defaults import MARKET, PLANS

#: Not one of them a default.
WORLDS_MINE: dict[str, Any] = {"runs": 20, "seed": 7, "block_months": 6}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _save(client: TestClient, **equity: Any) -> Any:
    got = client.get("/api/settings").json()
    settings = got["settings"]
    settings["equity"] = {**settings["equity"], **equity}
    return client.put("/api/settings", json={"revision": got["revision"], "settings": settings})


def _post(client: TestClient, path: str, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_worlds_take_what_they_leave_out_from_settings(client: TestClient) -> None:
    worlds = {**AppSettings().equity.worlds.model_dump(), **WORLDS_MINE}
    assert _save(client, worlds=worlds, assumed_cpi_pct=3.0).status_code == 200
    out = _post(client, "equity-worlds", PLANS)
    assert out["count"] == 20
    assert out["used"] == {**WORLDS_MINE, "assumed_cpi_pct": None}


def test_a_request_keeps_the_values_it_names(client: TestClient) -> None:
    worlds = {**AppSettings().equity.worlds.model_dump(), **WORLDS_MINE}
    assert _save(client, worlds=worlds, assumed_cpi_pct=3.0).status_code == 200
    body = {**PLANS, "runs": 15, "seed": 3, "block_months": 24, "assumed_cpi_pct": 1}
    out = _post(client, "equity-worlds", body)
    assert out["count"] == 15
    assert out["used"] == {"runs": 15, "seed": 3, "block_months": 24, "assumed_cpi_pct": None}


def test_with_no_settings_a_run_uses_the_values_before_def9(client: TestClient) -> None:
    used = _post(client, "equity-worlds", {**PLANS, "mode": "history", "years": 3})["used"]
    assert used == {
        "runs": WORLDS, "seed": WORLDS_SEED, "block_months": BLOCK_MONTHS, "assumed_cpi_pct": None
    }  # fmt: skip
    assert _post(client, "equity-plan", PLANS)["used"] == {
        "assumed_cpi_pct": 2.0, "runs": None, "seed": None, "block_months": None
    }  # fmt: skip
    assert _post(client, "income-tax", {"salary": 1, "year": 2031})["assumed_cpi_pct"] == 2.0


def test_the_assumed_cpi_moves_a_new_plan_and_the_tax_table(client: TestClient) -> None:
    table = {"salary": 500_000, "year": 2031}
    before_plan, before_table = (
        _post(client, "equity-plan", PLANS),
        _post(client, "income-tax", table),
    )
    assert _save(client, assumed_cpi_pct=5.0).status_code == 200
    plan, tax = _post(client, "equity-plan", PLANS), _post(client, "income-tax", table)
    assert plan["used"]["assumed_cpi_pct"] == tax["assumed_cpi_pct"] == 5.0
    # Higher brackets after 2027: less tax on the same salary. The plans' history ends before
    # 2028, so their tax does not move (``test_a_plan_s_later_years_move``).
    assert tax["income"] < before_table["income"]
    assert plan["summary"] == before_plan["summary"]
    # A request that names its CPI does not move with Settings.
    named = _post(client, "income-tax", {**table, "assumed_cpi_pct": 2})
    assert named["income"] == before_table["income"]


def test_a_known_year_does_not_move_with_the_assumed_cpi(client: TestClient) -> None:
    table = {"salary": 500_000, "year": 2026}
    before = _post(client, "income-tax", table)
    assert _save(client, assumed_cpi_pct=9.0).status_code == 200
    assert _post(client, "income-tax", table)["income"] == before["income"]


def test_a_market_plan_s_equity_does_not_read_settings(client: TestClient) -> None:
    """The Market plan's request carries the Equity tab's CPI; left out, the app's 2 %."""
    before = _post(client, "market", MARKET)
    assert _save(client, assumed_cpi_pct=9.0).status_code == 200
    after = _post(client, "market", MARKET)
    assert after["equity_deposits"] == before["equity_deposits"]


def test_the_sweep_s_range_is_its_months_back(client: TestClient) -> None:
    def first(months: int) -> int:
        sweep = {"months_back": months}
        return _post(client, "equity-sweep", {"symbol": "AAPL", "sweep": sweep})["t0"][0]

    assert first(24) > first(60)


@pytest.mark.parametrize(
    "bad",
    [
        {"growth_pct": 101},
        {"points": 21},
        {"index_symbol": ""},
        {"start_years_back": 26},
        {"start_month": 13},
        {"espp": {"contribution_pct": 51}},
        {"espp": {"offering_months": 28}},
        {"espp": {"track": "3j"}},
        {"rsu": {"grant": 0}},
        {"rsu": {"vest_every": 2}},
        {"rsu": {"cliff_months": 25}},
        {"worlds": {"runs": 9}},
        {"worlds": {"runs": 10_001}},
        {"worlds": {"seed": 2**31}},
        {"worlds": {"block_months": 121}},
        {"worlds": {"years": 41}},
        {"worlds": {"sd_pct": 201}},
        {"assumed_cpi_pct": 10.5},
        {"compare": {"lookback_months": 61}},
        {"compare": {"capital_rate_pct": 100}},
        {"sweep": {"months_back": 11}},
        {"sweep": {"holding_months": 121}},
        {"sweep": {"metric": "best"}},
        {"concentration_pct": 0.5},
        {"values": "both"},
        {"open_view": "home"},
    ],
)
def test_out_of_range_equity_settings_are_refused(client: TestClient, bad: dict[str, Any]) -> None:
    assert _save(client, **bad).status_code == 422


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("equity-worlds", {**PLANS, "runs": 10_001}),
        ("equity-worlds", {**PLANS, "block_months": 121}),
        ("equity-plan", {**PLANS, "assumed_cpi_pct": 11}),
        ("equity-plan", {**PLANS, "salary": eq.SALARY_MAX + 1}),
        ("income-tax", {"salary": 1, "year": 2031, "assumed_cpi_pct": -1}),
        ("equity-sweep", {"symbol": "AAPL", "sweep": {"months_back": 241}}),
    ],
)
def test_out_of_range_request_values_are_refused(
    client: TestClient, path: str, body: dict[str, Any]
) -> None:
    assert client.post(f"/api/planner/{path}", json=body).status_code == 422


def test_the_largest_salary_is_planned(client: TestClient) -> None:
    _post(client, "equity-plan", {**PLANS, "salary": eq.SALARY_MAX})


def test_a_version_3_document_from_before_def9_reads_todays_defaults(client: TestClient) -> None:
    """No migration: the section DEF9 adds reads today's values."""
    assert SCHEMA_VERSION == 7  # v4 moved a blue accent, v5 a rate of 0, v6 a start tab, v7 inbox
    saved = {"planner": {"seed": 4}, "appearance": {"density": "comfortable"}}
    response = client.put("/api/settings", json={"revision": 0, "settings": saved})
    assert response.status_code == 200, response.text
    got = client.get("/api/settings").json()["settings"]
    assert got["equity"] == AppSettings().model_dump(mode="json")["equity"]
    assert got["planner"]["seed"] == 4


def test_the_equity_defaults_are_todays() -> None:
    """Every default before DEF9, and the chart's panel and sweep on the same values."""
    e = AppSettings().equity
    assert (e.growth_pct, e.points, e.insurance, e.index_symbol) == (0, 2.25, True, "SPY")
    assert (e.start_years_back, e.start_month) == (5, 1)
    espp = e.espp
    assert (espp.contribution_pct, espp.discount_pct, espp.offering_months, espp.limit) == (
        15, 15, 6, True
    )  # fmt: skip
    assert (espp.leftover, espp.track, espp.period_start, espp.sale, espp.hold_years) == (
        "carry", "102", "purchase", "capital", 3
    )  # fmt: skip
    rsu = e.rsu
    assert (rsu.grant, rsu.grant_in, rsu.grants, rsu.vest_years, rsu.cliff_months) == (
        10_000, "value", 5, 4, 12
    )  # fmt: skip
    assert (rsu.vest_every, rsu.sale, rsu.hold_years) == (3, "capital", 3)
    w = e.worlds
    assert (w.mode, w.method, w.runs, w.seed, w.block_months, w.years) == (
        "simulate", "bootstrap", 1_000, 1, 12, 10
    )  # fmt: skip
    assert (w.estimate, w.mean_pct, w.sd_pct) == (True, 7, 30)
    assert e.assumed_cpi_pct == 2
    assert (e.add_to_market, e.concentration_pct, e.values, e.open_view) == (
        False, 10, "real", "espp"
    )  # fmt: skip
    c, panel = e.compare, EquityCompareSettings()
    assert (c.discount_pct, c.lookback_months) == (panel.discount, panel.lookback_months) == (15, 6)
    assert c.capital_rate_pct / 100 == panel.capital_rate == CAPITAL_RATE == 0.25
    assert c.marginal_rate_pct / 100 == panel.marginal_rate == TOP_RATE == 0.47
    assert (c.start, c.amount, c.unit, c.net) == (panel.start, panel.amount, panel.unit, panel.net)
    assert (c.start, c.amount, c.unit, c.net) == ("purchase", 10_000, "percent", True)
    s, sweep = e.sweep, EquitySweepSettings()
    assert (s.months_back, s.step, s.holding_months, s.metric) == (
        sweep.months_back, SweepAxisSettings().step, sweep.holding_months, sweep.metric
    )  # fmt: skip
    assert (s.months_back, s.step, s.holding_months, s.metric) == (60, 5, 24, "espp_vs_regular")


def test_a_plan_s_later_years_move_with_its_assumed_cpi() -> None:
    """The salary's index after the known years is the request's CPI, else the app's 2 %."""
    body = EquityPlanRequest.model_validate(PLANS)
    assert salary_of(body).index(2030) == assumed_index(2030) == 1.02**4
    five = salary_of(body.model_copy(update={"assumed_cpi_pct": 5.0}))
    assert five.index(2030) == pytest.approx(1.05**4, rel=1e-12)


@pytest.mark.parametrize("mode", [{}, {"mode": "history", "years": 3}])
def test_the_worlds_move_by_their_own_cpi_not_the_assumed_one(
    client: TestClient, mode: dict[str, Any]
) -> None:
    """Each world's CPI moves its tax tables, so the assumed CPI changes no world and is not
    reported as used (review of DEF9)."""

    def run(cpi: float) -> dict[str, Any]:
        out = _post(client, "equity-worlds", {**PLANS, **mode, "runs": 20, "assumed_cpi_pct": cpi})
        assert out.pop("used")["assumed_cpi_pct"] is None
        out.pop("seconds")
        return out

    assert run(0) == run(8)
