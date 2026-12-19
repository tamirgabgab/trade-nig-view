"""``/api/planner/withdraw/retire/study`` and ``/simulate`` (M6): the Market tab's deposit years
and the withdrawals on every realization, on the synthetic e2e data (AAPL's bars from 2001-12-24
to 2026-11-20; the CPI from 1994-01 to 2026-08)."""

from __future__ import annotations

import datetime as dt
import re
from statistics import median
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import withdraw_retire
from app.planner.deposits import add_months
from tests.api.test_planner_withdraw_plan import MARKET, PLAN

#: The last month start AAPL's bars cover: history until it, drawn after it.
SPLICE = dt.date(2026, 11, 1)
#: The history the drawn months come from (en dash).
SPAN = "01/2002\u201310/2026"
RETIRE: dict[str, Any] = {**PLAN, "retire": {"birth": "1970-05-01"}}
#: 2,000 a month from 2015 to the switch on 2025-01-15, then five years of withdrawals: the
#: deposit years are history, the withdrawals run past the data.
LATE_MARKET: dict[str, Any] = {
    **MARKET,
    "deposits": [],
    "recurring": [{"start": "2015-03-01", "amount": 2_000, "every_months": 1, "count": 118}],
    "end": "2025-01-15",
}
LATE: dict[str, Any] = {**RETIRE, "start": "2025-01-15", "months": 60, "plan": LATE_MARKET}
#: Both funds at their 2026 presets.
FUNDS: dict[str, Any] = {"vehicles": {}}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def post(client: TestClient, path: str, body: dict[str, Any], **changes: Any) -> Any:
    return client.post(f"/api/planner/withdraw/retire/{path}", json={**body, **changes})


def study(client: TestClient, body: dict[str, Any] = RETIRE, **changes: Any) -> dict[str, Any]:
    response = post(client, "study", body, **changes)
    assert response.status_code == 200, response.text
    return response.json()


def simulate(client: TestClient, body: dict[str, Any] = RETIRE, **changes: Any) -> dict[str, Any]:
    response = post(client, "simulate", body, **{"runs": 20, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def refused(client: TestClient, path: str, body: dict[str, Any], **changes: Any) -> str:
    response = post(client, path, body, **changes)
    assert response.status_code == 422, response.text
    return str(response.json()["detail"])


def market(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/api/planner/market", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def months_of(start: str, months: int) -> list[dt.date]:
    day = dt.date.fromisoformat(start)
    return [add_months(day, k) for k in range(months + 1)]


def shares(body: dict[str, Any], starts: list[str]) -> tuple[list[float], list[float]]:
    """By hand: the share of the realizations that read a drawn month at each checkpoint and at
    each income year's last month (every start here begins before the splice)."""

    def share(month: int) -> float:
        drawn = [months_of(start, month)[-1] > SPLICE for start in starts]
        return sum(drawn) / len(drawn)

    months = body["months"]
    return (
        [share(point["month"]) for point in body["survival"]],
        [share(min(12 * year["year"], months)) for year in body["income"]],
    )


# ---------------------------------------------------------------- windows of history


def test_the_entered_start_is_the_withdrawal_plan_from_the_market_tab(client: TestClient) -> None:
    body = study(client)
    assert (body["method"], body["switch"]) == ("windows", "2010-01-15")
    runs = body["realizations"]
    own = next(r for r in runs if r["start"] == "2010-01-15")
    single = client.post("/api/planner/withdraw", json=PLAN).json()["summary"]
    assert own["left"] == pytest.approx(single["balance"], rel=1e-12)
    assert own["taken_real"] == pytest.approx(single["taken_real"], rel=1e-12)
    assert own["tax"] == pytest.approx(single["tax"], rel=1e-12)
    assert own["depleted_month"] == single["depleted_month"]
    # The switch hands over what the Market tab's plan holds on its end date.
    assert own["switch_value"] == pytest.approx(market(client, MARKET)["summary"]["value"])
    assert own["first_drawn"] is None
    # Every start moves the whole plan: its first deposit from the bars' first month.
    starts = [r["start"] for r in runs]
    assert (starts[0], starts[-1]) == ("2006-11-15", "2031-08-15")
    assert starts == sorted(set(starts))
    assert "no data before" in body["before"]
    assert body["after"].startswith("A plan that starts after 10/2026 has no month of history")
    assert body["bounds"] == []
    # The drawn months add no history: the terms are what the 298 months of it hold.
    assert body["evidence"] == {
        "independent": pytest.approx(298 / 179),
        "history_months": None,
        "term_months": 179,
    }
    assert body["start_worth"] == pytest.approx(median(r["switch_value"] for r in runs))


def test_starts_past_the_data_draw_their_later_months(client: TestClient) -> None:
    body = study(client)
    runs = body["realizations"]
    starts = [r["start"] for r in runs]
    ends = [months_of(start, 120)[-1] for start in starts]
    # A start that ends by the splice is history; one past it is drawn from the splice on.
    assert [r["first_drawn"] for r in runs] == [
        None if end <= SPLICE else SPLICE.isoformat() for end in ends
    ]
    assert [r["drawn_share"] for r in runs] == pytest.approx(
        [sum(day > SPLICE for day in months_of(start, 120)) / 121 for start in starts]
    )
    assert [r["source"] for r in runs] == ["history" if end <= SPLICE else "drawn" for end in ends]
    survival, income = shares(body, starts)
    assert [p["drawn_share"] for p in body["survival"]] == pytest.approx(survival)
    assert [y["drawn_share"] for y in body["income"]] == pytest.approx(income)
    assert [p["source"] for p in body["survival"]] == [
        "drawn" if s > 0 else "history" for s in survival
    ]
    past = sum(end > SPLICE for end in ends)
    alone = [r for r, end in zip(runs, ends, strict=True) if end <= SPLICE]
    lasts = sum(r["depleted_month"] is None for r in alone) / len(alone)
    drawn = body["drawn"]
    assert drawn == {
        "splice": "2026-11-01",
        "first": None,
        # The entered plan (2005-03-01 to 2020-01-15) is history.
        "months_history": 179,
        "months_drawn": 0,
        "method": "bootstrap",
        "history_from": "2002-01-01",
        "history_to": "2026-10-01",
        # The 298 months from 01/2002 to 11/2026 for a plan of 179.
        "effective": pytest.approx(298 / 179),
        "starts_past": past,
        "history_lasts": pytest.approx(lasts),
        "history_count": len(alone),
        "note": f"{past} of {len(runs)} starts run past 10/2026; their later months are drawn "
        f"from {SPAN} by block bootstrap. Over the "
        f"{len(alone)} starts of history alone, the money lasts in {100 * lasts:.2f}%.",
    }


def test_the_starts_of_history_alone_draw_nothing(client: TestClient) -> None:
    one, two = study(client), study(client, seed=2)
    history = [(a, b) for a, b in zip(one["realizations"], two["realizations"], strict=True)]
    alone = [(a, b) for a, b in history if a["first_drawn"] is None]
    assert alone
    assert all(a == b for a, b in alone)
    assert all(a["drawn_share"] == 0 for a, _ in alone)
    # Another seed draws other months past the data.
    past = [(a, b) for a, b in history if a["first_drawn"] is not None]
    assert sum(a["left"] != b["left"] for a, b in past) > len(past) / 2


def test_the_capital_is_the_oldest_lot_from_the_first_day(client: TestClient) -> None:
    # No fees: a capital at its full cost is a deposit of it on the plan's first day.
    capital = study(client, capital=100_000, cost_share_pct=100)
    deposit = {"date": "2005-03-01", "amount": 100_000}
    plan = {**MARKET, "deposits": [deposit, *MARKET["deposits"]]}
    deposited = study(client, plan=plan)
    for key in ("start", "depleted_month"):
        assert [r[key] for r in capital["realizations"]] == [
            r[key] for r in deposited["realizations"]
        ]
    for key in ("switch_value", "left", "tax", "taken_real"):
        assert [r[key] for r in capital["realizations"]] == pytest.approx(
            [r[key] for r in deposited["realizations"]], rel=1e-9
        )


# ---------------------------------------------------------------- worlds


def test_a_plan_past_the_data_is_history_until_the_splice(client: TestClient) -> None:
    body = simulate(client, LATE)
    runs = body["realizations"]
    # The deposit years are history in every world: each hands over the Market tab's value.
    held = market(client, LATE_MARKET)["summary"]["value"]
    assert [r["switch_value"] for r in runs] == pytest.approx([held] * len(runs), rel=1e-12)
    assert len({round(r["left"]) for r in runs}) > 1
    assert {r["first_drawn"] for r in runs} == {"2026-11-01"}
    survival, income = shares(body, ["2025-01-15"])
    assert [p["drawn_share"] for p in body["survival"]] == survival
    assert [y["drawn_share"] for y in body["income"]] == income
    assert survival[:2] == [0, 0]
    assert survival[2:] == [1] * (len(survival) - 2)
    drawn = body["drawn"]
    assert (drawn["first"], drawn["months_history"], drawn["months_drawn"]) == (
        "2026-11-01",
        140,
        39,
    )
    assert (drawn["starts_past"], drawn["history_count"], drawn["history_lasts"]) == (20, 0, None)
    assert drawn["note"] == (
        f"From 11/2026 on, the market is drawn from {SPAN} by block bootstrap, not history: "
        "these months are assumptions only."
    )
    estimated = simulate(client, LATE, method="monte_carlo")["drawn"]
    assert estimated["method"] == "estimated"
    assert f"drawn by a model estimated from {SPAN}, not history" in estimated["note"]
    assert estimated["effective"] is None
    typed = simulate(client, LATE, method="monte_carlo", market_mean_pct=5, market_sd_pct=15)
    assert typed["drawn"]["note"].startswith(
        "From 11/2026 on, the market is drawn by a model with the typed mean and volatility"
    )
    assert (typed["drawn"]["history_from"], typed["drawn"]["history_to"]) == (None, None)


def test_a_plan_without_a_month_past_its_start_in_history_is_drawn_whole(
    client: TestClient,
) -> None:
    body = simulate(client)
    assert {r["first_drawn"] for r in body["realizations"]} == {"2005-03-01"}
    assert {p["drawn_share"] for p in body["survival"]} == {1}
    drawn = body["drawn"]
    assert (drawn["first"], drawn["months_history"], drawn["months_drawn"]) == (
        "2005-03-01",
        0,
        179,
    )
    assert drawn["note"] == (
        "Every month of this plan is drawn: the draws reuse 25 years of history "
        f"({SPAN}) for a 15-year plan."
    )
    assert body["evidence"] == {
        "independent": pytest.approx(298 / 179),
        "history_months": 298,
        "term_months": 179,
    }
    typed = simulate(client, method="monte_carlo", market_mean_pct=5, market_sd_pct=15)
    assert typed["drawn"]["note"] == (
        "Every month of this plan is drawn by a model with the typed mean and volatility."
    )
    assert typed["evidence"] == {"independent": None, "history_months": None, "term_months": 179}


def test_the_uncertainty_of_the_mean_is_a_choice_off_by_default(client: TestClient) -> None:
    off = simulate(client, LATE)
    assert simulate(client, LATE, uncertain_mean=False) == {
        **off,
        "seconds": pytest.approx(0, abs=60),
    }
    on = simulate(client, LATE, uncertain_mean=True)
    # History is history: only the drawn months move.
    assert [r["switch_value"] for r in on["realizations"]] == pytest.approx(
        [r["switch_value"] for r in off["realizations"]]
    )
    assert [r["left"] for r in on["realizations"]] != [r["left"] for r in off["realizations"]]
    typed = {"method": "monte_carlo", "market_mean_pct": 5, "market_sd_pct": 15}
    assert "not typed" in refused(client, "simulate", LATE, uncertain_mean=True, **typed)


def test_the_historical_cpi_ends_the_history_with_it(client: TestClient) -> None:
    historical = {"mode": "historical"}
    body = simulate(client, {**LATE, "inflation": historical})
    assert body["drawn"]["splice"] == "2026-08-01"
    assert body["drawn"]["note"].startswith(
        "From 08/2026 on, the market is drawn from 01/2002\u201307/2026 by block bootstrap"
    )


# ---------------------------------------------------------------- the vehicles


def test_each_vehicle_alone_beside_the_account(client: TestClient) -> None:
    plan = {**LATE_MARKET, **FUNDS}
    body = simulate(client, {**LATE, "plan": plan}, rule={"kind": "percent", "percent": 4})
    rows = body["vehicles"]
    assert [row["kind"] for row in rows] == ["account", "study_fund", "provident_fund"]
    # Every world hands over the same deposit years (history): the switch is M5's liquidation.
    got = {v["kind"]: v for v in market(client, plan)["vehicles"]}
    for row in rows[1:]:
        assert row["switch_value"] == pytest.approx(got[row["kind"]]["value"], rel=1e-12)
        assert row["switch_net"] == pytest.approx(got[row["kind"]]["net_value"], rel=1e-12)
        assert row["sustainable"] is None
    assert rows[0]["switch_value"] == pytest.approx(market(client, LATE_MARKET)["summary"]["value"])
    assert all(0 <= row["lasts"] <= 1 for row in rows)
    assert body["sustainable"] is None
    notes = " ".join(body["assumptions"])
    assert "A study fund pays 47% on all it gives in its first 6 years" in notes
    assert "A provident fund is taken as a lump sum" in notes
    annuity = {**LATE, "plan": plan, "retire": {**LATE["retire"], "provident": "annuity"}}
    notes = " ".join(simulate(client, annuity)["assumptions"])
    assert "until the month of age 60 and nothing after" in notes
    assert "whether the annuity must be a recognized one" in notes


def test_the_vehicles_sustainable_amounts_are_asked_for(client: TestClient) -> None:
    body = {**LATE, "plan": {**LATE_MARKET, **FUNDS}}
    plain = simulate(client, body)
    assert plain["sustainable"]["amount"] == plain["vehicles"][0]["sustainable"]
    assert [row["sustainable"] for row in plain["vehicles"][1:]] == [None, None]
    asked = simulate(client, body, vehicles_sustainable=True)
    assert all(row["sustainable"] > 0 for row in asked["vehicles"])
    assert asked["vehicles"][0] == plain["vehicles"][0]


@pytest.mark.parametrize(
    "inflation", [{"mean_pct": 2.5}, {"mode": "historical"}], ids=["assumed", "historical"]
)
def test_the_vehicles_switch_is_m5s_on_a_moving_index(
    client: TestClient, inflation: dict[str, Any]
) -> None:
    # The ceilings move by the index from 2026 to the plan's first day and on (M5's reading).
    plan = {**LATE_MARKET, **FUNDS, "inflation": inflation}
    body = simulate(client, {**LATE, "plan": plan, "inflation": inflation})
    got = {v["kind"]: v for v in market(client, plan)["vehicles"]}
    for row in body["vehicles"][1:]:
        assert row["switch_value"] == pytest.approx(got[row["kind"]]["value"], rel=1e-12)
        assert row["switch_net"] == pytest.approx(got[row["kind"]]["net_value"], rel=1e-12)


#: AAPL and MSFT (from 2019-03-25): deposits from 2019 to 2024, withdrawals to 2029.
PAIR: dict[str, Any] = {
    **MARKET,
    **FUNDS,
    "assets": [{"symbol": "AAPL", "weight": 60}, {"symbol": "MSFT", "weight": 40}],
    "deposits": [],
    "recurring": [{"start": "2019-06-03", "amount": 3_000, "every_months": 1, "count": 55}],
    "end": "2024-01-15",
}


@pytest.mark.parametrize("method", ["bootstrap", "monte_carlo"])
def test_a_mix_of_two_assets_runs_on_the_splice(client: TestClient, method: str) -> None:
    body = simulate(client, {**LATE, "start": "2024-01-15", "plan": PAIR}, method=method)
    got = market(client, PAIR)
    held = {"account": got["summary"]["value"]} | {v["kind"]: v["value"] for v in got["vehicles"]}
    # The deposit years are history: every world hands over the same lots.
    for row in body["vehicles"]:
        assert row["switch_value"] == pytest.approx(held[row["kind"]], rel=1e-12)
    assert body["drawn"]["history_from"] == "2019-04-01"


def test_a_mix_drawn_whole_from_a_model_is_one_asset(client: TestClient) -> None:
    later = {
        **PAIR,
        "recurring": [{"start": "2027-01-04", "amount": 3_000, "every_months": 1, "count": 24}],
        "end": "2029-01-15",
    }
    body = simulate(client, {**LATE, "start": "2029-01-15", "plan": later}, method="monte_carlo")
    assert [row["kind"] for row in body["vehicles"]] == ["account", "study_fund", "provident_fund"]
    assert body["drawn"]["first"] == "2027-01-04"
    assert body["drawn"]["method"] == "estimated"
    assert len({round(r["switch_value"]) for r in body["realizations"]}) > 1


# ---------------------------------------------------------------- refusals and the time


def test_what_two_phases_cannot_run(client: TestClient) -> None:
    for path in ("study", "simulate"):
        assert "Market tab's plan" in refused(client, path, RETIRE, plan=None)
        assert "apartment" in refused(client, path, RETIRE, home={"value": 1_000_000})
        assumed = {"mode": "assumed", "yearly_pct": 5}
        assert "assumed return" in refused(client, path, RETIRE, returns=assumed)
        assert "plan ends" in refused(client, path, RETIRE, start="2010-02-15")
        assert "birth date" in refused(client, path, RETIRE, retire={"birth": "2006-01-01"})
        # All of a sale taxed would leave nothing to withdraw.
        everything = {"birth": "1970-05-01", "early_pct": 100}
        assert refused(client, path, RETIRE, retire=everything) == "Request validation failed"


def test_worlds_beyond_the_memory_limit_are_refused_before_any_is_drawn(
    client: TestClient,
) -> None:
    body = {**RETIRE, "plan": {**MARKET, **FUNDS}}
    assert "GB of memory" in refused(client, "simulate", body, runs=5000, months=600)


def test_a_slow_run_says_how_long_it_took(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(withdraw_retire, "SLOW", 0.0)
    body = simulate(client)
    assert body["seconds"] > 0
    assert any(
        re.fullmatch(r"This run took \d+ s: 20 worlds x 1 alternatives x both phases", w)
        for w in body["warnings"]
    )
