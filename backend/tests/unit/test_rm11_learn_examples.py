"""RM11: every number in the worked examples of ``portfolio-goals.md``, computed by the app's own
code, as ``test_xy17_learn_examples.py`` does for the portfolio's other two pages."""

from __future__ import annotations

import math
from datetime import date

import numpy as np
import pytest

from app.ledger import employer, goals
from app.ledger.allocation import Dimension, Position, Shares
from app.ledger.performance import Prices

TODAY = date(2026, 11, 20)
MONTHS = 312
FLAT = np.ones(MONTHS)
TAXES = goals.Taxes(0.25, set_off=True, income=None, year=2026)


def _drawn(goal: goals.Goal, pot: goals.Pot, cpi: float = 1.0) -> goals.Drawn:
    past = goals.Months(goals.month_of(date(2000, 11, 1)), FLAT, FLAT * cpi)
    got = goals.draw(goal, TODAY, [pot], [], FLAT, past, TAXES, cautious=0.03, worlds=20)
    assert isinstance(got, goals.Drawn)
    return got


def _goal(amount: float) -> goals.Goal:
    return goals.Goal(1, "Down payment", date(2036, 11, 20), amount)


def test_a_deposit_with_no_swings() -> None:
    pot = goals.Pot(100_000.0, 0.0, 0.0, FLAT * 1.005, exempt=True)
    got = goals.outlook(_drawn(_goal(300_000.0), pot), 0.8)
    assert got.months == 120
    assert round(got.history.median) == 181_940
    assert got.history.deposit == 721
    assert round((1.005**120 - 1) / 0.005, 2) == 163.88
    assert math.ceil(0.8 * goals.WORLDS) == 1_600


def test_what_is_left_after_tax_in_todays_shekels() -> None:
    pot = goals.Pot(100_000.0, 100_000.0, 100_000.0, FLAT * 1.005)
    w = _drawn(_goal(1.0), pot, cpi=1.2 ** (1 / 120))
    e = w.ends(0.0, w.goal.day)
    assert round(float(e.left(0.0, TAXES, linked=False)[0])) == 166_455
    assert round(float(e.left(0.0, TAXES, linked=True)[0])) == 138_712
    assert round(0.25 * (181_940 - 120_000)) == 15_485


def test_the_cautious_growth() -> None:
    pot = goals.Pot(100_000.0, 0.0, 0.0, FLAT * 1.052 ** (1 / 12), exempt=True)
    w = _drawn(_goal(1.0), pot)
    assert (round(100 * w.mean, 4), round(100 * w.shift, 2)) == (0.4224, -0.18)
    assert round(100 * (w.mean + w.shift), 4) == 0.2463
    got = goals.outlook(w, 0.8)
    assert (round(got.history.median), round(got.cautious.median)) == (166_019, 134_392)
    assert got.past / got.months == 2.6


def _prices(reference: float, today: float) -> Prices:
    """``reference`` up to a grant in May 2023, then ``today``."""
    days = [date.fromordinal(n) for n in range(date(2023, 1, 1).toordinal(), TODAY.toordinal() + 1)]
    close = np.array([reference if d < date(2023, 5, 15) else today for d in days])
    return Prices(np.array([d.toordinal() for d in days]), close, close, "USD")


def test_an_rsu_grant() -> None:
    grant = employer.Award(1, "rsu", "AAPL", date(2023, 5, 15), 160.0)
    terms = employer.Terms()
    assert employer.vested(grant, TODAY) == pytest.approx(140.0)
    assert employer.capital_from(grant, terms) == date(2025, 5, 15)
    work, capital = employer.parts(grant, TODAY, _prices(400.0, 600.0), 1.0, terms)
    assert (work, capital) == (pytest.approx(56_000), pytest.approx(28_000))
    tax = employer.tax(work, capital, None, 2026)
    assert (tax, 84_000 - tax) == (pytest.approx(33_320), pytest.approx(50_680))
    lower = employer.parts(grant, TODAY, _prices(400.0, 300.0), 1.0, terms)
    assert lower == (pytest.approx(42_000), pytest.approx(0))


def test_an_espp_purchase_before_its_24_months() -> None:
    bought = employer.Award(1, "espp", "AAPL", date(2026, 5, 15), 20.0, 340.0)
    work, capital = employer.parts(bought, TODAY, _prices(400.0, 600.0), 1.0, employer.Terms())
    assert (work, capital) == (pytest.approx(5_200), pytest.approx(0))
    assert employer.tax(work, capital, None, 2026) == pytest.approx(2_444)


def test_the_exposure() -> None:
    def line(name: str, value: float) -> Position:
        groups: dict[Dimension, Shares] = {
            "holding": ((name, 1.0),),
            "sector": (("Tech", 1.0),),
            "currency": (("USD", 1.0),),
        }
        return Position(1, name, "USD", value, groups, units=1.0)

    mine = [line("AAPL", 20_000.0), line("SPY", 480_000.0)]
    rows = employer.exposure(mine, [line("AAPL", 84_000.0)], [line("AAPL", 12_000.0)])
    row = next(r for r in rows if r.kind == "employer")
    assert [round(100 * c.share, 2) for c in row.cells if c] == [4.0, 17.81, 19.46]
