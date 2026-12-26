"""A ledger with one of everything the real portfolio's numbers meet (WV8, ADR 0273), on the
synthetic E2E prices, on a frozen day: two currencies, a split, a partial sale, a price typed,
missing and old, a fund with a basket and one with none, cash below 0, an exempt account, a Model
portfolio, and bars in another currency than the holding's."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from datetime import UTC, date, datetime, tzinfo
from pathlib import Path
from typing import Any, Self

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.api.conftest import E2E_DATA
from tests.conftest import IsolatedSettings

#: A Tuesday, two trading days after the last bar.
DAY = date(2026, 11, 24)


class FrozenClock(datetime):
    @classmethod
    def now(cls, tz: tzinfo | None = None) -> Self:
        return cls(DAY.year, DAY.month, DAY.day, 12, tzinfo=tz or UTC)


@pytest.fixture
def rich_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The E2E universe on ``DAY``; XLF's bars end on 2026-10-30."""
    data = tmp_path / "bars"
    shutil.copytree(E2E_DATA, data, ignore=shutil.ignore_patterns("1m", "5m", "1h", "*.py"))
    xlf = data / "daily" / "XLF.csv"
    rows = xlf.read_text(encoding="utf-8").splitlines(keepends=True)
    xlf.write_text(
        "".join(r for r in rows if r.startswith("date") or r[:10] <= "2026-10-30"),
        encoding="utf-8",
    )
    monkeypatch.setattr("app.api.ledger_performance.datetime", FrozenClock)
    monkeypatch.setattr("app.api.ledger_allocation.israel_today", lambda: DAY)
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=tmp_path / "data",
        universe_file=data / "universe.toml",
        fixtures_dir=data,
        research_dir=data / "research",
    )
    with TestClient(create_app(settings)) as client:
        yield client


def ok(client: TestClient, path: str, **params: Any) -> Any:
    got = client.get(f"/api/ledger/{path}", params=params)
    assert got.status_code == 200, got.text
    return got.json()


def account(client: TestClient, name: str, kind: str = "brokerage", currency: str = "ILS") -> int:
    body = {"name": name, "kind": kind, "currency": currency}
    got = client.post("/api/ledger/accounts", json=body)
    assert got.status_code == 201, got.text
    return int(got.json()["id"])


def add(client: TestClient, account_id: int, day: str, kind: str, **fields: Any) -> None:
    body = {"account_id": account_id, "day": day, "kind": kind, "currency": "ILS", **fields}
    got = client.post("/api/ledger/transactions", json=body)
    assert got.status_code == 201, got.text


def put(client: TestClient, path: str, body: Any) -> None:
    got = client.put(f"/api/ledger/{path}", json=body)
    assert got.status_code == 204, got.text


def write_ledger(client: TestClient) -> dict[str, int]:
    """Writes it; the accounts' ids by name."""
    usd = {"currency": "USD"}
    bank = account(client, "Bank")
    add(client, bank, "2023-01-10", "deposit", amount=400_000)
    add(
        client,
        bank,
        "2023-01-11",
        "fx",
        amount=180_000,
        fee=90,
        to_currency="USD",
        to_amount=52_000,
    )
    add(client, bank, "2023-01-12", "buy", symbol="AAPL", units=900, price=17.5, fee=8, **usd)
    add(client, bank, "2023-06-05", "buy", symbol="AAPL", units=300, price=19.25, fee=8, **usd)
    add(client, bank, "2024-02-06", "sell", symbol="AAPL", units=400, price=20.5, fee=8, **usd)
    add(client, bank, "2024-05-14", "dividend", symbol="AAPL", amount=180, tax=45, **usd)
    add(client, bank, "2023-02-01", "buy", symbol="TEVA.TA", units=1500, price=33.1, fee=25)
    add(client, bank, "2025-03-04", "sell", symbol="TEVA.TA", units=500, price=30.2, fee=25)
    add(client, bank, "2024-01-08", "buy", symbol="XLF", units=60, price=37, fee=5, **usd)
    add(client, bank, "2026-02-03", "sell", symbol="XLF", units=10, price=45, fee=5, **usd)
    add(client, bank, "2024-03-05", "opening_lot", symbol="PRIV", units=100, amount=12_000)
    put(client, "prices/PRIV", {"day": "2025-12-31", "price": 151.5})
    add(client, bank, "2024-03-05", "opening_lot", symbol="LOST", units=10, amount=4_000)
    add(client, bank, "2026-05-05", "interest", amount=310, tax=46.5)
    add(client, bank, "2026-06-01", "fee", amount=40)
    # In shekels, with bars in dollars.
    add(client, bank, "2026-04-14", "buy", symbol="JPM", units=20, amount=6_100, fee=12)
    put(client, f"accounts/{bank}/terms", {"fee_min": 5, "fee_pct": 0.08, "tax_exempt": None})
    # Trades with no deposit typed; NVDA split 10 for 1 while it was held.
    abroad = account(client, "Abroad", currency="USD")
    add(client, abroad, "2022-05-10", "buy", symbol="NVDA", units=3, price=2400, fee=1, **usd)
    add(client, abroad, "2024-06-10", "split", symbol="NVDA", ratio=10, **usd)
    add(client, abroad, "2026-11-20", "buy", symbol="NVDA", units=2, price=830, fee=1, **usd)
    add(client, abroad, "2026-08-11", "buy", symbol="AAPL", units=50, price=27.5, fee=1, **usd)
    # The tax-exempt one, with a balance typed as a check only.
    study = account(client, "Study fund", "study_fund")
    add(client, study, "2024-09-02", "deposit", amount=30_000)
    add(client, study, "2024-09-03", "buy", symbol="TA35.TA", units=8, price=2100)
    add(client, study, "2026-11-20", "balance", amount=34_500)
    # Valued by balances: with a basket, and with none.
    pension = account(client, "Pension", "pension")
    add(client, pension, "2024-01-01", "balance", amount=250_000)
    add(client, pension, "2025-07-01", "deposit", amount=6_000)
    add(client, pension, "2026-01-01", "balance", amount=291_000)
    add(client, pension, "2026-09-01", "deposit", amount=2_000)
    basket = {
        "members": [{"symbol": "SPY", "weight": 60}, {"symbol": "TA35.TA", "weight": 30}],
        "cash": 10,
        "fee_balance": 0.22,
        "fee_deposit": 1.5,
        "hedged": 25,
    }
    put(client, f"baskets/{pension}", basket)
    old = account(client, "Old policy", "provident_fund")
    add(client, old, "2025-02-01", "balance", amount=48_000)
    # In no total.
    model = account(client, "Model", "model", "USD")
    add(client, model, "2025-01-06", "deposit", amount=10_000, **usd)
    add(client, model, "2025-01-06", "buy", symbol="MSFT", units=15, price=430, **usd)
    return {
        "Bank": bank,
        "Abroad": abroad,
        "Study fund": study,
        "Pension": pension,
        "Old policy": old,
        "Model": model,
    }


def tax_settings(client: TestClient, **portfolio: object) -> None:
    doc = client.get("/api/settings").json()
    planner = doc["settings"]["planner"]
    planner["losses"] |= portfolio.pop("losses", {})
    doc["settings"]["portfolio"] |= portfolio
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    assert client.put("/api/settings", json=body).status_code == 200
