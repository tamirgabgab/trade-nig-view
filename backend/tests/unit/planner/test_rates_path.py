"""The rate and inflation scenario (M3, ADR 0093): its path, its refusals, the quotes that follow
it, and the readers that take it in place of history."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.planner.data import InflationSpec, cpi_path
from app.planner.deposits import add_months, day_number
from app.planner.home import HomePlan
from app.planner.home_data import HomeSpec, home_series, month_days
from app.planner.inflation import CpiPath
from app.planner.market import PlanError
from app.planner.mortgage import RateKind, Track
from app.planner.rates_path import RateScenario, Step, followed, scenario_path
from app.planner.scenario_data import Change, OptionSpec, ScenarioSpec, build
from tests.unit.planner.test_scenario_data import MACRO

START = date(2010, 3, 15)
A = day_number(START)


def steps(*rows: tuple[int, float, float]) -> RateScenario:
    return RateScenario(tuple(Step(*row) for row in rows))


def months(n: int) -> int:
    return day_number(add_months(START, n))


def test_steps_are_levels_from_their_month_on_the_anchors_dates() -> None:
    path = scenario_path(steps((0, 0.03, 0.02), (36, 0.05, 0.04)), A, months(60), months(60), MACRO)
    grid = [day_number(add_months(START, k)) for k in range(61)]
    np.testing.assert_array_equal(path.days, grid)
    assert path.rate is not None
    np.testing.assert_array_equal(path.rate, [0.03] * 36 + [0.05] * 25)
    growth = path.values[1:] / path.values[:-1]
    np.testing.assert_allclose(growth[:36], 1.02 ** (1 / 12), rtol=1e-12)
    np.testing.assert_allclose(growth[36:], 1.04 ** (1 / 12), rtol=1e-12)
    assert path.values[0] == 100.0
    # On a day inside month 36 the rate is the new one; the day before it, the old one.
    on = path.rate_at(np.array([months(36) - 1, months(36), months(36) + 10]))
    np.testing.assert_array_equal(on, [0.03, 0.05, 0.05])


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        (((1, 0.03, 0.02),), "month 0"),
        (((0, 0.03, 0.02), (12, 0.04, 0.02), (12, 0.05, 0.02)), "later and later"),
    ],
)
def test_steps_refuse_a_bad_order(rows: tuple[tuple[int, float, float], ...], message: str) -> None:
    with pytest.raises(PlanError, match=message):
        scenario_path(steps(*rows), A, months(24), months(24), MACRO)


def test_a_period_is_historys_cpi_and_rate_moved_to_the_anchor() -> None:
    period = date(2004, 11, 1)
    path = scenario_path(RateScenario(period=period), A, months(24), months(24), MACRO)
    cpi = MACRO.series["cpi"]
    first = int(np.searchsorted(cpi.days, day_number(period)))
    np.testing.assert_allclose(
        path.values, 100.0 * cpi.values[first : first + 25] / cpi.values[first], rtol=1e-12
    )
    # 10 % until 2005-01-01, 4 % from that day: the level in effect on each month's 1st.
    assert path.rate is not None
    np.testing.assert_array_equal(path.rate[:3], [0.10, 0.10, 0.04])
    np.testing.assert_array_equal(path.days, [day_number(add_months(START, k)) for k in range(25)])


def test_a_period_stops_where_its_data_does_past_the_plans_end() -> None:
    # The CPI ends in 2026-06: from 2020-01 that is 77 months, a plan of 60 with a longer mortgage.
    path = scenario_path(RateScenario(period=date(2020, 1, 1)), A, months(300), months(60), MACRO)
    assert len(path.days) == 78


@pytest.mark.parametrize(
    ("period", "message"),
    [
        (date(1993, 12, 1), "from 1994"),
        (date(1994, 1, 1), "rate starts on 1994-01-27"),
        (date(2004, 11, 15), "1st of a month"),
        (date(2020, 1, 1), "The period from 2020-01 covers 77 months, the plan 120"),
    ],
)
def test_a_period_refuses_what_it_cannot_cover(period: date, message: str) -> None:
    with pytest.raises(PlanError, match=message):
        scenario_path(RateScenario(period=period), A, months(120), months(120), MACRO)


def test_cpi_path_takes_the_scenario_from_its_anchor() -> None:
    spec = InflationSpec("historical", scenario=steps((0, 0.01, 0.05)))
    path = cpi_path(spec, months(12), months(48), MACRO, anchor=A)
    assert path.days[0] == A
    assert path.days[-1] >= months(48)


def track(kind: RateKind = RateKind.FIXED, *, linked: bool = False) -> Track:
    return Track(300_000, 240, kind, 0.04 if kind is not RateKind.PRIME else -0.005, linked)


def test_the_quotes_follow_the_scenarios_rate_on_the_purchase_day() -> None:
    # Today's rate is 0.25 %: a first step there moves nothing, one at 3 % moves by 2.75 points.
    tracks = [
        track(),
        track(RateKind.VARIABLE),
        track(linked=True),
        track(RateKind.PRIME),
    ]
    plan = HomePlan(start=START, months=120, price=1e6, equity=4e5, tracks=tracks)
    flat = scenario_path(steps((0, 0.0025, 0.02)), A, months(24), months(24), MACRO)
    assert followed(plan, flat, MACRO) is plan
    high = scenario_path(steps((0, 0.03, 0.02), (12, 0.05, 0.02)), A, months(24), months(24), MACRO)
    moved = followed(plan, high, MACRO)
    assert [t.rate for t in moved.tracks] == pytest.approx([0.0675, 0.0675, 0.04, -0.005])
    later = followed(replace(plan, start=add_months(START, 12)), high, MACRO)
    assert later.tracks[0].rate == pytest.approx(0.04 + 0.0475, abs=1e-15)
    # Without a scenario, or with no track that moves, the published rate is not read.
    history = CpiPath(high.days, high.values)
    assert followed(plan, history, MACRO) is plan
    fixed_only = replace(plan, tracks=[track(linked=True), track(RateKind.PRIME)])
    assert followed(fixed_only, high, None) is fixed_only  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize("rates_mode", ["assumed", "historical"])
def test_the_scenarios_rate_replaces_the_apartments_own(rates_mode: str) -> None:
    plan = HomePlan(start=START, months=60, price=1e6, equity=4e5, tracks=[track(RateKind.PRIME)])
    spec = HomeSpec(plan, rates_mode=rates_mode, rates_base=0.09)  # type: ignore[arg-type]
    path = scenario_path(
        steps((0, 0.03, 0.02), (24, 0.06, 0.02)), A, months(240), months(60), MACRO
    )
    series, warnings = home_series(spec, path, MACRO)
    days = month_days(START, 240)
    np.testing.assert_array_equal(series.anchor, path.rate_at(days))
    np.testing.assert_array_equal(series.cpi, path.at(days))
    assert not warnings


def test_a_window_starts_the_scenario_again_and_its_quotes_follow() -> None:
    plan = HomePlan(start=START, months=60, price=1e6, equity=4e5, tracks=[track()])
    option = OptionSpec(home=HomeSpec(plan, rates_mode="historical"))
    scenario = steps((0, 0.03, 0.02), (24, 0.06, 0.05))
    spec = ScenarioSpec(
        option, OptionSpec(), add_months(START, 60), InflationSpec(scenario=scenario)
    )
    for shift in (0, 12):
        (x, _), _, cpi, _ = build(spec, MACRO, Change(shift=shift, historical=True))
        assert cpi.days[0] == day_number(add_months(START, shift))
        assert cpi.rate is not None
        assert cpi.rate[23] == 0.03
        assert cpi.rate[24] == 0.06
        assert x.home is not None
        assert x.home.tracks[0].rate == pytest.approx(0.04 + 0.03 - 0.0025, abs=1e-15)
    # Without following, the quotes are as entered.
    x = build(spec, MACRO, Change(historical=True, follow_rates=False))[0][0]
    assert x.home is not None
    assert x.home.tracks[0].rate == 0.04
    # Without the scenario a window follows history's rate on its day instead (10 % in 2004).
    history = replace(spec, inflation=InflationSpec())
    x = build(history, MACRO, Change(shift=-72, historical=True))[0][0]
    assert x.home is not None
    assert x.home.tracks[0].rate == pytest.approx(0.04 + 0.10 - 0.0025, abs=1e-15)
