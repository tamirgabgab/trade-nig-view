"""``/api/planner/hindsight`` (MX3a) on the E2E bars: the numbers are the replay's and add up, the
rows can be followed one by one, and what the form can ask for reaches the plan."""

from __future__ import annotations

from datetime import date
from typing import Any, cast

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.jobs import Jobs
from app.config import Settings
from app.hindsight import line
from app.hindsight.legs import legs
from app.main import create_app
from app.planner.data import AssetRequest, load_asset, official_usd_ils
from app.planner.deposits import day_number
from app.planner.inflation import CpiPath
from app.planner.market import Fees, Taxes
from tests.api.test_ledger_employer import setting

STOCKS = [{"symbol": x} for x in ("AAPL", "MSFT", "TEVA.TA")]
PLAN: dict[str, Any] = {
    "assets": STOCKS,
    "deposits": [{"date": "2021-03-01", "amount": 50_000}],
    "recurring": [{"start": "2021-06-01", "amount": 1000}],
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def run(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/hindsight", json={**PLAN, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def refused(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/hindsight", json={**PLAN, **changes})
    assert response.status_code == 422, response.text
    return response.json()


def test_every_number_adds_up(client: TestClient) -> None:
    got = run(client, cash={"rate_pct": 3}, costs={"deposit_pct": 1, "management_pct": 0.5})
    route = got["route"]
    assert got["exact"] is True
    assert got["bound"] == pytest.approx(route["final"])
    assert route["final"] == pytest.approx(
        route["deposited"] + sum(s["amount"] for s in got["steps"])
    )
    assert sum(s["total"] for s in got["stocks"]) == pytest.approx(route["profit"])
    assert route["before_tax"] - route["taxes"] == pytest.approx(route["final"])
    assert {got["even"]["deposited"], got["index"]["deposited"]} == {route["deposited"]}
    # 50,000 and a thousand on every first of a month until the last day with prices.
    assert (got["first"], got["end"], route["deposited"]) == ("2021-03-01", "2026-11-20", 116_000)


def test_the_plain_ways_buy_on_each_deposit_s_day(client: TestClient) -> None:
    """They pass a route that may buy once a year; none passes one that buys with every deposit
    from a list that holds the index."""
    spy = {"assets": [{"symbol": "SPY"}], "deposits": [{"date": "2021-03-01", "amount": 1000}]}
    waits = run(client, **spy)
    assert waits["exact"] is True
    assert waits["even"]["final"] > waits["route"]["final"]
    often = {"every_months": 12, "deposits": True}
    with_all = run(client, assets=[*STOCKS, {"symbol": "SPY"}], buy=often)
    best = with_all["route"]["final"]
    assert best >= max(with_all["even"]["final"], with_all["index"]["final"])


def test_the_change_of_whole_shares_is_not_a_stay_in_cash(client: TestClient) -> None:
    got = run(
        client, assets=[{"symbol": "SPY"}], recurring=[], whole_shares=True,
        buy={"every_months": 3}, switch={"every_months": 3},
    )  # fmt: skip
    kept = [r for r in got["actions"] if r["kind"] == "kept"]
    assert any(0 < r["cash"] < 0.05 * r["net"] for r in kept)
    assert all(r["symbols"] == ["SPY"] for r in kept)
    waiting = [r for r in got["actions"] if r["kind"] == "to_cash"]
    for r in got["actions"]:
        if r["kind"] == "stayed":
            assert any(w["date"] < r["date"] < w["until"] for w in waiting)


def test_an_assumed_yield_counts_in_what_the_best_stock_did(client: TestClient) -> None:
    def meanwhile(dividend: float) -> dict[str, float]:
        rows = run(
            client, assets=[{"symbol": "NVDA", "dividend_yield_pct": dividend}], recurring=[],
        )["actions"]  # fmt: skip
        years = {r["date"]: r["instead"] for r in rows if r["instead"]}
        return {day: x["change"] for day, x in years.items() if x["until"][5:7] == "01"}

    plain, paid = meanwhile(0), meanwhile(4)
    both = plain.keys() & paid.keys()  # a yield also moves years out of cash
    assert both
    for day in both:
        assert paid[day] == pytest.approx((1 + plain[day]) * 1.04 - 1, abs=1e-3)


def test_the_rows_can_be_followed(client: TestClient) -> None:
    rows = run(client)["actions"]
    assert [r["date"] for r in rows] == sorted(r["date"] for r in rows)
    held: dict[str, float] = {}
    for r in rows:
        assert 0.0 <= r["cash"] <= r["net"] * (1 + 1e-9)
        if r["kind"] == "buy":
            assert r["amount"] == pytest.approx(r["units"] * r["price"] * (r["rate"] or 1.0))
            held[r["symbols"][0]] = held.get(r["symbols"][0], 0.0) + r["units"]
        if r["kind"] == "sell":
            # Reinvested dividends add units.
            assert r["units"] >= held.pop(r["symbols"][0]) * (1 - 1e-9)
    assert not held
    # 2025: nothing beat cash, and the row says what the best stock did instead.
    waited = next(r for r in rows if r["kind"] == "to_cash" and r["amount"] > 100_000)
    assert (waited["date"], waited["until"]) == ("2025-01-01", "2026-01-01")
    assert waited["instead"]["change"] < 0
    # January 2024 bought with the year's deposits, and kept what was held.
    assert [r["kind"] for r in rows if r["date"] == "2024-01-01"] == [
        "deposit", "from_cash", "buy",
    ]  # fmt: skip


def test_the_graph_and_the_profit_between_deposits(client: TestClient) -> None:
    got = run(client, cash={"rate_pct": 3})
    graph, route = got["line"], got["route"]
    assert (graph["dates"][0], graph["dates"][-1]) == (got["first"], got["end"])
    assert graph["dates"] == sorted(set(graph["dates"]))
    assert {len(graph[k]) for k in ("net", "put", "level", "even", "index")} == {
        len(graph["dates"])
    }
    assert graph["net"][-1] == pytest.approx(route["final"])
    assert (graph["put"][-1], graph["level"][0]) == (pytest.approx(route["deposited"]), 1.0)
    assert graph["net"][-1] / graph["level"][-1] == pytest.approx(route["real"])
    assert graph["even"][-1] == pytest.approx(got["even"]["final"])
    assert graph["index"][-1] == pytest.approx(got["index"]["final"])
    # What was held on a day is what the rows bought and did not sell yet.
    at = {day: k for k, day in enumerate(graph["dates"])}
    values = {h["name"]: h["values"] for h in graph["holdings"]}
    assert graph["holdings"][-1]["kind"] == "cash"
    for row in got["actions"]:
        k = at[row["date"]]
        assert graph["net"][k] == pytest.approx(row["net"])
        if row["kind"] == "buy":
            assert values[row["symbols"][0]][k] >= row["amount"] * (1 - 1e-9)
        if row["date"] != got["end"]:
            assert values["Cash"][k] == pytest.approx(row["cash"])
    between = got["between"]
    for rows in between.values():
        assert sum(r["profit"] for r in rows) == pytest.approx(route["profit"])
        assert (rows[0]["start"], rows[-1]["end"]) == (0.0, pytest.approx(route["final"]))
    assert len(between["deposits"]) == sum(r["kind"] == "deposit" for r in got["actions"])
    assert [r["since"][:4] for r in between["year"]] == [str(y) for y in range(2021, 2027)]
    assert {x for r in between["year"] for x in r["held"]} <= set(values)


def test_a_thinned_line_keeps_the_day_of_every_row(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(line, "PARTS", 5)
    got = run(client, assets=[{"symbol": "SPY"}], recurring=[], buy={"every_months": 1},
              switch={"every_months": 1})  # fmt: skip
    drawn = dict(zip(got["line"]["dates"], got["line"]["net"], strict=True))
    assert len(drawn) < 200
    assert any(r["kind"] in ("kept", "stayed") for r in got["actions"])
    for row in got["actions"]:
        assert drawn[row["date"]] == pytest.approx(row["net"])


def test_a_decision_that_changed_nothing_has_a_row(client: TestClient) -> None:
    rows = run(client, assets=[{"symbol": "NVDA"}], recurring=[])["actions"]
    januaries = {y: [r for r in rows if r["date"].startswith(f"{y}-01")] for y in range(2022, 2027)}
    assert [r["kind"] for r in januaries[2022]] == ["kept"]
    assert januaries[2022][0]["symbols"] == ["NVDA"]
    assert januaries[2022][0]["net"] > januaries[2022][0]["cash"] == 0
    stayed = [r for r in rows if r["kind"] == "stayed"]
    assert stayed
    assert all(r["cash"] == r["net"] and r["instead"]["symbol"] == "NVDA" for r in stayed)
    assert all(januaries.values())


def test_one_stock_held_is_the_same_all_three_ways(client: TestClient) -> None:
    got = run(
        client, assets=[{"symbol": "SPY"}], recurring=[], buy={"every_months": 0},
        switch={"every_months": 0},
    )  # fmt: skip
    assert got["route"] == got["even"] == got["index"]
    # And the search's own leg, on the same bars.
    state = cast("Any", client.app).state
    fx = official_usd_ils(state.macro_service)
    spy = load_asset(state.bar_service, state.universe, AssetRequest("SPY"), fx).data
    days = np.array([day_number(date(2021, 3, 1)), day_number(date(2026, 11, 20))])
    flat = CpiPath(np.array([0, 40_000]), np.array([100.0, 100.0]))
    leg = legs(spy, days, np.array([0]), np.array([1]), fees=Fees(buy=0.0008, sell=0.0006),
               taxes=Taxes(), cpi=flat)  # fmt: skip
    assert got["route"]["final"] == pytest.approx(50_000 * leg.net[0, 0])


def test_what_the_form_opens_with(client: TestClient) -> None:
    """0.08% and 0.06%, cash that earns nothing, once a year in January, the deposit's day too."""
    got = run(client, recurring=[], assets=[{"symbol": "AAPL"}, {"symbol": "MSFT"}])
    buy = next(r for r in got["actions"] if r["kind"] == "buy")
    sale = next(r for r in got["actions"] if r["kind"] == "sell")
    assert buy["date"] == "2021-03-01"
    assert buy["costs"] == pytest.approx(0.0008 * buy["amount"])
    assert sale["costs"] == pytest.approx(0.0006 * sale["amount"])
    assert sale["date"].startswith("2022-01")
    assert next(s["amount"] for s in got["steps"] if s["key"] == "cash") == 0.0


def test_the_deposits(client: TestClient) -> None:
    def put(**row: Any) -> list[tuple[str, float]]:
        row = {"start": "2022-01-31", "amount": 100, **row}
        got = run(client, deposits=[], recurring=[row], end="2023-01-31")
        assert got["route"]["deposited"] == pytest.approx(
            sum(r["amount"] for r in got["actions"] if r["kind"] == "deposit")
        )
        return [(r["date"], r["amount"]) for r in got["actions"] if r["kind"] == "deposit"]

    assert len(put()) == 12
    assert [d for d, _ in put(every=6)] == ["2022-01-31", "2022-07-31"]
    assert [d for d, _ in put(every=2, unit="weeks", count=3)] == [
        "2022-01-31", "2022-02-14", "2022-02-28",
    ]  # fmt: skip
    assert len(put(every=1, unit="years")) == 1
    assert [a for _, a in put(count=3, raise_pct=10, raise_sum=5)] == pytest.approx([100, 115, 131])
    assert [a for _, a in put(count=4, amounts=[100, 0, 50])] == [100, 50, 50]
    # A count that runs past the plan's end, and past the last year there is.
    assert put(every=10, unit="years", count=1000) == put(count=1)
    assert len(put(count=600, raise_pct=5)) == 12


def test_deposits_in_dollars(client: TestClient) -> None:
    usd = run(client, deposit_currency="USD", recurring=[])
    ils = run(client, recurring=[])
    rate = usd["route"]["deposited"] / 50_000
    assert 3 < rate < 4
    assert usd["route"]["final"] == pytest.approx(rate * ils["route"]["final"])
    # Without the dollar's effect every deposit has the first one's rate.
    flat = run(client, deposit_currency="USD", use_fx=False)
    amounts = [r["amount"] for r in flat["actions"] if r["kind"] == "deposit"]
    assert amounts == pytest.approx([rate * 50_000] + [rate * 1000] * (len(amounts) - 1))
    assert flat["index"] is not None


def test_what_the_search_leaves_out_is_said(client: TestClient) -> None:
    flat = run(client, costs={"monthly_fee": 30})
    assert flat["exact"] is False
    assert flat["bound"] > flat["route"]["final"]
    assert any("The search leaves out" in w for w in flat["warnings"])
    whole = run(client, whole_shares=True)
    assert (whole["exact"], whole["bound"]) == (False, None)
    assert all(r["units"] == round(r["units"]) for r in whole["actions"] if r["kind"] == "buy")


def test_the_limits_and_the_rhythms_reach_the_plan(client: TestClient) -> None:
    often = run(client, buy={"every_months": 1}, switch={"every_months": 1})
    never = run(client, buy={"every_months": 1}, switch={"every_months": 0})
    long = run(client, buy={"every_months": 1}, switch={"every_months": 1}, least_months=24)
    assert often["route"]["final"] > long["route"]["final"] > never["route"]["final"]
    assert {r["date"] for r in never["actions"] if r["kind"] == "sell"} == {"2026-11-20"}
    with_deposits = run(client, buy={"every_months": 0, "deposits": True})
    bought = {r["date"][5:7] for r in with_deposits["actions"] if r["kind"] == "buy"}
    assert len(bought) > 6  # in most months of the year, not in January alone


def test_the_end_is_the_last_day_with_prices(client: TestClient) -> None:
    late = run(client, end="2027-05-01")
    assert late["end"] == "2026-11-20"
    assert "The plan ends on 2026-11-20, the last day with prices" in late["warnings"]
    assert late["route"] == run(client)["route"]
    early = run(client, end="2022-12-30")
    assert early["end"] == "2022-12-30"
    assert max(r["date"] for r in early["actions"]) == "2022-12-30"


def test_a_stock_that_joins_or_is_not_there(client: TestClient) -> None:
    warnings = run(client, end="2022-03-01")["warnings"]
    assert any(w.startswith("TEVA.TA has no prices in these dates") for w in warnings)
    warnings = run(client)["warnings"]
    assert "TEVA.TA joins on 2022-04-18, its first day with prices" in warnings


def test_refusals_name_their_input(client: TestClient) -> None:
    assert refused(client, end="2021-01-01")["field"] == "hindsight_end"
    assert "at least one deposit" in refused(client, deposits=[], recurring=[])["detail"]
    twice = [{"symbol": "AAPL"}, {"symbol": "aapl "}]
    assert "twice" in refused(client, assets=twice)["detail"]
    daily = {"start": "2021-06-01", "amount": 10, "unit": "days"}
    assert "At most 2,000 deposits" in refused(client, recurring=[daily, daily])["detail"]
    doubling = {**daily, "raise_pct": 100}
    assert "rise too fast" in refused(client, recurring=[doubling])["detail"]
    refused(client, least_months=12, most_months=6)
    refused(client, assets=[])


def test_the_tax_is_settings_until_one_is_typed(client: TestClient) -> None:
    before = run(client)["route"]["taxes"]
    typed = run(client, taxes={"gains_pct": 30})["route"]["taxes"]
    assert typed > before
    setting(client, "planner", gains_tax_pct=30)
    assert run(client)["route"]["taxes"] == typed
    assert run(client, taxes={"gains_pct": 25})["route"]["taxes"] == before


def test_a_run_in_the_background_is_the_same_run(client: TestClient) -> None:
    started = client.post("/api/planner/hindsight/job", json=PLAN)
    assert started.status_code == 200, started.text
    job = started.json()["id"]
    for thread in cast("Jobs", cast("Any", client.app).state.planner_jobs).threads:
        thread.join(60)
    state = client.get(f"/api/planner/jobs/{job}").json()
    assert (state["state"], state["done_pct"]) == ("done", 100)
    assert client.get(f"/api/planner/hindsight/jobs/{job}").json() == run(client)


def test_without_the_index_the_rest_stands(settings: Settings) -> None:
    """The small fixtures: one stock, and no S&P 500."""
    with TestClient(create_app(settings)) as small:
        got = small.post(
            "/api/planner/hindsight",
            json={"assets": [{"symbol": "AAA"}],
                  "deposits": [{"date": "2026-01-26", "amount": 1010}],
              "use_fx": False, "costs": {"buy_pct": 0, "sell_pct": 0},
              "taxes": {"gains_pct": 0, "dividend_pct": 0}, "inflation": {"mode": "assumed"}},
    ).json()  # fmt: skip
    # 10 units at 101; the 2% dividend is reinvested; sold at 119.
    assert got["route"]["final"] == pytest.approx(10 * 119 / 0.98)
    assert got["index"] is None
    assert got["line"]["index"] is None
    assert any(w.startswith("Nothing in the S&P 500 beside it") for w in got["warnings"])


# ---------------------------------------------------------------- the limits (MX4)

HALF = {"every_months": 6}
#: The limits, what kind of answer each gives, and what must be true of its actions.
LIMITS: list[tuple[dict[str, Any], set[str]]] = [
    ({"split": "range", "least_pct": 10, "most_pct": 50}, {"exact", "range"}),
    ({"split": "range", "most_pct": 50, "keep": "always"}, {"exact", "range"}),
    ({"switches": 1}, {"exact", "range"}),
    ({"stocks": 1}, {"exact", "range"}),
    ({"standing": True}, {"exact", "range"}),
    ({"apart_months": 7}, {"exact", "range"}),
    ({"invested": True}, {"exact", "range"}),
    ({"split": "best", "most_pct": 60, "keep": "always"}, {"found"}),
    ({"split": "fixed", "shares": [{"symbol": "aapl", "weight_pct": 60}]}, {"given"}),
]


@pytest.mark.parametrize(("limits", "answers"), LIMITS, ids="-".join)
def test_a_limit_and_the_plan_without_it(
    client: TestClient, limits: dict[str, Any], answers: set[str]
) -> None:
    got = run(client, buy=HALF, switch=HALF, limits=limits)
    route, free = got["route"], got["without"]
    assert got["answer"] in answers
    assert got["exact"] == (got["answer"] == "exact")
    assert (got["bound"] is None) == (got["answer"] in ("found", "given"))
    assert got["bound"] is None or got["bound"] >= route["final"]
    assert route["final"] == pytest.approx(
        route["deposited"] + sum(s["amount"] for s in got["steps"])
    )
    assert sum(s["total"] for s in got["stocks"]) == pytest.approx(route["profit"])
    assert got["line"]["without"][-1] == pytest.approx(free["final"])
    if not {"standing", "apart_months"} & limits.keys():  # they buy on other days
        assert route["final"] <= free["final"] * (1 + 1e-9)
    if "apart_months" in limits:
        assert route["final"] >= free["final"] * (1 - 1e-9)
    rows = got["actions"]
    if limits.get("switches"):
        sold = {r["date"] for r in rows if r["kind"] == "sell" and r["date"] < got["end"]}
        assert len(sold) <= 1
    if limits.get("stocks"):
        assert len({r["symbols"][0] for r in rows if r["kind"] == "buy"}) == 1
    if limits.get("invested"):
        assert not [r for r in rows if r["kind"] == "stayed"]


def test_with_no_limit_there_is_nothing_to_set_beside_it(client: TestClient) -> None:
    got = run(client)
    assert (got["answer"], got["without"], got["line"]["without"], got["weights"]) == (
        "exact", None, None, None,
    )  # fmt: skip


def test_a_holding_time_is_a_limit_too(client: TestClient) -> None:
    """The plan beside a limited one has none of them (review)."""
    free = run(client)["route"]["final"]
    alone = run(client, least_months=30)
    assert alone["without"]["final"] == pytest.approx(free)
    assert alone["route"]["final"] < free
    both = run(client, least_months=30, limits={"split": "range", "most_pct": 50})
    assert both["without"]["final"] == pytest.approx(free)


def test_the_shares_are_shown_and_kept(client: TestClient) -> None:
    shares = [{"symbol": "MSFT", "weight_pct": 25}, {"symbol": "AAPL", "weight_pct": 60}]
    limits = {"split": "fixed", "keep": "always", "shares": shares}
    got = run(client, buy=HALF, switch=HALF, limits=limits)
    assert [(w["name"], round(w["share"], 9)) for w in got["weights"]] == [
        ("AAPL", 0.6), ("MSFT", 0.25), ("Cash", 0.15),
    ]  # fmt: skip
    held = {h["name"]: h["values"] for h in got["line"]["holdings"]}
    traded = sorted({r["date"] for r in got["actions"] if r["kind"] == "sell"})[:-1]
    assert traded
    for day in traded:
        on = got["line"]["dates"].index(day)
        whole = sum(v[on] for v in held.values())
        assert held["AAPL"][on] / whole == pytest.approx(0.6)
        assert held["Cash"][on] / whole == pytest.approx(0.15)
    # Bought and then sold a part at a time: no day they are held until, and no days held.
    bought = [r for r in got["actions"] if r["kind"] == "buy"]
    assert bought[0]["until"] is None
    assert got["route"]["days_held"] is None
    # The best shares are no worse than these.
    best = run(client, buy=HALF, switch=HALF, limits={"split": "best", "keep": "always"})
    assert best["route"]["final"] >= got["route"]["final"]
    assert sum(w["share"] for w in best["weights"]) == pytest.approx(1.0)


def test_a_stock_with_a_range_of_its_own(client: TestClient) -> None:
    limits = {
        "split": "range", "most_pct": 40, "least_pct": 5,
        "shares": [{"symbol": "AAPL", "least_pct": 20}, {"symbol": "MSFT", "most_pct": 70}],
    }  # fmt: skip
    got = run(client, recurring=[], limits=limits, switch={"every_months": 0})
    first = {
        r["symbols"][0]: r["amount"] / 50_000
        for r in got["actions"]
        if r["kind"] == "buy" and r["date"] == "2021-03-01"
    }
    assert first["AAPL"] >= 0.2 * 0.999
    assert 0.05 * 0.999 <= first["MSFT"] <= 0.7
    # TEVA is not in the data yet; when it is, it takes its own least.
    assert "TEVA.TA" not in first


@pytest.mark.parametrize(
    ("limits", "why"),
    [
        ({"switches": 2, "standing": True}, "change one of the two"),
        ({"stocks": 1, "split": "fixed"}, "change one of the two"),
        ({"split": "fixed", "shares": [{"symbol": "NVDA", "weight_pct": 5}]}, "NVDA, which is not"),
        ({"split": "range", "least_pct": 40}, "more than 100%"),
        ({"split": "range", "keep": "band"}, "a band already"),
    ],
)
def test_limits_that_are_refused(client: TestClient, limits: dict[str, Any], why: str) -> None:
    assert why in refused(client, limits=limits)["detail"]
