"""RM3 (ADR 0225): ``/api/ledger/tax-papers`` against the tax by year, which accounts it counts, the
half-years marked as reported and the reminder; RM11 (ADR 0247): the year's income from abroad."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import ledger_papers
from app.ledger.book import Txn
from app.planner.data import FxSeries
from app.storage.ledger import LedgerStore


def _ok(response: Any) -> Any:
    assert response.status_code < 300, response.text
    return response.json() if response.content else None


def _account(client: TestClient, name: str, currency: str, kind: str = "brokerage") -> int:
    body = {"name": name, "currency": currency, "kind": kind}
    return int(_ok(client.post("/api/ledger/accounts", json=body))["id"])


def _trade(
    client: TestClient,
    account: int,
    day: str,
    kind: str,
    symbol: str,
    amount: float,
    **more: object,
) -> None:
    row = {
        "account_id": account,
        "day": day,
        "kind": kind,
        "symbol": symbol,
        "units": 10,
        "amount": amount,
        "currency": "ILS",
        **more,
    }
    _ok(client.post("/api/ledger/transactions", json=row))


def _settings(client: TestClient, **portfolio: object) -> None:
    doc = _ok(client.get("/api/settings"))
    doc["settings"]["portfolio"] |= portfolio
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    _ok(client.put("/api/settings", json=body))


def _settings_planner(client: TestClient, rule: str, *, value: bool) -> None:
    doc = _ok(client.get("/api/settings"))
    doc["settings"]["planner"]["losses"] |= {rule: value}
    body = {"revision": doc["revision"], "settings": doc["settings"]}
    _ok(client.put("/api/settings", json=body))


def _withheld(client: TestClient, account: int, value: bool | None) -> None:
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": None, "tax_withheld": value}
    _ok(client.put(f"/api/ledger/accounts/{account}/terms", json=terms))


def _papers(client: TestClient, year: int = 2025) -> Any:
    return _ok(client.get("/api/ledger/tax-papers", params={"year": year}))


def _year(client: TestClient, year: int = 2025) -> Any:
    got = _ok(client.get("/api/ledger/income", params={"fetch": False}))
    return next(y for y in got["years"] if y["year"] == year)


@pytest.fixture
def abroad(client: TestClient) -> int:
    """A broker abroad (its currency, the dollar, says no tax is withheld) with sales in both
    half-years of 2025, and an Israeli bank with a loss of its own. Bought in 2025 at an index that
    is the same on the sale's day, or in shekels at a gain far above any rise."""
    a = _account(client, "Abroad", "USD")
    bank = _account(client, "Bank", "ILS")
    for symbol, cost in (("G1", 1000), ("L1", 5000), ("G2", 1000)):
        _trade(client, a, "2025-01-20", "buy", symbol, cost)
    _trade(client, a, "2025-02-03", "sell", "G1", 3000)
    _trade(client, a, "2025-03-03", "sell", "L1", 2000)
    _trade(client, a, "2025-08-04", "sell", "G2", 9000)
    _trade(client, bank, "2025-01-20", "buy", "BL", 4000)
    _trade(client, bank, "2025-02-03", "sell", "BL", 1500)
    return a


def test_the_halves_are_the_years_sales_in_accounts_with_no_tax_withheld(
    client: TestClient, abroad: int
) -> None:
    got = _papers(client)
    first, second = got["halves"]
    rows = [r for t in got["tables"] for r in t["rows"]]
    assert [r["symbol"] for r in rows] == ["G1", "L1", "G2"]
    assert {r["account_id"] for r in rows} == {abroad}
    assert (first["due"], first["report_by"]) == ("2025-07-31", "2025-07-31")
    assert (second["due"], second["report_by"]) == ("2026-01-31", "2026-01-29")  # a Saturday
    assert (first["proceeds"], first["losses"], first["net"]) == (5000, 3000, 0)
    # The first half-year's loss is 3,000 less its gain, and goes on to the second one's gain.
    left = 3000 - first["gains"]
    assert second["net"] == pytest.approx(second["gains"] - left)
    assert second["advance"] == pytest.approx(0.25 * second["net"])
    # The bank's 2,500 would take that much off, with approval.
    assert (first["with_approval"], second["with_approval"]) == (0, pytest.approx(0.25 * 2500))
    assert [(t["half"], t["abroad"], len(t["rows"])) for t in got["tables"]] == [
        (1, False, 2),
        (2, False, 1),
    ]
    # The rows and the bank's loss are the whole year of Income & tax.
    year = _year(client)
    assert sum(r["gain"] for r in rows) == pytest.approx(year["gains"])
    assert sum(r["loss"] for r in rows) + 2500 == pytest.approx(-year["losses"])


def test_a_holding_with_no_price_is_no_warning_of_the_papers(
    client: TestClient, abroad: int
) -> None:
    _trade(client, abroad, "2025-09-01", "buy", "KEPT", 1000)
    income = _ok(client.get("/api/ledger/income", params={"fetch": False}))
    assert any("no price" in w for w in income["warnings"])
    assert not any("no price" in w for w in _papers(client)["warnings"])


def test_the_losses_modes_and_the_years_carried_loss(client: TestClient, abroad: int) -> None:
    del abroad
    _ok(client.put("/api/ledger/carried-loss", json={"amount": 1000, "year": 2025}))
    guided = _papers(client)
    assert guided["carried_in"] == 1000
    net = guided["halves"][1]["net"]
    _settings(client, advance_losses="lenient")
    assert _papers(client)["halves"][1]["net"] == pytest.approx(net - 2500)
    _settings(client, advance_losses="strict")
    strict = _papers(client)["halves"][1]
    assert (strict["net"], strict["with_approval"]) == (pytest.approx(strict["gains"]), 0)


def test_withholding_is_by_the_currency_until_it_is_set(client: TestClient, abroad: int) -> None:
    accounts = {a["account_id"]: a for a in _papers(client)["accounts"]}
    bank = next(a for a in accounts if a != abroad)
    assert accounts[abroad] == {"account_id": abroad, "withholds": False, "assumed": True}
    assert accounts[bank] == {"account_id": bank, "withholds": True, "assumed": True}
    _withheld(client, bank, value=False)
    _withheld(client, abroad, value=True)
    got = _papers(client)
    assert [r["symbol"] for t in got["tables"] for r in t["rows"]] == ["BL"]
    assert not any(a["assumed"] for a in got["accounts"])
    terms = _ok(client.get("/api/ledger/terms"))
    assert (terms[str(bank)]["tax_withheld"], terms[str(bank)]["withholds"]) == (False, False)
    _withheld(client, bank, value=None)  # back to its currency's
    assert _ok(client.get("/api/ledger/terms"))[str(bank)]["withholds"]


def test_the_issuers_country_splits_the_forms_and_an_exempt_account_has_none(
    client: TestClient, abroad: int
) -> None:
    _ok(client.put("/api/ledger/securities", json={"G1": {"kind": "share", "country": "US"}}))
    got = _papers(client)
    assert [(t["half"], t["abroad"], t["gain"] > 0) for t in got["tables"]] == [
        (1, True, True),
        (1, False, False),
        (2, False, True),
    ]
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": True}
    _ok(client.put(f"/api/ledger/accounts/{abroad}/terms", json=terms))
    empty = _papers(client)
    assert empty["tables"] == []
    # The year whose report is next stays in the list, to go back to.
    upcoming = _ok(client.get("/api/ledger/tax-papers"))["year"]
    assert empty["years"] == sorted({2025, upcoming}, reverse=True)
    assert [h["sales"] for h in empty["halves"]] == [0, 0]


def _cash(client: TestClient, account: int, day: str, kind: str, **more: object) -> None:
    row = {"account_id": account, "day": day, "kind": kind, "currency": "ILS", **more}
    _ok(client.post("/api/ledger/transactions", json=row))


def test_the_income_from_abroad_is_the_years_in_accounts_with_no_tax_withheld(
    client: TestClient, abroad: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A dollar is 4 shekels. The broker abroad pays an American dividend of $100 with $15
    withheld, an Israeli one, and interest; the Israeli bank has an American dividend too."""

    def official(_: object) -> FxSeries:
        days = np.array([(date(2020, 1, 1) - date(1970, 1, 1)).days])
        return FxSeries(days, np.array([4.0]), None, (), "official")

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", official)
    bank = next(a["account_id"] for a in _papers(client)["accounts"] if a["withholds"])
    issuers = {
        s: {"kind": "share", "country": c}
        for s, c in (("G1", "US"), ("L1", "IL"), ("G2", "IL"), ("BL", "IL"))
    }
    _ok(client.put("/api/ledger/securities", json=issuers))
    assert [x["kind"] for x in _papers(client)["abroad"]["lines"]] == ["sales"]
    before = _year(client)
    for account, symbol, amount, withheld in (
        (abroad, "G1", 100, 15),
        (abroad, "L1", 50, 12.5),
        (bank, "G1", 200, 50),
    ):
        _cash(
            client,
            account,
            "2025-04-01",
            "dividend",
            symbol=symbol,
            amount=amount,
            tax=withheld,
            currency="USD",
        )
    _cash(client, abroad, "2025-05-01", "interest", amount=20, tax=2, currency="USD")
    _cash(client, abroad, "2025-05-01", "interest", amount=300)
    _cash(client, bank, "2025-05-01", "interest", amount=500, tax=75)
    got = _papers(client)["abroad"]
    keys = ("income_field", "tax_field", "country", "symbols", "gross", "income", "withheld")
    assert [tuple(x[k] for k in keys) for x in got["lines"]] == [
        (462, 431, "US", ["G1"], 400, 400, 60),
        (457, 417, None, [], 80, 80, 8),
        (460, 412, None, [], 300, 300, 0),
        (439, 422, "US", ["G1"], 3000, 3000, None),
    ]
    assert (got["income"], got["withheld"]) == (780, 68)
    # Israel's 10% of the dividend, 15% of the dollars' interest and 15% of the shekels'.
    year = _year(client)
    assert year["owed"] == pytest.approx(40 + 12 + 45)
    assert year["interest"] == 880
    assert year["left_to_pay"] == pytest.approx(before["left_to_pay"] + 97)
    # At another rate it is on another line, and it changes what is left to pay.
    _settings(client, interest_usd_tax_pct=47)
    assert _papers(client)["abroad"]["lines"][1]["income_field"] == 467
    assert _year(client)["owed"] == pytest.approx(40 + 0.37 * 80 + 45)


def test_the_loss_on_the_form_is_the_years(client: TestClient) -> None:
    """A loss of 1,000 takes the 900 the bank taxed 25% first, and 100 of the 300 the broker abroad
    taxed 15%: the form's line has its own part, and an exempt account none."""
    a, bank = _account(client, "Abroad", "USD"), _account(client, "Bank", "ILS")
    share = {"kind": "share", "country": "US"}
    _trade(client, a, "2024-01-20", "buy", "US", 4000)
    _trade(client, a, "2024-02-20", "sell", "US", 3000)
    _ok(client.put("/api/ledger/securities", json={"US": share}))
    _cash(client, bank, "2024-06-03", "dividend", symbol="US", amount=900, tax=225)
    _cash(client, a, "2024-06-03", "dividend", symbol="US", amount=300, tax=45)
    papers, year = _papers(client, 2024), _year(client, 2024)
    # The bank sold nothing, and its currency decided that it withholds: that is said too.
    assert [(x["account_id"], x["withholds"]) for x in papers["accounts"]] == [
        (a, False),
        (bank, True),
    ]
    line = next(x for x in papers["abroad"]["lines"] if x["kind"] == "dividends")
    assert year["against_dividends"] == 1000
    assert 0 <= line["set_off"] <= 300
    assert (line["set_off"], line["income"]) == (100, 200)
    _settings_planner(client, "dividends", value=False)
    assert _papers(client, 2024)["abroad"]["lines"][0]["set_off"] == 0
    terms = {"fee_min": 0, "fee_pct": 0, "tax_exempt": True}
    _ok(client.put(f"/api/ledger/accounts/{a}/terms", json=terms))
    assert _papers(client, 2024)["abroad"] == {"lines": [], "income": 0, "withheld": 0}


def test_an_account_deleted_while_a_request_runs_fails_nothing(
    client: TestClient, abroad: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The accounts were read more than once: one deleted between two reads was a KeyError."""
    read = LedgerStore.transactions

    def deleted(self: LedgerStore, *args: Any, **kw: Any) -> list[Txn]:
        rows = read(self, *args, **kw)
        self.delete_account(abroad)
        return rows

    for path in ("tax-papers?year=2025", "income?fetch=false", "allocation", "if-sold"):
        monkeypatch.setattr(LedgerStore, "transactions", deleted)
        _ok(client.get(f"/api/ledger/{path}"))
        monkeypatch.setattr(LedgerStore, "transactions", read)
        abroad = _account(client, "Abroad", "USD")
        _trade(client, abroad, "2025-01-20", "buy", "G1", 1000)
        _trade(client, abroad, "2025-02-03", "sell", "G1", 3000)


def test_a_loss_bought_back_stays_in_the_table_and_leaves_the_losses_when_not_counted(
    client: TestClient, abroad: int
) -> None:
    _trade(client, abroad, "2025-03-05", "buy", "L1", 2000)
    marked = _papers(client)
    row = next(r for t in marked["tables"] for r in t["rows"] if r["symbol"] == "L1")
    assert (row["loss"], row["at_risk"]) == (3000, 3000)
    assert marked["halves"][0]["losses"] == 3000
    _settings(client, bought_back="exclude")
    got = _papers(client)
    assert got["halves"][0]["losses"] == 0
    assert next(t for t in got["tables"] if t["half"] == 1)["loss"] == 3000
    assert any("bought again near its sale" in n for n in got["notes"])


def test_the_form_is_by_the_law_whatever_the_years_are_counted_by(
    client: TestClient, abroad: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """$1,000 bought at 3.5 is 3,500; the dollar at 4.2 is a rise of 1.2: 4,200. Sold for $1,200:
    5,040, a gain of 840 (nominal: 1,540). And a lot from before 2006."""
    days = np.array([(d - date(1970, 1, 1)).days for d in (date(2020, 1, 1), date(2025, 1, 1))])
    fx = FxSeries(days, np.array([3.5, 4.2]), None, (), "official")

    def official(_: object) -> FxSeries:
        return fx

    monkeypatch.setattr("app.api.ledger_performance.official_usd_ils", official)
    trade = {"currency": "USD", "units": 1}
    _trade(client, abroad, "2024-03-04", "buy", "US", 1000, **trade)
    _trade(client, abroad, "2025-05-05", "sell", "US", 1200, **trade)
    _trade(client, abroad, "2005-03-01", "opening_lot", "PAST", 100)
    _trade(client, abroad, "2025-05-05", "sell", "PAST", 200)
    law = _papers(client)
    row = next(r for t in law["tables"] for r in t["rows"] if r["symbol"] == "US")
    numbers = [row[k] for k in ("cost", "rise", "adjusted", "proceeds", "gain", "loss")]
    assert numbers == pytest.approx([3500, 1.2, 4200, 5040, 840, 0])
    assert any("Bought before 2006" in n and "PAST" in n for n in law["notes"])
    _settings(client, tax_base="nominal")
    nominal = _papers(client)
    assert nominal["tables"] == law["tables"]
    assert any("Always by the law" in n for n in nominal["notes"])


def test_a_report_is_marked_with_what_was_paid_and_taken_back(
    client: TestClient, abroad: int
) -> None:
    before = _year(client)
    assert (before["advance_paid"], before["left_to_pay"]) == (0, pytest.approx(before["tax"]))
    _ok(client.put("/api/ledger/advances/2025/1", json={}))
    _ok(client.put("/api/ledger/advances/2025/2", json={"paid": 700}))
    assert [(h["reported"], h["paid"]) for h in _papers(client)["halves"]] == [
        (True, None),
        (True, 700),
    ]
    after = _year(client)
    assert after["advance_paid"] == 700
    assert after["left_to_pay"] == pytest.approx(before["tax"] - 700)
    # The tax a bank withheld, once it is a row of the ledger, is paid too.
    row = {"account_id": abroad, "day": "2025-12-31", "kind": "tax", "currency": "ILS"}
    _ok(client.post("/api/ledger/transactions", json={**row, "amount": 90}))
    assert _year(client)["left_to_pay"] == pytest.approx(before["tax"] - 790)
    # With its sales gone from the papers, the year stays there, to be unmarked.
    _withheld(client, abroad, value=True)
    assert 2025 in _ok(client.get("/api/ledger/tax-papers"))["years"]
    _ok(client.delete("/api/ledger/advances/2025/2"))
    assert client.delete("/api/ledger/advances/2025/2").status_code == 404
    assert not _papers(client)["halves"][1]["reported"]
    for path, body in (
        ("/api/ledger/advances/2025/3", {}),
        ("/api/ledger/advances/2025/1", {"paid": -1}),
        ("/api/ledger/advances/2025/1", {"name": "x"}),
    ):
        assert client.put(path, json=body).status_code == 422


def test_the_reminder_is_near_its_day_for_a_sale_not_marked(
    client: TestClient, abroad: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    def due(day: date) -> Any:
        monkeypatch.setattr(ledger_papers, "israel_today", lambda: day)
        return _ok(client.get("/api/ledger/advance-due"))

    assert due(date(2025, 6, 30)) is None
    july = due(date(2025, 7, 1))
    assert july == {
        "year": 2025,
        "half": 1,
        "report_by": "2025-07-31",
        "days_left": 30,
        "urgent": False,
        "sales": 2,
    }
    assert due(date(2025, 7, 24))["urgent"]
    assert due(date(2025, 8, 2))["days_left"] == -2
    assert due(date(2025, 9, 1)) is None
    january = due(date(2026, 1, 10))
    assert (january["half"], january["sales"], january["report_by"]) == (2, 1, "2026-01-29")
    _ok(client.put("/api/ledger/advances/2025/2", json={}))
    assert due(date(2026, 1, 10)) is None
    _ok(client.delete("/api/ledger/advances/2025/2"))
    _settings(client, advance_remind_days=0)
    assert due(date(2026, 1, 10)) is None
    _settings(client, advance_remind_days=30)
    _withheld(client, abroad, value=True)
    assert due(date(2026, 1, 10)) is None


def test_an_empty_ledger_has_the_next_reports_year(client: TestClient) -> None:
    got = _ok(client.get("/api/ledger/tax-papers"))
    assert got["years"] == [got["year"]]
    assert (got["tables"], got["accounts"], got["notes"]) == ([], [], [])
    assert [h["advance"] for h in got["halves"]] == [0, 0]
    assert _ok(client.get("/api/ledger/advance-due")) is None
