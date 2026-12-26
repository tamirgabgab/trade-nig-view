"""ES5's golden comparisons against the scalar model (``equity_worlds_model``), on every daily data
set, at rtol=1e-9, atol=1e-12: hold's and diversify's wealth and concentration at each
anniversary (the ESPP and the RSU on one stock, an index, savings), moved starts included, and a
drawn world's levels."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest

from app.models.bars import SECONDS_PER_DAY, BarFrame
from app.models.equity import Linkage
from app.planner.equity_lots import EsppPlan, RsuPlan, Salary
from app.planner.equity_worlds import (
    DIVERSIFY,
    HOLD,
    Bars,
    History,
    PlanTerms,
    Realization,
    Terms,
    evaluate,
    world,
)
from app.planner.inflation import CpiPath
from app.planner.paths import drawn_dates
from tests.golden.conftest import Row
from tests.golden.equity_lots_model import _after  # pyright: ignore[reportPrivateUsage]
from tests.golden.equity_worlds_model import golden_drawn, golden_evaluate
from tests.golden.harness import compare, golden_frames

DAILY = golden_frames()
#: (ESPP sale, RSU sale, years, savings, months moved)
CASES: list[tuple[Any, ...]] = [
    ("capital", "capital", 4, 0.0, 0),
    ("quick", "hold", 3, 250_000.0, 0),
    ("keep", "quick", 2, 100_000.0, 5),
]


def _rate(frame: BarFrame) -> np.ndarray:
    return 3.6 + 0.4 * np.sin(np.arange(len(frame)) / 90.0)


def _index(frame: BarFrame) -> np.ndarray:
    """A made-up index that trends and wobbles, with no price on the first 20 bars."""
    i = np.arange(len(frame), dtype=np.float64)
    out = 100.0 * np.exp(0.0003 * i + 0.05 * np.sin(i / 40.0))
    out[:20] = 0.0
    return out


@pytest.mark.parametrize("linkage", ["currency", "cpi"])
@pytest.mark.parametrize("case", CASES, ids=["capital", "quick-hold", "keep-quick-moved"])
@pytest.mark.parametrize("data", sorted(DAILY))
def test_worlds_match_golden_model(
    case: tuple[Any, ...], data: str, linkage: Linkage, scoreboard: list[Row]
) -> None:
    frame = DAILY[data]
    espp_sale, rsu_sale, years, savings, shift = case
    time, s, rate = frame.time, frame.close, _rate(frame)
    span = (int(time[-1]) - int(time[0])) / (365.25 * SECONDS_PER_DAY)
    years = min(years, int(span - 1 - shift / 12))
    if years < 1:
        pytest.skip(f"{data} is too short")
    start = int(time[0]) + 100 * SECONDS_PER_DAY
    index, index_rate = _index(frame), rate
    salary = Salary(40_000.0, 0.03, 2024, 2.25)
    terms = Terms(
        (
            PlanTerms("X", EsppPlan(start, 0.15, 0.15, 6), espp_sale, 2),
            PlanTerms("X", RsuPlan(start + 31 * SECONDS_PER_DAY, 20_000.0), rsu_sale, 1),
        ),
        salary, years, savings, linkage=linkage,
    )  # fmt: skip
    anchor = int(time[len(time) // 2])
    # 3 % a year; the tax tables of the years read are the published ones, which it does not move.
    cpi = CpiPath(np.array([0, 100_000]), np.array([100.0, 100.0 * 1.03 ** (100_000 / 365.25)]))
    r = Realization(
        {"X": Bars(time, s, rate, True)}, Bars(time, index, index_rate, True), cpi, shift, anchor
    )
    out = evaluate(r, terms)
    moved = _after(start, shift)
    wealth, conc = golden_evaluate(
        time.tolist(), s.tolist(), rate.tolist(), index.tolist(), index_rate.tolist(),
        espp={"start": moved, "contribution": 0.15, "discount": 0.15, "lookback": 6,
              "limit": True, "leftover": "carry", "track": "102", "period_start": "purchase",
              "dollars": True, "sale": espp_sale, "hold_years": 2},
        rsu={"start": _after(start + 31 * SECONDS_PER_DAY, shift), "grant": 20_000.0,
             "grant_in": "value", "grants": 5, "vest_years": 4, "cliff_months": 12,
             "vest_every": 3, "sale": rsu_sale, "hold_years": 1},
        monthly=40_000.0, growth=0.03, year0=2024, years=years, savings=savings, anchor=anchor,
        cpi=cpi.at(time // SECONDS_PER_DAY).tolist() if linkage == "cpi" else None,
    )  # fmt: skip
    stats = compare(out.wealth[HOLD], wealth[0])
    compare(out.wealth[DIVERSIFY], wealth[1])
    compare(out.concentration[HOLD], conc[0])
    compare(out.concentration[DIVERSIFY], conc[1])
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "equity_worlds",
            "params": f"{linkage},{espp_sale},{rsu_sale},Y={years},S={savings},shift={shift}",
            "data": data,
            "bars_compared": stats.compared,
            "max_abs_err": stats.max_abs,
            "max_rel_err": stats.max_rel,
        }
    )


@pytest.mark.parametrize("data", sorted(DAILY))
def test_a_drawn_world_matches_golden_model(data: str) -> None:
    frame = DAILY[data]
    time, s = frame.time, frame.close
    splice = int(time[-1]) // SECONDS_PER_DAY
    end = splice + 400
    rng = np.random.default_rng(7)
    keys = ("stock/X", "index", "fx", "cpi")
    g = np.exp(rng.normal(0.0, 0.05, (4, 20)))
    days = time // SECONDS_PER_DAY
    rate = np.full(len(time), 3.5)
    h = History(
        {"X": Bars(time, s, rate, True)}, Bars(time, s * 2, rate, True), (days, rate),
        CpiPath(np.array([days[0], splice]), np.array([100.0, 110.0])),
    )  # fmt: skip
    r = world(h, keys, g, splice, end)
    grid = drawn_dates(splice, end).tolist()
    after = (r.stocks["X"].time[len(time) :] // SECONDS_PER_DAY).tolist()
    assert all(np.is_busday(np.array(after, dtype="datetime64[D]")))
    compare(r.stocks["X"].close[len(time) :], golden_drawn(float(s[-1]), g[0], grid, after))
    compare(r.index.close[len(time) :], golden_drawn(float(s[-1] * 2), g[1], grid, after))
    compare(r.stocks["X"].rate[len(time) :], golden_drawn(3.5, g[2], grid, after))
    compare(r.cpi.at(np.array(grid)), golden_drawn(110.0, g[3], grid, grid))
