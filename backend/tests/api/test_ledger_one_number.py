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
    before = ok(rich_client, "overview")
    more: dict[str, Any] = {"amount": 1000, "currency": "USD"}
    add(rich_client, ids["Model"], "2026-12-10", "deposit", **more)
    assert ok(rich_client, "overview") == before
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
