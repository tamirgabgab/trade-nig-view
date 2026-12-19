from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.watchlists import seed_funds, seed_sectors
from app.data.universe import Universe
from app.errors import ChartLabError
from app.models.symbols import Sector, SymbolInfo
from app.storage.documents import DocumentStore

DEFAULT_SECTIONS = [
    {"title": "Stocks", "symbols": ["AAA"]},
    {"title": "Indices", "symbols": ["^IDX"]},
    {"title": "ETFs", "symbols": ["BBB"]},
]


def put(client: TestClient, name: str, revision: int, sections: list[dict[str, Any]]) -> Any:
    return client.put(f"/api/watchlists/{name}", json={"revision": revision, "sections": sections})


def test_default_is_synthesized_until_the_first_save(client: TestClient) -> None:
    assert client.get("/api/watchlists").json() == {
        "watchlists": [
            {
                "schema_version": 1,
                "name": "Default",
                "revision": 0,
                "updated_at": "",
                "sections": DEFAULT_SECTIONS,
                # XY4: the quotes' columns, unsorted, until the list picks its own
                "view": {"columns": ["spark", "last", "chg", "chg_pct"], "sort": None},
            }
        ]
    }
    saved = put(client, "Swing", 0, [{"title": "Mine", "symbols": ["idx", "aaa"]}])
    assert saved.status_code == 200
    doc = saved.json()
    assert (doc["name"], doc["revision"]) == ("Swing", 1)
    assert doc["sections"] == [{"title": "Mine", "symbols": ["^IDX", "AAA"]}]
    assert client.get("/api/watchlists").json() == {"watchlists": [doc]}


def test_saving_the_default_bumps_it(client: TestClient) -> None:
    first = put(client, "Default", 0, DEFAULT_SECTIONS).json()
    second = put(client, "Default", 1, DEFAULT_SECTIONS[:1]).json()
    assert (first["revision"], second["revision"]) == (1, 2)
    assert client.get("/api/watchlists").json()["watchlists"] == [second]


def test_stale_revision_is_a_409_problem(client: TestClient) -> None:
    put(client, "W", 0, DEFAULT_SECTIONS)
    response = put(client, "W", 0, DEFAULT_SECTIONS)
    assert response.status_code == 409
    assert response.json()["code"] == "revision_conflict"


def test_delete_brings_the_default_back(client: TestClient) -> None:
    missing = client.delete("/api/watchlists/W", params={"revision": 1})
    assert (missing.status_code, missing.json()["code"]) == (404, "watchlist_not_found")
    put(client, "W", 0, DEFAULT_SECTIONS)
    assert client.delete("/api/watchlists/W", params={"revision": 3}).status_code == 409
    assert client.delete("/api/watchlists/W", params={"revision": 1}).status_code == 204
    assert client.get("/api/watchlists").json()["watchlists"][0]["name"] == "Default"


INVALID: list[tuple[list[dict[str, Any]], str]] = [
    ([{"title": "A", "symbols": ["NOPE"]}], "invalid_watchlist"),
    (
        [{"title": "A", "symbols": ["AAA"]}, {"title": "B", "symbols": ["aaa"]}],
        "invalid_watchlist",
    ),
    ([{"title": "A", "symbols": ["^IDX", "IDX"]}], "invalid_watchlist"),
    ([{"title": "", "symbols": []}], "validation_error"),
    ([{"title": "A", "symbols": [], "x": 1}], "validation_error"),
    ([{"title": "A", "symbols": []}, {"title": "A", "symbols": []}], "invalid_watchlist"),
    ([{"title": f"S{i}", "symbols": []} for i in range(31)], "validation_error"),
]


@pytest.mark.parametrize(("sections", "code"), INVALID)
def test_invalid_watchlists_are_422(
    client: TestClient, sections: list[dict[str, Any]], code: str
) -> None:
    response = put(client, "W", 0, sections)
    assert response.status_code == 422
    assert response.json()["code"] == code


def test_bad_name_is_422(client: TestClient) -> None:
    assert put(client, "a%7Fb", 0, DEFAULT_SECTIONS).status_code == 422


def test_a_new_list_can_be_empty(client: TestClient) -> None:
    response = client.put("/api/watchlists/Tech", json={"revision": 0, "sections": []})
    assert response.status_code == 200
    assert response.json()["sections"] == []


def test_the_sectors_watchlist_is_saved_once_and_stays_deleted(tmp_path: Path) -> None:
    def stock(symbol: str, sector: Sector | None, **kw: str) -> SymbolInfo:
        base = {
            "display": symbol,
            "name": symbol,
            "type": "stock",
            "group": "G",
            "exchange": "NYSE",
        }
        return SymbolInfo.model_validate(base | {"symbol": symbol, "sector": sector} | kw)

    universe = Universe(
        [
            stock("^IDX", None, type="index", group="Indices"),
            stock("JPM", "Financials", group="Financials"),
            stock("XLF", "Financials", type="etf", group="Financials"),
            stock("XOM", "Energy", group="Energy"),
            stock("TA35.TA", None, type="index", group="Tel Aviv 35", exchange="TASE"),
            stock("LUMI.TA", "Financials", group="Tel Aviv 35", exchange="TASE"),
        ]
    )
    store = DocumentStore(tmp_path / "app.db", "watchlists", ChartLabError)
    seeds = DocumentStore(tmp_path / "app.db", "seeds", ChartLabError)
    seed_sectors(store, seeds, universe)
    names = [name for name, *_ in store.list()]
    assert sorted(names) == ["Default", "Sectors"]  # the Default the user saw is kept
    default = store.get("Default")
    assert default is not None
    # The sector and Tel Aviv groups are the Sectors watchlist's, not repeated in Default.
    assert default[1]["sections"] == [{"title": "Indices", "symbols": ["^IDX"]}]
    stored = store.get("Sectors")
    assert stored is not None
    assert stored[1]["sections"] == [
        {"title": "Financials", "symbols": ["XLF", "JPM"]},  # the ETF first
        {"title": "Energy", "symbols": ["XOM"]},
        {"title": "Tel Aviv 35", "symbols": ["TA35.TA", "LUMI.TA"]},
    ]
    store.delete("Sectors", stored[0])
    seed_sectors(store, seeds, universe)  # the next start
    assert store.get("Sectors") is None
    # A universe without sectors (the tests' own) seeds nothing.
    empty = DocumentStore(tmp_path / "other.db", "watchlists", ChartLabError)
    seed_sectors(empty, DocumentStore(tmp_path / "other.db", "seeds", ChartLabError), Universe([]))
    assert empty.list() == []


def test_the_tel_aviv_funds_watchlist_is_saved_once_and_stays_deleted(tmp_path: Path) -> None:
    # AB4: the funds' group is a watchlist of its own, saved once as Sectors is; not in Default.
    def info(symbol: str, group: str, **kw: str) -> SymbolInfo:
        base = {"display": symbol, "name": symbol, "type": "etf", "exchange": "TASE"}
        return SymbolInfo.model_validate(base | {"symbol": symbol, "group": group} | kw)

    universe = Universe(
        [
            info("SPY", "ETFs", exchange="NYSE Arca"),
            info("KSM-F74.TA", "Tel Aviv funds"),
            info("HRL-F4.TA", "Tel Aviv funds"),
        ]
    )
    store = DocumentStore(tmp_path / "app.db", "watchlists", ChartLabError)
    seeds = DocumentStore(tmp_path / "app.db", "seeds", ChartLabError)
    seed_funds(store, seeds, universe)
    assert sorted(name for name, *_ in store.list()) == ["Default", "Tel Aviv funds"]
    default, funds = store.get("Default"), store.get("Tel Aviv funds")
    assert default is not None
    assert funds is not None
    assert default[1]["sections"] == [{"title": "ETFs", "symbols": ["SPY"]}]
    assert funds[1]["sections"] == [
        {"title": "Tel Aviv funds", "symbols": ["KSM-F74.TA", "HRL-F4.TA"]}
    ]
    store.delete("Tel Aviv funds", funds[0])
    seed_funds(store, seeds, universe)  # the next start
    assert store.get("Tel Aviv funds") is None
    empty = DocumentStore(tmp_path / "other.db", "watchlists", ChartLabError)
    seed_funds(empty, DocumentStore(tmp_path / "other.db", "seeds", ChartLabError), Universe([]))
    assert empty.list() == []


def _ledger(client: TestClient) -> None:
    for name, kind in (("Leumi", "brokerage"), ("Model", "model")):
        made = client.post(
            "/api/ledger/accounts", json={"name": name, "currency": "USD", "kind": kind}
        )
        assert made.status_code == 201, made.text
        account = made.json()["id"]
        deposit = {"kind": "deposit", "currency": "USD", "amount": 5000, "day": "2026-01-05"}
        for body in (
            deposit,
            {"kind": "buy", "currency": "USD", "symbol": "AAA", "units": 5, "price": 100,
             "day": "2026-01-06"},
            {"kind": "buy", "currency": "USD", "symbol": "BBB", "units": 2, "price": 100,
             "day": "2026-01-06"},
            {"kind": "sell", "currency": "USD", "symbol": "BBB", "units": 2, "price": 110,
             "day": "2026-01-07"},
        ):  # fmt: skip
            added = client.post("/api/ledger/transactions", json={"account_id": account, **body})
            assert added.status_code == 201, added.text


def test_each_account_has_a_read_only_holdings_list_of_its_own(client: TestClient) -> None:
    """XY16: an account's symbols still held (BBB sold out is gone, a Model portfolio has none),
    on their own read: the watchlists' (Claude's tools and the skills) has none of them."""
    _ledger(client)
    assert [w["name"] for w in client.get("/api/watchlists").json()["watchlists"]] == ["Default"]
    lists = client.get("/api/watchlists/holdings").json()["watchlists"]
    assert [(w["name"], w["sections"]) for w in lists] == [
        ("Holdings: Leumi", [{"title": "Leumi", "symbols": ["AAA"]}])
    ]
    refused = client.put("/api/watchlists/Holdings: Leumi", json={"revision": 0, "sections": []})
    assert refused.status_code == 422
    assert "kept in step with the ledger" in refused.json()["detail"]
    gone = client.delete("/api/watchlists/Holdings: Leumi", params={"revision": 0})
    assert gone.status_code == 422


def test_a_long_account_name_still_makes_its_holdings_list(client: TestClient) -> None:
    """An account's name takes 60 characters, a section's title 40: the title is cut."""
    name = "Interactive Brokers joint account (retirement 2045)"
    made = client.post(
        "/api/ledger/accounts", json={"name": name, "currency": "USD", "kind": "brokerage"}
    )
    account = made.json()["id"]
    for body in (
        {"kind": "deposit", "currency": "USD", "amount": 5000, "day": "2026-01-05"},
        {"kind": "buy", "currency": "USD", "symbol": "AAA", "units": 5, "price": 100,
         "day": "2026-01-06"},
    ):  # fmt: skip
        added = client.post("/api/ledger/transactions", json={"account_id": account, **body})
        assert added.status_code == 201, added.text
    response = client.get("/api/watchlists/holdings")
    assert response.status_code == 200, response.text
    [listed] = response.json()["watchlists"]
    assert (listed["name"], listed["sections"][0]["title"]) == (f"Holdings: {name}", name[:40])
