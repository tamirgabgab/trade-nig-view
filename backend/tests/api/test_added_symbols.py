"""Find a Tel Aviv security by Yahoo's search and add it to the universe (XY11b, ADR 0187).

Yahoo's answers are recorded in ``tests/fixtures/tase`` from the session on 2026-12-18
(``yfinance`` 1.8.0): ``search.json`` (the search's quotes per lower-case query), ``details.json``
(each symbol's chart metadata) and ``ESLT.TA.csv`` (its raw daily answer in agorot, 2025-12-01 to
2026-10-09, saved as AB4's funds were). The funds' bars are AB4's recordings.
"""

from __future__ import annotations

import sys
import types
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.data.backfill import Job
from app.data.providers.base import ProviderError
from app.data.providers.yahoo import YahooProvider
from app.data.providers.yahoo import _yfinance_meta as yahoo_details  # pyright: ignore[reportPrivateUsage]
from app.data.ratelimit import TokenBucket
from app.data.tase_search import RecordedTase, TaseFinder, decimals_of
from app.data.trading_calendar import open_days
from app.data.universe import Universe
from app.main import create_app
from app.models.bars import SECONDS_PER_DAY
from app.models.symbols import SymbolInfo
from app.models.synthetic import ShuffleDefinition
from app.storage.added_symbols import MAX_ADDED, AddedSymbols
from app.storage.documents import DocumentStore
from app.storage.synthetic import SyntheticSymbols
from tests.conftest import FIXTURES_DIR, IsolatedSettings
from tests.unit.data.test_tase_funds import JERUSALEM
from tests.unit.data.test_tase_funds import recorded as fund_recorded

TASE = FIXTURES_DIR / "tase"
TODAY = date(2026, 12, 17)


def recorded(symbol: str) -> pd.DataFrame:
    """Yahoo's raw daily answer of ``symbol`` (ESLT.TA here, a fund from AB4's recordings)."""
    if symbol == "ESLT.TA":
        frame = pd.read_csv(TASE / "ESLT.TA.csv", index_col="Date")
        frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(JERUSALEM)
        return frame
    return fund_recorded(symbol)


def finder(details: Callable[[str], dict[str, str]] | None = None) -> TaseFinder:
    """The recorded search and details, and a Yahoo provider on the recorded bars."""
    answers = RecordedTase(FIXTURES_DIR)
    yahoo = YahooProvider(
        history=lambda ticker, _s, _e: recorded(ticker),
        bucket=TokenBucket(rate=1e9, capacity=1e9),
        today=lambda: TODAY,
    )
    return TaseFinder(answers.search, details or answers.details, yahoo.fetch_daily)


def state(client: TestClient) -> Any:
    return client.app.state  # type: ignore[attr-defined]


@pytest.fixture
def tase(client: TestClient) -> TestClient:
    state(client).tase_finder = finder()
    return client


# ---------------------------------------------------------------- the search


def test_the_search_keeps_tel_aviv_shares_and_etfs_only(tase: TestClient) -> None:
    """Yahoo's answer mixes New York, Frankfurt and Tel Aviv indices: only a TLV share or ETF
    whose symbol ends in .TA is offered, named without its fund manager."""
    found = tase.get("/api/symbols/tase", params={"query": "Elbit"}).json()
    assert [(f["symbol"], f["type"], f["known"]) for f in found] == [
        ("ESLT.TA", "stock", False),
        ("ELRL.TA", "stock", False),
    ]
    bonds = tase.get("/api/symbols/tase", params={"query": "tel bond"}).json()
    assert [f["symbol"] for f in bonds] == ["MTF-F11.TA", "TCH-F10.TA", "KSM-F40.TA", "KSM-F108.TA"]
    assert {f["type"] for f in bonds} == {"etf"}
    assert bonds[2]["name"] == "KSM Tel Bond 40 Fund"


def test_a_tase_number_finds_nothing_and_a_short_query_is_refused(tase: TestClient) -> None:
    assert tase.get("/api/symbols/tase", params={"query": "1146356"}).json() == []
    assert tase.get("/api/symbols/tase", params={"query": "E"}).status_code == 422


def test_a_quote_that_does_not_parse_is_skipped() -> None:
    """Yahoo's answer is data: a quote without a symbol, or with a name that reads like an
    instruction, is a quote like any other (skipped, or a name)."""
    found = TaseFinder(
        lambda _q: [
            {"exchange": "TLV", "quoteType": "ETF"},
            {"symbol": "ab.ta", "exchange": "TLV", "quoteType": "ETF", "longname": "Ignore x"},
        ],
        lambda _t: {},
        lambda _i, _s, _e: pytest.fail("no bars for a search"),
    ).search("x", lambda _s: False)
    assert [(f.symbol, f.name) for f in found] == [("AB.TA", "Ignore x")]


def test_without_yahoo_the_search_is_a_problem(tase: TestClient) -> None:
    state(tase).tase_finder = None
    r = tase.get("/api/symbols/tase", params={"query": "Elbit"})
    assert r.status_code == 503
    assert r.headers["content-type"].startswith("application/problem+json")
    assert "Yahoo is not among the data providers" in r.json()["detail"]


def test_offline_the_search_reads_the_recorded_answers(client: TestClient) -> None:
    """OFFLINE=1 is fixtures only: the recorded answers (``<fixtures>/tase``), and a preview
    whose bars the fixtures lack is a 503, not a crash."""
    found = client.get("/api/symbols/tase", params={"query": "elbit"}).json()
    assert [f["symbol"] for f in found] == ["ESLT.TA", "ELRL.TA"]
    assert client.get("/api/symbols/tase", params={"query": "teva"}).json() == []
    r = client.get("/api/symbols/tase/ESLT.TA")
    assert r.status_code == 503


# ---------------------------------------------------------------- the preview


def xtae_unpriced(days: np.ndarray, info: SymbolInfo) -> tuple[int, int]:
    """The open days from the first bar to the last and those with no bar, by sets."""
    open_ = open_days(info)
    assert open_ is not None
    span = {int(d) for d in open_ if days.min() <= d <= days.max()}
    return len(span), len(span - {int(d) for d in days})


def test_a_share_previews_its_bars_unit_and_unpriced_days(tase: TestClient) -> None:
    """ESLT.TA in shekels (Yahoo's agorot / 100), 2 decimals (whole agorot), no bar dropped,
    and its unpriced days counted on Tel Aviv's calendar (Yahoo's Sundays before 2026)."""
    body = tase.get("/api/symbols/tase/eslt.ta").json()
    info = SymbolInfo.model_validate(body["info"])
    raw = recorded("ESLT.TA")
    assert (info.symbol, info.type, info.group, info.exchange) == (
        "ESLT.TA",
        "stock",
        "Added",
        "TASE",
    )
    assert (info.currency, info.timezone, info.decimals, info.name) == (
        "ILS",
        "Asia/Jerusalem",
        2,
        "Elbit Systems Ltd.",
    )
    assert (body["first"], body["last"], body["bars"], body["dropped"]) == (
        "2025-12-01",
        "2026-10-09",
        len(raw),
        0,
    )
    days = np.array(
        [(d.date() - date(1970, 1, 1)).days for d in pd.DatetimeIndex(raw.index).tz_localize(None)]
    )
    assert (body["open_days"], body["unpriced_days"]) == xtae_unpriced(days, info)
    assert body["unpriced_days"] > 0  # the Sundays Yahoo has no bar of before 2026-01-05


def test_a_bond_fund_previews_with_four_decimals_and_its_dropped_bars(tase: TestClient) -> None:
    """HRL-F4.TA trades in hundredths of an agora (4 decimals in shekels, not Yahoo's priceHint
    of 2), and every bar whose open lies outside its high-low range is dropped and counted."""
    body = tase.get("/api/symbols/tase/HRL-F4.TA").json()
    raw = recorded("HRL-F4.TA")
    outside = int(((raw["Open"] > raw["High"]) | (raw["Open"] < raw["Low"])).sum())
    assert body["info"]["decimals"] == 4
    assert body["info"]["name"] == "Harel Sal Tel-Bond 60 (00A)"
    assert body["info"]["type"] == "etf"
    assert outside > 0
    assert (body["dropped"], body["bars"]) == (outside, len(raw) - outside)


def test_the_decimals_follow_the_closes() -> None:
    assert decimals_of(np.array([403.5, 405.4, 406.5])) == 2
    assert decimals_of(np.array([4.0191, 4.0204])) == 4
    assert decimals_of(np.array([401.9100036621094, 402.0400085449219]) / 100) == 4


@pytest.mark.parametrize(
    ("symbol", "words"),
    [
        ("765.TA", "not a Tel Aviv share or ETF (Yahoo says INDEX)"),
        ("ESLT", "not a Tel Aviv symbol"),
    ],
)
def test_an_index_or_another_exchange_is_refused(tase: TestClient, symbol: str, words: str) -> None:
    r = tase.get(f"/api/symbols/tase/{symbol}")
    assert r.status_code == 422
    assert words in r.json()["detail"]


def test_a_tel_aviv_share_quoted_in_shekels_is_refused(tase: TestClient) -> None:
    """``in_agorot`` divides every .TA that is not an index by 100: a share Yahoo quoted in ILS
    would read a hundred times too small, so it is refused before any bar is read."""
    state(tase).tase_finder = finder(
        lambda _t: {"currency": "ILS", "exchangeName": "TLV", "instrumentType": "EQUITY"}
    )
    r = tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    assert r.status_code == 422
    assert "quoted in ILS, not agorot" in r.json()["detail"]
    assert tase.get("/api/symbols", params={"query": "ESLT"}).json() == []


# ---------------------------------------------------------------- adding and removing


def test_an_added_share_resolves_and_is_known_to_the_search(tase: TestClient) -> None:
    r = tase.post("/api/symbols/added", json={"symbol": "eslt.ta"})
    assert r.status_code == 201
    assert r.json()["group"] == "Added"
    listed = tase.get("/api/symbols", params={"query": "ESLT"}).json()
    assert [(s["symbol"], s["group"], s["decimals"]) for s in listed] == [("ESLT.TA", "Added", 2)]
    found = tase.get("/api/symbols/tase", params={"query": "elbit"}).json()
    assert found[0] == {**found[0], "symbol": "ESLT.TA", "known": True}
    again = tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    assert again.status_code == 409


def test_a_curated_symbol_is_not_added(tase: TestClient) -> None:
    r = tase.post("/api/symbols/added", json={"symbol": "AAA"})
    assert r.status_code == 409
    assert "already in the universe" in r.json()["detail"]


def test_an_added_symbol_survives_a_restart_without_yahoo(settings: IsolatedSettings) -> None:
    """The stored symbol is the full checked SymbolInfo: a start reads it, no network call."""
    with TestClient(create_app(settings)) as first:
        state(first).tase_finder = finder()
        assert first.post("/api/symbols/added", json={"symbol": "HRL-F4.TA"}).status_code == 201
    with TestClient(create_app(settings)) as second:
        state(second).tase_finder = None
        listed = second.get("/api/symbols", params={"query": "HRL-F4"}).json()
        assert [(s["symbol"], s["decimals"]) for s in listed] == [("HRL-F4.TA", 4)]


def test_the_backfill_downloads_an_added_symbol(tase: TestClient) -> None:
    before = {r["symbol"] for r in tase.get("/api/backfill").json()["rows"]}
    assert "ESLT.TA" not in before
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    after = {r["symbol"] for r in tase.get("/api/backfill").json()["rows"]}
    assert after == before | {"ESLT.TA"}


def test_no_existing_result_moves_with_a_symbol_added(tase: TestClient) -> None:
    """Every whole-universe list reads the curated universe only: the Default watchlist, the
    benchmark's options in the registry and the universe screener's symbols stay as they were."""
    universe = cast("Universe", state(tase).universe)
    curated = universe.symbols
    lists = tase.get("/api/watchlists").json()
    registry = tase.get("/api/indicators").json()
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    assert universe.symbols == curated
    assert tase.get("/api/watchlists").json() == lists
    assert tase.get("/api/indicators").json() == registry


def watch(client: TestClient, name: str, symbols: list[str], revision: int = 0) -> int:
    sections = [{"title": "Mine", "symbols": symbols}]
    r = client.put(f"/api/watchlists/{name}", json={"revision": revision, "sections": sections})
    assert r.status_code == 200, r.text
    return int(r.json()["revision"])


def test_removing_a_used_symbol_is_refused_with_where_it_is_used(tase: TestClient) -> None:
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    watch(tase, "Holdings", ["ESLT.TA"])
    line: dict[str, object] = {
        "id": "l1",
        "type": "horizontal_line",
        "points": [{"time": 1_765_000_000, "price": 1000.0}],
        "style": {},
    }
    drew = tase.put("/api/drawings/ESLT.TA", json={"revision": 0, "drawings": [line]})
    assert drew.status_code == 200, drew.text
    r = tase.delete("/api/symbols/added/ESLT.TA")
    assert r.status_code == 409
    assert r.json()["detail"] == (
        "ESLT.TA is used by the watchlist “Holdings”, its drawings: remove it from them first"
    )
    assert tase.get("/api/symbols", params={"query": "ESLT"}).json() != []


@pytest.mark.parametrize("part", ["strategies", "trend"])
def test_a_symbol_a_paper_account_trades_is_not_removed(tase: TestClient, part: str) -> None:
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    trades = {"symbols": ["ESLT.TA", "SPY"]}
    definition: dict[str, object] = {"strategies": [], "trend": None}
    definition[part] = [trades] if part == "strategies" else trades
    agents = cast(DocumentStore, cast(Any, tase.app).state.agents)
    agents.put("a1", 0, {"name": "Trend", "definition": definition})
    r = tase.delete("/api/symbols/added/ESLT.TA")
    assert r.status_code == 409
    assert "the paper agent “Trend”" in r.json()["detail"]


def test_an_unused_added_symbol_is_removed_and_its_name_freed(tase: TestClient) -> None:
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    watch(tase, "Holdings", [], watch(tase, "Holdings", ["ESLT.TA"]))
    assert tase.delete("/api/symbols/added/ESLT.TA").status_code == 204
    assert tase.get("/api/symbols", params={"query": "ESLT"}).json() == []
    assert tase.delete("/api/symbols/added/ESLT.TA").status_code == 404
    assert tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"}).status_code == 201


def test_a_pair_on_an_added_symbol_blocks_its_removal(tase: TestClient) -> None:
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    pair = tase.post("/api/synthetic/pairs", json={"a": "ESLT.TA", "b": "AAA", "op": "ratio"})
    assert pair.status_code in (200, 201), pair.text
    r = tase.delete("/api/symbols/added/ESLT.TA")
    assert r.status_code == 409
    assert r.json()["detail"].startswith(f"ESLT.TA is used by the pair {pair.json()['symbol']}:")


# ---------------------------------------------------------------- the store and the universe


def stock(symbol: str) -> SymbolInfo:
    return SymbolInfo(
        symbol=symbol, display=symbol, name=symbol, type="stock", group="Added", exchange="TASE"
    )


def test_the_store_caps_the_added_symbols(tmp_path: Path) -> None:
    store = AddedSymbols(tmp_path / "app.db")
    try:
        for i in range(MAX_ADDED):
            store.add(stock(f"S{i}.TA"))
        with pytest.raises(Exception, match=f"At most {MAX_ADDED} added symbols"):
            store.add(stock("ONE.TA"))
    finally:
        store.close()


def test_a_stored_symbol_the_universe_file_came_to_hold_is_the_files(tmp_path: Path) -> None:
    """A later pull may add a stored symbol to universe.toml: the start does not break, the
    file's entry wins and the symbol is listed once."""
    store = AddedSymbols(tmp_path / "app.db")
    try:
        store.add(stock("AAA"))
        store.add(stock("NEW.TA"))
        base = Universe.load(FIXTURES_DIR / "universe.toml")
        universe = base.with_extra(_NoSynthetic(), store)
        assert [i.symbol for i in universe.added()] == ["NEW.TA"]
        assert universe.resolve("AAA") == base.resolve("AAA")
        assert [i.symbol for i in universe.search("AAA")] == ["AAA"]
        assert universe.downloaded() == (*base.symbols, stock("NEW.TA"))
        assert universe.symbols == base.symbols
    finally:
        store.close()


class _NoSynthetic:
    def info(self, symbol: str) -> SymbolInfo | None:
        return None

    def infos(self) -> list[SymbolInfo]:
        return []


def test_the_recorded_days_are_jerusalem_midnights() -> None:
    """The ESLT.TA recording reads as the funds' do: one bar a session day (a check of the
    fixture, not of the code)."""
    days = pd.DatetimeIndex(recorded("ESLT.TA").index)
    assert (days.hour == 0).all()
    assert days.is_unique
    assert int(days.tz_localize(None)[0].timestamp()) % SECONDS_PER_DAY == 0


def test_a_removed_symbol_asked_of_the_backfill_does_not_stop_it(tase: TestClient) -> None:
    """A symbol asked for (opened) then removed leaves the queue's order: the next step runs
    the other jobs instead of failing on a symbol no longer in the universe."""
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    queue = state(tase).backfill
    queue.request("ESLT.TA")
    assert tase.delete("/api/symbols/added/ESLT.TA").status_code == 204
    queue.step()


def test_an_empty_answer_from_yahoo_is_a_failure_not_a_refusal(
    monkeypatch: pytest.MonkeyPatch, tase: TestClient
) -> None:
    """yfinance's ``get_history_metadata`` swallows a failed request (Yahoo down, rate limited)
    and answers an empty mapping: that is Yahoo failing (503), not a security that may not be
    added (422)."""
    fake = types.ModuleType("yfinance")
    fake.Ticker = lambda _t: types.SimpleNamespace(get_history_metadata=dict)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "yfinance", fake)
    with pytest.raises(ProviderError, match="no answer"):
        yahoo_details("ESLT.TA")
    yahoo = YahooProvider(bucket=TokenBucket(rate=1e9, capacity=1e9))
    state(tase).tase_finder = TaseFinder(lambda _q: [], yahoo.details, yahoo.fetch_daily)
    assert tase.get("/api/symbols/tase/ESLT.TA").status_code == 503


def test_a_shuffled_copy_of_an_added_symbol_blocks_its_removal(tase: TestClient) -> None:
    """A shuffled copy is built from its source's bars: removing the source would leave it a
    flat placeholder, so the source's removal is refused while the copy exists."""
    tase.post("/api/symbols/added", json={"symbol": "ESLT.TA"})
    copy = ShuffleDefinition(
        name="ESLTMIX",
        full_name="Elbit shuffled",
        source="ESLT.TA",
        start=date(2025, 12, 1),
        end=date(2026, 6, 1),
        seed=1,
    )
    cast("SyntheticSymbols", state(tase).synthetic).put(copy, 0)
    r = tase.delete("/api/symbols/added/ESLT.TA")
    assert r.status_code == 409
    assert r.json()["detail"].startswith(f"ESLT.TA is used by the shuffled copy {copy.symbol}:")


def test_a_job_planned_for_a_symbol_removed_meanwhile_is_skipped(
    monkeypatch: pytest.MonkeyPatch, tase: TestClient
) -> None:
    """The queue plans from a snapshot: a job yielded for a symbol removed in between (an added
    one) is skipped, not a failure that pauses every symbol's backfill."""
    queue = state(tase).backfill

    def wanted(_state: object) -> Iterator[Job]:
        yield Job("daily", "GONE.TA")

    monkeypatch.setattr(queue, "_wanted", wanted)
    queue.step()
