"""The employer's shares (RM10, ADR 0244) against a scalar model written from the module's formulas,
and by hand."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger import employer as emp
from app.ledger.allocation import Position, groups_of
from app.ledger.employer import Award, Terms
from app.ledger.performance import Prices
from app.models.bars import date_to_ts
from app.planner.equity_lots import RsuPlan, rsu_lots
from app.planner.income_tax import tax_year

TODAY = date(2026, 11, 20)
FIRST = date(2022, 1, 3)


def bars(last: date = TODAY, first: date = FIRST) -> Prices:
    """A close a day, all distinct, up to ``last``."""
    days = np.arange(first.toordinal(), last.toordinal() + 1)
    close = 100 + 20 * np.sin(days / 97) + 0.03 * (days - days[0])
    return Prices(days, close, close, "USD")


def months_after(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    first = date(d.year + y, m + 1, 1)
    y, m = divmod(d.month + n, 12)
    last = date(d.year + y, m + 1, 1) - timedelta(1)
    return min(first + timedelta(d.day - 1), last)


def model(
    a: Award, prices: Prices, rate: float, terms: Terms, today: date
) -> tuple[float, float, float]:
    """The units held, the work income and the capital gain, tranche by tranche."""
    by_day = dict(zip(prices.days.tolist(), prices.close.tolist(), strict=True))
    s = prices.close[-1]
    if a.kind == "espp":
        vests, r, e = [(a.day, a.units)], by_day[a.day.toordinal()], a.price
        months = 24 - (terms.offering_months if terms.period_start == "offering" else 0)
    else:
        n = 12 * a.vest_years // a.vest_every
        vests = [
            (months_after(a.day, max(a.vest_every * (j + 1), a.cliff_months)), a.units / n)
            for j in range(n)
        ]
        before = [c for d, c in sorted(by_day.items()) if d < a.day.toordinal()][-30:]
        r, e, months = sum(before) / 30, 0.0, 24
    sold, units, work, capital = a.sold, 0.0, 0.0, 0.0
    for day, n in vests:
        gone = min(sold, n)
        sold -= gone
        if day > today:
            continue
        gain, left = s - e, n - gone
        if a.kind == "espp" and terms.track == "3i":
            w, k = 0.0, s - r
        elif today < months_after(a.day, months):
            w, k = max(gain, 0.0), min(gain, 0.0)
        else:
            w = min(max(r - e, 0.0), max(gain, 0.0))
            k = gain - w
        units += left
        work += w * left * rate
        capital += k * left * rate
    return units, work, capital


CASES = [
    Award(1, "rsu", "X", date(2023, 3, 31), 160),
    Award(1, "rsu", "X", date(2023, 3, 31), 160, sold=45),
    Award(1, "rsu", "X", date(2024, 11, 21), 160, vest_every=1),  # a day before its 24 months
    Award(1, "rsu", "X", date(2024, 11, 20), 160, vest_every=1),  # on the day
    Award(1, "rsu", "X", date(2022, 6, 30), 100, vest_years=3, cliff_months=24, vest_every=12),
    Award(1, "espp", "X", date(2023, 5, 31), 40, 80.0),
    Award(1, "espp", "X", date(2026, 5, 31), 40, 80.0),
    Award(1, "espp", "X", date(2025, 2, 28), 40, 200.0, sold=10),  # dear: a loss
]


@pytest.mark.parametrize("a", CASES)
@pytest.mark.parametrize(
    "terms", [Terms(), Terms(track="3i"), Terms(period_start="offering", offering_months=6)]
)
def test_the_parts_match_the_scalar_model(a: Award, terms: Terms) -> None:
    prices = bars()
    units, work, capital = model(a, prices, 3.5, terms, TODAY)
    assert sum(n for _, n in emp.held(a, TODAY)) == pytest.approx(units, rel=1e-12)
    assert emp.parts(a, TODAY, prices, 3.5, terms) == pytest.approx((work, capital), rel=1e-9)


def test_the_parts_linked_to_the_cpi_by_hand() -> None:
    # 100 units granted at a mean of 100 dollars, sold at 150: at 3.7 on the grant's day, the CPI
    # up by 5 % since. By the law's index, 100 x 3.7 x 1.05 a unit is work income.
    a = Award(1, "rsu", "X", date(2022, 6, 30), 100, vest_years=1)
    days = np.arange(FIRST.toordinal(), TODAY.toordinal() + 1)
    close = np.where(days < a.day.toordinal(), 100.0, 150.0)
    prices = Prices(days, close, close, "USD")
    link = emp.Link(3.7, 1.05)
    for rate, work, capital in (
        (3.7, 38_850.0, 16_650.0),
        (4.2, 38_850.0, 24_150.0),
        (2.0, 30_000.0, 0.0),  # never more than what is left of the gain
    ):
        assert emp.parts(a, TODAY, prices, rate, Terms(), link) == pytest.approx((work, capital))
    # Bought at 80 dollars and worth 150 that day: the cost, 80 x 3.7 x 1.05 a unit, moves with
    # the index, and the benefit above it is more than what is left of the gain.
    bought = Award(1, "espp", "X", date(2023, 5, 31), 100, 80.0)
    got = emp.parts(bought, TODAY, prices, 3.7, Terms(), link)
    assert got == pytest.approx((55_500 - 80 * 388.5, 0.0))
    # Without a trustee the discount was salary already, and the gain stays in dollars.
    free = Terms(track="3i")
    assert emp.parts(bought, TODAY, prices, 4.2, free, link) == emp.parts(
        bought, TODAY, prices, 4.2, free
    )


@given(
    start=st.dates(date(2022, 3, 1), date(2026, 11, 1)),
    years=st.integers(1, 6),
    cliff=st.integers(0, 24),
    every=st.sampled_from([1, 3, 12]),
)
def test_the_tranches_are_the_planners(start: date, years: int, cliff: int, every: int) -> None:
    """What vested by today, and what did not, as ``rsu_lots`` has it on the same closes."""
    a = Award(1, "rsu", "X", start, 1000, 0.0, years, cliff, every)
    assert sum(n for _, n in emp.tranches(a)) == pytest.approx(1000)
    prices = bars()
    time = np.array([date_to_ts(date.fromordinal(int(d))) for d in prices.days], dtype=np.int64)
    plan = RsuPlan(date_to_ts(start), 1000, "shares", 1, years, cliff, every)
    got = rsu_lots(time, prices.close, plan)
    assert got.unvested == pytest.approx(1000 - emp.vested(a, TODAY), abs=1e-6)
    assert np.sum(got.lots.shares) == pytest.approx(emp.vested(a, TODAY), abs=1e-6)
    if len(got.lots):
        assert got.lots.reference[0] == pytest.approx(emp.reference(a, prices))


def test_no_reference_makes_the_whole_gain_work_income() -> None:
    a = Award(1, "rsu", "X", date(2022, 1, 20), 160)  # 17 closes before it
    prices = bars()
    assert emp.reference(a, prices) is None
    work, capital = emp.parts(a, TODAY, prices, 2.0, Terms())
    assert work == pytest.approx(160 * prices.close[-1] * 2)
    assert capital == pytest.approx(0)
    before = Award(1, "espp", "X", date(2021, 6, 1), 10, 50.0)
    for terms in (Terms(), Terms(track="3i")):
        work, capital = emp.parts(before, TODAY, prices, 1.0, terms)
        assert (work, capital) == pytest.approx((10 * (prices.close[-1] - 50), 0))


def test_the_tax_by_hand() -> None:
    assert emp.tax(1000, 400, None, 2026) == pytest.approx(470 + 100)
    assert emp.tax(1000, -400, None, 2026) == pytest.approx(470)  # a loss saves nothing
    t = tax_year(2026)
    # Far over the threshold: every shekel of work pays the top bracket and its surtax, every one
    # of capital a quarter and both surtaxes. National Insurance stopped at its ceiling.
    rich = 2_000_000.0
    top = t.brackets[-1].rate + t.surtax_rate
    each = 0.25 + t.surtax_rate
    assert emp.tax(1000, 0, rich, 2026) == pytest.approx(1000 * top)
    assert emp.tax(0, 1000, rich, 2026) == pytest.approx(1000 * each)
    # The portfolio's own sale uses up the capital surtax's threshold first.
    both = each + t.capital_surtax_rate
    besides = t.surtax_threshold
    assert emp.tax(0, 1000, rich, 2026, besides=besides) == pytest.approx(1000 * both)
    low = 60_000.0
    assert emp.tax(1000, 0, low, 2026) > emp.tax(1000, 0, low, 2026, insurance=False)


def position(symbol: str, value: float, sector: str = "Technology", account: str = "A") -> Position:
    groups = groups_of(symbol, ("stock", sector), (("USD", 1.0),), account)
    return Position(1, symbol, "USD", value, groups, tradable=True)


def test_the_exposure_by_hand() -> None:
    cash = Position(1, None, "ILS", 100, groups_of("Cash", None, (("ILS", 1.0),), "A"))
    mine = [cash, position("AAPL", 100), position("XOM", 200, "Energy")]
    rows = emp.exposure(mine, [position("AAPL", 200)], [position("AAPL", 400)])
    assert {(r.kind, r.name): [c and round(c.share, 9) for c in r.cells] for r in rows} == {
        ("employer", "AAPL"): [0.25, 0.5, 0.7],
        ("sector", "Technology"): [0.25, 0.5, 0.7],
        ("currency", "USD"): [0.75, round(5 / 6, 9), 0.9],
        ("largest", None): [0.5, 0.5, 0.7],
        ("top5", None): [0.75, round(5 / 6, 9), 0.9],
    }
    assert [[c and c.name for c in r.cells] for r in rows if r.kind == "largest"] == [
        ["XOM", "AAPL", "AAPL"]
    ]


def test_the_exposure_of_an_empty_portfolio() -> None:
    rows = emp.exposure([], [], [position("AAPL", 400, "")])
    assert [r.kind for r in rows] == ["employer", "currency", "largest", "top5"]
    assert all(r.cells[:2] == (None, None) for r in rows)
    assert all(r.cells[2] is not None and r.cells[2].share == 1 for r in rows)
