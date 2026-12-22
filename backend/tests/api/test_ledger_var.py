"""``/api/ledger/var`` and the reverse stress of ``/api/ledger/stress`` (RM6, ADR 0236), on the
synthetic E2E prices: AAPL since 2001, SPY since 2021 and the dollar's rate since 2015."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.tools.catalog import TOOLS
from tests.api.test_ledger_stress import account, add, client, held, read

__all__ = ["client"]  # the fixture


def var(client: TestClient, **params: Any) -> dict[str, Any]:
    got = client.get("/api/ledger/var", params=params)
    assert got.status_code == 200, got.text
    return got.json()


def test_an_empty_ledger(client: TestClient) -> None:
    got = var(client)
    assert (got["ahead"], got["today"], got["was"], got["missing"]) == ([], [], [], [])
    stress = read(client)
    assert stress["reverse"] is None
    assert stress["reverse_note"] == "Too little history of SPY, the dollar or your holdings"


def test_the_week_the_month_and_both_pasts(client: TestClient) -> None:
    held(client)
    got = var(client)
    assert got["level"] == 0.95
    assert [a["ahead"] for a in got["ahead"]] == ["week", "month"]
    total = client.get("/api/ledger/risk").json()["covered"]
    for a in got["ahead"]:
        assert a["covered"] == pytest.approx(total)
        assert 0 < a["var_normal"] < a["es_normal"]
        assert 0 < a["var_historical"] < a["es_historical"]
    # TEVA.TA's prices start in April 2022: the month's window leans on its stand-in.
    assert got["ahead"][0]["stood_in"] == 0
    assert got["ahead"][1]["stood_in"] == pytest.approx(
        next(x["value"] for x in read(client)["holdings"] if x["symbol"] == "TEVA.TA")
    )
    for past in ("today", "was"):
        assert [w["ahead"] for w in got[past]] == ["day", "week", "month"]
        for w in got[past]:
            assert [t["method"] for t in w["tested"]] == ["normal", "historical"]
            for t in w["tested"]:
                assert t["expected"] == pytest.approx(0.05 * t["periods"])
                assert (t["verdict"] == "few") == (t["expected"] < 5)
    # The ledger starts on 2025-01-06: its first tested close.
    assert got["was"][0]["start"] == "2025-01-06"
    assert got["today"][0]["start"] < "2025-01-06"
    assert got["warnings"] == []


def test_the_last_thousand_days_have_no_stand_in(client: TestClient) -> None:
    held(client)
    got = var(client, past="recent")
    assert {w["stood_in"] for w in got["today"]} == {0.0}
    assert got["today"][0]["tested"][0]["periods"] <= 1000
    assert got["today"][0]["start"] > "2022-10"
    assert got["was"] == var(client)["was"]
    assert client.get("/api/ledger/var", params={"past": "all"}).status_code == 422


def test_a_holding_with_no_past_is_named(client: TestClient) -> None:
    held(client)
    broker = account(client, "Other", currency="ILS")
    add(client, broker, "buy", symbol="MINE", units=1, price=50, currency="ILS")
    got = var(client)
    assert got["missing"] == ["MINE"]
    assert got["was"][0]["measured"] < 1


def test_reversing_a_loss(client: TestClient) -> None:
    held(client)
    got = read(client)["reverse"]
    assert got["loss"] == 0.2
    assert sum(x["value"] * x["change"] for x in got["lines"]) == pytest.approx(
        -0.2 * got["covered"]
    )
    assert {x["name"] for x in got["lines"]} == {"AAPL", "SPY", "TEVA.TA", "USD cash"}
    # Most of it is dollars: the dollar alone can do it, and no fall of SPY can.
    assert got["spy_alone"] is None
    shock = read(client, usd_pct=got["dollar_alone"] * 100, together=False)["shock"]
    assert shock["change"] < -0.2 * 0.9
    assert got["happened"]["since"] >= "2015"
    assert date.fromisoformat(got["happened"]["worst_end"]) <= date(2026, 11, 20)
    same = read(client, loss=0.2 * got["covered"], loss_unit="ils")["reverse"]
    assert same["loss"] == pytest.approx(0.2)
    assert same["likeliest"] == pytest.approx(got["likeliest"])
    month = read(client, over="month")["reverse"]
    assert month["chance"] < got["chance"]
    much = read(client, loss=100)
    assert much["reverse"] is None
    assert much["reverse_note"] == "More than everything that can fall is worth"
    for bad in ({"loss": 0}, {"loss": -5}, {"over": "week"}, {"loss_unit": "usd"}):
        assert client.get("/api/ledger/stress", params=bad).status_code == 422


def test_no_claude_tool_reads_it() -> None:
    assert not [name for name, t in TOOLS.items() if "/ledger/var" in t.endpoint]
