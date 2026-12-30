"""``/api/ledger/month`` (DH8, ADR 0298) is the tabs' own numbers over a month's days, on the ledger
with one of everything; its today is Tuesday 2026-11-24."""

from __future__ import annotations

from itertools import pairwise
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api import rich_ledger as rich
from tests.api.rich_ledger import ok, rich_client

__all__ = ["rich_client"]

near = pytest.approx


def months(first: str, last: str) -> list[str]:
    out = [first]
    while out[-1] < last:
        year, month = map(int, out[-1].split("-"))
        out.append(f"{year + month // 12}-{month % 12 + 1:02d}")
    return out


@pytest.mark.parametrize("currency", ["ILS", "USD"])
def test_a_month_that_goes_on_is_decisions_and_performance_from_its_first_day(
    rich_client: TestClient, currency: str
) -> None:
    rich.write_ledger(rich_client)
    got = ok(rich_client, "month", month="2026-11", currency=currency, benchmark="SPY")
    asked = {"start": "2026-11-01", "currency": currency}
    decisions = ok(rich_client, "decisions", **asked)
    whole = ok(rich_client, "performance", currency=currency, benchmark="SPY")
    assert (got["start"], got["end"], got["over"]) == ("2026-11-01", "2026-11-24", False)
    assert got["lines"] == decisions["contributions"]
    way = decisions["way"] | {"sale_tax": None, "sale_fees": None}
    assert got["way"] == way
    assert got["profit"] == near(decisions["profit"])
    assert sum(x["total"] for x in got["lines"]) == near(got["profit"])
    at = whole["days"].index("2026-10-31")
    assert got["days"] == whole["days"][at:]
    assert got["value"] == near(whole["value"][at:])
    put = [got["value"][0] + v - whole["invested"][at] for v in whole["invested"][at:]]
    assert got["put"] == near(put)
    assert got["ret"] == near(whole["growth"][-1] / whole["growth"][at] - 1)
    bench = whole["benchmark_growth"]
    assert got["benchmark"] == whole["benchmark"]
    assert got["benchmark_ret"] == near(bench[-1] / bench[at] - 1)
    assert [t["day"] for t in got["transactions"]] == ["2026-11-20"] * 2


def test_the_months_add_up_to_the_whole(rich_client: TestClient) -> None:
    """A month with a split, a sale, a dividend or a typed price is one link of the same chain."""
    rich.write_ledger(rich_client)
    whole = ok(rich_client, "performance")
    value = dict(zip(whole["days"], whole["value"], strict=True))
    every = [ok(rich_client, "month", month=m) for m in months("2022-05", "2026-11")]
    growth, made = 1.0, 0.0
    for before, after in pairwise(every):
        assert after["way"]["start"] == near(before["way"]["value"])
        assert before["over"]
    for got in every:
        assert got["way"]["value"] == near(value[got["end"]])
        assert sum(x["total"] for x in got["lines"]) == near(got["profit"], abs=1e-6)
        growth *= 1 + got["ret"]
        made += got["profit"]
    assert growth == near(whole["growth"][-1])
    assert made == near(whole["value"][-1] - whole["invested"][-1])
    assert every[0]["start"] == "2022-05-10"  # the portfolio's first day, not the month's
    assert every[0]["way"]["start"] == 0
    listed = sum(len(got["transactions"]) for got in every)
    assert listed == len([t for t in ok(rich_client, "transactions") if t["account_id"] != 6])


def test_what_the_month_paid_is_in_its_way(rich_client: TestClient) -> None:
    rich.write_ledger(rich_client)
    way = ok(rich_client, "month", month="2024-05", currency="USD")["way"]
    assert (way["dividends"], way["tax"]) == (near(180), near(-45))
    way = ok(rich_client, "month", month="2026-06")["way"]
    assert way["fees"] == near(-40)


def test_the_transactions_are_by_date_however_they_were_typed(rich_client: TestClient) -> None:
    bank = rich.account(rich_client, "Bank")
    for day in ("20", "02", "11"):
        rich.add(rich_client, bank, f"2026-10-{day}", "deposit", amount=100)
    got = ok(rich_client, "month", month="2026-10")
    assert [t["day"][-2:] for t in got["transactions"]] == ["02", "11", "20"]


def test_an_account_alone_and_a_row_typed_ahead(rich_client: TestClient) -> None:
    ids = rich.write_ledger(rich_client)
    bank = {"month": "2026-11", "account_id": ids["Bank"]}
    before = ok(rich_client, "month", **bank)
    rich.add(rich_client, ids["Bank"], "2026-11-28", "deposit", amount=9_000)
    after = ok(rich_client, "month", **bank)
    # Not counted, and the report says so (DH9): the page's own value counts it.
    said = (
        "1 transaction typed ahead of today: counted in the value at the top of the page, not here"
    )
    assert after.pop("warnings") == [*before.pop("warnings"), said]
    assert after == before
    assert before["transactions"] == []
    assert {x["name"] for x in before["lines"] if x["kind"] == "holding"} == {
        "AAPL", "TEVA.TA", "XLF", "PRIV", "LOST", "JPM",
    }  # fmt: skip


def test_what_is_no_month_of_the_portfolio(rich_client: TestClient) -> None:
    def asked(**params: Any) -> Any:
        return rich_client.get("/api/ledger/month", params=params)

    assert ok(rich_client, "month", month="2026-11")["way"] is None  # an empty ledger
    rich.write_ledger(rich_client)
    early = ok(rich_client, "month", month="2022-04")
    assert (early["way"], early["days"], early["lines"]) == (None, [], [])
    assert asked(month="2026-12").status_code == 422
    assert asked(month="2026-13").status_code == 422
    assert asked(month="0000-01").status_code == 422
    assert asked(month="9999-12").status_code == 422
    assert asked(month="2026-11", account_id=99).status_code == 404
    none = ok(rich_client, "month", month="2026-11", benchmark="NOPE")
    assert none["benchmark"] is None
    assert "No bars of the benchmark NOPE" in none["warnings"]
