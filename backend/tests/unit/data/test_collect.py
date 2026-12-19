"""The daily intraday collector (``python -m app.data.collect``), on fixture providers."""

from __future__ import annotations

import shutil
import time
from datetime import date
from pathlib import Path
from typing import ClassVar

import pytest

from app.api.watchlists import WatchlistNotFoundError
from app.config import Settings
from app.data import collect
from app.data.providers.base import DataProvider
from app.data.providers.fixtures import (
    FixtureProvider,
    read_intraday_fixture,
    write_intraday_fixture,
)
from app.models.bars import BarFrame, Interval
from app.models.symbols import SymbolInfo
from app.storage.added_symbols import AddedSymbols
from app.storage.documents import DocumentStore

TESTS = Path(__file__).parents[2]


def settings(tmp_path: Path, *, offline: bool = False) -> Settings:
    return Settings(
        offline=offline,
        chartlab_data_dir=tmp_path / "data",
        universe_file=TESTS / "fixtures" / "universe.toml",
    )


def test_collects_each_base_of_every_watchlist_symbol(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fixtures = tmp_path / "fixtures"
    shutil.copytree(TESTS / "fixtures" / "daily", fixtures / "daily")
    shutil.copytree(TESTS / "fixtures" / "1h", fixtures / "1h")
    # Any bars will do as 5m ones, moved by whole weeks into Yahoo's last 60 days.
    hourly = read_intraday_fixture(fixtures / "1h" / "AAA.csv")
    week = 7 * 86_400
    shift = (int(time.time()) - int(hourly.time[-1])) // week * week
    recent = BarFrame(
        hourly.time + shift, hourly.open, hourly.high, hourly.low, hourly.close,
        hourly.adj_close, hourly.volume,
    )  # fmt: skip
    write_intraday_fixture(fixtures / "5m" / "AAA.csv", recent)

    def providers(_settings: Settings) -> list[DataProvider]:
        return [FixtureProvider(fixtures)]

    monkeypatch.setattr(collect, "get_settings", lambda: settings(tmp_path))
    monkeypatch.setattr(collect, "build_providers", providers)

    # AAA has no 1m bars, IDX no intraday, BBB nothing: reported, but something was collected.
    assert collect.main() == 0
    out = capsys.readouterr().out
    assert "OK   AAA        1D " in out  # daily bars of every symbol (E1)
    assert "OK   AAA        5m " in out
    assert "OK   AAA        1h " in out
    assert "FAIL AAA        1m " in out
    assert "3 symbols, 4 collected, 8 failed" in out


def test_a_series_the_backfill_queue_has_is_left_to_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """E1: Alpaca keeps a symbol's intraday bars since 2016, so the collector, a second process
    against Alpaca's rate limit, takes only its daily bars."""
    daily = FixtureProvider(TESTS / "fixtures")

    class Sip:
        id = "alpaca"
        asked: ClassVar[list[str]] = []

        def supports(self, symbol: SymbolInfo) -> bool:
            return False

        def supports_intraday(self, symbol: SymbolInfo, base: Interval) -> bool:
            return symbol.symbol == "AAA"

        def fetch_daily(self, symbol: SymbolInfo, start: date, end: date) -> BarFrame:
            raise AssertionError("no daily bars from Alpaca")

        def fetch_intraday(
            self, symbol: SymbolInfo, base: Interval, start: date, end: date
        ) -> BarFrame:
            self.asked.append(f"{symbol.symbol} {base}")
            return BarFrame.empty()

    def providers(_settings: Settings) -> list[DataProvider]:
        return [daily, Sip()]

    monkeypatch.setattr(collect, "get_settings", lambda: settings(tmp_path))
    monkeypatch.setattr(collect, "build_providers", providers)
    assert collect.main() == 0
    out = capsys.readouterr().out
    assert "OK   AAA        1D " in out
    assert "AAA        5m" not in out
    assert "AAA        1h" not in out
    assert Sip.asked == []
    assert "^IDX       1h" in out  # not Alpaca's: still collected (and failing here: no fixture)


def test_offline_has_nothing_to_collect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(collect, "get_settings", lambda: settings(tmp_path, offline=True))
    assert collect.main() == 1


def test_synthetic_symbols_in_a_watchlist_are_skipped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The collector loads the curated universe alone: a synthetic symbol never resolves there.
    store = DocumentStore(tmp_path / "data" / "app.db", "watchlists", WatchlistNotFoundError)
    sections = [{"title": "Mine", "symbols": ["^IDX", "SYN:WALK"]}]
    store.put("W", 0, {"schema_version": 1, "sections": sections})
    store.close()

    def providers(_settings: Settings) -> list[DataProvider]:
        return [FixtureProvider(TESTS / "fixtures")]

    monkeypatch.setattr(collect, "get_settings", lambda: settings(tmp_path))
    monkeypatch.setattr(collect, "build_providers", providers)
    collect.main()
    out = capsys.readouterr().out
    assert "SYN:WALK" not in out
    assert "IDX" in out


def test_a_symbol_added_from_yahoo_in_a_watchlist_is_collected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """XY11b: a Tel Aviv security added to the universe (app.db) and to a watchlist is collected
    as a curated one is: the collector's universe holds the added symbols too."""
    fixtures = tmp_path / "fixtures"
    (fixtures / "daily").mkdir(parents=True)
    shutil.copy(TESTS / "fixtures" / "daily" / "AAA.csv", fixtures / "daily" / "NEW.TA.csv")
    app_db = tmp_path / "data" / "app.db"
    added = AddedSymbols(app_db)
    added.add(
        SymbolInfo(
            symbol="NEW.TA", display="NEW.TA", name="New", type="stock", group="Added",
            exchange="TASE", currency="ILS", timezone="Asia/Jerusalem",
        )
    )  # fmt: skip
    added.close()
    store = DocumentStore(app_db, "watchlists", WatchlistNotFoundError)
    store.put(
        "Mine", 0, {"schema_version": 1, "sections": [{"title": "Mine", "symbols": ["NEW.TA"]}]}
    )
    store.close()
    monkeypatch.setattr(collect, "get_settings", lambda: settings(tmp_path))

    def providers(_settings: Settings) -> list[DataProvider]:
        return [FixtureProvider(fixtures)]

    monkeypatch.setattr(collect, "build_providers", providers)

    collect.main()
    assert "OK   NEW.TA     1D " in capsys.readouterr().out
