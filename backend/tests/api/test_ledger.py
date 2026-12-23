"""XY12 (ADR 0190): ``/api/ledger``: accounts, transactions, holdings, the CSV import with its
preview and undo, the column mappings and the split proposals."""

from __future__ import annotations

import base64
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.data.corporate_actions import Event
from app.errors import DataUnavailableError
from app.models.symbols import SymbolInfo

CSV = (
    "תאריך,סוג,נייר,כמות,סכום,עמלה,מטבע\n"
    '05/01/2026,קנייה,AAPL,10,"1,000.00",1,$\n'
    "06/01/2026,קנייה,AAPL,5,600,0,$\n"
    "07/01/2026,מכירה,AAPL,20,2000,0,$\n"
    "08/01/2026,זה לא סוג,AAPL,1,1,0,$\n"
)
MAPPING = {
    "columns": {
        "day": "תאריך",
        "kind": "סוג",
        "symbol": "נייר",
        "units": "כמות",
        "amount": "סכום",
        "fee": "עמלה",
        "currency": "מטבע",
    },
    "kinds": {"קנייה": "buy", "מכירה": "sell"},
}


def _account(client: TestClient, name: str = "Bank", currency: str = "ILS") -> int:
    made = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": currency, "kind": "brokerage"}
    )
    assert made.status_code == 201, made.text
    return int(made.json()["id"])


def _import(account: int, text: str = CSV) -> dict[str, object]:
    content = base64.b64encode(text.encode("cp1255")).decode()
    return {"account_id": account, "file_name": "bank.csv", "content": content, "mapping": MAPPING}


def _ledger_rows(settings: Settings) -> dict[str, list[tuple[object, ...]]]:
    path: Path = settings.chartlab_data_dir / "app.db"
    with closing(sqlite3.connect(path)) as conn:
        return {
            t: conn.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()  # noqa: S608
            for t in ("ledger_accounts", "ledger_transactions", "ledger_imports")
        }


def test_accounts_are_added_listed_refused_twice_and_deleted(client: TestClient) -> None:
    a = _account(client, "Bank")
    _account(client, "Study fund")
    assert [x["name"] for x in client.get("/api/ledger/accounts").json()] == ["Bank", "Study fund"]
    twice = client.post(
        "/api/ledger/accounts", json={"name": "Bank", "currency": "USD", "kind": "cash"}
    )
    assert twice.status_code == 409
    assert twice.headers["content-type"] == "application/problem+json"
    assert client.delete(f"/api/ledger/accounts/{a}").status_code == 204
    assert client.delete(f"/api/ledger/accounts/{a}").status_code == 404


def test_transactions_make_holdings_at_their_fifo_cost(client: TestClient) -> None:
    a = _account(client)
    for body in (
        {"kind": "deposit", "currency": "USD", "amount": 5000, "day": "2026-01-02"},
        {"kind": "buy", "symbol": "aapl", "units": 10, "price": 100, "fee": 2, "day": "2026-01-05"},
        {"kind": "buy", "symbol": "AAPL", "units": 10, "amount": 1200, "day": "2026-01-06"},
        {
            "kind": "sell",
            "symbol": "AAPL",
            "units": 15,
            "amount": 1650,
            "fee": 3,
            "day": "2026-01-07",
        },
    ):
        made = client.post(
            "/api/ledger/transactions", json={"account_id": a, "currency": "USD"} | body
        )
        assert made.status_code == 201, made.text
    held = client.get("/api/ledger/holdings").json()
    (h,) = held["holdings"]
    assert (h["symbol"], h["units"], h["currency"]) == ("AAPL", 5, "USD")
    assert h["cost"] == pytest.approx(600)
    assert h["average_cost"] == pytest.approx(120)
    assert h["cost_ils"] == pytest.approx(600 * 3.164)  # 2026-01-06's Bank of Israel rate
    assert h["has_bars"] is False  # not in the test universe
    assert h["name"] is None
    assert held["cash"] == [
        {"account_id": a, "currency": "USD", "amount": pytest.approx(5000 - 1002 - 1200 + 1647)}
    ]
    listed = client.get("/api/ledger/transactions").json()
    assert [t["kind"] for t in listed] == ["sell", "buy", "buy", "deposit"]  # newest first
    assert listed[2]["price"] == 100


def test_an_oversell_is_a_422_and_deleting_the_buy_it_rests_on_a_409(client: TestClient) -> None:
    a = _account(client)
    buy = client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "buy",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 2,
            "amount": 200,
            "day": "2026-01-05",
        },
    ).json()
    over = client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "sell",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 3,
            "amount": 300,
            "day": "2026-01-06",
        },
    )
    assert over.status_code == 422
    assert "more than the 2 held" in over.json()["detail"]
    sell = client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "sell",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 2,
            "amount": 300,
            "day": "2026-01-06",
        },
    ).json()
    conflict = client.delete(f"/api/ledger/transactions/{buy['id']}")
    assert conflict.status_code == 409
    assert f"transaction {sell['id']}" in conflict.json()["detail"]
    assert client.delete(f"/api/ledger/transactions/{sell['id']}").status_code == 204
    assert client.delete(f"/api/ledger/transactions/{buy['id']}").status_code == 204


def test_a_trade_on_a_closed_day_is_kept_with_a_warning(client: TestClient) -> None:
    a = _account(client)
    made = client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "buy",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 1,
            "amount": 100,
            "day": "2026-01-03",
        },  # a Saturday
    )
    assert made.status_code == 201
    assert made.json()["warning"] == "AAPL's exchange was closed on 2026-01-03"


def test_a_transaction_of_no_account_is_a_404(client: TestClient) -> None:
    made = client.post(
        "/api/ledger/transactions",
        json={
            "account_id": 99,
            "kind": "deposit",
            "currency": "ILS",
            "amount": 1,
            "day": "2026-01-05",
        },
    )
    assert made.status_code == 404


def test_the_preview_marks_each_skipped_row_and_writes_nothing(
    client: TestClient, settings: Settings
) -> None:
    a = _account(client)
    before = _ledger_rows(settings)
    preview = client.post("/api/ledger/import/preview", json=_import(a))
    assert preview.status_code == 200, preview.text
    body = preview.json()
    assert body["encoding"] == "windows-1255"
    assert body["headers"][0] == "תאריך"
    assert body["problem"] is None
    assert body["valid"] == 2
    errors = [r["error"] for r in body["rows"]]
    assert errors[:2] == [None, None]
    assert "more than the 15 held" in errors[2]  # the oversell
    assert errors[3] == "the kind 'זה לא סוג' is not mapped"
    assert body["rows"][0]["transaction"]["amount"] == 1000
    assert _ledger_rows(settings) == before


def test_the_preview_gives_the_headers_before_the_mapping_fits(client: TestClient) -> None:
    a = _account(client)
    empty: dict[str, object] = {"columns": {}}
    preview = client.post("/api/ledger/import/preview", json=_import(a) | {"mapping": empty}).json()
    assert preview["headers"][1] == "סוג"
    assert preview["problem"] == "Map the day, kind column first"
    assert preview["rows"] == []


def test_an_import_saves_its_valid_rows_and_its_undo_puts_back_exactly_the_state_before(
    client: TestClient, settings: Settings
) -> None:
    a = _account(client)
    client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "deposit",
            "currency": "USD",
            "amount": 9,
            "day": "2026-01-01",
        },
    )
    before = _ledger_rows(settings)
    done = client.post("/api/ledger/import", json=_import(a))
    assert done.status_code == 201, done.text
    assert done.json()["saved"] == 2
    assert done.json()["skipped"] == 2
    (record,) = client.get("/api/ledger/imports").json()
    assert record["file_name"] == "bank.csv"
    assert record["rows"] == 2
    assert client.get("/api/ledger/holdings").json()["holdings"][0]["units"] == 15
    assert client.delete(f"/api/ledger/imports/{done.json()['import_id']}").status_code == 204
    assert _ledger_rows(settings) == before
    assert client.get("/api/ledger/imports").json() == []


def test_undoing_an_import_a_later_sell_rests_on_is_a_409(client: TestClient) -> None:
    a = _account(client)
    done = client.post("/api/ledger/import", json=_import(a)).json()
    sell = client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "sell",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 15,
            "amount": 1,
            "day": "2026-01-09",
        },
    ).json()
    undo = client.delete(f"/api/ledger/imports/{done['import_id']}")
    assert undo.status_code == 409
    assert f"transaction {sell['id']}" in undo.json()["detail"]


def test_an_import_with_no_valid_row_or_bad_content_is_refused(client: TestClient) -> None:
    a = _account(client)
    bad = "תאריך,סוג,נייר,כמות,סכום,עמלה,מטבע\n05/01/2026,x,AAPL,1,1,0,$\n"
    assert client.post("/api/ledger/import", json=_import(a, bad)).status_code == 422
    garbage = _import(a) | {"content": "not base64!"}
    assert client.post("/api/ledger/import/preview", json=garbage).status_code == 422


def test_mappings_are_saved_listed_and_deleted(client: TestClient) -> None:
    assert client.put("/api/ledger/mappings/My bank", json=MAPPING).status_code == 204
    saved = client.get("/api/ledger/mappings").json()
    assert saved["My bank"]["columns"]["day"] == "תאריך"
    assert saved["My bank"]["day_first"] is True
    assert client.delete("/api/ledger/mappings/My bank").status_code == 204
    assert client.delete("/api/ledger/mappings/My bank").status_code == 404


def test_a_mapping_named_with_a_slash_is_saved_and_deleted(client: TestClient) -> None:
    assert client.put("/api/ledger/mappings/Leumi%202024%2F25", json=MAPPING).status_code == 204
    assert "Leumi 2024/25" in client.get("/api/ledger/mappings").json()
    assert client.delete("/api/ledger/mappings/Leumi%202024%2F25").status_code == 204
    assert client.get("/api/ledger/mappings").json() == {}


def test_a_row_that_breaks_a_saved_sell_is_the_row_skipped(client: TestClient) -> None:
    """A file's sell before a saved sell that needs every unit: the preview names the file's row,
    and the rest of the file still imports."""
    a = _account(client)
    for kind, day in (("opening_lot", "2026-01-01"), ("sell", "2026-03-01")):
        made = client.post(
            "/api/ledger/transactions",
            json={
                "account_id": a,
                "kind": kind,
                "currency": "USD",
                "symbol": "AAPL",
                "units": 10,
                "amount": 1000,
                "day": day,
            },
        )
        assert made.status_code == 201, made.text
    saved_sell = made.json()["id"]
    text = (
        "תאריך,סוג,נייר,כמות,סכום,עמלה,מטבע\n"
        "01/02/2026,מכירה,AAPL,5,600,0,$\n"
        "02/02/2026,קנייה,MSFT,1,100,0,$\n"
    )
    preview = client.post("/api/ledger/import/preview", json=_import(a, text))
    assert preview.status_code == 200, preview.text
    rows = preview.json()["rows"]
    assert rows[0]["error"].startswith(f"it leaves transaction {saved_sell} impossible: Selling 10")
    assert rows[1]["error"] is None
    done = client.post("/api/ledger/import", json=_import(a, text))
    assert done.json()["saved"] == 1


def test_splits_after_the_oldest_lot_are_proposed_once(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    a = _account(client)
    client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "buy",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 1,
            "amount": 100,
            "day": "2020-01-02",
        },
    )
    seen: list[date] = []

    def actions(_: object, info: SymbolInfo, start: date, end: date) -> tuple[list[Event], date]:
        seen.append(start)
        return [
            Event("split", date(2014, 6, 9), 7.0),
            Event("dividend", date(2020, 5, 8), 0.82),
            Event("split", date(2020, 8, 31), 4.0),
        ], end

    monkeypatch.setattr("app.data.bar_service.BarService.yahoo_actions", actions)
    found = client.get("/api/ledger/splits").json()
    assert found == {
        "proposals": [
            # the holding's currency, not the (shekel) account's: the split is entered in it
            {
                "account_id": a,
                "symbol": "AAPL",
                "day": "2020-08-31",
                "ratio": 4.0,
                "currency": "USD",
            }
        ],
        "employer": [],
        "warnings": [],
    }
    assert seen == [date(2019, 12, 23)]  # a few days before the first trade
    client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "split",
            "currency": "USD",
            "symbol": "AAPL",
            "ratio": 4,
            "day": "2020-08-31",
        },
    )
    assert client.get("/api/ledger/splits").json()["proposals"] == []
    assert client.get("/api/ledger/holdings").json()["holdings"][0]["units"] == 4


def test_splits_say_when_yahoo_cannot_be_read(client: TestClient) -> None:
    a = _account(client)
    client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "buy",
            "currency": "USD",
            "symbol": "AAPL",
            "units": 1,
            "amount": 100,
            "day": "2020-01-02",
        },
    )
    found = client.get("/api/ledger/splits").json()  # offline: Yahoo is not a provider
    assert found["proposals"] == []
    assert found["warnings"] == ["AAPL: Yahoo is not in DATA_PROVIDERS"]
    assert DataUnavailableError  # the error the endpoint turns into a warning


def test_a_universe_symbol_has_bars_and_its_name(client: TestClient) -> None:
    a = _account(client)
    client.post(
        "/api/ledger/transactions",
        json={
            "account_id": a,
            "kind": "opening_lot",
            "currency": "USD",
            "symbol": "aaa",
            "units": 3,
            "amount": 30,
            "day": "2025-06-02",
        },
    )
    (h,) = client.get("/api/ledger/holdings").json()["holdings"]
    assert (h["symbol"], h["has_bars"], h["name"]) == ("AAA", True, "Alpha Test Corp")
    assert client.get("/api/ledger/holdings").json()["cash"] == []  # an opening lot moves no cash


def test_only_the_files_sell_is_skipped_when_a_saved_sell_lacks_units(client: TestClient) -> None:
    """A file's sell, then a buy, before a saved sell of every unit: the buy only adds units, so
    the sell is the row skipped and the buy imports."""
    a = _account(client)
    for kind, day in (("buy", "2026-01-01"), ("sell", "2026-01-12")):
        made = client.post(
            "/api/ledger/transactions",
            json={
                "account_id": a,
                "kind": kind,
                "currency": "USD",
                "symbol": "AAPL",
                "units": 10,
                "amount": 1000,
                "day": day,
            },
        )
        assert made.status_code == 201, made.text
    text = (
        "תאריך,סוג,נייר,כמות,סכום,עמלה,מטבע\n"
        "10/01/2026,מכירה,AAPL,5,600,0,$\n"
        "11/01/2026,קנייה,AAPL,1,100,0,$\n"
    )
    rows = client.post("/api/ledger/import/preview", json=_import(a, text)).json()["rows"]
    assert rows[0]["error"] is not None
    assert rows[1]["error"] is None
