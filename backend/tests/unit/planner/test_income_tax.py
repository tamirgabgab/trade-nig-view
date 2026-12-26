"""ES1's income tax (ADR 0106): hand vectors, a scalar golden model, the booklets' monthly
tables, and properties."""

from __future__ import annotations

from dataclasses import MISSING, fields, replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.planner import equity_rules as eq
from app.planner.income_tax import (
    DEFAULT_POINTS,
    RULES,
    YEARS,
    Tax,
    TaxYear,
    added_tax,
    assumed_index,
    insurance_month,
    tax_year,
    year_tax,
)
from tests.unit.planner.test_equity_rules import OFFICIAL_HOSTS

RTOL = 1e-9
ATOL = 1e-12

#: The booklets' monthly bracket bounds and surtax thresholds, copied apart from ``YEARS``.
MONTHLY: dict[int, tuple[tuple[int, ...], int]] = {
    2022: ((6_450, 9_240, 14_840, 20_620, 42_910), 55_270),
    2023: ((6_790, 9_730, 15_620, 21_710, 45_180), 58_190),
    2024: ((7_010, 10_060, 16_150, 22_440, 46_690), 60_130),
    2025: ((7_010, 10_060, 16_150, 22_440, 46_690), 60_130),
    2026: ((7_010, 10_060, 19_000, 25_100, 46_690), 60_130),
}
RATES = (0.10, 0.14, 0.20, 0.31, 0.35, 0.47)
#: The rest of each year, copied apart too: the credit point, the capital surtax, and National
#: Insurance and health's reduced-rate ceiling, maximum income (monthly) and two rates.
OTHER: dict[int, tuple[float, float, float, float, float, float]] = {
    2022: (223, 0.0, 6_331, 45_075, 0.035, 0.12),
    2023: (235, 0.0, 7_122, 47_465, 0.035, 0.12),
    2024: (242, 0.0, 7_522, 49_030, 0.035, 0.12),
    2025: (242, 0.02, 7_522, 50_695, 0.0427, 0.1217),
    2026: (242, 0.02, 7_703, 51_910, 0.0427, 0.1217),
}


def golden(
    salary: float,
    year: int,
    *,
    one_time: float = 0.0,
    capital: float = 0.0,
    points: float = DEFAULT_POINTS,
    capital_on_top: bool = False,
    by_month: bool = True,
) -> Tax:
    """A scalar model built from ``MONTHLY`` x 12, independent of the engine's tables."""
    bounds, monthly_threshold = MONTHLY[year]
    credit_point, capital_surtax, reduced_up_to, ceiling_month, reduced_rate, full_rate = OTHER[
        year
    ]
    work = salary + one_time
    brackets = 0.0
    lower = 0.0
    for i, rate in enumerate(RATES):
        upper = 12.0 * bounds[i] if i < len(bounds) else float("inf")
        if work > lower:
            brackets += rate * (min(work, upper) - lower)
        lower = upper
    income = max(brackets - 12.0 * points * credit_point, 0.0)
    threshold = 12.0 * monthly_threshold
    above = max(work + capital - threshold, 0.0)
    if capital_on_top:
        capital_above = capital if capital < above else above
    else:
        capital_above = capital - threshold if capital > threshold else 0.0

    def nii(wage: float, months: float) -> float:
        total = 0.0
        reduced, ceiling = reduced_up_to * months, ceiling_month * months
        if wage > 0.0:
            total += reduced_rate * (wage if wage < reduced else reduced)
        if wage > reduced:
            total += full_rate * ((wage if wage < ceiling else ceiling) - reduced)
        return total

    if by_month:
        insurance = 0.0
        for month in range(12):
            insurance += nii(salary / 12.0 + (one_time if month == 11 else 0.0), 1.0)
    else:
        insurance = nii(work, 12.0)
    return Tax(
        income,
        0.25 * capital,
        0.03 * above + capital_surtax * capital_above,
        insurance,
    )


def close(a: Tax, b: Tax) -> None:
    for x, y in zip(
        (a.income, a.capital, a.surtax, a.insurance),
        (b.income, b.capital, b.surtax, b.insurance),
        strict=True,
    ):
        assert x == pytest.approx(y, rel=RTOL, abs=ATOL)


# --- the tables ------------------------------------------------------------------------------


def test_the_annual_tables_are_twelve_times_the_booklets_monthly_ones() -> None:
    assert set(YEARS) == set(MONTHLY) == set(OTHER)
    for year, (bounds, threshold) in MONTHLY.items():
        t = YEARS[year]
        assert t.year == year
        assert [b.up_to for b in t.brackets] == [12.0 * b for b in bounds] + [None]
        assert [b.rate for b in t.brackets] == list(RATES)
        assert t.surtax_threshold == 12.0 * threshold
        assert t.surtax_rate == 0.03


def test_the_capital_surtax_starts_in_2025() -> None:
    assert [YEARS[y].capital_surtax_rate for y in sorted(YEARS)] == [0.0, 0.0, 0.0, 0.02, 0.02]


def test_2026_insurance_rates_are_national_insurance_plus_health() -> None:
    t = YEARS[2026]
    assert t.reduced_rate == pytest.approx(0.0104 + 0.0323, rel=RTOL)
    assert t.full_rate == pytest.approx(0.07 + 0.0517, rel=RTOL)


def test_es0_constants_are_the_2026_table() -> None:
    t = YEARS[2026]
    assert t.brackets[-1].rate == eq.TOP_RATE
    assert t.surtax_threshold == eq.SURTAX_THRESHOLD
    assert t.surtax_rate == eq.SURTAX_RATE
    assert t.capital_surtax_rate == eq.SURTAX_CAPITAL_RATE
    assert f"{t.credit_point:.0f}" in next(r for r in eq.RULES if r.id == "credit_point").rule


def test_a_year_cannot_be_made_without_saying_whether_it_was_verified() -> None:
    verified = next(f for f in fields(TaxYear) if f.name == "verified")
    assert verified.default is MISSING


def test_every_year_and_rule_names_its_official_sources() -> None:
    for item in (*YEARS.values(), *RULES):
        assert item.sources
        assert item.read
        assert all(s.name and s.url.startswith(OFFICIAL_HOSTS) for s in item.sources)
        assert item.verified
    assert len({r.id for r in RULES}) == len(RULES)


# --- hand vectors ----------------------------------------------------------------------------


def test_hand_vector_2026_salary_300000() -> None:
    # Brackets 8,412 + 5,124 + 21,456 + 22,320 = 57,312, less 2.25 x 242 x 12 = 6,534.
    # NI: 12 x (4.27% x 7,703 + 12.17% x (25,000 - 7,703)) = 12 x 2,433.963.
    tax = year_tax(300_000.0, YEARS[2026])
    assert tax.income == pytest.approx(50_778.0, rel=RTOL)
    assert tax.insurance == pytest.approx(29_207.556, rel=RTOL)
    assert tax.surtax == 0.0
    assert tax.capital == 0.0


def test_hand_vector_2022_salary_100000() -> None:
    # Brackets 7,740 + 14% x 22,600 = 10,904, less 2.25 x 223 x 12 = 6,021.
    # NI: 12 x (3.5% x 6,331 + 12% x (8,333.33 - 6,331)) = 12 x 461.865.
    tax = year_tax(100_000.0, YEARS[2022])
    assert tax.income == pytest.approx(4_883.0, rel=RTOL)
    assert tax.insurance == pytest.approx(5_542.38, rel=RTOL)


def test_hand_vector_2026_surtax() -> None:
    # Brackets to 700,000: 8,412 + 5,124 + 21,456 + 22,692 + 90,678 + 65,668.4 = 214,030.4.
    # Above the threshold: 800,000 - 721,560 = 78,440: 3% of it. The capital by itself is below the
    # threshold, so none of it pays the 2%.
    t = YEARS[2026]
    tax = year_tax(700_000.0, t, capital=100_000.0)
    assert tax.income == pytest.approx(214_030.4 - 6_534.0, rel=RTOL)
    assert tax.capital == pytest.approx(25_000.0, rel=RTOL)
    assert tax.surtax == pytest.approx(2_353.2, rel=RTOL)
    # Every month at the ceiling: 4.27% x 7,703 + 12.17% x 44,207 = 5,708.91.
    assert tax.insurance == pytest.approx(12 * 5_708.91, rel=RTOL)
    # A capital of 821,560 is 100,000 above the threshold by itself: 3% of 800,000 and 2% of it.
    large = year_tax(700_000.0, t, capital=821_560.0)
    assert large.surtax == pytest.approx(26_000.0, rel=RTOL)
    # The other reading: the capital is the top slice, so all the 78,440 is capital: 5% of it.
    on_top = year_tax(700_000.0, t, capital=100_000.0, capital_on_top=True)
    assert on_top.surtax == pytest.approx(3_922.0, rel=RTOL)


def test_hand_vector_insurance_by_month_and_by_year() -> None:
    t = YEARS[2026]
    # Eleven months of 10,000 (608.463 each) and a month of 110,000, at the ceiling (5,708.91).
    by_month = year_tax(120_000.0, t, one_time=100_000.0)
    assert by_month.insurance == pytest.approx(11 * 608.463 + 5_708.91, rel=RTOL)
    # The year's limits: 4.27% x 92,436 + 12.17% x (220,000 - 92,436).
    by_year = year_tax(120_000.0, t, one_time=100_000.0, by_month=False)
    assert by_year.insurance == pytest.approx(3_947.0172 + 15_524.5388, rel=RTOL)


def test_credit_points_never_make_the_tax_negative() -> None:
    assert year_tax(50_000.0, YEARS[2026]).income == 0.0
    assert year_tax(0.0, YEARS[2026]).total == 0.0


def test_added_tax_of_a_one_time_amount() -> None:
    t = YEARS[2026]
    added = added_tax(300_000.0, t, one_time=50_000.0)
    # 50,000 more in the 31% bracket (300,000 to 301,200 then 35%): 1,200 x 31% + 48,800 x 35%.
    assert added.income == pytest.approx(372.0 + 17_080.0, rel=RTOL)
    assert added.capital == 0.0
    assert added.surtax == 0.0


# --- the years -------------------------------------------------------------------------------


def test_years_before_2022_take_the_2022_table() -> None:
    t = tax_year(2019)
    assert t.year == 2019
    assert replace(t, year=2022) == YEARS[2022]


def test_negative_amounts_are_refused() -> None:
    t = YEARS[2026]
    with pytest.raises(ValueError, match=">= 0"):
        year_tax(-1.0, t)
    with pytest.raises(ValueError, match=">= 0"):
        year_tax(100_000.0, t, one_time=-1.0)
    with pytest.raises(ValueError, match=">= 0"):
        year_tax(100_000.0, t, capital=-1.0)


def test_2027_keeps_2026s_tax_amounts_but_indexes_insurance() -> None:
    t, base = tax_year(2027), YEARS[2026]
    assert t.year == 2027
    assert t.brackets == base.brackets
    assert t.credit_point == base.credit_point
    assert t.surtax_threshold == base.surtax_threshold
    assert t.ceiling == pytest.approx(base.ceiling * 1.02, rel=RTOL)
    assert t.reduced_up_to == pytest.approx(base.reduced_up_to * 1.02, rel=RTOL)


def test_from_2028_the_cpi_moves_the_amounts_without_catching_up() -> None:
    cpi = {2026: 100.0, 2027: 103.0, 2028: 110.0, 2030: 121.0}
    base = YEARS[2026]
    for year in (2028, 2030):
        t = tax_year(year, cpi.__getitem__)
        tax, insurance = cpi[year] / cpi[2027], cpi[year] / cpi[2026]
        assert t.credit_point == pytest.approx(base.credit_point * tax, rel=RTOL)
        assert t.surtax_threshold == pytest.approx(base.surtax_threshold * tax, rel=RTOL)
        for b, b0 in zip(t.brackets[:-1], base.brackets[:-1], strict=True):
            assert b.up_to == pytest.approx((b0.up_to or 0.0) * tax, rel=RTOL)
            assert b.rate == b0.rate
        assert t.brackets[-1].up_to is None
        assert t.ceiling == pytest.approx(base.ceiling * insurance, rel=RTOL)


def test_the_assumed_index_rises_two_percent_a_year() -> None:
    assert assumed_index(2026) == 1.0
    assert assumed_index(2029) / assumed_index(2028) == pytest.approx(1.02, rel=RTOL)


# --- properties ------------------------------------------------------------------------------

money = st.floats(min_value=0.0, max_value=3e6, allow_nan=False)
years = st.sampled_from(sorted(YEARS))


@given(money, money, money, years, st.booleans(), st.booleans())
def test_the_engine_matches_the_golden_model(
    salary: float, one_time: float, capital: float, year: int, on_top: bool, by_month: bool
) -> None:
    close(
        year_tax(
            salary,
            YEARS[year],
            one_time=one_time,
            capital=capital,
            capital_on_top=on_top,
            by_month=by_month,
        ),
        golden(
            salary,
            year,
            one_time=one_time,
            capital=capital,
            capital_on_top=on_top,
            by_month=by_month,
        ),
    )


@given(money, money, money, years)
def test_every_part_is_non_negative_and_rises_with_income(
    salary: float, extra: float, capital: float, year: int
) -> None:
    t = YEARS[year]
    low = year_tax(salary, t, capital=capital)
    assert min(low.income, low.capital, low.surtax, low.insurance) >= 0.0
    assert year_tax(salary + extra, t, capital=capital).total >= low.total - 1e-6
    assert year_tax(salary, t, one_time=extra, capital=capital).total >= low.total - 1e-6
    assert year_tax(salary, t, capital=capital + extra).total >= low.total - 1e-6


@given(money, st.floats(min_value=1.0, max_value=1e6), money, years)
def test_marginal_rates_are_bounded(salary: float, extra: float, capital: float, year: int) -> None:
    t = YEARS[year]
    work = added_tax(salary, t, one_time=extra, base_capital=capital)
    # A shekel of work never lifts capital into the 2%.
    top = t.brackets[-1].rate + t.surtax_rate + t.full_rate
    assert -1e-9 <= work.total / extra <= top + 1e-9
    cap = added_tax(salary, t, capital=extra, base_capital=capital)
    rate = cap.total / extra
    assert 0.25 - 1e-9 <= rate <= 0.25 + t.surtax_rate + t.capital_surtax_rate + 1e-9


@given(money, years)
def test_the_tax_is_continuous_at_every_bound(salary: float, year: int) -> None:
    t = YEARS[year]
    bounds = [b.up_to for b in t.brackets if b.up_to is not None]
    for bound in (*bounds, t.surtax_threshold, 12.0 * t.ceiling):
        below = year_tax(bound - 1e-3, t, capital=salary)
        above = year_tax(bound + 1e-3, t, capital=salary)
        assert abs(above.total - below.total) < 1e-2


@given(money, years)
def test_insurance_by_year_equals_twelve_months_without_a_one_time_amount(
    salary: float, year: int
) -> None:
    t = YEARS[year]
    assert insurance_month(salary, t, 12.0) == pytest.approx(
        12.0 * insurance_month(salary / 12.0, t), rel=RTOL, abs=ATOL
    )


@given(money, money, years)
def test_capital_on_top_never_charges_less_surtax(salary: float, capital: float, year: int) -> None:
    t = YEARS[year]
    on_top = year_tax(salary, t, capital=capital, capital_on_top=True).surtax
    alone = year_tax(salary, t, capital=capital).surtax
    assert on_top >= alone - 1e-9


@given(money, years, st.floats(min_value=0.0, max_value=10.0))
def test_more_credit_points_never_raise_the_tax(salary: float, year: int, points: float) -> None:
    t = YEARS[year]
    more = year_tax(salary, t, points=points + 0.5).income
    assert more <= year_tax(salary, t, points=points).income
