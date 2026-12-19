"""ES3's and ES4's ``/api/planner/equity-plan``: the lots priced off the stock's split-adjusted
closes, the summary, the years and every sale rule agreeing with each other, a shekel stock with
no limit or rate, the switches, the RSU's grants and vests, both plans taxed together, and the
422s."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.deps import get_macro_service
from app.macro.series import MacroSeries
from app.macro.service import MacroService
from app.models.bars import date_to_ts

BODY: dict[str, Any] = {"salary": 40_000, "year": 2026, "growth_pct": 3}


def post(client: TestClient, status: int = 200, **espp: Any) -> dict[str, Any]:
    top = ("salary", "insurance", "index_symbol", "growth_pct")
    extra = {k: espp.pop(k) for k in top if k in espp}
    plan = {"symbol": "AAPL", "start": "2021-01-01", **espp}
    response = client.post("/api/planner/equity-plan", json={**BODY, **extra, "espp": plan})
    assert response.status_code == status, response.text
    return response.json()


def closes(client: TestClient, symbol: str) -> dict[int, float]:
    params = {"symbol": symbol, "adjusted": "false", "start": "2020-01-01", "limit": 50_000}
    bars = client.get("/api/bars", params=params).json()["bars"]
    return {date_to_ts(date.fromisoformat(b["time"])): b["close"] for b in bars}


def on_or_before(close: dict[int, float], t: int) -> float:
    return close[max(k for k in close if k <= t)]


def test_lots_are_priced_off_the_closes(e2e_client: TestClient) -> None:
    out = post(e2e_client)
    close = closes(e2e_client, "AAPL")
    assert len(out["lots"]) == 11  # 1 Jan 2021 to the bars' end (Nov 2026), 6 months each
    for lot in out["lots"]:
        start, bought = on_or_before(close, lot["start"]), close[lot["bought"]]
        assert lot["price_paid"] == pytest.approx(0.85 * min(start, bought), rel=1e-12)
        assert lot["reference"] == pytest.approx(bought, rel=1e-12)
        assert lot["shares"] == int(lot["shares"])  # carry: whole shares
        # Shekels at the purchase day's rate (``rate`` is the sale day's).
        assert 2.5 < lot["spent"] / (lot["shares"] * lot["price_paid"]) < 5.0
        assert lot["tax"] == pytest.approx(
            lot["income"] + lot["surtax"] + lot["insurance"] + lot["capital_tax"], rel=1e-12
        )
        assert lot["net"] == pytest.approx(lot["proceeds"] - lot["tax"], rel=1e-12)
        # The default rule sells at the end of the 24 months, the next trading day.
        if lot["sold"]:
            assert lot["sale"] >= lot["capital_from"]
            assert lot["sale"] - lot["capital_from"] < 5 * 86_400
    assert out["verified"] is False
    assert any("Dividends" in w for w in out["assumptions"])
    # The offering's own start date (1 January, 1 July), not the bar before it.
    starts = {datetime.fromtimestamp(lot["start"], UTC).date() for lot in out["lots"]}
    assert {(d.month, d.day) for d in starts} == {(1, 1), (7, 1)}
    assert out["hold_years"] == 3
    assert not any("dollar rate ends" in w for w in out["warnings"])


def test_summary_years_rules_and_curve_agree(e2e_client: TestClient) -> None:
    out = post(e2e_client)
    s, lots, years = out["summary"], out["lots"], out["years"]
    assert s["contributed"] == pytest.approx(sum(y["contributed"] for y in years), rel=1e-12)
    assert s["refunded"] == pytest.approx(sum(y["refunded"] for y in years), rel=1e-12)
    assert s["contributed"] == pytest.approx(s["spent"] + s["refunded"], rel=1e-9)
    assert s["net"] == pytest.approx(sum(lot["net"] for lot in lots) + s["refunded"], rel=1e-12)
    unsold = [lot for lot in lots if not lot["sold"]]
    assert s["unsold_tax"] == pytest.approx(sum(lot["tax"] for lot in unsold), rel=1e-12)
    # The years hold the sold lots' tax; the unsold ones' is a layer on the last year.
    assert s["tax"] == pytest.approx(sum(y["tax"] for y in years) + s["unsold_tax"], rel=1e-9)
    assert [r["sale"] for r in out["rules"]] == ["quick", "capital", "hold", "keep"]
    chosen = out["rules"][1]
    assert (chosen["net"], chosen["tax"]) == (s["net"], s["tax"])
    assert out["curve"]["plan"][-1] == pytest.approx(s["net"], rel=1e-9)
    assert out["curve"]["contributed"][-1] == pytest.approx(s["contributed"], rel=1e-9)
    assert s["index_gain"] == pytest.approx(s["index_net"] - s["contributed"], rel=1e-12)
    last = datetime.fromtimestamp(out["last"], UTC).year
    assert [y["year"] for y in years] == list(range(2021, last + 1))


def test_the_limit_cuts_a_high_salary(e2e_client: TestClient) -> None:
    out = post(e2e_client, salary=400_000)
    close = closes(e2e_client, "AAPL")
    used: dict[int, float] = {}
    for lot in out["lots"]:
        y = datetime.fromtimestamp(lot["bought"], UTC).year
        used[y] = used.get(y, 0.0) + lot["shares"] * on_or_before(close, lot["start"])
    assert max(used.values()) <= 25_000
    assert max(used.values()) > 20_000
    free = post(e2e_client, salary=400_000, limit=False)
    assert free["summary"]["shares"] > out["summary"]["shares"]


def test_a_shekel_stock_has_no_limit_and_no_rate(e2e_client: TestClient) -> None:
    out = post(e2e_client, symbol="TEVA.TA")
    assert out["lots"][0]["currency"] == "ILS"
    assert all(lot["rate"] == 1.0 for lot in out["lots"])
    assert any("$25,000" in w for w in out["assumptions"])


def test_switches(e2e_client: TestClient) -> None:
    off = post(e2e_client, insurance=False)
    assert all(lot["insurance"] == 0.0 for lot in off["lots"])
    assert off["summary"]["net"] > post(e2e_client)["summary"]["net"]
    three = post(e2e_client, track="3i")
    assert all(lot["capital_from"] == lot["bought"] for lot in three["lots"])
    quick = post(e2e_client, sale="quick")
    assert all(lot["sale"] == lot["bought"] for lot in quick["lots"])
    assert post(e2e_client, sale="keep")["summary"]["proceeds"] == 0.0
    assert post(e2e_client, index_symbol="MSFT")["index_symbol"] == "MSFT"


@pytest.mark.parametrize(
    "bad",
    [{"contribution": 60}, {"discount": -1}, {"lookback_months": 0}, {"hold_years": 0},
     {"leftover": "keep"}, {"track": "103"}, {"sale": "never"}, {"start": "1989-12-31"}],
)  # fmt: skip
def test_bad_fields_are_422(e2e_client: TestClient, bad: dict[str, Any]) -> None:
    post(e2e_client, status=422, **bad)


def test_a_symbol_with_no_bars_is_an_error(e2e_client: TestClient) -> None:
    response = e2e_client.post(
        "/api/planner/equity-plan",
        json={**BODY, "espp": {"symbol": "ZZZZ", "start": "2021-01-01"}},
    )
    assert response.status_code == 404, response.text
    assert response.json()["title"] == "Not Found"


def test_each_month_is_in_its_own_year(e2e_client: TestClient) -> None:
    out = post(e2e_client, growth_pct=0)
    years = {y["year"]: y for y in out["years"]}
    # 15% of 40,000 a month: twelve months in a full year, December's included.
    assert years[2022]["contributed"] == pytest.approx(12 * 0.15 * 40_000, rel=1e-12)
    assert years[2021]["contributed"] == pytest.approx(12 * 0.15 * 40_000, rel=1e-12)


def test_the_bars_before_the_dollar_rate_are_left_out(e2e_client: TestClient) -> None:
    # The Bank of Israel's rate in the e2e data starts on 2 January 2015: the offerings from
    # January 2010 to January 2015 (11, the last one's first day a bar before it) are left out.
    out = post(e2e_client, start="2010-01-01")
    assert out["skipped"] == 11
    assert any("shekel rate: left out" in w for w in out["warnings"])
    assert min(lot["bought"] for lot in out["lots"]) >= date_to_ts(date(2015, 1, 1))


def test_a_rate_that_ends_early_is_said(e2e_client: TestClient) -> None:
    """A Bank of Israel series that stopped (a failed refresh, an old snapshot) is not carried
    forward in silence, and the cache's own warning is passed on."""
    app: FastAPI = e2e_client.app  # pyright: ignore[reportAssignmentType]
    real: MacroService = app.state.macro_service
    cached = real.get("usd_ils_boi")
    cut = cached.data.days < date_to_ts(date(2025, 1, 1)) // 86_400
    short = replace(
        cached,
        data=MacroSeries(cached.data.days[cut], cached.data.values[cut]),
        warnings=("Serving cached data; refresh failed",),
    )

    class Stale:
        def get(self, series: str) -> Any:
            return short if series == "usd_ils_boi" else real.get(series)

    app.dependency_overrides[get_macro_service] = Stale
    try:
        out = post(e2e_client)
    finally:
        app.dependency_overrides.clear()
    assert "Serving cached data; refresh failed" in out["warnings"]
    assert any("The dollar rate ends on 2024-12-31" in w for w in out["warnings"])


RSU: dict[str, Any] = {"symbol": "AAPL", "start": "2021-03-10"}


def post_plans(client: TestClient, status: int = 200, **plans: Any) -> dict[str, Any]:
    response = client.post("/api/planner/equity-plan", json={**BODY, **plans})
    assert response.status_code == status, response.text
    return response.json()


def test_the_rsu_alone(e2e_client: TestClient) -> None:
    out = post_plans(e2e_client, rsu=RSU)
    close = closes(e2e_client, "AAPL")
    days = sorted(close)
    lots = out["lots"]
    assert {lot["kind"] for lot in lots} == {"rsu"}
    grants = sorted({lot["start"] for lot in lots})
    # Five grants a year apart from 10 Mar 2021; the bars end in Nov 2026.
    assert [datetime.fromtimestamp(g, UTC).date().isoformat() for g in grants] == [
        f"{y}-03-10" for y in range(2021, 2026)
    ]
    for lot in lots:
        before = [close[d] for d in days if d < lot["start"]][-30:]
        assert lot["reference"] == pytest.approx(sum(before) / 30, rel=1e-12)
        assert lot["price_paid"] == 0.0
        assert lot["spent"] == 0.0
        assert lot["bought"] > lot["start"]
        assert lot["capital_from"] == date_to_ts(
            datetime.fromtimestamp(lot["start"], UTC).date().replace(
                year=datetime.fromtimestamp(lot["start"], UTC).year + 2
            )
        )  # fmt: skip
        assert lot["index_net"] > 0.0
    # A $10,000 grant at each value; what vests after the last bar is counted apart.
    s = out["summary"]
    granted = sum(10_000.0 / r for r in {lot["start"]: lot["reference"] for lot in lots}.values())
    assert s["shares"] + s["unvested"] == pytest.approx(granted, rel=1e-9)
    assert s["unvested"] > 0.0
    assert s["contributed"] == 0.0
    assert s["apart_tax"] is None
    assert out["curve"]["plan"][-1] == pytest.approx(s["net"], rel=1e-9)
    # The curve's index leg puts in each lot's at-vest net, as the lot table does at the end.
    assert out["curve"]["index"][-1] == pytest.approx(s["index_net"], rel=1e-9)
    assert [lot["bought"] for lot in lots] == sorted(lot["bought"] for lot in lots)
    assert [r["chosen"] for r in out["rules"]] == [False, True, False, False]


def test_the_rsu_s_schedule_and_grant_in_shares(e2e_client: TestClient) -> None:
    rsu = {**RSU, "grant": 120, "grant_in": "shares", "grants": 1, "vest_years": 1,
           "cliff_months": 0, "vest_every": 1}  # fmt: skip
    lots = post_plans(e2e_client, rsu=rsu)["lots"]
    assert len(lots) == 12
    assert all(lot["shares"] == pytest.approx(10.0) for lot in lots)


def test_both_plans_together_on_two_stocks(e2e_client: TestClient) -> None:
    espp = {"symbol": "AAPL", "start": "2021-01-01"}
    rsu = {**RSU, "symbol": "TEVA.TA", "sale": "quick", "hold_years": 2}
    both = post_plans(e2e_client, espp=espp, rsu=rsu)
    alone_e = post_plans(e2e_client, espp=espp)
    alone_r = post_plans(e2e_client, rsu=rsu)
    s = both["summary"]
    assert {(lot["kind"], lot["currency"]) for lot in both["lots"]} == {
        ("espp", "USD"), ("rsu", "ILS")
    }  # fmt: skip
    assert len(both["lots"]) == len(alone_e["lots"]) + len(alone_r["lots"])
    # Taxed apart, each plan's tax is its own run's; together the year's work income adds up.
    assert s["apart_tax"] == pytest.approx(
        alone_e["summary"]["tax"] + alone_r["summary"]["tax"], rel=1e-9
    )
    assert s["tax"] > s["apart_tax"]
    assert s["shares"] is None  # AAPL and TEVA.TA shares do not add up
    assert s["net"] == pytest.approx(
        alone_e["summary"]["net"] + alone_r["summary"]["net"] - (s["tax"] - s["apart_tax"]),
        rel=1e-9,
    )
    assert s["tax"] == pytest.approx(
        sum(y["tax"] for y in both["years"]) + s["unsold_tax"], rel=1e-9
    )
    assert both["curve"]["plan"][-1] == pytest.approx(s["net"], rel=1e-9)
    # The plans sell by different rules and hold for different years: no rule is everyone's.
    assert not any(r["chosen"] for r in both["rules"])
    assert both["hold_years"] is None


@pytest.mark.parametrize(
    "plans",
    [
        {},
        {"rsu": {**RSU, "vest_every": 2}},
        {"rsu": {**RSU, "cliff_months": 25}},
        {"rsu": {**RSU, "grant": 0}},
        {"rsu": {**RSU, "grants": 21}},
        {"rsu": {**RSU, "grant_in": "options"}},
    ],
)  # fmt: skip
def test_bad_rsu_fields_are_422(e2e_client: TestClient, plans: dict[str, Any]) -> None:
    post_plans(e2e_client, 422, **plans)
