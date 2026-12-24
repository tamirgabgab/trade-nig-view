"""XY17: every number in the worked examples of ``portfolio-returns.md`` and
``portfolio-risk-tax.md``, computed by the app's own code; a page that quotes a number this file
does not check can drift."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from app.analysis import portfolio_risk
from app.data.issuers import Issuer, IssuerKind
from app.ledger import decisions, tax
from app.ledger import performance as perf
from app.ledger.advance import Results, advances
from app.ledger.allocation import CASH, Position
from app.ledger.guard import US_BAND, US_LIMIT, step, us_assets
from app.ledger.securities import Security
from app.ledger.year_end import saved
from app.planner.capital_gains import (
    LAW,
    LENIENT,
    LossRules,
    Paid,
    YearResults,
    settle,
    taxable,
)

ISSUERS: dict[str, IssuerKind] = {"AAPL": "share", "SPY": "fund"}


def test_portfolio_returns_twr_against_mwr() -> None:
    days = [date(2024, 1, 1), date(2024, 12, 31), date(2025, 1, 1), date(2026, 1, 1)]
    value = np.array([1000.0, 1100.0, 2100.0, 1995.0])
    flow = np.array([1000.0, 0.0, 1000.0, 0.0])
    r = perf.daily_returns(value, flow)
    np.testing.assert_allclose(r, [0, 0.10, 0, -0.05], atol=1e-12)
    twr = float(np.prod(1 + r) - 1)
    assert round(twr, 4) == 0.045
    assert round(perf.yearly(twr, (days[-1] - days[0]).days) or 0, 4) == 0.0222
    assert round(perf.mwr(days, value, flow, 0, 3) or 0, 4) == -0.0017
    assert round((days[2] - days[0]).days / 365.25, 4) == 1.0021
    assert round((days[3] - days[0]).days / 365.25, 4) == 2.0014


def test_portfolio_returns_prices_against_the_dollar() -> None:
    v = perf.Values(np.zeros(2), np.array([100.0, 110.0]), np.zeros(2), np.array([100.0, 0.0]))
    prices, dollar = perf.split(v, np.array([3.5, 3.6]), 0, 1)
    assert (prices, dollar) == (pytest.approx(36.0), pytest.approx(10.0))
    assert prices + dollar == pytest.approx(110 * 3.6 - 100 * 3.5)


def test_portfolio_returns_a_funds_day() -> None:
    assert round(10_000 * 1.01 * (1 - 0.0055) ** (1 / 365.25), 2) == 10_099.85


def test_portfolio_returns_the_same_money_in_spy() -> None:
    days = [date(2024, 1, 1), date(2024, 6, 1), date(2024, 12, 1)]
    pool = decisions.Pool(0.0, np.array([1000.0, 500.0, 0.0]), np.array([100.0, 125.0, 150.0]))
    got = decisions.same_money(days, 2000.0, [pool], 0, 2)
    assert got is not None
    assert (got.theirs, got.ahead) == (pytest.approx(2100), pytest.approx(-100))
    assert round(got.per_one or 0, 2) == 0.95


def test_portfolio_returns_skill_or_luck() -> None:
    """The page's gap and error (read off QQQ and SPY) give its range and its years."""
    wave = np.array([1.0, -1.0] * 65)
    gaps = wave / wave.std(ddof=1) * 0.0825 / np.sqrt(12) + 0.0452 / 12
    got = decisions.evidence([(float(g), 0.0) for g in gaps])
    assert (got.months, got.told) == (130, False)
    assert (round(got.low or 0, 4), round(got.high or 0, 4)) == (-0.0044, 0.0948)
    assert round(got.years or 0, 1) == 13.3
    assert [round(decisions.t_quantile(0.975, n - 1), 2) for n in (12, 120)] == [2.20, 1.98]


def test_portfolio_risk_tax_component_var() -> None:
    w, s, rho = np.array([0.6, 0.4]), np.array([0.02, 0.01]), 0.5
    cov = np.array([[s[0] ** 2, rho * s[0] * s[1]], [rho * s[0] * s[1], s[1] ** 2]])
    assert float(w @ cov @ w) == pytest.approx(0.000208)
    risk = portfolio_risk.normal(w, np.zeros(2), cov, 0.95)
    assert round(float(np.sqrt(w @ cov @ w)), 4) == 0.0144
    assert round(risk.var, 4) == 0.0237
    np.testing.assert_allclose(np.round(risk.component, 4), [0.0192, 0.0046])
    assert risk.component.sum() == pytest.approx(risk.var)
    assert round(float(risk.component[0] / risk.var), 4) == 0.8077


def test_portfolio_risk_tax_the_lots() -> None:
    got = taxable(
        np.array([12_000.0, 9_500.0, 4_200.0]),
        np.array([10_000.0, 10_000.0, 3_700.0]),
        np.array([10_300.0, 10_300.0, 1_000.0 * 3.5]),
    )
    np.testing.assert_allclose(got, [1_700.0, -500.0, 500.0])
    assert 1_700 * 0.25 == 425.0


def test_portfolio_risk_tax_a_year_with_a_loss_and_a_dividend() -> None:
    year = settle(YearResults(losses=-3_000.0), 0.0, [Paid(4_000.0, 0.25)], 0.25)
    assert (year.taxable, year.against_dividends, year.refund, year.carried) == (
        0.0,
        3_000.0,
        750.0,
        0.0,
    )


def test_portfolio_risk_tax_a_sale_after_a_loss_and_the_surtax() -> None:
    day = date(2026, 6, 1)
    this_year = tax.Taxed([(day, -4_000.0, False)], [], [], None, 0.25, 0.25)
    assert this_year.added(2026, [(day, 10_000.0, False)]).tax == 1_500.0
    assert 29_990 - 1_500 == 28_490
    assert tax.surtax(700_000, 100_000, 2026) == pytest.approx(2_353.20)
    assert tax.surtax(800_000, 100_000, 2026) == pytest.approx(3_000)


def test_portfolio_risk_tax_two_losses_at_the_years_end() -> None:
    day = date(2026, 12, 22)
    base = tax.Taxed([(day, 20_000.0, False)], [], [], None, 0.25, 0.25)
    one, other = (day, -12_000.0, False), (day, -15_000.0, False)
    assert saved(base, 2026, [one]).saving == 3_000.0
    assert saved(base, 2026, [other]).saving == 3_750.0
    both = saved(base, 2026, [one, other])
    assert (both.saving, both.used, both.left) == (5_000.0, 20_000.0, 7_000.0)
    # Half of the second holding's units bought again: half of its loss is at risk.
    assert saved(base, 2026, [(day, -7_500.0, False)]).saving == 1_875.0


def test_portfolio_risk_tax_a_half_years_advance() -> None:
    halves = [Results(17_600.0, 28_900.0, 13_700.0), Results(61_100.0, 0.0, 13_700.0)]
    first, second = advances(halves, 0.0, "guidance", LAW)
    assert (first.net, second.net, second.net / 4) == (0.0, 49_800.0, 12_450.0)
    assert second.with_approval / 4 == 3_425.0
    assert advances(halves, 0.0, "strict", LAW)[1].net / 4 == 15_275.0


def test_portfolio_risk_tax_a_rule_speaks_twice_in_six_closes() -> None:
    told: dict[str, date] = {}
    spoke: list[float] = []
    for n, weight in enumerate([0.195, 0.204, 0.196, 0.202, 0.189, 0.201]):
        told, new = step(told, {"AAA": weight}, 0.20, 0.01, date(2026, 6, 1 + n))
        spoke += [weight] * len(new)
    assert spoke == [0.204, 0.201]


def test_portfolio_risk_tax_us_assets_beside_the_cash() -> None:
    known = {s: Security(s, None, Issuer(k, "US"), True) for s, k in ISSUERS.items()}
    lines = [
        Position(1, s, "USD", dollars * 3.5, {"holding": ((s or CASH, 1.0),)}, units=1.0)
        for s, dollars in (("AAPL", 45_000.0), ("SPY", 17_000.0), (None, 5_000.0))
    ]
    us = us_assets(lines, known, {1}, 3.5)
    assert (us.total, us.cash) == (62_000.0, 5_000.0)
    assert (US_LIMIT, US_LIMIT - US_BAND) == (60_000.0, 57_000.0)


@pytest.mark.parametrize(
    ("loss", "israel", "left", "stricter"),
    [(0, 1_000, 0, 1_000), (2_000, 500, 0, 800), (4_000, 0, 0, 600), (7_000, 0, 750, 300)],
)
def test_tax_years_a_dividend_with_less_than_25_withheld_abroad(
    loss: float, israel: float, left: float, stricter: float
) -> None:
    day = date(2026, 6, 1)
    us = Issuer("share", "US")
    paid = tax.Dividend(day, 10_000.0, 1_500.0, 0.10, us, owed=True, foreign_rate=0.15)
    for rules, owed, kept in ((LAW, israel, left), (LossRules(pro_rata_credit=True), stricter, 0)):
        sold = [(day, -loss, True)]
        (year,) = tax.years(sold, [paid], [], None, 0.25, 0.25, 2026, rules)
        assert (year.due, year.foreign_left) == (pytest.approx(owed), pytest.approx(kept))


@pytest.mark.parametrize(
    ("year", "paid", "law", "lenient"),
    [
        # (tax before the refund, refund, carried) of each row of tax-years.md's table (RM0).
        (
            YearResults(gains=10_000.0, losses_abroad=-10_000.0),
            Paid(4_000.0, 0.0, abroad=True),
            (1_000.0, 0.0, 0.0),
            (0.0, 0.0, 0.0),
        ),
        (
            YearResults(losses_abroad=-10_000.0),
            Paid(4_000.0, 0.0, abroad=True),
            (0.0, 0.0, 6_000.0),
            (0.0, 0.0, 10_000.0),
        ),
        (
            YearResults(losses=-5_000.0),
            Paid(5_000.0, 0.25, fund=True),
            (0.0, 0.0, 5_000.0),
            (0.0, 1_250.0, 0.0),
        ),
    ],
)
def test_tax_years_a_loss_from_abroad_and_a_funds_payout(
    year: YearResults, paid: Paid, law: tuple[float, ...], lenient: tuple[float, ...]
) -> None:
    for rules, expected in ((LAW, law), (LENIENT, lenient)):
        got = settle(year, 0.0, [paid], 0.25, rules)
        assert (0.25 * got.taxable, got.refund, got.carried) == expected
