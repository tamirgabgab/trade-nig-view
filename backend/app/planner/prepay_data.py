"""What ``app.planner.prepay`` runs on: the rate and the index a loan had until today, and the ones
the user assumes after it (MG1, ADR 0300).

The Bank of Israel rate and the CPI on the loan's payment dates :math:`d_0 .. d_n` are history's up
to the repayment. Where they are not published yet (a repayment to come, or the last weeks) the last
rate stays and prices rise by ``INFLATION`` a year, whatever is assumed after it (the user's choice,
ADR 0301), so what is owed on the day and the fee depend on no assumption. After the repayment they
are one of:

* **constant**: a rate that stays (today's, unless another is given) and a constant inflation;
* **drawn**: a simulated world of the Planner (``app.planner.paths``): blocks of twelve
  consecutive months since 1994, the rate's level and the index's growth of the same months. The bar
  is then a range over many worlds, not a number. The 1990s' rates above 10% are among them.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from app.models.bars import FloatArray
from app.models.planner import BLOCK_MONTHS, WORLDS_SEED
from app.planner.data import InflationSpec
from app.planner.deposits import add_months, day_number
from app.planner.home_data import MONTH_DAYS, month_days
from app.planner.inflation import historical_cpi
from app.planner.market import PlanError
from app.planner.mortgage import Track
from app.planner.paths import Panel, WorldSpec, make_world, monthly
from app.planner.prepay import check_month
from app.planner.scenario_data import panel_of
from app.planner.xirr import DAYS_PER_YEAR

if TYPE_CHECKING:
    from app.planner.data import Macro

#: A year's rise of prices, unless another is given (the user's choice; the Planner's own is 2.5%).
INFLATION = 0.02


class Path(NamedTuple):
    """On the loan's payment dates: the Bank of Israel rate (a fraction) and the CPI."""

    anchor: FloatArray
    cpi: FloatArray


def known_path(track: Track, start: date, month: int, macro: Macro, *, whole: bool = False) -> Path:
    """History's path, and after its last values the same rate and an even rise of prices;
    ``whole``: refused where it needs any, but for the days since the last index."""
    check_month(track, month)
    days = month_days(start, track.months)
    cpi, boi = historical_cpi(macro.get("cpi").data), macro.get("boi_rate").data
    if int(days[0]) < int(boi.days[0]):
        raise PlanError(
            "The Bank of Israel rate is known from 1994: the loan starts before it", "start"
        )
    if whole and int(days[-1]) > int(cpi.days[-1]) + MONTH_DAYS:
        raise PlanError("The loan ends after the last published consumer price index", "start")
    past = np.maximum(days - cpi.days[-1], 0) / DAYS_PER_YEAR
    return Path(
        monthly(boi.days, boi.values / 100.0, days), cpi.at(days) * (1.0 + INFLATION) ** past
    )


def constant_path(
    track: Track,
    start: date,
    month: int,
    macro: Macro,
    *,
    rate: float | None = None,
    inflation: float = INFLATION,
) -> Path:
    """After the repayment the rate is ``rate`` (None: it stays) and prices rise evenly."""
    path = known_path(track, start, month, macro)
    ahead = np.arange(track.months - month + 1.0)
    path.anchor[month + 1 :] = path.anchor[month] if rate is None else rate
    path.cpi[month:] = path.cpi[month] * (1.0 + inflation) ** (ahead / 12.0)
    return path


def drawn_paths(
    track: Track,
    start: date,
    month: int,
    macro: Macro,
    *,
    seed: int = WORLDS_SEED,
    block: int = BLOCK_MONTHS,
    worlds: int,
) -> list[Path]:
    """After the repayment each path is a world's; the month under way keeps its known rate."""
    path = known_path(track, start, month, macro)
    cpi, boi = historical_cpi(macro.get("cpi").data), macro.get("boi_rate").data
    months, growth = panel_of(
        {"cpi": (cpi.days, cpi.values), "rate": (boi.days, boi.values / 100.0)}
    )
    spec = WorldSpec(
        first=int(month_days(start, track.months)[month]),
        months=track.months - month,
        seed=seed,
        block=block,
        panel=Panel(
            months, {"cpi": growth["cpi"]}, monthly(boi.days, boi.values / 100.0, months)[:-1]
        ),
        inflation=InflationSpec(mode="historical"),
        rate_now=float(path.anchor[month]),
    )
    out: list[Path] = []
    for i in range(worlds):
        world = make_world(spec, i)
        assert world.rate is not None  # noqa: S101 - the panel has one
        out.append(
            Path(
                np.concatenate((path.anchor[: month + 1], world.rate[1:], world.rate[-1:])),
                np.concatenate(
                    (path.cpi[:month], path.cpi[month] * (world.cpi.values / world.cpi.values[0]))
                ),
            )
        )
    return out


def index_change(day: date, macro: Macro) -> float | None:
    """The average monthly change of the last twelve indices published before ``day``, when it is
    the 1st to the 15th (section 5 of the order); None after it. A month's index comes out on the
    15th of the next one, so the last is of two months before, or the last one known when the day is
    further ahead."""
    if day.day > 15:  # noqa: PLR2004
        return None
    cpi = macro.get("cpi").data
    last = add_months(day.replace(day=1), -2)
    levels = cpi.values[cpi.days <= day_number(last)][-13:]
    return float(np.mean(levels[1:] / levels[:-1] - 1.0))
