"""TY8's fan (``app.planner.fan``) against a scalar model of its definition, and the scatter's
colours against rates known in advance."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.api.scenario import first_mix_return
from app.planner import fan
from app.planner.deposits import add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.objective import Kind, Objective, score
from app.planner.scenario import PairResult, Side, SideResult
from app.planner.scenario_data import growing_asset
from app.planner.study import YEAR_DAYS, real_path, side_objective
from tests.unit.planner.test_study import grower, plan

KINDS = [Kind.END_VALUE, Kind.AVERAGE, Kind.DRAWDOWN, Kind.GOAL, Kind.SLOPE]


def scalar(
    result: PairResult, side: SideResult, months: list[int], chosen: Objective
) -> tuple[list[float], list[float]]:
    """The definition, month by month: the path cut at the month (held flat to it) scored as if
    the plan ended there, before the exit; the last month the net end value and the objective."""
    times, worth = real_path(result, side)
    first = date.fromordinal(date(1970, 1, 1).toordinal() + int(result.days[0]))
    kind = chosen.kind if chosen.kind in fan.ON_THE_WAY else Kind.END_VALUE
    nets: list[float] = []
    values: list[float] = []
    for k in months[:-1]:
        t = min(day_number(add_months(first, k)), day_number(result.end)) - int(result.days[0])
        t /= YEAR_DAYS
        cut_t = [float(v) for v in times if v <= t]
        cut_w = [float(w) for v, w in zip(times, worth, strict=True) if v <= t]
        if cut_t[-1] < t:
            cut_t.append(t)
            cut_w.append(cut_w[-1])
        nets.append(cut_w[-1])
        values.append(float(score(replace(chosen, kind=kind), np.array(cut_t), np.array(cut_w))))
    nets.append(side.wealth_real)
    values.append(side_objective(result, side, chosen) if kind is chosen.kind else side.wealth_real)
    return nets, values


@pytest.mark.parametrize("kind", KINDS)
def test_each_month_is_the_plan_cut_there(kind: Kind) -> None:
    result = plan(0.08, -0.03, months=30)
    months = fan.drawn_months(int(result.days[0]), day_number(result.end))
    worth, scores = fan.realization(result, months, Objective(kind=kind, penalty=0.7))
    for o, side in enumerate(result.options):
        nets, values = scalar(result, side, months, Objective(kind=kind, penalty=0.7))
        np.testing.assert_allclose(worth[o], nets, rtol=1e-9, atol=1e-12)
        np.testing.assert_allclose(scores[o], values, rtol=1e-9, atol=1e-12)


def test_the_bands_are_the_percentiles_of_the_paths() -> None:
    windows = [plan(0.06 + 0.01 * k, 0.04, shift=k) for k in range(7)]
    months = fan.drawn_months(int(windows[0].days[0]), day_number(windows[0].end))
    chosen = Objective(kind=Kind.AVERAGE)
    drawn = [fan.realization(w, months, chosen) for w in windows]
    found = fan.fan(np.array([d[0] for d in drawn]), np.array([d[1] for d in drawn]), (0, 1))
    for o in range(2):
        paths = np.array([scalar(w, w.options[o], months, chosen)[0] for w in windows])
        for band, p in zip(found.bands, fan.BANDS, strict=True):
            np.testing.assert_allclose(band[o], np.percentile(paths, p, axis=0), rtol=1e-9)
    scores = np.array([[scalar(w, s, months, chosen)[1] for s in w.options] for w in windows])
    x, y = scores[:, 0], scores[:, 1]
    lead = np.where(x > y, 1.0, np.where(x == y, 0.5, 0.0))
    np.testing.assert_allclose(found.lead, lead.mean(axis=0), rtol=1e-12)


def test_the_months_of_a_plan() -> None:
    first = day_number(date(2010, 1, 15))
    assert fan.drawn_months(first, day_number(date(2020, 1, 15))) == list(range(121))
    thirty = fan.drawn_months(first, day_number(date(2040, 1, 15)))
    assert thirty == list(range(0, 361, 2))
    # A part of a month at the end counts as one; a plan under a month has its end alone.
    assert fan.drawn_months(first, day_number(date(2010, 3, 1))) == [0, 2]
    assert fan.drawn_months(first, day_number(date(2010, 1, 30))) == [1]
    days = fan.month_days(plan(0.05, 0.05, months=3), [0, 1, 2, 3])
    assert [int(d) for d in days] == [
        day_number(date(2000, 1, 10)),
        day_number(date(2000, 2, 10)),
        day_number(date(2000, 3, 10)),
        day_number(date(2000, 4, 10)),
    ]


def test_a_goal_and_a_slope_follow_the_end_value() -> None:
    assert fan.by(Objective(kind=Kind.GOAL)) is Kind.END_VALUE
    assert fan.by(Objective(kind=Kind.SLOPE)) is Kind.END_VALUE
    assert fan.by(Objective(kind=Kind.DRAWDOWN)) is Kind.DRAWDOWN


def test_a_tie_at_the_top_is_shared() -> None:
    scores = np.array([[[1.0], [1.0], [0.0]], [[0.0], [2.0], [2.0]]])
    found = fan.fan(scores, scores, (0, 1))
    np.testing.assert_allclose(found.best[:, 0], [0.25, 0.5, 0.25])
    np.testing.assert_allclose(found.lead, [0.25])


def test_a_mix_returns_its_growth() -> None:
    first, end = day_number(date(2001, 3, 7)), day_number(date(2011, 8, 20))
    mix = [growing_asset(0.07, first, end), replace(growing_asset(0.03, first, end), weight=3.0)]
    # Restored monthly, two constant rates make a constant monthly mix of their growths.
    got = fan.mix_return(mix, first, end)
    assert got is not None
    assert 0.03 + 0.04 / 4 - 1e-3 < got < 0.03 + 0.04 / 4 + 1e-3
    assert fan.mix_return([growing_asset(0.07, first, end)], first, end) == pytest.approx(0.07)
    with_yield = [replace(growing_asset(0.05, first, end), dividend_yield=0.02)]
    assert fan.mix_return(with_yield, first, end) == pytest.approx(1.05 * 1.02 - 1)
    # No bar on the first day: no return.
    assert fan.mix_return([growing_asset(0.07, first + 30, end)], first, end) is None


def test_the_inflation_rate_of_a_realization() -> None:
    days = np.arange(0, 20_000, 30, dtype=np.int64)
    cpi = CpiPath(days, 100 * 1.02 ** (days / YEAR_DAYS))
    result = plan(0.05, 0.05, months=60)
    assert fan.inflation_rate(replace(result, cpi=cpi)) == pytest.approx(0.02, rel=1e-9)


def test_no_mix_has_no_market_return() -> None:
    result = plan(0.05, 0.05, months=12)
    assert first_mix_return([Side(), Side()], result) is None
    assert first_mix_return([Side(), Side(account=grower(0.05))], result) == pytest.approx(0.05)
