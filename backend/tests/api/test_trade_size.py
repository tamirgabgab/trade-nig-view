"""``/api/trade-plan/size``, ``/api/trade-plan/check-list`` and ``/api/day-entries`` (DT4, DT5,
ADR 0126) on the synthetic e2e universe, offline, on a fixed clock."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import agents as agents_api
from app.api import trade_size
from app.api.accounts import Book, BookClosed
from app.data.bar_service import BarService
from app.models.bars import Interval

#: 15:59:30 in New York on the e2e data's last day: AAPL's last 1m bar (20:59, close 22.92) is
#: 30 s old.
NOW = datetime(2026, 11, 20, 20, 59, 30, tzinfo=UTC)
LATE = {"window_start": "09:45", "window_end": "16:00"}


@pytest.fixture
def api(e2e_client: TestClient) -> TestClient:
    app = cast(FastAPI, e2e_client.app)
    app.dependency_overrides[agents_api.clock] = lambda: NOW
    service = cast(BarService, app.state.bar_service)
    service.history(service.resolve("AAPL"), Interval.MIN1)  # the cache a quote reads
    service.daily(service.resolve("MSFT"))  # MSFT has no 1m bars: its quote is a day old
    return e2e_client


def size(api: TestClient, status: int = 200, **body: Any) -> Any:
    request = {"symbol": "AAPL", "entry": 23.0, "stop": 22.5, "target": 24.0,
               "immediate": True, "check": LATE, **body}  # fmt: skip
    r = api.post("/api/trade-plan/size", json=request)
    assert r.status_code == status, r.text
    return r.json()


def test_a_size_at_a_fresh_price_and_its_check(api: TestClient) -> None:
    got = size(api)
    assert got["side"] == "long"
    assert got["fresh"] == {"price": 22.92, "age_s": 30.0, "source": "bar", "fresh": True}
    # a long's fresh price below its entry does not lower it; risk 0.5, reward 1
    assert (got["price"], got["resized"], got["reward_risk"]) == (23.0, False, 2.0)
    units = {r["id"]: r["units"] for r in got["rows"]}
    # max loss 100 / 0.5; cap 2,500 / 23; order 25,000 / 23; cash 9,500 / 23; thin: 25 / 0.5
    assert units == {"max_loss": 200, "position_cap": 108, "largest_order": 1086,
                     "cash": 413, "kelly": None, "ladder": 50}  # fmt: skip
    assert (got["units"], got["binding"]) == (50, "ladder")
    assert got["ladder"] == {"level": "thin", "cap": 0.25, "criteria": []}
    assert got["account"] == {"source": "settings", "name": None, "equity": 10_000, "cash": 10_000}
    assert got["check"]["passed"]
    assert got["check"]["loss"] == pytest.approx(25)


def test_a_stale_price_and_a_closed_window_block_with_their_fixes(api: TestClient) -> None:
    got = size(api, check={})  # 09:45 to 15:30: 15:59 is past it
    reasons = {r["code"]: r for r in got["check"]["reasons"]}
    assert not got["check"]["passed"]
    assert reasons["window"]["block"]
    assert reasons["window"]["fix"]
    stale = size(api, sizing={"quote_max_age_min": 0.1})  # 6 s
    assert not stale["fresh"]["fresh"]
    assert "price_age" in {r["code"] for r in stale["check"]["reasons"]}
    flat = size(api, stop=23.0)  # the stop on the entry: refused, not an error
    assert (flat["refused"], flat["units"]) == ("stop_side", 0)


def test_kelly_and_the_ladder_from_a_history_run(api: TestClient) -> None:
    edge = {"target": 60, "stop": 40, "neither": 25, "low": 0.55, "high": 0.65, "win": 2.0,
            "loss": -1.0, "recent_target": 8, "recent_stop": 6}  # fmt: skip
    got = size(api, edge=edge)
    assert got["ladder"]["level"] == "strong"
    assert got["kelly"] == pytest.approx(0.5 * (0.55 - 0.45 / 2))
    assert got["neither"] == pytest.approx(0.2)
    model = size(api, edge=edge, model=True)  # a model's ticket: no Kelly, no ladder
    assert {r["id"] for r in model["rows"]} == {"max_loss", "position_cap", "largest_order", "cash"}
    assert model["kelly"] is None


def test_todays_entries_count_in_the_check(api: TestClient) -> None:
    assert api.get("/api/day-entries").json() == []
    entry = {"symbol": "AAPL", "side": "long", "entry": 23.0, "stop": 22.5, "units": 10}
    added = api.post("/api/day-entries", json=entry).json()
    assert added["day"] == "2026-11-20"
    got = size(api)
    assert [c["source"] for c in got["counted"]] == ["list"]
    assert got["counted"][0]["rho"] == 1.0
    assert "duplicate" in {r["code"] for r in got["check"]["reasons"] if r["block"]}
    assert api.delete(f"/api/day-entries/{added['id']}").status_code == 204
    assert api.get("/api/day-entries").json() == []
    assert api.delete(f"/api/day-entries/{added['id']}").status_code == 404


def test_an_unknown_account_is_not_found(api: TestClient) -> None:
    size(api, 404, account_id="nobody")


def test_a_list_splits_the_budget_and_checks_in_order(api: TestClient) -> None:
    rows = [
        {"symbol": "AAPL", "entry": 23.0, "stop": 22.5, "target": 24.0, "weight": 1},
        {"symbol": "MSFT", "entry": 100.0, "stop": 98.0, "target": 104.0, "weight": 3},
        {"symbol": "AAPL", "entry": 23.0, "stop": 22.5, "target": 24.0, "weight": 1},
    ]
    r = api.post("/api/trade-plan/check-list", json={"rows": rows, "budget": 5_000, "check": LATE})
    assert r.status_code == 200, r.text
    got = r.json()
    assert got["room"] == pytest.approx(4_750)  # a 5% buffer
    slices = [x["slice"] for x in got["rows"]]
    # 950, 2,850, 950 by weight; MSFT's capped at 25% of 10,000 and its 350 shared 1:1
    assert slices == pytest.approx([1_125, 2_500, 1_125])
    assert got["rows"][1]["why"] == "capped"
    assert sum(slices) + got["unspent"] == pytest.approx(4_750)
    assert [x["check"]["passed"] for x in got["rows"]] == [True, False, False]
    assert "price_age" in {c["code"] for c in got["rows"][1]["check"]["reasons"]}
    assert "duplicate" in {c["code"] for c in got["rows"][2]["check"]["reasons"]}


def test_a_list_spends_the_cash_of_the_rows_that_passed(api: TestClient) -> None:
    rows = [
        {"symbol": "AAPL", "entry": 23.0, "stop": 22.5, "target": 24.0},
        {"symbol": "MSFT", "entry": 100.0, "stop": 98.0, "target": 104.0},
    ]
    body = {"rows": rows, "budget": 5_000, "check": LATE, "sizing": {"cash": 1_000}}
    r = api.post("/api/trade-plan/check-list", json=body)
    assert r.status_code == 200, r.text
    got = r.json()["rows"]
    # AAPL: (1,000 - the 500 buffer) / 23 = 21; it passes, so 483 of the cash is spent
    assert (got[0]["units"], got[0]["binding"], got[0]["check"]["passed"]) == (21, "cash", True)
    # MSFT: 1,000 - 483 is under the buffer: nothing left
    assert (got[1]["units"], got[1]["binding"]) == (0, "cash")


def test_an_earnings_date_inside_the_trade_warns_and_never_blocks(api: TestClient) -> None:
    """DT8: the drawing's span against the user's date; no span (an agent's ticket) adds nothing."""
    entry = int(NOW.timestamp()) - 29 * 60  # 15:30 New York, Friday 20 Nov 2026
    span = {"interval": "5m", "entry_time": entry, "bars": 12}  # into Monday's session
    plain = size(api)
    assert [r["code"] for r in plain["check"]["reasons"]] == [
        r["code"] for r in size(api, trade=None)["check"]["reasons"]
    ]
    unknown = size(api, trade=span)["check"]
    (reason,) = [r for r in unknown["reasons"] if r["code"] == "earnings"]
    assert reason == {"code": "earnings", "block": False,
                      "text": "Earnings date unknown: none entered (News tab)",
                      "fix": "Enter the next report's date in the News tab"}  # fmt: skip
    assert unknown["passed"] == plain["check"]["passed"]
    api.put("/api/earnings/AAPL", json={"date": "2026-11-20", "when": "after_close"})
    inside = size(api, trade=span)["check"]
    (reason,) = [r for r in inside["reasons"] if r["code"] == "earnings"]
    assert reason["text"] == "Earnings inside the trade: 2026-11-20, after the close"
    assert (reason["block"], inside["passed"]) == (False, plain["check"]["passed"])
    api.put("/api/earnings/AAPL", json={"date": "2026-12-10", "when": "before_open"})
    outside = size(api, trade=span)["check"]
    assert "earnings" not in {r["code"] for r in outside["reasons"]}


def test_the_odds_under_break_even_warn_and_never_block(api: TestClient) -> None:
    # DT14: entry 23, stop 22.5, target 24: R = 2, break-even 1 / 3
    plain = size(api)
    assert "odds_p" not in plain  # an input only
    assert size(api, odds_p=None) == plain  # none sent, none read: DT5 as it was
    reached = size(api, odds_p=1 / 3)
    assert reached["check"] == plain["check"]  # at break-even it reaches it (DT12's rule)
    (rule,) = [r for r in reached["explain"]["rules"] if r["code"] == "odds"]
    assert (rule["state"], rule["value"], rule["threshold"]) == ("pass", 1 / 3, 1 / 3)
    under = size(api, odds_p=0.3)
    (reason,) = [r for r in under["check"]["reasons"] if r["code"] == "odds"]
    assert reason["block"] is False
    assert reason["text"] == (
        "The calibrated probability 30.00% is under break-even 33.33% (before costs)"
    )
    (rule,) = [r for r in under["explain"]["rules"] if r["code"] == "odds"]
    assert (rule["state"], rule["note"]) == ("warn", reason["text"])
    # only the reason and its card row are new: the size, the verdict and every other number stay
    for got in (reached, under):
        got["check"]["reasons"] = [r for r in got["check"]["reasons"] if r["code"] != "odds"]
        got["explain"]["rules"] = [r for r in got["explain"]["rules"] if r["code"] != "odds"]
        assert got == plain
    # a check that blocks stays blocked, with the warning beside its reasons
    blocked = size(api, check={}, odds_p=0.1)
    assert not blocked["check"]["passed"]
    assert {"window", "odds"} <= {r["code"] for r in blocked["check"]["reasons"]}
    size(api, 422, odds_p=1.2)


def test_a_trade_closed_today_is_not_in_the_correlated_bet(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DT16's review (DT-D2, ADR 0139): a paper account's trade closed today counts in the day's
    risk and trades (ADR 0126), not as an open position the new one is correlated with."""
    closed = BookClosed("AAPL", 1, 23.0, int(NOW.timestamp()) - 3600, 90.0)
    book = Book("paper", 10_000.0, 10_000.0, [], [closed])

    def account_book(_desk: object, _id: str) -> Book:
        return book

    monkeypatch.setattr(trade_size, "account_book", account_book)
    got = size(api, account_id="paper")
    assert [(c["source"], c["closed"]) for c in got["counted"]] == [("account", True)]
    assert got["rows"][0]["id"] == "max_loss"
    units = {r["id"]: r["units"] for r in got["rows"]}
    assert "correlated" not in units  # 100 - 1.0 * 90 would have left 20 units
    assert got["check"]["correlated"] == pytest.approx(got["check"]["loss"])
    assert got["check"]["day_risk"] == pytest.approx(got["check"]["loss"] + 90.0)
