"""One USD/ILS for the whole app (DEF5, ADR 0129): the Bank of Israel's official rate, Yahoo's
market rate only where the official one is missing (``boi``); the Market plan's before DEF5
(``yahoo``); the Bank of Israel's alone (``official``); and no copy of the series' names left."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest

from app.data.bar_service import CachedBars
from app.data.universe import Universe
from app.errors import DataUnavailableError
from app.macro.series import SERIES, MacroSeries
from app.macro.service import CachedSeries
from app.models.bars import BarFrame
from app.models.symbols import SymbolInfo
from app.planner.data import USD_ILS, USD_ILS_BOI, official_usd_ils, usd_ils

EMPTY = Universe([])
APP = Path(__file__).resolve().parents[3] / "app"
#: The Bank of Israel's days 100..109 at 3.5, Yahoo's 105..114 at 3.7.
OFFICIAL = MacroSeries(np.arange(100, 110, dtype=np.int64), np.full(10, 3.5))
MARKET_DAYS = np.arange(105, 115, dtype=np.int64)


class Rates:
    """The two rates, either one missing on request."""

    def __init__(self, *, official: bool = True, market: bool = True) -> None:
        self.official, self.market = official, market

    def get(self, series: str) -> CachedSeries:
        assert series == USD_ILS_BOI
        if not self.official:
            raise DataUnavailableError("The Bank of Israel is down")
        return CachedSeries(SERIES[USD_ILS_BOI], OFFICIAL, "test", False, 0.0)

    def daily(self, info: SymbolInfo) -> CachedBars:
        assert info.symbol == USD_ILS
        if not self.market:
            raise DataUnavailableError("Yahoo is down")
        close = np.full(len(MARKET_DAYS), 3.7)
        frame = BarFrame(
            MARKET_DAYS * 86_400, close, close, close, close, close, np.zeros(len(close))
        )
        return CachedBars(frame, "test", stale=False, fetched_at=0.0)


def _fx(rates: Rates, source: str = "boi"):  # noqa: ANN202 - the test's shorthand
    return usd_ils(rates, rates, EMPTY, source)  # type: ignore[arg-type]


def test_boi_is_the_official_rate_and_yahoo_only_after_its_last_day() -> None:
    fx = _fx(Rates())
    np.testing.assert_array_equal(fx.days, np.arange(100, 115))
    np.testing.assert_array_equal(fx.values, [3.5] * 10 + [3.7] * 5)
    assert (fx.market_from, fx.source, fx.warnings) == (110, "boi", ())


def test_yahoo_is_the_market_plans_rate_before_def5() -> None:
    fx = _fx(Rates(), "yahoo")
    np.testing.assert_array_equal(fx.days, np.arange(100, 115))
    np.testing.assert_array_equal(fx.values, [3.5] * 5 + [3.7] * 10)
    assert (fx.market_from, fx.source) == (105, "yahoo")


def test_official_is_the_bank_of_israel_alone() -> None:
    fx = _fx(Rates(), "official")
    np.testing.assert_array_equal(fx.days, OFFICIAL.days)
    assert (fx.market_from, fx.source) == (None, "official")
    alone = official_usd_ils(Rates())
    np.testing.assert_array_equal(alone.values, OFFICIAL.values)
    assert alone.source == "official"


@pytest.mark.parametrize("source", ["boi", "yahoo", "official"])
def test_yahoo_serves_every_day_when_the_bank_of_israel_cannot_be_read(source: str) -> None:
    fx = _fx(Rates(official=False), source)
    np.testing.assert_array_equal(fx.days, MARKET_DAYS)
    assert fx.market_from == 105
    assert fx.source == source
    assert "Bank of Israel USD/ILS unavailable" in fx.warnings[0]


@pytest.mark.parametrize("source", ["boi", "yahoo"])
def test_without_yahoo_the_official_rate_serves_alone(source: str) -> None:
    fx = _fx(Rates(market=False), source)
    np.testing.assert_array_equal(fx.days, OFFICIAL.days)
    assert fx.market_from is None
    assert "Yahoo USD/ILS unavailable" in fx.warnings[0]


def test_no_rate_at_all_is_an_error() -> None:
    with pytest.raises(DataUnavailableError, match="No USD/ILS rate"):
        _fx(Rates(official=False, market=False))


#: Where a dollar rate's series may be named: the one module, the macro catalogue, and the
#: screens that show the series themselves (Markets lists macro series; Sectors' own rates; QW6's
#: market strip, whose first symbols are a setting's default).
NAMED_IN = {
    "planner/data.py",
    "macro/series.py",
    "api/markets.py",
    "api/sectors.py",
    "models/settings.py",
}


def test_no_copy_of_the_rates_names_is_left() -> None:
    found = {
        path.relative_to(APP).as_posix()
        for path in APP.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and node.value in (USD_ILS, USD_ILS_BOI)
    }
    assert found <= NAMED_IN, sorted(found - NAMED_IN)
