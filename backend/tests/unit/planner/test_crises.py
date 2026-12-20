"""TY6's crisis list (ADR 0204): the windows, why a plan cannot play one, and what one plays."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from app.macro.fixtures import MacroFixtureSource
from app.macro.service import MacroCache, MacroService
from app.models.bars import FloatArray
from app.planner import crises
from app.planner.deposits import add_months, day_number
from app.planner.market import AssetData, PlanError
from app.planner.paths import monthly

#: The Bank of Israel's real series, committed (the CPI from 1951, the rate and dwellings 1994).
FIXTURES = Path(__file__).parents[3] / "fixtures"
FIRST = date(1990, 1, 1)


@pytest.fixture
def macro(tmp_path: Path) -> MacroService:
    return MacroService(MacroCache(tmp_path / "bars.db"), [MacroFixtureSource(FIXTURES)])


def _asset(symbol: str = "A", *, dividend_yield: float = 0.0, weight: float = 1.0) -> AssetData:
    """Monthly bars from 1990 to 2030: 1% a month, a dividend step every 12 months, a shekel rate
    that rises 0.5% a month."""
    k = np.arange(481, dtype=np.float64)
    days = np.array([day_number(add_months(FIRST, int(m))) for m in k], dtype=np.int64)
    close: FloatArray = np.power(1.01, k)
    factor: FloatArray = np.power(1.02, k // 12)
    fx: FloatArray = 3.0 * np.power(1.005, k)
    return AssetData(
        symbol, weight, days, close, close, close, close, factor, fx, dividend_yield
    )  # fmt: skip


def test_each_crisis_is_a_window_of_whole_months() -> None:
    assert len({c.id for c in crises.CRISES}) == len(crises.CRISES) == 10
    for c in crises.CRISES:
        grid = crises.window(c.start, c.months)
        assert c.start.day == 1
        assert len(grid) == c.months + 1
        assert grid[0] == day_number(c.start)
        assert grid[-1] == day_number(add_months(c.start, c.months))
    # Any day of the first month starts it.
    assert (
        crises.window(date(2007, 10, 17), 3).tolist()
        == crises.window(date(2007, 10, 1), 3).tolist()
    )


def test_the_cpi_reaches_back_to_1951_and_the_rate_and_dwellings_to_1994(
    macro: MacroService,
) -> None:
    alone = crises.series_of([], macro, [], rate=False)
    assert set(alone) == {"cpi"}
    spans = {n: (int(d[0]), int(d[-1])) for n, (d, _) in alone.items()}
    assert all(crises.missing(c.start, c.months, spans) is None for c in crises.CRISES)
    full = crises.series_of([], macro, ["dwelling"], rate=True)
    spans = {n: (int(d[0]), int(d[-1])) for n, (d, _) in full.items()}
    by_id = {c.id: crises.missing(c.start, c.months, spans) for c in crises.CRISES}
    assert by_id["us-1973"] == (
        f"{crises.label('dwelling')} starts 01/1994: the crisis needs it from 01/1973"
    )
    assert by_id["il-1983"] is not None
    assert by_id["us-2007"] is None
    # The rate is read in percent and played as a fraction.
    days, values = full["rate"]
    assert values.max() < 1
    assert days[0] == day_number(date(1994, 1, 27))


def test_a_series_that_does_not_reach_names_its_first_or_last_month() -> None:
    spans = {"AAPL/close": (day_number(date(2001, 12, 24)), day_number(date(2026, 11, 20)))}
    assert crises.missing(date(2000, 4, 1), 30, spans) == (
        "AAPL starts 12/2001: the crisis needs it from 04/2000"
    )
    assert crises.missing(date(2026, 1, 1), 12, spans) == (
        "AAPL ends 11/2026: the crisis needs it to 01/2027"
    )
    assert crises.missing(date(2007, 10, 1), 17, spans) is None
    assert crises.label("SPY:fx/fx") == "SPY"
    assert crises.label("cpi") == "The CPI"
    assert crises.label("rate") == "The Bank of Israel rate"


def test_a_crisis_plays_every_series_its_own_months(macro: MacroService) -> None:
    a, b = _asset("A", dividend_yield=0.12), _asset("B", weight=3.0)
    series = crises.series_of([a, b], macro, ["dwelling"], rate=True)
    start, months = date(2007, 10, 1), 17
    played = crises.stress(start, months, series, [a, b], [a, b])
    grid = crises.window(start, months)
    ratios = played.ratios
    assert np.allclose(ratios["A:fx/close"], 1.01, rtol=1e-12)
    assert np.allclose(ratios["A:fx/fx"], 1.005, rtol=1e-12)
    steps = monthly(a.days, a.factor, grid)
    assert np.allclose(ratios["A:fx/factor"], steps[1:] / steps[:-1], rtol=1e-12)
    # A modelled asset's growth in shekels keeps an assumed yield out: the account pays it.
    assert np.allclose(
        ratios["A:fx/total"],
        ratios["A:fx/close"] * ratios["A:fx/factor"] * ratios["A:fx/fx"],
        rtol=1e-12,
    )
    # One market stands for the first mix, its assumed yields in, as the lognormal market.
    a_total = ratios["A:fx/total"] * 1.12 ** (1 / 12)
    assert np.allclose(ratios["MARKET"], 0.25 * a_total + 0.75 * ratios["B:fx/total"], rtol=1e-12)
    cpi = macro.get("cpi").data
    levels = monthly(cpi.days, cpi.values, grid)
    assert np.allclose(ratios["cpi"], levels[1:] / levels[:-1], rtol=1e-12)
    assert "dwelling" in ratios
    assert played.rate is not None
    assert len(played.rate) == months
    boi = macro.get("boi_rate").data
    assert np.allclose(played.rate, monthly(boi.days, boi.values / 100, grid)[:-1], rtol=1e-12)
    assert all(len(v) == months for v in ratios.values())


def test_no_rate_is_played_unless_the_plan_resamples_it(macro: MacroService) -> None:
    series = crises.series_of([_asset()], macro, [], rate=False)
    played = crises.stress(date(2020, 2, 1), 2, series, [_asset()], [])
    assert played.rate is None
    assert "MARKET" not in played.ratios


def test_a_crisis_before_a_series_starts_is_refused(macro: MacroService) -> None:
    series = crises.series_of([_asset()], macro, [], rate=False)
    with pytest.raises(PlanError, match=r"^A starts 01/1990: the crisis needs it from 01/1973$"):
        crises.stress(date(1973, 1, 1), 21, series, [_asset()], [])
