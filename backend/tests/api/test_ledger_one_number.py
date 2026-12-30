"""WV9 (ADR 0274): one number on every screen, also on the ledger's first day, with a row typed
ahead, after midnight in Israel and with no dollar rate at all."""

from __future__ import annotations

from datetime import UTC, date, datetime, tzinfo
from typing import Any, Self

import pytest
from fastapi.testclient import TestClient

from app.api import ledger_performance
from app.errors import DataUnavailableError
from tests.api.rich_ledger import account, add, ok, put, rich_client, write_ledger

__all__ = ["rich_client"]


def test_a_models_row_typed_ahead_moves_no_real_number(rich_client: TestClient) -> None:
    ids = write_ledger(rich_client)
    model = ids["Model"]

    def real() -> Any:
        got = ok(rich_client, "overview")
        del got["accounts"][str(model)]
        return got | {"holdings": [h for h in got["holdings"] if h["account_id"] != model]}

    before = real()
    dollars: dict[str, Any] = {"currency": "USD"}
    add(rich_client, model, "2026-12-10", "deposit", amount=1000, **dollars)
    add(rich_client, model, "2026-12-11", "buy", symbol="AAPL", units=5, amount=900, **dollars)
    assert real() == before
    # The Model's own number is the same on every screen, its row ahead in it.
    now = ok(rich_client, "overview")
    value = ok(rich_client, "performance", account_id=model)["value"][-1]
    assert now["accounts"][str(model)]["value"] == pytest.approx(value)
    assert (model, "AAPL") in {(h["account_id"], h["symbol"]) for h in now["holdings"]}
    units = ok(rich_client, "explain", number="units", account_id=model, symbol="AAPL")
    assert units["value"] == pytest.approx(5)
    # Its explanation makes the number of /if-sold, and did not (a 500).
    sold = ok(rich_client, "if-sold")["after_tax"]
    assert ok(rich_client, "explain", number="after_tax")["value"] == pytest.approx(sold)


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_a_fund_opened_by_a_deposit_is_worth_the_same_alone_and_among_the_rest(
    rich_client: TestClient, currency: str
) -> None:
    """Its first day has its basket's dollar move whether or not another account came before it."""
    write_ledger(rich_client)
    fund = account(rich_client, "New pension", "pension")
    put(rich_client, f"baskets/{fund}", {"members": [{"symbol": "SPY", "weight": 100}]})
    before = ok(rich_client, "day", day="2025-04-07", currency=currency)["made"]
    add(rich_client, fund, "2025-04-07", "deposit", amount=100_000)
    alone: dict[str, Any] = {"account_id": fund, "currency": currency}
    first = ok(rich_client, "day", day="2025-04-07", **alone)
    among = ok(rich_client, "day", day="2025-04-07", currency=currency)["made"]
    assert first["made"] == pytest.approx(among - before, abs=1e-6)
    assert abs(first["made"]) > 10
    value = ok(rich_client, "performance", **alone)["value"][-1]
    assert value == pytest.approx(ok(rich_client, "decisions", **alone)["way"]["value"])
    if currency == "ILS":
        headline = ok(rich_client, "overview")["accounts"][str(fund)]
        assert value == pytest.approx(headline["value"])
        assert headline["value"] - 100_000 == pytest.approx(headline["profit"])


def test_a_row_typed_for_next_year_does_not_start_the_year(rich_client: TestClient) -> None:
    ids = write_ledger(rich_client)

    def starts() -> dict[str, str]:
        return {p["name"]: p["start"] for p in ok(rich_client, "performance")["periods"]}

    before = starts()
    assert before["Year to date"] == "2026-01-01"
    add(rich_client, ids["Bank"], "2027-01-10", "deposit", amount=10)
    assert starts() == before


def test_after_midnight_in_israel_every_screen_is_on_its_day(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """00:30 of the 25th in Israel, the 24th in UTC."""

    class Night(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> Self:
            return cls(2026, 11, 24, 22, 30, tzinfo=UTC).astimezone(tz)

    write_ledger(rich_client)
    monkeypatch.setattr(ledger_performance, "datetime", Night)
    today = ledger_performance.israel_today()
    assert today == date(2026, 11, 25)
    monkeypatch.setattr("app.api.ledger_allocation.israel_today", lambda: today)
    whole = ok(rich_client, "performance")
    assert whole["days"][-1] == "2026-11-25"
    value = whole["value"][-1]
    assert ok(rich_client, "overview")["total"]["value"] == pytest.approx(value)
    assert ok(rich_client, "day", day="2026-11-25")["value"] == pytest.approx(value)
    assert ok(rich_client, "decisions", start="2026-11-25")["days"] == ["2026-11-25"]
    sold = ok(rich_client, "if-sold")
    assert sold["after_tax"] == pytest.approx(value - sold["tax"] - sold["fees"])


def test_a_dollar_with_no_rate_at_all_is_never_a_shekel(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def none(_: object) -> None:
        raise DataUnavailableError("offline")

    monkeypatch.setattr(ledger_performance, "official_usd_ils", none)
    paths = {"performance": {}, "decisions": {}, "day": {"day": "2026-11-20"}}

    def codes(**more: Any) -> set[int]:
        return {
            rich_client.get(f"/api/ledger/{path}", params=p | more).status_code
            for path, p in paths.items()
        }

    bank = account(rich_client, "Bank")
    add(rich_client, bank, "2026-03-01", "deposit", amount=100)
    assert (codes(), codes(currency="USD")) == ({200}, {422})
    # A holding in shekels whose bars are in dollars.
    add(rich_client, bank, "2026-04-14", "buy", symbol="JPM", units=1, amount=90)
    assert codes() == {422}


SHEKELS = (
    "allocation allocation/days risk var stress income start costs tax-papers sales "
    "overview if-sold goals performance decisions"
)


def test_every_page_in_shekels_refuses_a_dollar_with_no_rate(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DH9: seven of them counted a dollar as a shekel, with only a warning beside it."""

    def none(_: object) -> None:
        raise DataUnavailableError("offline")

    monkeypatch.setattr(ledger_performance, "official_usd_ils", none)

    def codes() -> dict[str, int]:
        return {p: rich_client.get(f"/api/ledger/{p}").status_code for p in SHEKELS.split()}

    bank = account(rich_client, "Bank")
    add(rich_client, bank, "2026-03-01", "deposit", amount=1000)
    add(rich_client, bank, "2026-03-02", "buy", symbol="NOBARS", units=2, amount=100)
    add(rich_client, bank, "2026-04-02", "sell", symbol="NOBARS", units=1, amount=60)
    assert codes() == dict.fromkeys(SHEKELS.split(), 200)
    broker = account(rich_client, "Broker")
    add(rich_client, broker, "2026-03-01", "deposit", amount=1000, currency="USD")
    buy = {"symbol": "NOBARS2", "units": 2, "currency": "USD"}
    add(rich_client, broker, "2026-03-02", "buy", **buy, amount=100)
    add(rich_client, broker, "2026-04-02", "sell", **buy, amount=160)
    assert codes() == dict.fromkeys(SHEKELS.split(), 422)


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_a_period_from_the_start_counts_the_benchmark_as_its_line_does(
    rich_client: TestClient, currency: str
) -> None:
    """From the close of the first day, when the money came in, and not the day before's."""
    bank = account(rich_client, "Bank")
    add(rich_client, bank, "2025-04-08", "deposit", amount=1000, currency="USD")
    got = ok(rich_client, "performance", currency=currency, benchmark="SPY")
    since = next(p for p in got["periods"] if p["name"] == "Since start")
    assert since["benchmark"] == pytest.approx(got["benchmark_growth"][-1] - 1)


def test_a_day_after_a_value_below_zero_says_the_percent_it_shows(rich_client: TestClient) -> None:
    fund = account(rich_client, "Pension", "pension")
    add(rich_client, fund, "2026-02-02", "balance", amount=100)
    add(rich_client, fund, "2026-03-02", "withdrawal", amount=150)
    add(rich_client, fund, "2026-03-03", "deposit", amount=200)
    add(rich_client, fund, "2026-03-03", "interest", amount=10)
    day = ok(rich_client, "day", day="2026-03-03")
    assert day["ret"] == pytest.approx(10 / 150)
    assert day["ret_of"]["value"] == pytest.approx(100 * day["ret"])
