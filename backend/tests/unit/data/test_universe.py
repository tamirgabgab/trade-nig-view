from __future__ import annotations

from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from app.config import REPO_ROOT
from app.data.universe import Universe
from app.models.symbols import Sector, SymbolInfo
from app.models.synthetic import PairDefinition
from app.storage.synthetic import SyntheticSymbols

REAL_UNIVERSE = REPO_ROOT / "backend" / "config" / "universe.toml"


def test_real_universe_loads_with_expected_sections() -> None:
    universe = Universe.load(REAL_UNIVERSE)
    groups = list(dict.fromkeys(info.group for info in universe.symbols))
    assert groups[:7] == ["Indices", "Benchmarks", "ETFs", "Stocks", "Futures", "Forex", "Crypto"]
    # E0: one group a sector; QB4: the industry, factor and cross-asset ETFs.
    assert groups[7:] == [
        *get_args(Sector),
        "Industry, factor and cross-asset ETFs",
        "Tel Aviv 35",
        "Tel Aviv funds",
    ]
    assert len(universe.search(group="Industry, factor and cross-asset ETFs")) == 25
    assert universe.resolve("SPX") == universe.resolve("^gspc")
    # Phase H: total-return benchmarks, Israel, and the shekel.
    assert [i.display for i in universe.search(group="Benchmarks")] == ["SPXTR", "TA125"]
    ta125, usd_ils = universe.resolve("TA125"), universe.resolve("USDILS")
    assert ta125 is not None
    assert (ta125.timezone, ta125.friday_hours) == ("Asia/Jerusalem", "10:00-14:00")
    assert usd_ils is not None
    assert usd_ils.symbol == "ILS=X"
    assert universe.resolve("AAPL") is not None
    indices = universe.search(group="Indices")
    assert all(not info.has_volume for info in indices)


def test_search_matches_symbol_display_and_name() -> None:
    universe = Universe.load(REAL_UNIVERSE)
    assert [i.symbol for i in universe.search("apple")] == ["AAPL"]
    assert [i.display for i in universe.search("gold")] == ["GC1!", "GS", "GLD"]  # Goldman Sachs
    assert universe.search("zzz") == []


def test_every_stock_has_a_sector_and_every_sector_its_etf_and_a_line_on_it() -> None:
    universe = Universe.load(REAL_UNIVERSE)
    assert all(i.about for i in universe.symbols)
    assert all(i.sector is not None and i.industry for i in universe.symbols if i.type == "stock")
    us_etfs = {i.sector: i.symbol for i in universe.symbols if i.type == "etf" and i.sector}
    assert set(us_etfs) == set(get_args(Sector))
    us = [i for i in universe.symbols if i.type == "stock" and i.exchange != "TASE"]
    assert all(sum(i.sector == s for i in us) >= 5 for s in get_args(Sector))
    tase = universe.search(group="Tel Aviv 35")
    assert len(tase) == 13
    assert all((i.currency, i.timezone) == ("ILS", "Asia/Jerusalem") for i in tase)


def test_duplicate_display_names_are_rejected() -> None:
    a = SymbolInfo(symbol="A", display="X", name="a", type="stock", group="S", exchange="E")
    b = SymbolInfo(symbol="B", display="X", name="b", type="stock", group="S", exchange="E")
    with pytest.raises(ValueError, match="Duplicate"):
        Universe([a, b])


def test_a_pairs_leg_the_universe_does_not_know_keeps_its_ticker(tmp_path: Path) -> None:
    store = SyntheticSymbols(tmp_path / "app.db")
    store.put(PairDefinition(a="GONE", b="^GSPC"), 0)
    store.close()  # read from its index
    universe = Universe.load(REAL_UNIVERSE).with_extra(store)
    (listed,) = universe.search("gone")
    assert (listed.symbol, listed.display) == ("SYN:GONE_^GSPC", "GONE/SPX")
    assert universe.resolve("SYN:GONE_^GSPC") == listed


def test_sessions_spanning_midnight_have_a_session_start() -> None:
    """Futures, forex and ICE DXY trade overnight: their 1h bars need a session start."""
    universe = Universe.load(REAL_UNIVERSE)
    for info in universe.symbols:
        overnight = info.type in {"future", "forex"} or info.symbol == "DX-Y.NYB"
        assert (info.session_start is not None) == overnight, info.symbol
    assert universe.resolve("GC1!") == universe.resolve("GC=F")


@pytest.mark.parametrize("hours", ["10:00", "17:00-09:00", "9-17", "10:00-25:00"])
def test_trading_hours_are_validated(hours: str) -> None:
    with pytest.raises(ValidationError):
        SymbolInfo(
            symbol="X", display="X", name="X", type="index", group="G", exchange="E",
            cash_hours=hours,
        )  # fmt: skip
