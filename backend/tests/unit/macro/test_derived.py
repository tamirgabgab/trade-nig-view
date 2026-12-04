"""``app.macro.derived``: when a CPI is known, and the real rate without lookahead (M2)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.macro.derived import known_on, monthly_change, published, real_rate, yearly_change
from app.macro.series import MacroSeries
from app.models.bars import IntArray


def day(text: str) -> int:
    return (date.fromisoformat(text) - date(1970, 1, 1)).days


def months(first: str, count: int) -> IntArray:
    start = np.datetime64(first, "M")
    return (start + np.arange(count)).astype("datetime64[D]").astype(np.int64)


#: A CPI whose every month differs from every other (so its 12-month changes all differ too):
#: from 2020-01, ten years of 100 * 1.001^(k^1.5).
CPI_DAYS = months("2020-01", 120)
CPI = MacroSeries(CPI_DAYS, (100.0 * 1.001 ** (np.arange(120) ** 1.5)).astype(np.float64))
#: A daily rate (as the Bank of Israel's series is), decided on a few days.
DECIDED = np.array([day("2019-06-01"), day("2022-05-24"), day("2023-01-02"), day("2025-01-06")])
RATE_DAYS: IntArray = np.arange(DECIDED[0], day("2029-12-31") + 1, dtype=np.int64)
RATE = MacroSeries(
    RATE_DAYS,
    np.array([0.25, 0.75, 3.25, 4.5])[np.searchsorted(DECIDED, RATE_DAYS, side="right") - 1],
)


def test_a_month_is_known_from_the_16th_of_the_next_one() -> None:
    assert published(np.array([day("2026-10-01")]))[0] == day("2026-11-16")
    # The year rolls over.
    assert published(np.array([day("2026-12-01")]))[0] == day("2027-01-16")


def test_on_the_15th_the_month_before_last_is_the_last_known_and_on_the_16th_the_last() -> None:
    at = known_on(CPI, np.array([day("2027-01-15"), day("2027-01-16")]))
    assert [str(np.datetime64(int(CPI.days[i]), "D")) for i in at] == [
        "2026-11-01",
        "2026-12-01",
    ]
    # Before the first month is published, nothing is known.
    assert known_on(CPI, np.array([day("2020-02-15")]))[0] == -1


def inflation_of(month: str) -> float:
    change = yearly_change(CPI)
    return float(change.values[change.days == day(month)][0])


def real_on(day_text: str) -> float:
    series = real_rate(RATE, CPI)
    return float(series.values[np.searchsorted(series.days, day(day_text), side="right") - 1])


def fisher(rate: float, month: str) -> float:
    """The real rate of ``rate`` on the inflation of ``month``, by the Fisher ratio."""
    return 100.0 * ((1 + rate / 100) / (1 + inflation_of(month) / 100) - 1)


def test_the_real_rate_takes_the_known_month_and_no_other() -> None:
    # On 2025-03-15 the last CPI known is January's; on the 16th, February's.
    assert real_on("2025-03-15") == pytest.approx(fisher(4.5, "2025-01-01"), rel=1e-15)
    assert real_on("2025-03-16") == pytest.approx(fisher(4.5, "2025-02-01"), rel=1e-15)
    # A wrong month would give another number: every month's change differs.
    assert real_on("2025-03-16") != pytest.approx(fisher(4.5, "2025-03-01"), rel=1e-15)
    assert real_on("2025-03-15") != pytest.approx(fisher(4.5, "2025-02-01"), rel=1e-15)
    # A decision moves it on its own day, with the inflation still the known one.
    assert real_on("2025-01-06") == pytest.approx(fisher(4.5, "2024-11-01"), rel=1e-15)
    assert real_on("2025-01-05") == pytest.approx(fisher(3.25, "2024-11-01"), rel=1e-15)


def test_the_real_rate_starts_when_both_are_known() -> None:
    series = real_rate(RATE, CPI)
    # The first 12-month change is 2021-01's, known from 2021-02-16.
    assert series.days[0] == day("2021-02-16")
    assert len(real_rate(RATE, MacroSeries.from_pairs({}))) == 0


def test_the_monthly_change_is_against_the_month_before() -> None:
    change = monthly_change(CPI)
    assert change.days[0] == day("2020-02-01")
    assert change.values[0] == 100.0 * (CPI.values[1] / CPI.values[0] - 1.0)


@settings(max_examples=60, deadline=None)
@given(st.integers(min_value=day("2021-01-01"), max_value=day("2029-12-31")))
def test_later_prints_never_change_the_value_on_a_day(t: int) -> None:
    """Truncated to what was published by day t (the CPI months known on t, the rate decided
    by t), the series has the same value on t as with everything."""
    full = real_rate(RATE, CPI)
    known = published(CPI.days) <= t
    cut = real_rate(
        MacroSeries(RATE.days[RATE.days <= t], RATE.values[RATE.days <= t]),
        MacroSeries(CPI.days[known], CPI.values[known]),
    )

    def value(series: MacroSeries) -> float | None:
        i = int(np.searchsorted(series.days, t, side="right")) - 1
        return None if i < 0 else float(series.values[i])

    assert value(cut) == value(full)
