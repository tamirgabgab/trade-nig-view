"""DH9: the portfolio's value is one number on every screen Phase DH added, on ledgers drawn at
random (their seeds are fixed): the headline, Performance's last day, the net worth's portfolio, the
allocation by day in every cut, and the month's report, whose months add up to the whole."""

from __future__ import annotations

import random
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api import rich_ledger as rich
from tests.api.rich_ledger import DAY, ok, rich_client

__all__ = ["rich_client"]

SYMBOLS = {"AAPL": "USD", "MSFT": "USD", "SPY": "USD", "TEVA.TA": "ILS", "PRIV": "ILS"}


def write(client: TestClient, seed: int) -> None:
    """Two or three accounts with up to 20 rows each over 14 months, some typed ahead."""
    rng = random.Random(seed)
    first = DAY - timedelta(days=rng.randint(3, 420))
    span = (DAY - first).days
    kinds = ["brokerage", "study_fund", "pension", "model"]
    for k in range(rng.randint(2, 3)):
        kind = "brokerage" if k == 0 else rng.choice(kinds)
        account = rich.account(client, f"A{k}", kind, rng.choice(["ILS", "USD"]))
        rich.add(client, account, str(first), "deposit", amount=rng.randint(1, 90) * 1000)
        if kind == "pension":
            for _ in range(3):
                day = first + timedelta(days=rng.randint(0, span))
                rich.add(client, account, str(day), "balance", amount=rng.randint(50, 90) * 1000)
            continue
        for _ in range(rng.randint(3, 20)):
            symbol, currency = rng.choice(list(SYMBOLS.items()))
            day = str(first + timedelta(days=rng.randint(0, span + 9)))
            more: dict[str, Any] = rng.choice(
                [
                    {"kind": "buy", "symbol": symbol, "units": rng.randint(1, 40), "price": 20},
                    {"kind": "buy", "symbol": symbol, "units": rng.randint(1, 9), "price": 9},
                    {"kind": "deposit", "amount": rng.randint(1, 20) * 500},
                    {"kind": "withdrawal", "amount": rng.randint(1, 9) * 100},
                    {"kind": "dividend", "symbol": symbol, "amount": 40, "tax": 10},
                    {"kind": "interest", "amount": 30, "tax": 4.5},
                    {"kind": "fee", "amount": 12},
                ]
            )
            rich.add(client, account, day, more.pop("kind"), **more, currency=currency)
    if rng.random() < 0.5:
        rich.put(client, "prices/PRIV", {"day": str(first), "price": 31.5})


@pytest.mark.parametrize("seed", range(6))
def test_one_value_on_every_screen(rich_client: TestClient, seed: int) -> None:
    write(rich_client, seed)

    def near(x: float) -> Any:
        return pytest.approx(x, abs=0.01)

    grown = ok(rich_client, "performance")
    value = dict(zip(grown["days"], grown["value"], strict=True))
    last, today = grown["days"][-1], str(DAY)
    # The headline counts a row typed ahead, as Performance's last day does (ADR 0268).
    assert ok(rich_client, "overview")["total"]["value"] == near(value[last])
    worth = rich_client.post("/api/ledger/net-worth", json={"apartment": "", "home": None}).json()
    [part] = [p for p in worth["parts"] if p["group"] == "portfolio"]
    for day in {today, last}:
        assert part["values"][worth["days"].index(day)] == near(value[day])
        for cut in ("holding", "currency", "account", "sector", "asset_type"):
            by_day = ok(rich_client, "allocation/days", dimension=cut)
            i = by_day["days"].index(day)
            groups = [*by_day["groups"], *([by_day["rest"]] if by_day["rest"] else [])]
            assert sum(g["values"][i] for g in groups) == near(value[day]), cut

    months = sorted({d[:7] for d in grown["days"] if d <= today})
    reports = [ok(rich_client, "month", month=m) for m in months]
    assert reports[-1]["way"]["value"] == near(value[today])
    at = grown["days"].index(today)
    assert sum(r["profit"] for r in reports) == near(value[today] - grown["invested"][at])
    growth = 1.0
    for r in reports:
        assert sum(line["total"] for line in r["lines"]) == near(r["profit"])
        growth *= 1 + r["ret"]
    assert growth == pytest.approx(grown["growth"][at], rel=1e-9)
