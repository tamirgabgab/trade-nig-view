"""RM1 (ADR 0218): the tax a sale adds to its year against a scalar golden model and against the
ledger with that sale really written, the surtax's vectors, and the units a net amount takes."""

from __future__ import annotations

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.data.issuers import Issuer
from app.ledger import book, tax
from app.ledger.allocation import Terms
from app.ledger.book import Holding, Kind, Lot, Txn, normalize
from app.ledger.sale import Sale, Seller, units_for
from app.planner.capital_gains import LAW, LossRules

DAY = date(2026, 6, 1)
NOMINAL = tax.Indexes(lambda _: 1.0, None, "nominal")
#: The surtax's threshold of 2025 to 2027 (the Tax Authority's 2026 booklet).
H = 721_560.0
IL = Issuer("share", "IL")


def _year(
    *realized: float,
    dividends: float = 0.0,
    carried: float = 0.0,
    income: float | None = None,
    rules: LossRules = LAW,
) -> tax.Taxed:
    """2026 with pieces of ``realized`` shekels, Israeli dividends taxed at 25% and a loss from
    before."""
    paid = [tax.Dividend(DAY, dividends, 0.25 * dividends, 0.25, IL)] if dividends else []
    return tax.Taxed(
        [(DAY, v, False) for v in realized],
        paid,
        [],
        (carried, 2026) if carried else None,
        0.25,
        0.25,
        rules,
        [] if income is None else [tax.Income(income, 2026)],
    )


def _golden(realized: list[float], dividends: float, carried: float, income: float | None) -> float:
    """The year's tax by hand, all of it Israeli: the net less the carried loss at 25%, less 25%
    of the dividends a loss of the year is set against, and the surtax."""
    gains = losses = 0.0
    for v in realized:
        if v > 0:
            gains += v
        else:
            losses -= v
    net = gains - losses
    taxable = net - carried if net > carried else 0.0
    against = 0.0
    if net < 0:
        against = -net if -net < dividends else dividends
    owed = 0.25 * taxable - 0.25 * against
    if income is None:
        return owed
    capital = taxable + dividends - against
    for total, rate in ((income + capital - H, 0.03), (H - income, 0.0), (capital - H, 0.02)):
        if total > 0:
            owed += rate * total
    if income > H:
        owed -= 0.03 * (income - H)
    return owed


amounts = st.floats(-900_000, 900_000)


@given(
    st.lists(amounts, max_size=4),
    st.lists(amounts, min_size=1, max_size=3),
    st.floats(0, 100_000),
    st.floats(0, 300_000),
    st.none() | st.floats(0, 2_000_000),
)
def test_a_sales_tax_is_the_year_with_it_less_the_year_without_it(
    realized: list[float],
    sold: list[float],
    dividends: float,
    carried: float,
    income: float | None,
) -> None:
    got = _year(*realized, dividends=dividends, carried=carried, income=income).added(
        2026, [(DAY, v, False) for v in sold]
    )
    want = _golden([*realized, *sold], dividends, carried, income) - _golden(
        realized, dividends, carried, income
    )
    assert got.tax == pytest.approx(want, abs=1e-6)
    parts = got.gains + got.dividends + (got.surtax or 0.0)
    assert parts == pytest.approx(got.tax, abs=1e-6)
    # One more shekel of proceeds never costs more than a shekel.
    assert got.tax <= 0.30 * sum(max(v, 0.0) for v in sold) + 1e-6


@pytest.mark.parametrize(
    ("income", "capital", "want"),
    [
        (0, 700_000, 0),  # both under the threshold
        (700_000, 21_560, 0),  # exactly at it
        (700_000, 121_560, 3_000),  # 100,000 above it, the capital itself far below: no 2%
        (900_000, 100_000, 3_000),  # the work is above it alone: all the capital at 3%
        (0, 821_560, 5_000),  # the capital itself 100,000 above it: 3% and 2%
        (900_000, 821_560, 26_646.8),  # 3% of all of it and 2% of the 100,000
    ],
)
def test_the_surtax_is_the_booklets(income: float, capital: float, want: float) -> None:
    assert tax.surtax(income, capital, 2026) == pytest.approx(want)


def test_a_loss_that_returned_dividend_tax_is_eaten_by_a_later_gain() -> None:
    """A loss of 1,000 returned 25% of 600 of dividends (150) and handed on 400. A gain of 1,000
    leaves nothing to return: it owes no gains tax but costs those 150."""
    got = _year(-1000, dividends=600).added(2026, [(DAY, 1000, False)])
    assert (got.tax, got.gains, got.dividends) == pytest.approx((150, 0, 150))
    assert got.carried_out == 0


def test_january_starts_from_the_loss_this_year_hands_on() -> None:
    year = _year(-1000)
    january = year.added(2027, [(date(2027, 1, 1), 1500, False)])
    assert january.tax == pytest.approx(0.25 * 500)
    assert january.carried_out == 0
    # This year's loss does not reach January when Settings > Tax carries none.
    strict = _year(-1000, rules=LossRules(carry=False))
    assert strict.added(2027, [(date(2027, 1, 1), 1500, False)]).tax == pytest.approx(375)


def test_no_surtax_before_the_year_the_income_was_typed_for() -> None:
    base = tax.Taxed(
        [(date(2025, 3, 1), 900_000, False)], [], [], None, 0.25, 0.25, LAW, [tax.Income(0, 2026)]
    )
    (past, now) = base.years(2026)
    assert (past.surtax, now.surtax) == (None, 0)


def test_each_year_is_counted_with_the_last_income_typed_up_to_it() -> None:
    """TX5: 2023 typed, 2025 typed as none, 2026 typed; each year's gain is 100,000. A year with no
    row takes the one before it, 0 is an income of nothing, and the order typed in is nothing."""
    years = range(2022, 2029)
    incomes = [tax.Income(900_000, 2026), tax.Income(800_000, 2023), tax.Income(0, 2025)]
    used = {2022: None, 2023: 800_000, 2024: 800_000, 2025: 0, 2026: 900_000, 2027: 900_000}
    used[2028] = 900_000
    sold = [(date(y, 3, 1), 100_000.0, False) for y in years]
    got = tax.Taxed(sold, [], [], None, 0.25, 0.25, LAW, incomes).years(2028)
    assert [(y.year, y.surtax) for y in got] == [
        (y, None if x is None else tax.surtax(x, 100_000, y)) for y, x in used.items()
    ]
    assert [y.surtax for y in got] == [
        None,
        *(pytest.approx(x) for x in (3_000, 3_000, 0, 3_000, 3_000, 3_000)),
    ]


@given(
    gross=st.lists(st.floats(0.01, 9_999.99).map(lambda v: round(v, 2)), min_size=2, max_size=8),
    rates=st.lists(st.sampled_from([0.0, 0.1, 0.15, 0.25]), min_size=8, max_size=8),
)
def test_a_loss_that_used_every_dividend_leaves_nothing_for_the_surtax(
    gross: list[float], rates: list[float]
) -> None:
    """The dividends are added in two orders, so what is left may round to just below 0: it once
    was a negative capital, refused by the surtax."""
    issuer = Issuer("share", "US")
    paid = [tax.Dividend(DAY, g, 0, r, issuer) for g, r in zip(gross, rates, strict=False)]
    base = tax.Taxed(
        [(DAY, -1e6, True)], paid, [], None, 0.25, 0.25, LAW, [tax.Income(400_000, 2026)]
    )
    (year,) = base.years(2026)
    assert year.surtax == 0


_ids = iter(range(1, 10_000))


def _t(day: date, kind: Kind, symbol: str, units: float, amount: float, fee: float = 0) -> Txn:
    return normalize(
        Txn(next(_ids), 1, day, kind, "ILS", symbol=symbol, units=units, amount=amount, fee=fee)
    )


@pytest.mark.parametrize("rules", [LAW, LossRules(carry=False), LossRules(set_off=False)])
@pytest.mark.parametrize(("units", "price"), [(30, 40.0), (70, 40.0), (70, 5.0), (100, 12.0)])
@pytest.mark.parametrize("income", [None, 700_000.0])
def test_the_simulated_tax_is_what_the_years_tax_moves_by_when_the_sale_is_written(
    rules: LossRules, units: float, price: float, income: float | None
) -> None:
    """The oracle: the same sale added to the ledger moves the year by exactly that much."""
    txns = [
        _t(date(2025, 1, 2), "buy", "A", 50, 500),
        _t(date(2025, 5, 2), "buy", "A", 50, 1000),
        _t(date(2025, 1, 2), "buy", "B", 10, 1000),
        _t(date(2026, 2, 2), "sell", "B", 10, 700),
    ]

    def year(rows: list[Txn]) -> tuple[tax.Taxed, book.Book]:
        ran = book.run(rows, lambda _: 1.0)
        pieces = [(p.day, tax.taxable_ils(p, NOMINAL), False) for p in ran.sold]
        typed = [] if income is None else [tax.Income(income, 2026)]
        return tax.Taxed(pieces, [], [], (100.0, 2025), 0.25, 0.25, rules, typed), ran

    base, ran = year(txns)
    seller = Seller(ran.holdings[(1, "A")], Terms(fee_min=5, fee_pct=0.001), NOMINAL, DAY, 1.0)
    sale = seller.sell(units, price)
    added = base.added(2026, [(DAY, v, False) for _, v in sale.pieces])
    written = [*txns, _t(DAY, "sell", "A", units, sale.gross, sale.fee)]
    before, after = (year(rows)[0].years(2026)[-1] for rows in (txns, written))
    assert added.tax == pytest.approx(after.due - before.due)
    assert added.carried_out == pytest.approx(after.carried_out)
    # The holding itself is as it was.
    assert ran.holdings[(1, "A")].units == 100


@given(
    st.lists(st.tuples(st.integers(1, 40), st.floats(0, 200)), min_size=1, max_size=3),
    st.floats(1, 100),
    st.floats(1, 5000),
    st.floats(-3000, 3000),
    st.floats(0, 30),
)
def test_the_units_for_a_net_are_the_fewest_that_reach_it(
    lots: list[tuple[int, float]], price: float, wanted: float, earlier: float, fee: float
) -> None:
    """Against trying every whole number of units from 1."""
    held = Holding(1, "A", "ILS", [Lot(date(2025, 1, 2), n, n * c, n * c) for n, c in lots])
    base = _year(earlier)
    seller = Seller(held, Terms(fee_min=fee, fee_pct=0.002), NOMINAL, DAY, 1.0)

    def net(units: float) -> float:
        sale = seller.sell(units, price)
        return sale.net(base.added(2026, [(DAY, v, False) for _, v in sale.pieces]).tax)

    total = int(held.units)
    want = next((n for n in range(1, total + 1) if net(n) >= wanted), None)
    assert units_for(wanted, held.units, seller.step, net) == want


def test_a_coin_and_a_fraction_sell_in_parts_and_a_share_whole() -> None:
    def step(units: float, whole: bool) -> float:
        held = Holding(1, "A", "ILS", [Lot(DAY, units, 1, 1)])
        return Seller(held, Terms(), NOMINAL, DAY, 1.0, whole).step

    assert (step(3, True), step(2.5, True), step(3, False)) == (1, 1e-4, 1e-4)
    # The last step is what is left of the holding, never more than it.
    assert units_for(9.99, 2.50003, 1e-4, lambda n: 4 * n) == pytest.approx(2.4975)
    assert units_for(10.0001, 2.50003, 1e-4, lambda n: 4 * n) == 2.50003


def test_a_dollar_sale_nets_in_shekels_and_a_saving_is_not_cash() -> None:
    held = Holding(1, "US", "USD", [Lot(date(2025, 1, 2), 10, 1000, 3600)])
    sale = Seller(held, Terms(fee_min=4), tax.Indexes(lambda _: 4.0, None, "nominal"), DAY, 4.0)
    got: Sale = sale.sell(5, 120)
    assert (got.gross, got.gross_ils, got.fee_ils) == pytest.approx((600, 2400, 4))
    assert got.net(100) == pytest.approx(2296)
    assert got.net(-100) == pytest.approx(2396)
    assert got.unknown == 0
