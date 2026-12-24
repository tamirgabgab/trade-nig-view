"""``/api/planner``: the depth table and the market account on the offline test fixtures.

AAA: closes 101 .. 119 (one a day from 2026-01-26), a 2 % dividend on 2026-02-09, 1h bars from
2026-02-05. No ``ILS=X`` fixture, so USD/ILS is the Bank of Israel's snapshot.
"""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

BASE: dict[str, Any] = {
    "assets": [{"symbol": "AAA"}],
    "use_fx": False,
    "deposits": [{"date": "2026-01-26", "amount": 1010}],
    "end": "2026-02-20",
    "taxes": {"gains_pct": 0, "dividend_pct": 0},
}


def run(client: TestClient, **changes: Any) -> dict[str, Any]:
    response = client.post("/api/planner/market", json={**BASE, **changes})
    assert response.status_code == 200, response.text
    return response.json()


def test_depth_table_reports_each_ticker_and_its_errors(client: TestClient) -> None:
    body = {"assets": [{"symbol": "aaa"}, {"symbol": "NOPE"}, {"symbol": "A B"}]}
    rows = client.post("/api/planner/assets", json=body).json()
    assert rows[0] == {
        "symbol": "AAA",
        "currency": "USD",
        "first": "2026-01-26",
        "last": "2026-02-20",
        "bars": 19,
        "has_dividends": True,
        "sell_date": None,
        "sell_price": None,
        "sell_fx": None,
        "error": None,
    }
    assert rows[1]["symbol"] == "NOPE"
    assert "No 1D data" in rows[1]["error"]
    assert rows[2]["error"] == "'A B' is not a ticker"


def test_one_deposit_without_fx_fees_or_tax(client: TestClient) -> None:
    body = run(client)
    summary = body["summary"]
    # 10 units at 101; the 2 % dividend is reinvested; sold at 119.
    assert summary["value"] == pytest.approx(10 * 119 / 0.98)
    assert summary["deposited"] == 1010
    assert summary["tax"] == 0
    assert body["earliest_start"] == "2026-01-26"
    assert body["fx_market_from"] is None
    assert body["warnings"] == []
    sold = body["assets"][0]
    assert (sold["sell_date"], sold["sell_price"], sold["sell_fx"]) == ("2026-02-20", 119.0, 1.0)
    (row,) = body["deposits"]
    assert row["lots"] == [
        {"symbol": "AAA", "date": "2026-01-26", "price": 101.0, "fx": 1.0, "units": 10.0,
         "cost": 1010.0, "value": pytest.approx(10 * 119 / 0.98)}
    ]  # fmt: skip
    # One month end (January) and the end of the plan.
    assert [p["date"] for p in body["path"]] == ["2026-01-31", "2026-02-20"]
    assert body["path"][0]["value"] == pytest.approx(10 * 105)


def test_taxes_and_fees_reach_the_summary(client: TestClient) -> None:
    summary = run(
        client,
        taxes={"gains_pct": 25, "dividend_pct": 25},
        fees={"deposit_pct": 1, "buy_pct": 0.5, "sell_pct": 0.5, "monthly_fee": 5},
    )["summary"]
    assert summary["deposit_fees"] == pytest.approx(10.1)
    assert summary["account_fees"] == pytest.approx(5.0)
    assert summary["dividend_tax"] > 0
    assert summary["tax"] == pytest.approx(0.25 * summary["taxable_gain"])
    assert summary["net_value"] == pytest.approx(summary["proceeds"] - summary["tax"])
    assert summary["net_gain"] == pytest.approx(summary["net_value"] - 1010)
    assert summary["xirr_net"] < summary["xirr_gross"]


def test_dollar_assets_use_the_bank_of_israel_rate_when_yahoo_has_none(client: TestClient) -> None:
    body = run(client, use_fx=True)
    (lot,) = body["deposits"][0]["lots"]
    assert lot["fx"] == 3.137  # 2026-01-26
    assert lot["units"] == pytest.approx(1010 / 3.137 / 101)
    assert body["summary"]["value"] == pytest.approx(lot["units"] * 119 / 0.98 * 3.123)
    assert body["fx_market_from"] is None
    assert any("Bank of Israel rate is used" in w for w in body["warnings"])


def test_a_plan_records_its_dollar_source_and_a_saved_one_keeps_its_numbers(
    client: TestClient,
) -> None:
    """DEF5 (ADR 0129): a plan saved before it has no ``fx_source`` and keeps Yahoo's rule; a new
    one asks for the Bank of Israel's. Without ``ILS=X`` both read the official rate alone."""
    saved = run(client, use_fx=True)
    new = run(client, use_fx=True, fx_source="boi")
    assert (saved["fx_source"], new["fx_source"]) == ("yahoo", "boi")
    assert new["usd_ils_last"] == 3.123  # the totals' day's rate, for Settings' home currency
    assert saved["summary"] == new["summary"]
    assert saved["deposits"] == new["deposits"]
    assert run(client)["fx_source"] is None  # no dollar: no rate read


def test_recurring_deposits_and_the_real_result(client: TestClient) -> None:
    body = run(
        client,
        deposits=[],
        recurring=[{"start": "2026-01-26", "amount": 100, "every_months": 1, "count": 12}],
        inflation={"mean_pct": 10},
    )
    # Only the deposits before the end date count: the February one falls after it.
    assert [d["date"] for d in body["deposits"]] == ["2026-01-26"]
    assert body["warnings"] == ["Deposits on or after the end date are left out"]
    # Monthly steps over 25 days: about the yearly rate (months differ in length).
    assert body["summary"]["inflation_yearly"] == pytest.approx(0.10, abs=0.01)
    assert body["summary"]["net_value_real"] < body["summary"]["net_value"]


def cpi_level(day: str) -> float:
    """Golden: 10 % a year in equal monthly steps from January 2026, geometric inside a month."""
    d = date.fromisoformat(day)
    month = calendar.monthrange(d.year, d.month)[1]
    months = (d.year - 2026) * 12 + (d.month - 1) + (d.day - 1) / month
    return 1.10 ** (months / 12)


@pytest.mark.parametrize("timing", ["end", "yearly"])
def test_the_path_in_shekels_of_the_first_deposit(client: TestClient, timing: str) -> None:
    """UI1: each value over the CPI's rise since the first deposit's day, against a scalar loop;
    the last one agrees with the net value, real."""
    taxes = {"gains_pct": 25, "timing": timing}
    flat = run(client, taxes=taxes, inflation={"mean_pct": 0})
    assert [p["real"] for p in flat["path"]] == pytest.approx([p["value"] for p in flat["path"]])

    body = run(client, taxes=taxes, inflation={"mean_pct": 10})
    summary = body["summary"]
    assert len(body["path"]) > 1
    for point in body["path"]:
        rise = cpi_level(point["date"]) / cpi_level("2026-01-26")
        assert rise > 1
        assert point["real"] == pytest.approx(point["value"] / rise, rel=1e-9)
    last = body["path"][-1]
    assert last["real"] / last["value"] == pytest.approx(
        summary["net_value_real"] / summary["net_value"]
    )


def test_a_deposit_with_a_time_fills_from_the_hourly_bar(client: TestClient) -> None:
    # 17:00 in Israel on 2026-02-05 is 15:00 UTC: inside the 14:30 bar (open 108, close 108.1429).
    timed = [{"date": "2026-02-05", "amount": 1000, "time": "17:00"}]
    close = run(client, deposits=timed)["deposits"][0]["lots"][0]
    assert close["price"] == 108.1429
    linear = run(client, deposits=timed, fill={"mode": "linear"})["deposits"][0]["lots"][0]
    assert linear["price"] == pytest.approx(108.0 + 0.5 * 0.1429)
    # Before the hourly data starts, the time is a position in the daily bar: 17:00 in Israel is
    # 10:00 in New York, half an hour into a 6.5 hour session.
    early = run(
        client,
        deposits=[{"date": "2026-01-27", "amount": 1000, "time": "17:00"}],
        fill={"mode": "linear"},
    )["deposits"][0]["lots"][0]
    assert early["price"] == pytest.approx(101.0 + (0.5 / 6.5) * (102.0 - 101.0))


def test_a_timed_deposit_buys_on_the_exchanges_date_of_that_moment(client: TestClient) -> None:
    # 23:00 on 2026-01-27 in Honolulu is 04:00 on the 28th in New York: before the 28th's open,
    # not after the 27th's close (the bar of the request's own date, a price from before it).
    late = [{"date": "2026-01-27", "amount": 1000, "time": "23:00"}]
    lot = run(client, deposits=late, timezone="Pacific/Honolulu", fill={"mode": "linear"})
    opened = run(client, deposits=[{"date": "2026-01-28", "amount": 1000}], fill={"mode": "open"})
    got, want = lot["deposits"][0]["lots"][0], opened["deposits"][0]["lots"][0]
    assert (got["date"], got["price"]) == ("2026-01-28", want["price"])
    # After the close it waits for the next open, whatever the zone says of that moment: 01:00
    # on the 28th in Jerusalem and 23:30 on the 27th are both after the 27th's close.
    for day, time in (("2026-01-28", "01:00"), ("2026-01-27", "23:30")):
        night = [{"date": day, "amount": 1000, "time": time}]
        lot = run(client, deposits=night, fill={"mode": "linear"})["deposits"][0]["lots"][0]
        assert (lot["date"], lot["price"]) == ("2026-01-28", want["price"]), time
    # A first deposit bought before its own date (Tokyo's morning is New York's afternoon) keeps
    # the bar it lands on.
    tokyo = [{"date": "2026-01-28", "amount": 1000, "time": "05:00"}]
    lot = run(client, deposits=tokyo, timezone="Asia/Tokyo", fill={"mode": "linear"})
    early = lot["deposits"][0]["lots"][0]
    assert early["date"] == "2026-01-27"


@pytest.mark.parametrize(
    ("changes", "detail"),
    [
        ({"deposits": []}, "at least one deposit"),
        (
            {"deposits": [{"date": "2026-01-05", "amount": 100}]},
            "AAA has no data before 2026-01-26",
        ),
        ({"end": "2026-01-26"}, "after the first deposit"),
        ({"inflation": {"mode": "historical"}, "deposits": [{"date": "1990-01-01", "amount": 1}]},
         "from 1994"),
        ({"assets": [{"symbol": "A B"}]}, "not a ticker"),
    ],
)  # fmt: skip
def test_plans_that_cannot_run_are_422(
    client: TestClient, changes: dict[str, Any], detail: str
) -> None:
    response = client.post("/api/planner/market", json={**BASE, **changes})
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_plan"
    assert detail in response.json()["detail"]


def test_a_timed_deposit_on_a_day_without_trading_buys_at_the_next_open(
    client: TestClient,
) -> None:
    # Saturday 2026-01-31, 20:00 in Israel: the purchase lands on Monday's bar (open 105).
    saturday = [{"date": "2026-01-31", "amount": 1000, "time": "20:00"}]
    lot = run(client, deposits=saturday, fill={"mode": "linear"})["deposits"][0]["lots"][0]
    assert (lot["date"], lot["price"]) == ("2026-02-02", 105.0)


def test_an_end_date_long_after_the_data_or_before_the_first_deposit_is_422(
    client: TestClient,
) -> None:
    late = client.post("/api/planner/market", json={**BASE, "end": "2031-02-20"})
    assert (late.status_code, late.json()["code"]) == (422, "invalid_plan")
    assert "AAA has no data after 2026-02-20" in late.json()["detail"]
    early = client.post(
        "/api/planner/market",
        json={**BASE, "end": "2025-10-01", "inflation": {"sd_pct": 1, "seed": 1}},
    )
    assert (early.status_code, early.json()["code"]) == (422, "invalid_plan")
    assert "after the first deposit" in early.json()["detail"]


def test_an_unknown_time_zone_is_a_validation_error(client: TestClient) -> None:
    bad = client.post("/api/planner/market", json={**BASE, "timezone": "Mars/Phobos"})
    assert (bad.status_code, bad.json()["code"]) == (422, "validation_error")


@pytest.mark.parametrize(
    "changes",
    [
        {"fill": {"mode": "linear", "seed": -1}},
        {"inflation": {"sd_pct": 1, "seed": -1}},
        {"recurring": [{"start": "9999-12-01", "amount": 10}]},  # past the calendar's end
        {"timezone": "a" * 300},  # too long a file name for the zone database
    ],
)
def test_fields_beyond_their_range_are_validation_errors(
    client: TestClient, changes: dict[str, Any]
) -> None:
    # Each was a 500 (V4-3, V4-4, V4-8).
    bad = client.post("/api/planner/market", json={**BASE, **changes})
    assert (bad.status_code, bad.json()["code"]) == (422, "validation_error")


def test_bad_fields_and_missing_data(client: TestClient) -> None:
    bad = client.post("/api/planner/market", json={**BASE, "taxes": {"gains_pct": 150}})
    assert (bad.status_code, bad.json()["code"]) == (422, "validation_error")
    missing = client.post("/api/planner/market", json={**BASE, "assets": [{"symbol": "NOPE"}]})
    assert (missing.status_code, missing.json()["code"]) == (503, "data_unavailable")


def test_a_date_error_names_its_input_and_a_fix_that_clears_it(client: TestClient) -> None:
    """The fix (ADR 0081): applied as the form would, the run goes through."""

    def refused(**changes: Any) -> dict[str, Any]:
        response = client.post("/api/planner/market", json={**BASE, **changes})
        assert response.status_code == 422, response.text
        return response.json()

    early = refused(deposits=[{"date": "2026-01-05", "amount": 1000}])
    assert (early["field"], early["fix"]) == ("deposits", "2026-01-26")
    run(client, deposits=[{"date": early["fix"], "amount": 1000}])
    # A timed deposit bought the day before its date keeps that day inside the data.
    tokyo = {"timezone": "Asia/Tokyo", "fill": {"mode": "linear"}}
    timed = refused(deposits=[{"date": "2026-01-26", "amount": 1000, "time": "05:00"}], **tokyo)
    assert (timed["field"], timed["fix"]) == ("deposits", "2026-01-27")
    run(client, deposits=[{"date": timed["fix"], "amount": 1000, "time": "05:00"}], **tokyo)
    # Too late: the sale moves to the last bar (in a mix, the last bar every asset has: the unit
    # tests).
    late = refused(end="2031-02-20")
    assert (late["field"], late["fix"]) == ("sell", "2026-02-20")
    run(client, end=late["fix"])
    # An error about an input with no single answer names the input only.
    before = refused(end="2026-01-26")
    assert before["field"] == "sell"
    assert "fix" not in before
    # An error about no input carries neither.
    assert {"field", "fix"}.isdisjoint(refused(deposits=[]))
