"""``/api/planner/constant`` (CR2): the card starts from the plan, moves one input at a time, and
agrees with Compare's engine and with itself."""

from __future__ import annotations

import random
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_scenario import BASE, HISTORICAL, HOME, MARKET, client

__all__ = ["client"]

PLAN = {
    **MARKET,
    "fees": {"deposit_pct": 0.4, "buy_pct": 0.1, "sell_pct": 0.1, "management_pct": 0.5},
}


def ask(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/constant", json={**BASE, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def axes(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {a["id"]: a for a in body["axes"]}


def adds_up(body: dict[str, Any]) -> None:
    """What every answer must hold: the parts, the engine, and the curve through the value."""
    assert sum(p["value"] for p in body["parts"]) == pytest.approx(body["difference"], abs=0.05)
    assert body["x"]["wealth"] - body["y"]["wealth"] == pytest.approx(body["difference"])
    # Equal months against days: under 0.2% of what they end with.
    ends = max(abs(body[side]["wealth"]) for side in "xy")
    assert body["engine"] == pytest.approx(body["plain"], abs=0.002 * ends)
    here = axes(body)[body["axis"]]["value"]
    at = next(p["difference"] for p in body["curve"] if p["value"] == here)
    assert at == pytest.approx(body["difference"])
    values = [p["value"] for p in body["curve"]]
    assert values == sorted(values)
    assert (body["ranges"][0]["low"], body["ranges"][-1]["high"]) == (values[0], values[-1])


def test_the_card_starts_from_the_plan(client: TestClient) -> None:
    body = ask(client, y={"market": PLAN})
    adds_up(body)
    found = axes(body)
    assert all(a["value"] == a["plan"] for a in found.values())
    assert all(a["low"] <= a["plan"] <= a["high"] for a in found.values())
    # The assumed growth, and the two tracks' 5% and 3.25% + 1.5% - 0.5% by their amounts.
    assert found["appreciation"]["plan"] == pytest.approx(0.03, abs=1e-4)
    assert found["loan_rate"]["plan"] == pytest.approx((0.05 + 0.0425) / 2)
    assert (found["management_fee"]["plan"], found["deposit_fee"]["plan"]) == (0.005, 0.004)
    # A home lived in has no vacancy, and a rent that follows the CPI no growth of its own.
    assert not {"vacancy", "rent_growth", "income", "refinance_rate"} & found.keys()
    assert body["refinance_gain"] is None


def test_the_apartment_can_grow_like_the_market(client: TestClient) -> None:
    start = axes(ask(client))
    market = start["market"]["plan"]
    assert market > 0.10  # over the apartment's own range
    assert start["appreciation"]["high"] > market
    alike = ask(client, values={"appreciation": market}, axis="appreciation")
    adds_up(alike)
    assert axes(alike)["appreciation"]["value"] == market


def test_a_solution_makes_the_two_equal(client: TestClient) -> None:
    for axis in ("market", "price", "rent", "management_fee"):
        body = ask(client, axis=axis)
        for solution in body["solutions"]:
            moved = ask(client, axis=axis, values={axis: solution})
            assert moved["difference"] == pytest.approx(0, abs=5)
            assert axes(moved)[axis]["value"] == solution
    body = ask(client, axis="market")
    assert len(body["solutions"]) == 1
    assert [r["leader"] for r in body["ranges"]] == ["x", "y"]


def test_the_sign_follows_the_pair_and_not_the_apartment(client: TestClient) -> None:
    one, other = ask(client), ask(client, x=BASE["y"], y=BASE["x"])
    adds_up(other)
    assert other["difference"] == pytest.approx(-one["difference"])
    assert other["solutions"] == pytest.approx(one["solutions"])
    assert [r["leader"] for r in other["ranges"]] == ["y", "x"]


def test_the_holding_time_is_solved_in_whole_months(client: TestClient) -> None:
    body = ask(client, axis="months", values={"market": 0.055})
    adds_up(body)
    assert all(p["value"] == int(p["value"]) for p in body["curve"])
    for month in body["solutions"]:
        assert month == int(month)
        before, after = (
            ask(client, values={"market": 0.055, "months": m})["difference"]
            for m in (month - 1, month)
        )
        assert before * after <= 0  # the lead changes on that very month


def test_paths_become_their_average_rates(client: TestClient) -> None:
    """An apartment on the dwelling index and the Bank of Israel's rates, and an account taxed as
    it goes: the index of the test data grows at one rate, the CPI at 2.5%."""
    taxes = {"base": "law", "timing": "yearly"}
    body = ask(client, x={"home": {**HOME, **HISTORICAL}}, y={"market": {**PLAN, "taxes": taxes}})
    adds_up(body)
    found = axes(body)
    assert found["inflation"]["plan"] == pytest.approx(0.025, abs=2e-3)
    # The prime track paid 4% + 1% before 2015 and 0.25% + 1% after: its average is between.
    assert (0.05 + 0.0125) / 2 < found["loan_rate"]["plan"] < 0.05
    assert (
        body["difference"]
        == ask(
            client,
            x={"home": {**HOME, **HISTORICAL}},
            y={"market": {**PLAN, "taxes": {"base": "nominal"}}},
            tax_base="law",
        )["difference"]
    )
    assert any("charged once, at the end" in note for note in body["assumptions"])


def test_own_deposits_on_other_days_are_the_engines(client: TestClient) -> None:
    """Deposits of both options, before the purchase, between its month dates and on them."""
    fifth = {"start": "2009-10-05", "amount": 9_000, "count": 60, "indexed": True}
    lump = [{"date": "2012-03-15", "amount": 50_000}]
    owned = {
        "x": {"home": HOME, "market": {**PLAN, "deposits": lump}},
        "y": {"market": {**PLAN, "recurring": [fifth]}},
    }
    body = ask(client, **owned, values={"market": 0.07})
    adds_up(body)
    without = ask(client, values={"market": 0.07})
    assert body["y"]["wealth"] > without["y"]["wealth"] + 60 * 9_000
    # Sold before the last of them: those after the sale are not made.
    adds_up(ask(client, **owned, values={"months": 24}))


def test_the_equity_stays_when_the_price_moves(client: TestClient) -> None:
    dear = ask(client, values={"price": 2_000_000})
    adds_up(dear)
    assert (axes(dear)["equity"]["value"], axes(dear)["equity"]["high"]) == (600_000, 2_000_000)
    # Below the equity the apartment is bought in cash: no loan is left and nothing is paid.
    cheap = ask(client, values={"price": 750_000, "equity": 1_000_000})
    adds_up(cheap)
    assert axes(cheap)["equity"]["value"] == 750_000
    assert not {"loan", "payments"} & {p["key"] for p in cheap["parts"]}


def test_the_purchase_tax_is_the_table_until_it_is_moved(client: TestClient) -> None:
    table = [{"up_to": 1_600_000, "rate_pct": 0}, {"up_to": None, "rate_pct": 8}]
    home = {**HOME, "purchase": {"tax_brackets": table}}

    def entry(**values: float) -> float:
        body = ask(client, x={"home": home}, values={"market": 0, **values})
        return -next(p["value"] for p in body["parts"] if p["key"] == "purchase")

    assert entry() == pytest.approx(600_000)
    assert entry(price=2_000_000) == pytest.approx(600_000 + 0.08 * 400_000)
    dear = ask(client, x={"home": home}, values={"price": 2_000_000}, axis="purchase_tax")
    adds_up(dear)
    assert axes(dear)["purchase_tax"]["value"] == pytest.approx(0.08 * 400_000 / 2_000_000)
    assert entry(purchase_tax=0.05) == pytest.approx(600_000 + 0.05 * 1_500_000)


def test_a_fee_or_a_tax_moves_for_both_accounts(client: TestClient) -> None:
    free = ask(client, y={"market": PLAN}, values={"gains_tax": 0, "management_fee": 0,
               "deposit_fee": 0, "buy_fee": 0, "sell_fee": 0, "betterment_tax": 0})  # fmt: skip
    assert not {"fees", "gains_tax", "betterment_tax"} & {p["key"] for p in free["parts"]}
    # Less tax for the market: the apartment is further behind.
    assert ask(client, tax_base="law")["difference"] < ask(client)["difference"]


def test_refinancing_and_the_surtax_bring_their_own_inputs(client: TestClient) -> None:
    plain = ask(client)
    body = ask(client, refinance=True, axis="refinance_rate")
    adds_up(body)
    found = axes(body)
    assert found["refinance_month"]["value"] == 60
    assert found["refinance_rate"]["value"] == pytest.approx(found["loan_rate"]["value"] - 0.01)
    assert body["plain"] == pytest.approx(plain["difference"])
    assert body["refinance_gain"] == pytest.approx(body["difference"] - plain["difference"])
    assert body["refinance_gain"] > 0
    # Its axes go with it: the curve falls back to the market's return.
    assert ask(client, axis="refinance_rate")["axis"] == "market"

    taxed = ask(client, surtax=True, values={"income": 1_000_000})
    adds_up(taxed)
    assert "surtax" in {p["key"] for p in taxed["parts"]}
    assert taxed["difference"] > plain["difference"]
    assert any("was not read" in note for note in taxed["assumptions"])


def test_an_apartment_paid_in_cash_has_no_loan_to_move(client: TestClient) -> None:
    home: dict[str, Any] = {**HOME, "equity": 1_500_000, "tracks": []}
    body = ask(client, x={"home": home}, refinance=True, values={"loan_rate": 0.02})
    adds_up(body)
    assert not {"loan_rate", "equity", "refinance_rate"} & axes(body).keys()


def test_a_value_outside_its_range_is_held_at_its_edge(client: TestClient) -> None:
    assert axes(ask(client, values={"vacancy": 0.2, "inflation": 9}))["inflation"]["value"] == 0.1


def test_any_inputs_together_add_up(client: TestClient) -> None:
    """Values drawn over every axis at once, on accounts with fees of their own: no refusal, the
    parts add up, and the curve passes through the answer."""
    rng = random.Random(7)
    dear = {**MARKET, "fees": {"deposit_pct": 0.1, "management_pct": 1.2, "monthly": 15}}
    let = {"mode": "rent_out", "monthly": 6_000, "vacancy_pct": 5, "tax_pct": 10}
    plan: dict[str, Any] = {
        "x": {"home": {**HOME, "rent": let}, "market": dear},
        "y": {"market": PLAN},
        "refinance": True,
        "surtax": True,
    }
    inputs = list(axes(ask(client, **plan)).values())
    assert len(inputs) > 20
    for _ in range(12):
        moved = rng.sample(inputs, rng.randint(1, len(inputs)))
        values = {a["id"]: rng.uniform(a["low"], a["high"]) for a in moved}
        body = ask(client, **plan, values=values, axis=rng.choice(inputs)["id"])
        adds_up(body)


def test_a_fee_moved_far_stays_a_fee_in_the_other_account(client: TestClient) -> None:
    """The market's 0.02% a year up to 2% is a hundredfold: the other's 1.2% stops at the end."""
    dear = {**MARKET, "fees": {"management_pct": 1.2}}
    body = ask(
        client,
        x={"home": HOME, "market": dear},
        y={"market": {**PLAN, "fees": {"management_pct": 0.02}}},
        axis="management_fee",
        values={"management_fee": 0.02},
    )
    adds_up(body)


def test_no_fees_is_none_in_both_accounts_when_the_market_has_none(client: TestClient) -> None:
    """The market option pays no fee and the apartment's account does: moved to zero, neither."""
    dear = {**MARKET, "fees": {"management_pct": 1.2, "deposit_pct": 0.5, "monthly": 15}}
    plan: dict[str, Any] = {
        # A rent above the bills, so the account beside the apartment holds something.
        "x": {"home": {**HOME, "rent": {"mode": "live", "monthly": 20_000}}, "market": dear},
        "axis": "management_fee",
    }
    typed = ask(client, **plan)
    adds_up(typed)
    assert axes(typed)["management_fee"]["value"] == 0
    assert "fees" in {p["key"] for p in typed["parts"]}
    none = {"management_fee": 0, "deposit_fee": 0, "monthly_fee": 0}
    free = ask(client, **plan, values=none)
    adds_up(free)
    assert "fees" not in {p["key"] for p in free["parts"]}


def test_the_curve_is_the_card_moved_there(client: TestClient) -> None:
    """The inputs that follow the moved one (the equity held to the price, the refinancing's month
    to the sale) follow it along the curve too."""
    asked: dict[str, Any] = {"values": {"equity": 700_000, "price": 500_000}, "refinance": True}
    for name, there in (("price", 1_000_000), ("months", 12), ("months", 360)):
        point = ask(client, **asked, axis=name)
        near = min(point["curve"], key=lambda p, to=there: abs(p["value"] - to))
        moved = {**asked["values"], name: near["value"]}
        card = ask(client, **{**asked, "values": moved}, axis=name)
        assert near["difference"] == pytest.approx(card["difference"], abs=0.01)


def test_among_more_options_the_pair_ends_at_its_own_sale(client: TestClient) -> None:
    """Another apartment sold later moves Compare's end and shares its money, not this pair's."""
    sale = "2015-01-15"
    alone = ask(client, end=sale)
    ran = client.post("/api/planner/run", json={**BASE, "end": sale}).json()
    assert alone["own"] == pytest.approx(ran["x"]["wealth"] - ran["y"]["wealth"])
    more = [{"home": {**HOME, "price": 2_000_000}}]
    later = ask(client, x={"home": HOME, "sold_on": sale}, more=more)
    assert axes(later)["months"]["plan"] == axes(alone)["months"]["plan"]
    assert later["own"] == pytest.approx(alone["own"])
    assert any(
        "their apartment's sale" in note for note in later["warnings"] + later["assumptions"]
    )


def test_a_plan_of_a_few_months_can_be_held_longer(client: TestClient) -> None:
    body = ask(client, end="2010-07-15", axis="months")
    adds_up(body)
    months = axes(body)["months"]
    assert (months["low"], months["value"], months["high"]) == (6, 6, 360)


def test_it_needs_one_apartment_and_a_mix(client: TestClient) -> None:
    def refused(**changes: Any) -> str:
        response = client.post("/api/planner/constant", json={**BASE, **changes})
        assert response.status_code == 422
        return response.json()["detail"]

    assert "one apartment" in refused(x={"home": HOME, "market": MARKET}, y={"home": HOME})
    assert "asset mix" in refused(y={})
