"""Historical crises played as the first months of every world (TY6, ADR 0204).

A crisis is a window of whole months, :math:`t_0 .. t_S` (month starts). It plays every series
the plan uses over those months: each asset's price, dividend factor and shekel rate (and its
growth in shekels with the dividends in its prices, for a modelled asset), the first option's
mix (for one modelled market), the CPI (its whole history, from 1951, not only the actual index
from 1994), the dwelling indices an apartment follows and the Bank of Israel rate when the plan
resamples it. A series that does not cover the window makes the crisis unavailable for that
plan, and the reason names the series and the month it starts or ends.

The windows run from a market's peak month to its trough (the S&P 500's for the US, the Tel Aviv
indices' for Israel), the lost decade over the 2000s, the inflation of 1983-85 to the
stabilisation plan of July 1985, and the dwelling prices' real fall from 1997 to 2008.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

import numpy as np

from app.macro.series import SERIES
from app.models.bars import FloatArray, IntArray
from app.planner.data import Macro
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.home_data import dwelling_index
from app.planner.market import AssetData, PlanError
from app.planner.paths import Stress, monthly
from app.planner.scenario_data import asset_growth, asset_key, asset_series, mix_growth

Series = dict[str, tuple[IntArray, FloatArray]]


@dataclass(frozen=True, slots=True)
class Crisis:
    id: str
    name: str
    region: Literal["US", "Israel"]
    #: The first month (its first day) and how many months it runs.
    start: date
    months: int


CRISES: tuple[Crisis, ...] = (
    Crisis("us-1973", "1973-74: the oil shock", "US", date(1973, 1, 1), 21),
    Crisis("us-2000", "2000-02: the dot-com crash", "US", date(2000, 4, 1), 30),
    Crisis("us-2000s", "2000-09: the lost decade", "US", date(2000, 1, 1), 120),
    Crisis("us-2007", "2007-09: the financial crisis", "US", date(2007, 10, 1), 17),
    Crisis("us-2020", "2020: the pandemic crash", "US", date(2020, 2, 1), 2),
    Crisis("us-2022", "2022: inflation and rates", "US", date(2022, 1, 1), 9),
    Crisis(
        "il-2001", "2001-03: the intifada and the dot-com crash", "Israel", date(2001, 1, 1), 27
    ),
    Crisis("il-2008", "2008: the financial crisis", "Israel", date(2007, 11, 1), 16),
    Crisis("il-1983", "1983-85: hyperinflation", "Israel", date(1983, 1, 1), 30),
    Crisis("il-1997", "1997-2008: dwelling prices' real fall", "Israel", date(1997, 1, 1), 132),
)


def _month(day: int) -> str:
    return (EPOCH + timedelta(days=int(day))).strftime("%m/%Y")


def label(name: str) -> str:
    """A series' name as a reason says it."""
    if name == "cpi":
        return "The CPI"
    if name == "rate":
        return "The Bank of Israel rate"
    if name in SERIES:
        return SERIES[name].name
    return name.split("/", maxsplit=1)[0].removesuffix(":fx")


def window(start: date, months: int) -> IntArray:
    """The month starts :math:`t_0 .. t_S` of a crisis."""
    first = start.replace(day=1)
    return np.array([day_number(add_months(first, k)) for k in range(months + 1)], dtype=np.int64)


def missing(start: date, months: int, spans: Mapping[str, tuple[int, int]]) -> str | None:
    """Why the crisis cannot be played on series that run from and to the days of ``spans``
    (None: every one covers it)."""
    grid = window(start, months)
    for name, (first, last) in spans.items():
        if first > grid[0]:
            return (
                f"{label(name)} starts {_month(first)}: the crisis needs it from {_month(grid[0])}"
            )
        if last < grid[-1]:
            return f"{label(name)} ends {_month(last)}: the crisis needs it to {_month(grid[-1])}"
    return None


def series_of(
    assets: Sequence[AssetData], macro: Macro, dwellings: Sequence[str], *, rate: bool
) -> Series:
    """Every series a crisis plays for a plan (the module docstring)."""
    series: Series = {}
    for asset in assets:
        series.update(asset_series(asset))
    cpi = macro.get("cpi").data
    series["cpi"] = (cpi.days, cpi.values)
    for name in dwellings:
        index = dwelling_index(macro, name)
        series[name] = (index.days, index.values)
    if rate:
        boi = macro.get("boi_rate").data
        series["rate"] = (boi.days, boi.values / 100.0)
    return series


def stress(
    start: date, months: int, series: Series, assets: Sequence[AssetData], mix: Sequence[AssetData]
) -> Stress:
    """The crisis's growths of every series, each asset's in shekels (``<key>/total``, its assumed
    dividend yield left to the account) and the
    first option's mix's (``MARKET``, when it has one), and the rate's levels."""
    spans = {name: (int(days[0]), int(days[-1])) for name, (days, _) in series.items()}
    reason = missing(start, months, spans)
    if reason is not None:
        raise PlanError(reason)
    grid = window(start, months)
    levels = {name: monthly(days, values, grid) for name, (days, values) in series.items()}
    rate = levels.pop("rate", None)
    ratios = {name: v[1:] / v[:-1] for name, v in levels.items()}
    for asset in assets:
        ratios[f"{asset_key(asset)}/total"] = asset_growth(asset, ratios)
    if mix:
        ratios["MARKET"] = mix_growth(mix, ratios)
    return Stress(ratios, None if rate is None else rate[:-1])
