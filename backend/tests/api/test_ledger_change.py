"""UI2 (ADR 0256): a transaction changed in its place, what was said of its trade going with it, and
an import that knows the rows the ledger has already."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.storage.ledger import LedgerStore
from tests.api.test_ledger import _import  # pyright: ignore[reportPrivateUsage]
from tests.api.test_ledger_decisions import account, add
from tests.api.test_ledger_rules import get, send, switch, trade

HEAD = "תאריך,סוג,נייר,כמות,סכום,עמלה,מטבע\n"
BUY = "05/01/2026,קנייה,AAPL,10,1000,1,$\n"
NEXT = "06/01/2026,קנייה,AAPL,5,600,0,$\n"
FILE = HEAD + BUY + NEXT


def stored(settings: Settings, table: str = "ledger_transactions") -> list[tuple[Any, ...]]:
    with closing(sqlite3.connect(settings.chartlab_data_dir / "app.db")) as conn:
        return conn.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()  # noqa: S608


def body(row: dict[str, Any], **changes: Any) -> dict[str, Any]:
    """A saved transaction as the form sends it back."""
    gone = {"id", "price", "import_id", "as_imported", "warning"}
    return {k: v for k, v in row.items() if k not in gone} | changes


def change(
    client: TestClient, row: dict[str, Any], status: int = 200, said: Any = None, **to: Any
) -> Any:
    """The changed row, or why it is refused."""
    sent: dict[str, Any] = {"transaction": body(row, **to), **(said or {})}
    got = send(client, "PUT", f"transactions/{row['id']}", sent, status)
    return got["transaction"] if status == 200 else got


def rows(client: TestClient) -> list[dict[str, Any]]:
    """Every transaction, the oldest first."""
    return list(reversed(get(client, "transactions")))


def test_a_change_with_nothing_changed_leaves_the_row_as_it_was(
    client: TestClient, settings: Settings
) -> None:
    a = account(client, "Bank")
    add(client, a, "buy", "2026-01-05", symbol="AAPL", units=3, amount=100, fee=1.5, note="First")
    add(client, a, "deposit", "2026-01-02", amount=0.1 + 0.2)
    before = stored(settings)
    for row in rows(client):
        assert change(client, row) == row
    assert stored(settings) == before


def test_a_change_is_in_its_place(client: TestClient, settings: Settings) -> None:
    a, b = account(client, "Bank"), account(client, "Other")
    add(client, a, "buy", "2026-01-05", symbol="AAPL", units=10, price=100)
    add(client, a, "buy", "2026-01-06", symbol="AAPL", units=1, price=100)
    before = stored(settings)
    row = rows(client)[0]
    got = change(client, row, amount=None, price=90, units=20, day="2026-01-04", symbol="msft",
                 account_id=b, note="Typed wrong")  # fmt: skip
    assert (got["id"], got["as_imported"], got["import_id"]) == (row["id"], None, None)
    assert (got["amount"], got["symbol"], got["account_id"]) == (1800, "MSFT", b)
    after = stored(settings)
    assert after[1] == before[1]
    assert after[0][-1] == before[0][-1]  # when it was added: Today does not show it as new
    held = {(h["account_id"], h["symbol"]): h["units"] for h in get(client, "holdings")["holdings"]}
    assert held == {(b, "MSFT"): 20, (a, "AAPL"): 1}


def test_a_change_the_ledger_cannot_hold_is_refused_and_writes_nothing(
    client: TestClient, settings: Settings
) -> None:
    a = account(client, "Bank")
    add(client, a, "buy", "2026-01-05", symbol="AAPL", units=10, price=100)
    add(client, a, "sell", "2026-01-07", symbol="AAPL", units=8, price=100)
    before = stored(settings)
    buy, sell = rows(client)
    said = change(client, buy, 409, amount=None, price=100, units=5)
    assert "Selling 8 AAPL on 2026-01-07 is more than the 5 held then" in said
    assert "Change that one first" in said
    assert "more than the 10 held" in change(client, sell, 422, units=11)  # itself, not a later one
    assert "Units must be a number above 0" in change(client, buy, 422, units=0)
    change(client, buy | {"id": 99}, 404)
    change(client, buy, 404, account_id=99)
    assert stored(settings) == before


def said_of(client: TestClient) -> dict[tuple[Any, ...], tuple[str, bool | None]]:
    return {
        (x["day"], x["symbol"], x["side"]): (x["reason"], x["as_written"])
        for x in get(client, "answers")
    }


def test_the_words_of_a_trade_go_with_it_and_come_back(client: TestClient) -> None:
    a = account(client, "Bank")
    typed = trade(a, "buy", "2026-01-05", "AAPL", 10, 100)
    send(client, "POST", "trades", {"transaction": typed, "reason": "Had to"}, 201)
    row = rows(client)[0]
    change(client, row, day="2026-01-06")
    assert said_of(client) == {("2026-01-06", "AAPL", "buy"): ("Had to", None)}
    change(client, row)  # Undo
    assert said_of(client) == {("2026-01-05", "AAPL", "buy"): ("Had to", None)}
    # The form's own words are of the trade as it is now; what it does not send stays.
    change(client, row, said={"reason": "Another why"}, symbol="MSFT")
    assert said_of(client) == {("2026-01-05", "MSFT", "buy"): ("Another why", None)}
    change(client, row, said={"reason": ""})
    assert said_of(client) == {("2026-01-05", "AAPL", "buy"): ("", None)}


def test_the_words_when_a_part_of_the_trade_stays_and_when_the_new_one_has_its_own(
    client: TestClient,
) -> None:
    a = account(client, "Bank")
    for day, reason in (("2026-01-05", "First"), ("2026-01-08", "Second")):
        typed = trade(a, "buy", day, "AAPL", 10, 100)
        send(client, "POST", "trades", {"transaction": typed, "reason": reason}, 201)
    add(client, a, "buy", "2026-01-05", symbol="AAPL", units=1, price=100)
    first, part, second = rows(client)
    first_said = {("2026-01-05", "AAPL", "buy"): ("First", None)}
    second_said = {("2026-01-08", "AAPL", "buy"): ("Second", None)}
    change(client, part, day="2026-01-06")  # the day's other buy keeps the trade and its words
    moved = {("2026-01-06", "AAPL", "buy"): ("First", None)}
    assert said_of(client) == first_said | second_said | moved
    change(client, second, day="2026-01-05")  # a trade with words of its own keeps them
    assert said_of(client)["2026-01-05", "AAPL", "buy"] == ("First", None)
    # No trade any more: its words wait for it, as a deleted one's do.
    change(client, first, kind="deposit", symbol=None, units=None, amount=1000)
    assert said_of(client)["2026-01-05", "AAPL", "buy"] == ("First", None)


def test_an_undo_gives_back_the_words_of_both_trades(client: TestClient) -> None:
    a = account(client, "Bank")
    for day, reason in (("2026-01-05", "First"), ("2026-01-08", "Second")):
        typed = trade(a, "buy", day, "AAPL", 10, 100)
        send(client, "POST", "trades", {"transaction": typed, "reason": reason}, 201)
    before, row = said_of(client), rows(client)[0]
    path = f"transactions/{row['id']}"
    sent = {"transaction": body(row, day="2026-01-08"), "reason": "Third"}
    done = send(client, "PUT", path, sent, 200)
    assert said_of(client) == {("2026-01-08", "AAPL", "buy"): ("Third", None)}
    another = done["said"][0] | {"symbol": "MSFT"}  # neither of the two trades
    restore = [*done["said"], another]
    send(client, "PUT", path, {"transaction": body(row), "restore": restore}, 200)
    assert said_of(client) == before


def test_a_deleted_trades_words_do_not_take_the_place_of_a_moved_ones(client: TestClient) -> None:
    a = account(client, "Bank")
    for day, reason in (("2026-01-05", "Mine"), ("2026-01-06", "Deleted")):
        typed = trade(a, "buy", day, "AAPL", 10, 100)
        send(client, "POST", "trades", {"transaction": typed, "reason": reason}, 201)
    row, gone = rows(client)
    send(client, "DELETE", f"transactions/{gone['id']}")
    change(client, row, day="2026-01-06")
    assert said_of(client) == {("2026-01-06", "AAPL", "buy"): ("Mine", None)}


def test_the_rules_of_a_change_are_read_without_the_row_it_changes(e2e_client: TestClient) -> None:
    store = cast("LedgerStore", cast("FastAPI", e2e_client.app).state.ledger)
    store._clock = lambda: 1_764_590_400.0  # pyright: ignore[reportPrivateUsage] - 2025-12-01
    a = account(e2e_client, "Broker")
    typed = trade(a, "buy", "2026-01-05", "AAPL", 10, 100)
    switch(e2e_client, "pace", 1)
    send(e2e_client, "POST", "transactions", typed, 201)
    (row,) = rows(e2e_client)
    check = {"transaction": typed | {"units": 12}}
    assert [b["rule"] for b in send(e2e_client, "POST", "rules/check", check, 200)] == []
    other = {"transaction": typed | {"symbol": "SPY"}}
    assert [b["number"] for b in send(e2e_client, "POST", "rules/check", other, 200)] == [2]
    assert send(e2e_client, "POST", "rules/check", other | {"instead": row["id"]}, 200) == []
    sale = trade(a, "sell", "2026-01-05", "AAPL", 10, 100)
    refused = {"transaction": sale, "instead": row["id"]}  # nothing is held without the row
    send(e2e_client, "POST", "rules/check", refused, 422)


# An import and what the ledger has already


def preview(client: TestClient, a: int, text: str, **more: Any) -> tuple[list[bool], int]:
    got = send(client, "POST", "import/preview", _import(a, text) | more, 200)
    return [r["known"] for r in got["rows"]], got["valid"]


def test_the_same_file_again_adds_nothing(client: TestClient, settings: Settings) -> None:
    a = account(client, "Bank")
    assert preview(client, a, FILE) == ([False, False], 2)
    send(client, "POST", "import", _import(a, FILE), 201)
    before = stored(settings)
    assert preview(client, a, FILE) == ([True, True], 0)
    assert "No row" in send(client, "POST", "import", _import(a, FILE), 422)
    more = FILE + "07/01/2026,מכירה,AAPL,15,2000,0,$\n"
    assert preview(client, a, more) == ([True, True, False], 1)
    done = send(client, "POST", "import", _import(a, more), 201)
    assert (done["saved"], done["skipped"]) == (1, 2)
    assert stored(settings)[:2] == before
    # Another account's rows are its own.
    assert preview(client, account(client, "Other"), FILE) == ([False, False], 2)


def test_two_equal_trades_of_a_day_are_two(client: TestClient) -> None:
    a = account(client, "Bank")
    twice = HEAD + BUY + BUY
    assert preview(client, a, twice) == ([False, False], 2)  # the file says two
    add(client, a, "buy", "2026-01-05", symbol="AAPL", units=10, price=100, fee=1, note="By hand")
    assert preview(client, a, twice) == ([True, False], 1)  # the one typed is one of them
    assert preview(client, a, twice, keep=[2]) == ([True, False], 2)
    send(client, "POST", "import", _import(a, twice) | {"keep": [2]}, 201)
    assert get(client, "holdings")["holdings"][0]["units"] == 30


def test_an_edited_row_is_of_its_import_and_known_as_its_file_gave_it(
    client: TestClient, settings: Settings
) -> None:
    a, b = account(client, "Bank"), account(client, "Other")
    done = send(client, "POST", "import", _import(a, FILE), 201)
    before = stored(settings)
    row = rows(client)[0]
    got = change(client, row, amount=None, price=90, account_id=b)
    assert (got["import_id"], got["amount"]) == (done["import_id"], 900)
    assert got["as_imported"] == body(row) | {"price": 100}
    assert preview(client, a, FILE) == ([True, True], 0)
    assert preview(client, a, HEAD + BUY.replace("1000", "900")) == ([False], 1)
    assert preview(client, b, HEAD + BUY.replace("1000", "900")) == ([True], 0)
    again = change(client, got, note="Twice")  # still what the file gave at first
    assert again["as_imported"] == got["as_imported"]
    assert preview(client, a, FILE) == ([True, True], 0)
    assert change(client, row) == row  # Undo: as its file gave it
    assert stored(settings) == before
    assert stored(settings, "ledger_edits") == []
    change(client, row, note="Mine", account_id=b)
    send(client, "DELETE", f"imports/{done['import_id']}")
    assert stored(settings) == stored(settings, "ledger_edits") == []


@pytest.mark.parametrize("lines", [BUY + NEXT, NEXT + BUY])
def test_a_row_edited_into_another_leaves_both_known(client: TestClient, lines: str) -> None:
    a = account(client, "Bank")
    send(client, "POST", "import", _import(a, FILE), 201)
    first, second = rows(client)
    change(client, first, **{k: second[k] for k in ("day", "units", "amount", "fee")})
    assert preview(client, a, HEAD + lines) == ([True, True], 0)
    # What it is now stands for a third row, of another file; not for a fourth.
    assert preview(client, a, HEAD + NEXT + NEXT + NEXT) == ([True, True, False], 1)


def test_a_deleted_edited_row_put_back_is_of_its_import_as_before(
    client: TestClient, settings: Settings
) -> None:
    a = account(client, "Bank")
    done = send(client, "POST", "import", _import(a, FILE), 201)
    row = change(client, rows(client)[1], units=3)
    added = stored(settings)[1][-1]
    again = {k: v for k, v in row.items() if k not in ("id", "price", "warning")}
    send(client, "DELETE", f"transactions/{row['id']}")
    back = send(client, "POST", "transactions", again, 201)
    assert back == row | {"id": back["id"]}
    assert stored(settings)[1][-1] == added  # not new to Today
    assert preview(client, a, FILE) == ([True, True], 0)
    send(client, "DELETE", f"imports/{done['import_id']}")
    assert stored(settings) == stored(settings, "ledger_edits") == []
    # The import is gone: it is put back as one typed.
    alone = send(client, "POST", "transactions", again, 201)
    assert (alone["import_id"], alone["as_imported"]) == (None, None)


@pytest.mark.parametrize("how", ["transaction", "account"])
def test_what_a_file_gave_goes_with_the_transaction(
    client: TestClient, settings: Settings, how: str
) -> None:
    a = account(client, "Bank")
    send(client, "POST", "import", _import(a, FILE), 201)
    row = change(client, rows(client)[1], note="Mine")
    assert len(stored(settings, "ledger_edits")) == 1
    path = f"transactions/{row['id']}" if how == "transaction" else f"accounts/{a}"
    send(client, "DELETE", path)
    assert stored(settings, "ledger_edits") == []


def test_today_has_one_line_for_an_import(client: TestClient) -> None:
    a = account(client, "Bank")
    add(client, a, "deposit", "2026-01-02", amount=5000)
    send(client, "POST", "import", _import(a, FILE), 201)
    send(client, "POST", "import", _import(a, HEAD + "08/01/2026,מכירה,AAPL,5,700,0,$\n"), 201)
    portfolio = client.get("/api/today").json()["portfolio"]
    assert [t["kind"] for t in portfolio["added"]] == ["deposit"]
    last, first = portfolio["imported"]
    assert (first["file_name"], first["account"], first["rows"]) == ("bank.csv", "Bank", 2)
    assert [t["day"] for t in first["transactions"]] == ["2026-01-06", "2026-01-05"]
    assert [t["kind"] for t in last["transactions"]] == ["sell"]
