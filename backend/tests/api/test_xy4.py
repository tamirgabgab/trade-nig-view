"""XY4: the watchlist's columns (the screener's fields of a whole list in one request, computed in
the background, the view kept per list) and the journal's daily note (round trip, delete, the
backup)."""

from __future__ import annotations

import sqlite3
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import screens as screens_module
from app.api.screens import LEFT_OUT_TTL_S, VALUES_TTL_S, FieldValuesCache
from app.models.screens import LeftOut
from app.models.watchlists import QUOTE_COLUMNS, WatchColumn
from tests.api.test_screens import SYMBOLS, body, gt, run, watchlist

NOW = datetime(2026, 11, 25, 12, tzinfo=UTC)
FIELD_IDS = [
    "age_days",
    "gap_pct",
    "volume",
    "volume_ratio",
    "from_high_52w_pct",
    "from_low_52w_pct",
    "atr_pct",
    "volatility_percentile",
    "regime",
    "sector",
]


def values(client: TestClient, symbols: list[str], fields: list[str]) -> list[dict[str, Any]]:
    """The values once none is pending (computed in the background, from the cache: each
    symbol's daily bars are read once first, as the quotes' backfill does)."""
    for symbol in symbols:
        client.get(f"/api/bars?symbol={symbol}&interval=1D")
    query = "&".join(f"fields={f}" for f in fields)
    deadline = time.monotonic() + 60
    while True:
        got = client.get(f"/api/screens/values?symbols={','.join(symbols)}&{query}")
        assert got.status_code == 200, got.text
        rows: list[dict[str, Any]] = got.json()
        if not any(r["pending"] for r in rows):
            return rows
        assert time.monotonic() < deadline
        time.sleep(0.05)


def test_the_columns_are_the_screeners_values(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One implementation: every field equals a screener run's on the same bar, at the same now."""
    monkeypatch.setattr(screens_module, "now", lambda: NOW)
    watchlist(api)
    rows = [gt("price", 0), *[gt(f, -1e12) for f in FIELD_IDS if f not in ("regime", "sector")]]
    regime = {"left": {"field": "regime"}, "op": "in", "right": {"values": [-1, 0, 1]}}
    sector = {"left": {"field": "sector"}, "op": "in", "right": {"values": list(range(20))}}
    screened = run(api, body([{"op": "or", "rows": rows}, {"rows": [regime, sector]}]))
    by_symbol = {r["symbol"]: r for r in screened["rows"]}
    got = values(api, SYMBOLS, FIELD_IDS)
    assert [r["symbol"] for r in got] == SYMBOLS
    for row in got:
        theirs = by_symbol[row["symbol"]]
        assert row["time"] == theirs["time"]
        assert row["values"] == {f: theirs["values"][f] for f in FIELD_IDS}
        assert row["reason"] is None


def test_only_the_asked_fields_and_why_none(api: TestClient) -> None:
    got = values(api, ["AAPL", "NOPE", "AAPL"], ["atr_pct", "regime"])
    assert [r["symbol"] for r in got] == ["AAPL", "NOPE"]  # each symbol once
    assert set(got[0]["values"]) == {"atr_pct", "regime"}
    assert got[1]["values"] == {}
    assert got[1]["time"] is None
    assert got[1]["reason"].startswith("no data")
    refused = api.get("/api/screens/values?symbols=AAPL&fields=nope")
    assert refused.status_code == 422
    assert api.get("/api/screens/values?symbols=AAPL").status_code == 422  # a field at least


def test_a_symbol_behind_its_calendar_keeps_its_values_with_why(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = screens_module.values_of

    def older(symbol: str, *args: Any) -> Any:
        got = real(symbol, *args)
        if symbol == "MSFT" and not isinstance(got, LeftOut):
            return replace(got, day="2026-11-19")
        return got

    monkeypatch.setattr(screens_module, "values_of", older)
    got = {r["symbol"]: r for r in values(api, ["AAPL", "MSFT"], ["atr_pct"])}
    assert got["AAPL"]["reason"] is None
    assert got["MSFT"]["values"]["atr_pct"] is not None
    assert got["MSFT"]["reason"] == "stale: its last bar is 19/11/2026, others' 20/11/2026"


class Clock:
    def __init__(self) -> None:
        self.t = 1_000.0

    def __call__(self) -> float:
        return self.t


def _settle(cache: FieldValuesCache, symbols: list[str]) -> list[Any]:
    deadline = time.monotonic() + 10
    while None in (got := cache.get(symbols)):
        assert time.monotonic() < deadline
        time.sleep(0.01)
    return got


def test_the_cache_computes_once_then_again_in_the_background() -> None:
    calls: list[str] = []

    def compute(symbol: str) -> Any:
        calls.append(symbol)
        if symbol == "BAD":
            raise ValueError("broken")
        return LeftOut(symbol=symbol, reason=f"r{len(calls)}") if symbol == "OUT" else symbol

    clock = Clock()
    cache = FieldValuesCache(compute, clock)
    try:
        assert _settle(cache, ["A", "OUT", "BAD"])[1:] == [
            LeftOut(symbol="OUT", reason="r2"),
            LeftOut(symbol="BAD", reason="no data: broken"),
        ]
        assert sorted(calls) == ["A", "BAD", "OUT"]
        cache.get(["A", "OUT"])  # fresh: nothing computed again
        assert len(calls) == 3
        clock.t += LEFT_OUT_TTL_S  # a symbol without values is tried again sooner
        assert cache.get(["A", "OUT"])[0] == "A"
        time.sleep(0.2)
        assert sorted(calls) == ["A", "BAD", "OUT", "OUT"]
        clock.t += VALUES_TTL_S  # an old value is served while it is computed again
        assert cache.get(["A"]) == ["A"]
        time.sleep(0.2)
        assert calls.count("A") == 2
    finally:
        cache.close()


# --- The watchlist's view --------------------------------------------------------------------


def _list(client: TestClient, name: str) -> dict[str, Any]:
    return next(w for w in client.get("/api/watchlists").json()["watchlists"] if w["name"] == name)


SECTIONS = [{"title": "All", "symbols": ["AAPL", "MSFT"]}]


def test_the_view_is_kept_per_list_and_by_a_save_of_the_sections(api: TestClient) -> None:
    put = api.put("/api/watchlists/V", json={"revision": 0, "sections": SECTIONS})
    assert put.json()["view"] == {"columns": list(QUOTE_COLUMNS), "sort": None}
    view = {
        "columns": ["last", "atr_pct", "regime"],
        "sort": {"column": "atr_pct", "descending": True},
    }
    saved = api.put("/api/watchlists/V", json={"revision": 1, "sections": SECTIONS, "view": view})
    assert saved.status_code == 200, saved.text
    assert _list(api, "V")["view"] == view
    # A save of the sections alone (an older page, a symbol dragged) keeps the view.
    again = api.put("/api/watchlists/V", json={"revision": 2, "sections": SECTIONS[:0]})
    assert again.json()["view"] == view
    assert _list(api, "V")["view"] == view
    api.put("/api/watchlists/W", json={"revision": 0, "sections": SECTIONS[:0]})
    assert _list(api, "W")["view"]["columns"] == list(QUOTE_COLUMNS)  # each list its own


@pytest.mark.parametrize(
    "view",
    [
        {"columns": ["last", "last"]},
        {"columns": ["price"]},  # the quotes' Last stands for it
        {"columns": ["change_pct"]},  # and their Chg% for this one
        {"columns": [], "sort": {"column": "nope", "descending": False}},
    ],
)
def test_a_bad_view_is_refused(api: TestClient, view: dict[str, Any]) -> None:
    put = api.put("/api/watchlists/X", json={"revision": 0, "sections": [], "view": view})
    assert put.status_code == 422


def test_the_columns_are_the_fields_but_price_and_change() -> None:
    fields = set(screens_module.FIELDS) - {"price", "change_pct"}
    assert set(WatchColumn.__args__) == fields | set(QUOTE_COLUMNS)


# --- The daily note --------------------------------------------------------------------------


def test_a_daily_note_round_trip(client: TestClient) -> None:
    assert client.get("/api/journal/days").json() == {"days": []}
    made = client.put("/api/journal/days/2026-12-17", json={"revision": 0, "text": " Calm day.\n"})
    assert made.status_code == 200, made.text
    assert made.json()["text"] == "Calm day."
    assert made.json()["revision"] == 1
    client.put("/api/journal/days/2026-12-01", json={"revision": 0, "text": "Earlier"})
    edited = client.put("/api/journal/days/2026-12-17", json={"revision": 1, "text": "Two\nlines"})
    assert edited.json()["revision"] == 2
    days = client.get("/api/journal/days").json()["days"]
    assert [(d["day"], d["text"]) for d in days] == [
        ("2026-12-01", "Earlier"),
        ("2026-12-17", "Two\nlines"),
    ]
    stale = client.put("/api/journal/days/2026-12-17", json={"revision": 1, "text": "lost"})
    assert stale.status_code == 409
    gone = client.put("/api/journal/days/2026-12-17", json={"revision": 2, "text": "  "})
    assert gone.json()["text"] == ""
    assert gone.json()["revision"] == 3
    listed = {d["day"]: d for d in client.get("/api/journal/days").json()["days"]}
    assert listed["2026-12-17"]["text"] == ""  # its row kept, empty
    # Written again elsewhere, its revision goes on: a window still on revision 1 gets a 409.
    again = client.put("/api/journal/days/2026-12-17", json={"revision": 3, "text": "New plan"})
    assert again.json()["revision"] == 4
    late = client.put("/api/journal/days/2026-12-17", json={"revision": 1, "text": "old window"})
    assert late.status_code == 409
    # An empty new note saves nothing.
    assert (
        client.put("/api/journal/days/2026-12-02", json={"revision": 0, "text": ""}).json()[
            "revision"
        ]
        == 0
    )


@pytest.mark.parametrize(
    ("day", "text"), [("2026-13-01", "x"), ("yesterday", "x"), ("2026-12-17", "x" * 2_001)]
)
def test_a_bad_note_is_refused(client: TestClient, day: str, text: str) -> None:
    assert (
        client.put(f"/api/journal/days/{day}", json={"revision": 0, "text": text}).status_code
        == 422
    )


def test_the_backup_holds_the_notes(client: TestClient) -> None:
    client.put("/api/journal/days/2026-12-17", json={"revision": 0, "text": "In the backup"})
    made = client.post("/api/backups").json()
    copy = Path(made["folder"]) / made["backups"][0]["name"]
    with sqlite3.connect(copy) as db:
        names = [r[0] for r in db.execute("SELECT name FROM journal_days")]
    assert names == ["2026-12-17"]
