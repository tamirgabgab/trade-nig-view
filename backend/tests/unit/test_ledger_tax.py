"""XY15 (ADR 0194): the sold pieces, their taxable shekels, the tax years against the ledger and
``capital_gains.settle``, the dividends' Israeli rate, and the plan's tax against the years'."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.data.issuers import Issuer
from app.ledger import allocation as alloc
from app.ledger import book, income, tax
from app.ledger.book import Currency, Kind, Txn, normalize
from app.macro.series import MacroSeries
from app.planner.capital_gains import LAW, LossRules, Paid, YearResults, settle
from app.planner.deposits import day_number

_ids = iter(range(1, 10_000))
NOMINAL = tax.Indexes(lambda _: 4.0, None, "nominal")
IL, US = Issuer("share", "IL"), Issuer("share", "US")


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


# The CPI of a sale (RM3): the last one published before the day (form 1325, note 4)

MONTHS = [date(2010 + m // 12, m % 12 + 1, 1) for m in range(16 * 12)]


def _cpi(levels: Sequence[float]) -> MacroSeries:
    days = [day_number(m) for m in MONTHS[: len(levels)]]
    return MacroSeries(np.array(days), np.array(levels, dtype=np.float64))


def _shekel_piece(buy: date, sale: date) -> book.Piece:
    return book.Piece(1, "A", "ILS", sale, buy, 1.0, 1e9, 100.0, 100.0)


def _golden_level(levels: Sequence[float], day: date) -> float:
    """The scalar model: the newest month whose 15th of the next month is before ``day``."""
    level = levels[0]
    for month, value in zip(MONTHS, levels, strict=False):
        after = date(month.year + month.month // 12, month.month % 12 + 1, 15)
        if after < day:
            level = value
    return level


def test_a_sale_on_the_day_a_cpi_is_published_takes_the_one_before_it() -> None:
    """January's 100, February's 110, March's 121. On 15 April March's comes out that evening, so
    a sale then takes February's; on 16 April it takes March's. Bought on 20 February 2010: 100."""
    ix = tax.Indexes(lambda _: None, _cpi([100.0, 110.0, 121.0]))
    buy = date(2010, 2, 20)
    assert ix.cpi_rise(_shekel_piece(buy, date(2010, 4, 15))) == pytest.approx(1.10)
    assert ix.cpi_rise(_shekel_piece(buy, date(2010, 4, 16))) == pytest.approx(1.21)
    # Inside a month nothing moves: the index is not worked out by the day.
    assert ix.cpi_rise(_shekel_piece(buy, date(2010, 5, 10))) == pytest.approx(1.21)
    assert tax.taxable_ils(_shekel_piece(buy, date(2010, 4, 16)), ix) == pytest.approx(1e9 - 121)


def test_only_inflation_after_1993_is_taken_off() -> None:
    """The index doubles from 1990 to 1994 and again until 2026: a lot of 1990 is indexed by the
    second doubling only, as one bought on 1 January 1994."""
    days = [day_number(date(y, 1, 1)) for y in (1990, 1993, 2020)]
    ix = tax.Indexes(lambda _: None, MacroSeries(np.array(days), np.array([25.0, 50.0, 100.0])))
    sale = date(2026, 1, 5)
    assert ix.cpi_rise(_shekel_piece(date(1990, 6, 1), sale)) == 2.0
    assert ix.cpi_rise(_shekel_piece(date(1994, 1, 1), sale)) == 2.0


@given(
    levels=st.lists(st.floats(80, 130), min_size=3, max_size=len(MONTHS)),
    buy=st.dates(date(2009, 6, 1), date(2026, 6, 1)),
    held=st.integers(0, 4000),
    later=st.floats(1.1, 3.0),
)
def test_the_cpis_rise_is_the_scalar_models_and_never_sees_a_later_print(
    levels: list[float], buy: date, held: int, later: float
) -> None:
    piece = _shekel_piece(buy, buy + timedelta(days=held))
    got = tax.Indexes(lambda _: None, _cpi(levels)).cpi_rise(piece)
    golden = _golden_level(levels, piece.day) / _golden_level(levels, buy)
    assert got == pytest.approx(golden, rel=1e-9, abs=1e-12)
    # Every index published on the sale's day or after it moved: the same rise. (The first of all
    # stands for the days before it, so it stays.)
    cut = [
        v if i == 0 or date(m.year + m.month // 12, m.month % 12 + 1, 15) < piece.day else v * later
        for i, (m, v) in enumerate(zip(MONTHS, levels, strict=False))
    ]
    assert tax.Indexes(lambda _: None, _cpi(cut)).cpi_rise(piece) == got


def test_a_piece_without_its_shekel_cost_is_left_out_not_taxed_as_zero() -> None:
    txns = [
        _t(date(2024, 1, 2), "buy", "USD", symbol="US", units=1, amount=100),
        _t(date(2025, 1, 2), "sell", "USD", symbol="US", units=1, amount=120),
    ]
    (piece,) = book.run(txns, lambda _: None).sold
    assert tax.taxable_ils(piece, NOMINAL) is None
    (year,) = tax.years([(piece.day, None, False)], [], [], None, 0.25, 0.25, 2025)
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
        ((p.day, tax.taxable_ils(p, NOMINAL), False) for p in sold), [], [], None, 0.25, 0.25, 2025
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
        [(date(2025, 2, 1), 400.0, False), (date(2025, 9, 1), -150.0, False)],
        [],
        [],
        None,
        0.25,
        0.25,
        2025,
    )
    (y,) = got
    assert (y.net, y.taxable, y.tax) == (250, 250, pytest.approx(62.5))


def test_a_carried_loss_from_before_the_ledger_enters_its_year() -> None:
    got = tax.years([(date(2025, 3, 1), 1000.0, False)], [], [], (300.0, 2024), 0.25, 0.25, 2025)
    assert [y.year for y in got] == [2024, 2025]
    assert got[0].carried_out == 300
    assert (got[1].carried_in, got[1].taxable) == (300, 700)


def _paid(
    day: date, currency: Currency, gross: float, withheld: float, issuer: Issuer
) -> tax.Dividend:
    here, there = tax.dividend_rates(currency, gross, withheld, 0.25, issuer)
    return tax.Dividend(day, gross, withheld, here, issuer, foreign_rate=there)


def test_a_years_loss_returns_the_israeli_tax_of_its_dividends_as_settle_does() -> None:
    """A loss of 1,000 on an Israeli share and a dividend of 400 taxed 25% in Israel: 400 set off,
    100 back; the American dividend's 400, withheld 25% there, take 400 more and return nothing;
    200 go on."""
    il = _paid(date(2025, 4, 1), "ILS", 400, 100, IL)
    us = _paid(date(2025, 5, 1), "USD", 400, 100, US)
    (y,) = tax.years([(date(2025, 6, 1), -1000.0, False)], [il, us], [], None, 0.25, 0.25, 2025)
    paid = [Paid(400, 0.25), Paid(400, 0.0, abroad=True)]
    expected = settle(YearResults(losses=-1000), 0, paid, 0.25)
    assert (y.against_dividends, y.refund, y.carried_out) == (
        expected.against_dividends,
        expected.refund,
        expected.carried,
    )
    assert (y.against_dividends, y.refund, y.carried_out) == (800, 100, 200)
    assert (y.dividends, y.withheld) == (800, 200)


def test_a_loss_abroad_is_spent_on_the_dividends_abroad_before_an_israeli_gain() -> None:
    """RM0's first example: 10,000 lost on an American share, 10,000 gained on an Israeli one, an
    American dividend of 4,000: 1,000 of tax by the law, none by the lenient rules."""
    day = date(2025, 6, 1)
    pieces = [(day, -10_000.0, True), (day, 10_000.0, False)]
    us = _paid(day, "USD", 4_000, 1_000, US)
    (law,) = tax.years(pieces, [us], [], None, 0.25, 0.25, 2025)
    assert (law.net, law.against_dividends, law.taxable, law.tax) == (0, 4_000, 4_000, 1_000)
    pool = LossRules(foreign_first=False, funds=True)
    (lenient,) = tax.years(pieces, [us], [], None, 0.25, 0.25, 2025, pool)
    assert (lenient.against_dividends, lenient.tax) == (0, 0)


def test_an_israeli_funds_payout_returns_no_tax() -> None:
    fund = _paid(date(2025, 4, 1), "ILS", 5_000, 1_250, Issuer("fund", "IL"))
    (y,) = tax.years([(date(2025, 6, 1), -5_000.0, False)], [fund], [], None, 0.25, 0.25, 2025)
    assert (y.refund, y.carried_out) == (0, 5_000)


def test_without_a_carry_no_earlier_loss_enters_a_year() -> None:
    pieces = [(date(2024, 3, 1), -500.0, False), (date(2025, 3, 1), 1000.0, False)]
    got = tax.years(pieces, [], [], (300.0, 2024), 0.25, 0.25, 2025, LossRules(carry=False))
    assert [(y.carried_in, y.taxable, y.carried_out) for y in got] == [(0, 0, 0), (0, 1000, 0)]


def test_whose_a_dividends_tax_is_goes_by_its_issuer() -> None:
    """In dollars from an Israeli company the tax withheld is Israel's; from abroad it is not."""
    assert tax.dividend_rates("ILS", 100, 25, 0.25, IL) == (0.25, 0)
    assert tax.dividend_rates("USD", 100, 25, 0.25, IL) == (0.25, 0)
    assert tax.dividend_rates("USD", 100, 25, 0.25, US) == (0, 0.25)
    assert tax.dividend_rates("USD", 100, 15, 0.25, US) == (pytest.approx(0.10), 0.15)
    # 30% withheld there: Israel credits no more than its own 25%.
    assert tax.dividend_rates("USD", 100, 30, 0.25, US) == (0, 0.25)
    # A foreign fund paid in shekels: a bank in Israel withheld it.
    assert tax.dividend_rates("ILS", 100, 25, 0.25, Issuer("fund", "other")) == (0.25, 0)


def test_the_tax_paid_rows_are_summed_by_year() -> None:
    got = tax.years(
        [], [], [(date(2025, 1, 5), 50.0), (date(2025, 12, 5), -20.0)], None, 0.25, 0.25, 2025
    )
    assert got[0].tax_paid == 30


def test_israels_part_is_owed_where_no_israeli_tax_was_withheld() -> None:
    """RM11 and ADR 0250: 1,000 from abroad with 15% withheld there owe 10% here. A loss of 200
    leaves 800, whose 200 of tax are credited all 150: 50 to pay. By its part, 10% of the 800.
    Interest of 200 with 10% withheld owes 15% more."""
    day = date(2025, 4, 1)
    d = replace(_paid(day, "USD", 1_000, 150, US), owed=True)
    cash = tax.Interest(day, 200, 20, 0.15)
    sold = [(day, -200.0, True)]
    part = LossRules(pro_rata_credit=True)
    (y,) = tax.years(sold, [d], [], None, 0.25, 0.25, 2025, interest=[cash])
    assert (y.against_dividends, y.spared, y.refund) == (200, (200,), 0)
    assert (y.interest, y.owed) == (200, pytest.approx(50 + 30))
    assert y.due == pytest.approx(80)
    assert y.capital == 800 + 200
    (y,) = tax.years(sold, [d], [], None, 0.25, 0.25, 2025, part)
    assert (y.owed, y.foreign_left) == (pytest.approx(80), 0)
    # An account that withholds paid it there: the same loss brings its 50 back.
    held = replace(d, owed=False)
    (y,) = tax.years(sold, [held], [], None, 0.25, 0.25, 2025)
    assert (y.refund, y.owed, y.due) == (pytest.approx(50), 0, pytest.approx(-50))
    (y,) = tax.years(sold, [held], [], None, 0.25, 0.25, 2025, part)
    assert (y.refund, y.owed, y.due) == (pytest.approx(20), 0, pytest.approx(-20))
    # A loss of 700 leaves 300, whose 75 of tax take half of the 150: 75 are for later years.
    (y,) = tax.years([(day, -700.0, True)], [d], [], None, 0.25, 0.25, 2025)
    assert (y.owed, y.foreign_left) == (pytest.approx(0), pytest.approx(75))
    # A rule that sets no loss against dividends leaves all of it to pay.
    (y,) = tax.years(sold, [d], [], None, 0.25, 0.25, 2025, LossRules(dividends=False))
    assert (y.refund, y.owed, y.spared) == (0, pytest.approx(100), (0,))
    (y,) = tax.years(sold, [d], [], None, 0.25, 0.25, 2025, LossRules(set_off=False))
    assert (y.owed, y.spared) == (pytest.approx(100), (0,))


@given(
    pieces=st.lists(st.tuples(st.floats(-5_000, 5_000), st.booleans()), max_size=5),
    paid=st.lists(
        st.tuples(st.floats(1, 3_000), st.floats(0, 0.25), st.booleans(), st.booleans()),
        max_size=5,
    ),
    interest=st.lists(st.tuples(st.floats(1, 3_000), st.floats(0, 0.25)), max_size=3),
    rules=st.sampled_from([LAW, LossRules(dividends=False), LossRules(foreign_first=False)]),
)
def test_a_tax_not_withheld_is_the_only_difference(
    pieces: list[tuple[float, bool]],
    paid: list[tuple[float, float, bool, bool]],
    interest: list[tuple[float, float]],
    rules: LossRules,
) -> None:
    """Whoever collects it, a year costs the same: what an account did not withhold is added to
    what is due, dividend by dividend, and the losses take the same off both."""
    day = date(2025, 4, 1)
    sold = [(day, v, abroad) for v, abroad in pieces]
    dividends = [
        tax.Dividend(
            day, gross, 0.0, rate, US if abroad else IL, 0, "", owed, 0.25 - rate if abroad else 0.0
        )
        for gross, rate, abroad, owed in paid
    ]
    cash = [tax.Interest(day, gross, 0.0, rate) for gross, rate in interest]

    def due(rows: list[tax.Dividend], of: list[tax.Interest]) -> float:
        got = tax.years(
            [*sold, (day, 0.0, False)], rows, [], None, 0.25, 0.25, 2025, rules, interest=of
        )
        assert got[0].refund >= 0
        assert got[0].owed >= -1e-9
        assert sum(got[0].spared) <= -sum(min(v, 0.0) for v, _ in pieces) + 1e-6
        return got[0].due

    collected = [replace(d, owed=False) for d in dividends]
    left = sum(d.gross * d.israeli_rate for d in dividends if d.owed)
    left += sum(i.gross * i.israeli_rate for i in cash)
    assert due(dividends, cash) == pytest.approx(due(collected, []) + left, abs=1e-6)


def _plan_rules(ix: tax.Indexes, today: date, rules: LossRules = LAW) -> alloc.Rules:
    """A plan's rules at 25%, in a year with nothing else."""
    year = tax.Taxed([], [], [], None, 0.25, 0.25, rules)

    def added(pieces: Sequence[alloc.SoldPiece]) -> float:
        return year.added(today.year, [(today, v, False) for _, v in pieces]).tax

    return alloc.Rules(0, 1, ix, added, rules.set_off)


def test_the_plans_sale_tax_equals_the_years_engine_on_the_same_sale_appended() -> None:
    """One path: the plan's sale of 60 units today and the ledger with that sale appended give
    the same taxable shekels (the CPI's index included)."""
    today = date(2026, 6, 1)
    txns = [
        _t(date(2024, 1, 2), "buy", symbol="A", units=50, amount=250),
        _t(date(2025, 1, 2), "buy", symbol="A", units=50, amount=750),
    ]
    cpi = MacroSeries(
        np.array([day_number(date(2023, 11, 1)), day_number(date(2026, 4, 1))]),
        np.array([100.0, 108.0]),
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
        _plan_rules(ix, today),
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
        ((s.day, tax.taxable_ils(s, ix), False) for s in sold), [], [], None, 0.25, 0.25, 2026
    )
    assert sale.taxable == pytest.approx(year.net)
    assert p.tax == pytest.approx(year.tax)


def test_dividends_received_are_summed_by_month_in_shekels() -> None:
    txns = [
        _t(date(2025, 3, 3), "dividend", symbol="A", amount=100, tax=25),
        _t(date(2025, 3, 20), "dividend", "USD", symbol="US", amount=10, tax=2.5),
        _t(date(2025, 4, 1), "dividend", symbol="A", amount=50),
        _t(date(2025, 4, 30), "interest", "USD", amount=10, tax=1),
        _t(date(2025, 5, 30), "interest", amount=30),
    ]
    months, missing = income.received(txns, lambda _: 4.0)
    assert missing == 0
    assert [(m.month, m.gross, m.withheld, m.net, m.interest) for m in months] == [
        ("2025-03", 140, 35, 105, 0),
        ("2025-04", 50, 0, 50, 36),
        ("2025-05", 0, 0, 0, 30),
    ]
    assert income.received(txns, lambda _: None)[1] == 2


def test_an_expected_dividend_is_its_amount_a_share_times_the_units_held() -> None:
    announced = [
        income.Announced("US", date(2026, 7, 1), date(2026, 7, 15), 0.5),
        income.Announced("GONE", date(2026, 7, 2), None, 1.0),
    ]
    (e,) = income.expected(announced, {"US": 40}, {"US": "USD"}, 3.7)
    assert (e.symbol, e.units, e.amount, e.amount_ils) == ("US", 40, 20, pytest.approx(74))
    assert e.day == date(2026, 7, 1)


def test_the_plan_taxes_every_gain_whole_when_losses_do_not_count() -> None:
    """Two lots, one at a gain and one at a loss, sold together: 50 x (10 - 5) - 50 x (15 - 10)."""
    today = date(2026, 6, 1)
    txns = [
        _t(date(2024, 1, 2), "buy", symbol="A", units=50, amount=250),
        _t(date(2025, 1, 2), "buy", symbol="A", units=50, amount=750),
    ]
    lots = book.run(txns, lambda _: 1.0).holdings
    groups = alloc.groups_of("A", ("stock", None), (("ILS", 1.0),), "T")
    cash = alloc.groups_of(alloc.CASH, None, (("ILS", 1.0),), "T")
    held = [
        alloc.Position(1, "A", "ILS", 1000.0, groups, 100, 10.0, tradable=True),
        alloc.Position(1, None, "ILS", 0.0, cash, tradable=True),
    ]

    def taxed(set_off: bool) -> float:
        rules = _plan_rules(NOMINAL, today, LossRules(set_off=set_off))
        got = alloc.plan(
            held, "holding", {alloc.CASH: 1.0}, "with_sales", 0.0, 1, {1: alloc.Terms()}, lots,
            rules, 1.0, today, {1: "T"}, lambda _: ("stock", None), lambda _: None,
        )  # fmt: skip
        return got.tax

    assert taxed(True) == 0
    assert taxed(False) == pytest.approx(0.25 * 250)
