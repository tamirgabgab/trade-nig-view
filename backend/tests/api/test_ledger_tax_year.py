"""TX2 (ADR 0310): ``GET /api/ledger/tax-year`` against a year worked out by hand, against the
income page's years, and on the days around a year's end."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.rich_ledger import account, add, ok, put, rich_client, tax_settings, write_ledger

__all__ = ["rich_client"]


def _on(monkeypatch: pytest.MonkeyPatch, day: str) -> None:
    monkeypatch.setattr("app.api.ledger_allocation.israel_today", lambda: date.fromisoformat(day))
    monkeypatch.setattr("tests.api.rich_ledger.DAY", date.fromisoformat(day))  # the other pages'


def _sold(client: TestClient, a: int, symbol: str, day: str, cost: float, got: float) -> None:
    """100 units bought for ``cost`` in 2025 and sold for ``got`` on ``day``."""
    add(client, a, "2025-02-03", "buy", symbol=symbol, units=100, amount=cost)
    add(client, a, day, "sell", symbol=symbol, units=100, amount=got)


@pytest.fixture
def two(rich_client: TestClient) -> tuple[int, int]:
    """Nominal. A bank that withholds: 2026's gain of 10,000 and loss of 4,000, and 1,400 of tax
    rows. A broker that does not: a loss of 3,000, and 200 marked as paid in advance. A loss of 500
    came into 2026."""
    tax_settings(rich_client, tax_base="nominal")
    bank = account(rich_client, "Bank")
    broker = account(rich_client, "Broker")
    put(rich_client, f"accounts/{broker}/terms", {"tax_withheld": False})
    _sold(rich_client, bank, "WON", "2026-03-04", 10_000, 20_000)
    _sold(rich_client, bank, "LOST1", "2026-04-07", 9_000, 5_000)
    _sold(rich_client, broker, "LOST2", "2026-05-05", 5_000, 2_000)
    add(rich_client, bank, "2026-03-04", "tax", amount=1_400)
    put(rich_client, "advances/2026/1", {"paid": 200})
    put(rich_client, "carried-loss", {"amount": 500, "year": 2026})
    return bank, broker


def test_the_year_worked_out_by_hand(rich_client: TestClient, two: tuple[int, int]) -> None:
    """Together 10,000 - 4,000 - 3,000 - 500 = 2,500: 625 of tax. The bank by itself: 25% of
    6,000. The broker alone owes nothing, and 200 were paid: 200 too much. Closing them together
    gives back 25% of 3,500."""
    got = ok(rich_client, "tax-year")
    assert (got["as_of"], got["year"], got["years"]) == ("2026-11-24", 2026, [2026])
    of = got["of"]
    assert (of["gains"], of["losses"], of["carried_in"]) == (10_000, -7_000, 500)
    assert of["tax"] == pytest.approx(625)
    (bank,) = got["banks"]
    assert bank == {
        "account_id": two[0],
        "name": "Bank",
        "assumed": True,
        "tax": pytest.approx(1500),
        "recorded": 1400,
    }
    own = got["own"]
    assert (own["accounts"], own["assumed"]) == (["Broker"], [])
    assert (own["tax"], own["recorded"], own["advances"]) == (pytest.approx(0), 0, 200)
    assert own["left"] == pytest.approx(-200)
    assert got["between"] == pytest.approx(-875)
    # What the income page has left to pay is the same year, by what was really paid.
    paid = bank["recorded"] + own["recorded"] + own["advances"]
    assert of["left_to_pay"] == pytest.approx(bank["tax"] + own["tax"] + got["between"] - paid)
    assert (got["unused_own"], got["unused_carried"]) == (0, 0)
    assert got["free_gain"] == pytest.approx(0, abs=0.01)


def test_every_year_is_the_income_pages(rich_client: TestClient) -> None:
    ids = write_ledger(rich_client)
    tax_settings(rich_client, incomes_ils={2026: 600_000})
    before = ok(rich_client, "transactions")
    years = {y["year"]: y for y in ok(rich_client, "income", fetch=False)["years"]}
    page = ok(rich_client, "tax-year")
    assert page["years"] == sorted(years, reverse=True)
    for year, row in years.items():
        got = ok(rich_client, "tax-year", year=year)
        assert got["of"] == row
        parts = sum(b["tax"] for b in got["banks"]) + got["own"]["tax"] + got["between"]
        paid = row["tax_paid"] + row["advance_paid"]
        assert parts == pytest.approx(got["due"], abs=1e-6)
        assert parts - paid == pytest.approx(row["left_to_pay"], abs=1e-6)
        assert got["unused_own"] + got["unused_carried"] == pytest.approx(row["carried_out"])
        over = year < 2026
        assert (got["venues"] == []) is over
        assert (got["surtax_room"] is None) is over
        assert (got["free_gain"] is None) is (got["free_gain_abroad"] is None) is over
    room = page["surtax_room"]
    assert room["left"] == pytest.approx(721_560 - 600_000 - room["capital"])
    assert room["capital"] > 0
    assert {b["account_id"] for b in page["banks"]} == {ids["Bank"]}
    assert ok(rich_client, "transactions") == before  # nothing was written


def test_a_year_that_is_over_keeps_its_surtax(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """TX5 (ADR 0313). 200,000 of gains on 700,000 a year: 50,000, and 3% of the 178,440 above the
    threshold. On 1 January 2027 the year owes the same, and the new one is counted with 2026's
    income until it has its own, which moves nothing of 2026."""
    tax_settings(rich_client, tax_base="nominal", incomes_ils={2026: 700_000})
    _sold(rich_client, account(rich_client, "Bank"), "WON", "2026-03-04", 10_000, 210_000)
    surtax = pytest.approx(0.03 * 178_440)
    due = pytest.approx(50_000 + 0.03 * 178_440)

    def taxes(year: int = 2026) -> tuple[Any, ...]:
        page = ok(rich_client, "tax-year", year=year)
        (row,) = (y for y in ok(rich_client, "income")["years"] if y["year"] == year)
        (cost,) = (y for y in ok(rich_client, "costs")["years"] if y["year"] == year)
        my_tax = ok(rich_client, "decisions")["after_tax"]["my_tax"]
        own = page["own"]["tax"]
        return page["due"], own, row["surtax"], row["left_to_pay"], cost["sales_tax"], my_tax

    assert taxes() == (due, surtax, surtax, due, due, due)
    _on(monkeypatch, "2027-01-01")
    for incomes in ({2026: 700_000}, {2026: 700_000, 2027: 0}):
        tax_settings(rich_client, incomes_ils=incomes)
        assert taxes() == (due, surtax, surtax, due, due, due)
        over = ok(rich_client, "tax-year", year=2026)
        assert over["surtax_room"] is None
        assert over["income"] == {"amount": 700_000, "since": 2026}
        assert "surtax" not in " ".join(over["not_modelled"]).lower()
        new, since = ok(rich_client, "tax-year"), max(incomes)
        assert new["income"] == {"amount": incomes[since], "since": since}
        assert new["surtax_room"]["left"] == pytest.approx(721_560 - incomes[since])


def test_a_year_before_the_first_income_says_its_surtax_is_missing(
    rich_client: TestClient,
) -> None:
    write_ledger(rich_client)
    tax_settings(rich_client, incomes_ils={2026: 700_000})
    first = ok(rich_client, "tax-year")["years"][-1]
    assert first < 2026
    past = ok(rich_client, "tax-year", year=first)
    assert (past["income"], past["of"]["surtax"]) == (None, None)
    assert "surtax" in " ".join(past["not_modelled"]).lower()


def test_where_each_holding_is_sold_and_until_when(rich_client: TestClient) -> None:
    write_ledger(rich_client)
    got = {v["venue"]: v for v in ok(rich_client, "tax-year")["venues"]}
    assert list(got) == ["new_york", "tel_aviv", "london", "crypto", "fund"]
    # The study fund pays no tax, so its TA35.TA has no last day; the Model's MSFT is not real.
    assert got["tel_aviv"]["symbols"] == ["TEVA.TA"]
    assert got["new_york"]["symbols"] == ["AAPL", "JPM", "NVDA", "XLF"]
    assert got["fund"] == {"venue": "fund", "symbols": ["LOST", "PRIV"], "days": None}
    assert got["london"] == {
        "venue": "london",
        "symbols": [],
        "days": {
            "trade": "2026-12-31",
            "trade_settles": "2027-01-05",
            "safe": "2026-12-29",
            "safe_settles": "2026-12-31",
        },
    }


@pytest.mark.parametrize(
    ("bank", "symbols"),
    [("unknown", ["AAPL", "TEVA.TA"]), ("settlement", ["AAPL", "TEVA.TA"]), ("trade", [])],
)
def test_a_sale_of_the_last_days_that_settled_in_january(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch, bank: str, symbols: list[str]
) -> None:
    """On 30 December 2025 a sale still settled on the 31st in New York and in Tel Aviv, and two
    days later in London; the next day's settled in January."""
    _on(monkeypatch, "2026-01-08")
    a = account(rich_client, "Bank")
    _sold(rich_client, a, "JPM", "2025-12-30", 1_000, 1_100)
    _sold(rich_client, a, "AAPL", "2025-12-31", 1_000, 1_100)
    add(rich_client, a, "2025-03-03", "buy", symbol="TEVA.TA", units=50, amount=900)
    add(rich_client, a, "2025-04-03", "buy", symbol="TEVA.TA", units=50, amount=950)
    add(rich_client, a, "2025-12-31", "sell", symbol="TEVA.TA", units=100, amount=3_000)
    tax_settings(rich_client, bank_year=bank, tax_base="nominal")
    got = ok(rich_client, "tax-year", year=2025)
    assert got["bank_year"] == bank
    assert [x["symbol"] for x in got["turned"]] == symbols  # a sale of two lots once
    for x in got["turned"]:
        want = {"AAPL": "2026-01-02", "TEVA.TA": "2026-01-01"}[x["symbol"]]
        assert (x["account"], x["day"], x["settles"]) == ("Bank", "2025-12-31", want)
    # A mutual fund's days are its own: each of its sales of December is named, with no day.
    for day in ("2025-11-28", "2025-12-15"):
        add(rich_client, a, day, "buy", symbol="5113022", units=10, amount=100)
        add(rich_client, a, day, "sell", symbol="5113022", units=10, amount=100)
    funds = [x for x in ok(rich_client, "tax-year", year=2025)["turned"] if x["settles"] is None]
    assert [(x["symbol"], x["day"]) for x in funds] == (
        [] if bank == "trade" else [("5113022", "2025-12-15")]
    )
    # The sale is of the year of its trade whatever the bank counts.
    assert got["of"]["gains"] == pytest.approx(100 + 100 + 1_150)
    assert ok(rich_client, "tax-year")["turned"] == []


def test_the_first_day_of_a_year_and_an_empty_ledger(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _on(monkeypatch, "2027-01-01")
    empty = ok(rich_client, "tax-year")
    assert (empty["year"], empty["years"], empty["banks"]) == (2027, [2027], [])
    zero = ("gains", "losses", "tax", "left_to_pay", "more_without")
    assert [empty["of"][k] for k in zero] == [0] * 5
    assert (empty["own"]["left"], empty["between"]) == (0, 0)
    write_ledger(rich_client)
    got = ok(rich_client, "tax-year")
    assert (got["year"], got["years"][0], got["years"][1]) == (2027, 2027, 2026)
    assert got["of"]["carried_in"] == ok(rich_client, "tax-year", year=2026)["of"]["carried_out"]
    assert got["venues"][0]["days"]["safe"] == "2027-12-30"


def test_a_year_that_has_not_started_is_refused(rich_client: TestClient) -> None:
    got = rich_client.get("/api/ledger/tax-year", params={"year": 2027})
    assert (got.status_code, got.json()["detail"]) == (422, "The tax year 2027 has not started")
    assert rich_client.get("/api/ledger/tax-year", params={"year": "x"}).status_code == 422


def test_dollars_with_no_rate_are_refused(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.api import ledger_performance  # noqa: PLC0415 - only here

    write_ledger(rich_client)

    def none(*_: Any) -> Any:
        from app.errors import DataUnavailableError  # noqa: PLC0415 - only here

        raise DataUnavailableError("no rate")

    monkeypatch.setattr(ledger_performance, "official_usd_ils", none)
    got = rich_client.get("/api/ledger/tax-year")
    assert got.status_code == 422
    assert "No Bank of Israel dollar rate" in got.json()["detail"]
