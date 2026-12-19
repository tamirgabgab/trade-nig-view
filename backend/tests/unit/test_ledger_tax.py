"""XY15 (ADR 0194): the sold pieces, their taxable shekels, the tax years against the ledger and
``capital_gains.settle``, the dividends' Israeli rate, and the plan's tax against the years'."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from app.ledger import allocation as alloc
from app.ledger import book, income, tax
from app.ledger.book import Currency, Kind, Txn, normalize
from app.planner.capital_gains import settle
from app.planner.deposits import day_number
from app.planner.inflation import CpiPath

_ids = iter(range(1, 10_000))
NOMINAL = tax.Indexes(lambda _: 4.0, None, "nominal")


def _t(day: date, kind: Kind, currency: Currency = "ILS", account: int = 1, **kw: object) -> Txn:
    return normalize(Txn(next(_ids), account, day, kind, currency, **kw))  # type: ignore[arg-type]


def test_a_sell_across_two_lots_gives_two_pieces_with_their_shares() -> None:
    txns = [
        _t(date(2024, 1, 2), "buy", symbol="A", units=50, amount=250),
        _t(date(2024, 6, 2), "buy", symbol="A", units=50, amount=750),
        _t(date(2025, 3, 2), "sell", symbol="A", units=60, amount=600, fee=6),
    ]
    sold = book.run(txns, lambda _: 1.0).sold
    assert [(p.buy_day, p.units) for p in sold] == [(date(2024, 1, 2), 50), (date(2024, 6, 2), 10)]
    assert [p.proceeds for p in sold] == pytest.approx([594 * 50 / 60, 594 * 10 / 60])
    assert [p.cost for p in sold] == pytest.approx([250, 150])
    assert sum(tax.taxable_ils(p, NOMINAL) or 0 for p in sold) == pytest.approx(594 - 400)


def test_a_dollar_piece_is_taxed_in_shekels_with_the_dollar_as_its_index() -> None:
    """Bought for $100 at 3.5 (350), sold for $100 at 4.0 (400): nominally a gain of 50, all of
    it the dollar's move, so by the law nothing is taxed; nominal taxes the 50."""
    rates = {date(2024, 1, 2): 3.5, date(2025, 1, 2): 4.0}
    txns = [
        _t(date(2024, 1, 2), "buy", "USD", symbol="US", units=1, amount=100),
        _t(date(2025, 1, 2), "sell", "USD", symbol="US", units=1, amount=100),
    ]
    (piece,) = book.run(txns, rates.get).sold
    assert piece.cost_ils == pytest.approx(350)
    law = tax.Indexes(rates.get, None, "law")
    assert tax.taxable_ils(piece, law) == pytest.approx(0)
    assert tax.taxable_ils(piece, tax.Indexes(rates.get, None, "nominal")) == pytest.approx(50)


def test_a_piece_without_its_shekel_cost_is_left_out_not_taxed_as_zero() -> None:
    txns = [
        _t(date(2024, 1, 2), "buy", "USD", symbol="US", units=1, amount=100),
        _t(date(2025, 1, 2), "sell", "USD", symbol="US", units=1, amount=120),
    ]
    (piece,) = book.run(txns, lambda _: None).sold
    assert tax.taxable_ils(piece, NOMINAL) is None
    (year,) = tax.years([(piece.day, None)], [], [], None, 0.25, 0.25, 2025)
    assert year.unknown == 1
    assert year.net == 0


def test_the_years_sums_are_the_ledgers_and_a_loss_carries_forward_only() -> None:
    """2024: a gain of 100 and a loss of 300 (net -200); 2025: a gain of 500, of which the 200
    carried are set off: 300 taxable, a tax of 75."""
    txns = [
        _t(date(2024, 1, 2), "buy", symbol="A", units=10, amount=100),
        _t(date(2024, 1, 2), "buy", symbol="B", units=10, amount=600),
        _t(date(2024, 5, 2), "sell", symbol="A", units=10, amount=200),
        _t(date(2024, 6, 2), "sell", symbol="B", units=10, amount=300),
        _t(date(2025, 1, 2), "buy", symbol="C", units=10, amount=100),
        _t(date(2025, 6, 2), "sell", symbol="C", units=10, amount=600),
    ]
    sold = book.run(txns, lambda _: 1.0).sold
    got = tax.years(
        ((p.day, tax.taxable_ils(p, NOMINAL)) for p in sold), [], [], None, 0.25, 0.25, 2025
    )
    y24, y25 = got
    assert (y24.gains, y24.losses, y24.net, y24.taxable, y24.carried_out) == (
        100,
        -300,
        -200,
        0,
        200,
    )
    assert (y25.carried_in, y25.net, y25.taxable, y25.tax, y25.carried_out) == (
        200,
        500,
        300,
        75,
        0,
    )


def test_a_loss_within_a_year_sets_off_that_years_gain() -> None:
    got = tax.years(
        [(date(2025, 2, 1), 400.0), (date(2025, 9, 1), -150.0)], [], [], None, 0.25, 0.25, 2025
    )
    (y,) = got
    assert (y.net, y.taxable, y.tax) == (250, 250, pytest.approx(62.5))


def test_a_carried_loss_from_before_the_ledger_enters_its_year() -> None:
    got = tax.years([(date(2025, 3, 1), 1000.0)], [], [], (300.0, 2024), 0.25, 0.25, 2025)
    assert [y.year for y in got] == [2024, 2025]
    assert got[0].carried_out == 300
    assert (got[1].carried_in, got[1].taxable) == (300, 700)


def test_a_years_loss_returns_the_israeli_tax_of_its_dividends_as_settle_does() -> None:
    """A loss of 1,000 and a shekel dividend of 400 taxed 25% in Israel: 400 set off, 100 back,
    600 carried; a dollar dividend withheld 25% abroad returns nothing."""
    il = tax.Dividend(date(2025, 4, 1), 400, 100, tax.israeli_rate("ILS", 400, 100, 0.25))
    us = tax.Dividend(date(2025, 5, 1), 400, 100, tax.israeli_rate("USD", 400, 100, 0.25))
    (y,) = tax.years([(date(2025, 6, 1), -1000.0)], [il, us], [], None, 0.25, 0.25, 2025)
    expected = settle(-1000, 0, [(400, 0.25), (400, 0.0)], 0.25)
    assert (y.against_dividends, y.refund, y.carried_out) == (
        expected.against_dividends,
        expected.refund,
        expected.carried,
    )
    assert (y.against_dividends, y.refund, y.carried_out) == (400, 100, 600)
    assert (y.dividends, y.withheld) == (800, 200)


def test_a_dividends_israeli_rate_is_by_its_currency() -> None:
    assert tax.israeli_rate("ILS", 100, 25, 0.25) == pytest.approx(0.25)
    assert tax.israeli_rate("USD", 100, 25, 0.25) == 0
    assert tax.israeli_rate("USD", 100, 15, 0.25) == pytest.approx(0.10)


def test_the_tax_paid_rows_are_summed_by_year() -> None:
    got = tax.years(
        [], [], [(date(2025, 1, 5), 50.0), (date(2025, 12, 5), -20.0)], None, 0.25, 0.25, 2025
    )
    assert got[0].tax_paid == 30


def test_the_plans_sale_tax_equals_the_years_engine_on_the_same_sale_appended() -> None:
    """One path: the plan's sale of 60 units today and the ledger with that sale appended give
    the same taxable shekels (the CPI's index included)."""
    today = date(2026, 6, 1)
    txns = [
        _t(date(2024, 1, 2), "buy", symbol="A", units=50, amount=250),
        _t(date(2025, 1, 2), "buy", symbol="A", units=50, amount=750),
    ]
    cpi = CpiPath(
        np.array([day_number(date(2024, 1, 1)), day_number(today)]), np.array([100.0, 108.0])
    )
    ix = tax.Indexes(lambda _: 1.0, cpi, "law")
    lots = book.run(txns, lambda _: 1.0).holdings
    groups = alloc.groups_of("A", ("stock", None), (("ILS", 1.0),), "Taxable")
    held = [
        alloc.Position(1, "A", "ILS", 1000.0, groups, 100, 10.0, tradable=True),
        alloc.Position(
            1,
            None,
            "ILS",
            0.0,
            alloc.groups_of(alloc.CASH, None, (("ILS", 1.0),), "Taxable"),
            tradable=True,
        ),
    ]
    terms = {1: alloc.Terms(fee_min=3)}
    p = alloc.plan(
        held,
        "holding",
        {"A": 0.4, alloc.CASH: 0.6},
        "with_sales",
        0.0,
        1,
        terms,
        lots,
        alloc.Rules(0, 1, 0.25, ix),
        1.0,
        today,
        {1: "Taxable"},
        lambda _: ("stock", None),
        lambda _: None,
    )
    (sale,) = p.trades
    appended = [
        *txns,
        _t(today, "sell", symbol="A", units=sale.units, amount=sale.gross, fee=sale.fee),
    ]
    sold = book.run(appended, lambda _: 1.0).sold
    (year,) = tax.years(
        ((s.day, tax.taxable_ils(s, ix)) for s in sold), [], [], None, 0.25, 0.25, 2026
    )
    assert sale.taxable == pytest.approx(year.net)
    assert p.tax == pytest.approx(year.tax)


def test_dividends_received_are_summed_by_month_in_shekels() -> None:
    txns = [
        _t(date(2025, 3, 3), "dividend", symbol="A", amount=100, tax=25),
        _t(date(2025, 3, 20), "dividend", "USD", symbol="US", amount=10, tax=2.5),
        _t(date(2025, 4, 1), "dividend", symbol="A", amount=50),
    ]
    months, missing = income.received(txns, lambda _: 4.0)
    assert missing == 0
    assert [(m.month, m.gross, m.withheld, m.net) for m in months] == [
        ("2025-03", 140, 35, 105),
        ("2025-04", 50, 0, 50),
    ]


def test_an_expected_dividend_is_its_amount_a_share_times_the_units_held() -> None:
    announced = [
        income.Announced("US", date(2026, 7, 1), date(2026, 7, 15), 0.5),
        income.Announced("GONE", date(2026, 7, 2), None, 1.0),
    ]
    (e,) = income.expected(announced, {"US": 40}, {"US": "USD"}, 3.7)
    assert (e.symbol, e.units, e.amount, e.amount_ils) == ("US", 40, 20, pytest.approx(74))
    assert e.day == date(2026, 7, 1)
