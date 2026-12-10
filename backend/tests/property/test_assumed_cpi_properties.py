"""Properties of the assumed CPI (DEF9, ADR 0137): the app's 2 % is the index before DEF9, a known
year's table never moves with it, and a later year's income tax and surtax on the same salary never
rise as the CPI rises (the brackets, the credit point and the threshold grow with it). National
Insurance is left out: a higher CPI raises its ceiling, so a salary above it pays more."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.equity import ASSUMED_CPI_PCT
from app.planner.income_tax import (
    FROZEN_UNTIL,
    YEARS,
    assumed,
    assumed_index,
    tax_year,
    year_tax,
)

years = st.integers(min_value=FROZEN_UNTIL + 1, max_value=FROZEN_UNTIL + 30)
cpis = st.floats(min_value=0.0, max_value=10.0, allow_nan=False)


@given(years)
def test_the_app_s_cpi_is_the_index_before_def9(year: int) -> None:
    assert assumed(ASSUMED_CPI_PCT)(year) == assumed_index(year)


@given(st.sampled_from(sorted(YEARS)), cpis)
def test_a_known_year_does_not_move_with_the_cpi(year: int, cpi: float) -> None:
    assert tax_year(year, assumed(cpi)) == YEARS[year]


@settings(max_examples=60)
@given(years, cpis, cpis, st.floats(min_value=0.0, max_value=5e6, allow_nan=False))
def test_a_higher_cpi_never_raises_the_income_tax_on_the_same_salary(
    year: int, a: float, b: float, salary: float
) -> None:
    low, high = sorted((a, b))
    taxes = (year_tax(salary, tax_year(year, assumed(c))) for c in (low, high))
    tax = (t.income + t.surtax for t in taxes)
    assert next(tax) >= next(tax) - 1e-6
