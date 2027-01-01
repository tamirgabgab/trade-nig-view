"""TX4: every number of the worked example of ``one-tax-year.md`` three ways: the page's own
arithmetic, a year closed shekel by shekel, and the app's two routes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import REPO_ROOT
from tests.api.rich_ledger import account, add, ok, put, rich_client, tax_settings

__all__ = ["rich_client"]

#: The page on one line, its real minus signs as hyphens.
PAGE = " ".join(
    (REPO_ROOT / "docs/indicators/one-tax-year.md")
    .read_text(encoding="utf-8")
    .replace("\u2212", "-")
    .split()
)
RATE = 0.25
UNITS = 100


@dataclass
class Year:
    """A year whose bank withheld the dividends' tax: what it owes, and the loss it hands on."""

    due: float
    left: int


def year(gain: int, dividends: int, loss: int = 0, carried: int = 0) -> Year:
    """It, a shekel of loss at a time: the year's own against the gains and then the dividends, the
    carried one against the gains alone."""
    gains, paid, own, old = gain, dividends, loss, carried
    for _ in range(loss):
        if gains:
            gains -= 1
        elif paid:
            paid -= 1
        else:
            break
        own -= 1
    for _ in range(carried):
        if not gains:
            break
        gains -= 1
        old -= 1
    return Year(RATE * gains - RATE * (dividends - paid), own + old)


def told(text: str) -> None:
    assert text in PAGE, text


def ledger(client: TestClient, cost: int, carried: int = 0) -> tuple[Any, Any]:
    """The example written in the ledger: its tax year, and the one line of Now, or wait."""
    tax_settings(client)
    bank = account(client, "Bank")
    add(client, bank, "2026-02-02", "buy", symbol="WON", units=100, amount=20_000)
    add(client, bank, "2026-02-04", "sell", symbol="WON", units=100, amount=26_000)
    add(client, bank, "2026-05-04", "dividend", symbol="PAYS", amount=8_000, tax=2_000)
    add(client, bank, "2026-02-03", "buy", symbol="DOWN", units=UNITS, amount=cost)
    put(client, "prices/DOWN", {"day": "2026-11-20", "price": 300})
    if carried:
        put(client, "carried-loss", {"amount": carried, "year": 2026})
    got = client.post("/api/ledger/wait", json={})
    assert got.status_code == 200, got.text
    (line,) = got.json()["lines"]
    return ok(client, "tax-year"), line


def check(line: Any, before: Year, after: Year, loss: int) -> None:
    """The line of a holding worth 30,000 against the years of the scalar model."""
    saved = before.due - after.due
    (day,) = line["days"]
    now, later = line["now"], day["later"]
    assert (now["gross"], now["tax"]) == (30_000, pytest.approx(-saved))
    assert now["stays"] == pytest.approx(30_000 + saved)
    assert now["unused"] == pytest.approx(after.left - before.left)
    assert (day["turn"], day["day"]) == ("year", "2027-01-01")
    # January: nothing to set the loss against.
    alone = year(0, 0, loss, before.left)
    assert (later["tax"], later["unused"]) == (0, pytest.approx(alone.left - before.left))
    used = RATE * (alone.left - after.left)  # the later gains that use what each side left
    assert (day["worth"], day["worth_used"]) == (
        pytest.approx(-saved),
        pytest.approx(used - saved),
    )
    assert day["even"] == pytest.approx(300 + saved / UNITS, abs=1e-6)
    assert day["even_used"] == pytest.approx(300)


def test_the_example(rich_client: TestClient) -> None:
    page, line = ledger(rich_client, 40_000)
    before, after = year(6_000, 8_000), year(6_000, 8_000, 10_000)
    assert (before.due, after.due, after.left) == (1_500, -1_000, 0)
    assert page["due"] == pytest.approx(before.due)
    check(line, before, after, 10_000)
    told("$25\\,\\% \\times 6{,}000 =$ **₪1,500** on the gain")
    told("$25\\,\\% \\times 4{,}000 =$ ₪1,000 comes back")
    told("Together **₪2,500**. The year ends at $1{,}500 - 2{,}500 =$ -₪1,000, and ₪32,500 stays")
    told("| **What stays** | **₪32,500** | **₪30,000** | **₪32,500** |")
    told("| **Waiting is worth** | | **-₪2,500** | **₪0** |")
    told("| **Price that leaves the same** | | **₪325.00** | **₪300.00** |")
    assert round(100 * (325 / 300 - 1), 2) == 8.33
    told("$300 + 2{,}500 / 100 =$ **₪325.00**, 8.33 % higher")


def test_a_larger_loss(rich_client: TestClient) -> None:
    _, line = ledger(rich_client, 50_000)
    before, after = year(6_000, 8_000), year(6_000, 8_000, 20_000)
    assert (before.due - after.due, after.left) == (3_500, 6_000)
    check(line, before, after, 20_000)
    told("could use ₪14,000 of the ₪20,000. Selling today saves **₪3,500**, and **₪6,000** is left")
    told("Waiting is worth -₪3,500, or ₪0 with later gains, and the price is ₪335.00")


def test_a_loss_carried_in(rich_client: TestClient) -> None:
    page, line = ledger(rich_client, 40_000, 5_000)
    before, after = year(6_000, 8_000, 0, 5_000), year(6_000, 8_000, 10_000, 5_000)
    assert (before.due, before.due - after.due, after.left) == (250, 1_250, 5_000)
    assert page["due"] == pytest.approx(before.due)
    check(line, before, after, 10_000)
    told("$25\\,\\% \\times 1{,}000 =$ ₪250 before the sale")
    told("and the old ₪5,000 waits again: the sale saves **₪1,250**, half as much")
    # Once sold, a new gain is taxed from its first shekel.
    assert year(7_000, 8_000, 10_000, 5_000).due - after.due == pytest.approx(RATE * 1_000)
    add(rich_client, 1, "2026-11-23", "sell", symbol="DOWN", units=UNITS, amount=30_000)
    sold = ok(rich_client, "tax-year")
    assert (sold["due"], sold["unused_carried"]) == (pytest.approx(after.due), 5_000)
    assert sold["free_gain"] == 0
