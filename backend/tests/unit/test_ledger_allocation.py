"""XY14 (ADR 0194): the real portfolio's positions, groups and rebalancing plan, against hand
portfolios, ``capital_gains`` and invariants on random portfolios."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger import allocation as alloc
from app.ledger import book
from app.ledger import performance as perf
from app.ledger.book import Currency, Kind, Txn, normalize
from app.ledger.tax import Indexes, Taxed
from app.macro.series import MacroSeries
from app.planner.capital_gains import taxable
from app.planner.deposits import day_number

TODAY = date(2026, 6, 1)
NAMES = {1: "Taxable", 2: "Exempt", 3: "Fund", 4: "Other"}


def _kind(_: str) -> tuple[str | None, str | None]:
    return ("stock", "Information Technology")


def _pos(
    account: int,
    symbol: str,
    units: float,
    price: float,
    currency: Currency = "ILS",
    rate: float = 1.0,
    *,
    kind: tuple[str | None, str | None] = ("stock", "Information Technology"),
) -> alloc.Position:
    value = units * price * (rate if currency == "USD" else 1.0)
    groups = alloc.groups_of(symbol, kind, ((currency, 1.0),), NAMES[account])
    return alloc.Position(account, symbol, currency, value, groups, units, price, tradable=True)


def _cash(account: int, amount: float, currency: Currency = "ILS", rate: float = 1.0):  # noqa: ANN202
    groups = alloc.groups_of(alloc.CASH, None, ((currency, 1.0),), NAMES[account])
    value = amount * (rate if currency == "USD" else 1.0)
    return alloc.Position(account, None, currency, value, groups, tradable=True)


def _lots(account: int, symbol: str, *lots: tuple[int, float, float]) -> book.Holding:
    """Lots of (days before today, units, cost)."""
    return book.Holding(
        account,
        symbol,
        "ILS",
        [book.Lot(TODAY - timedelta(days=d), u, c, c) for d, u, c in lots],
    )


NOMINAL = Indexes(lambda _: 1.0, None, "nominal")


def _rules(
    min_trade: float = 0.0,
    max_fee_share: float = 1.0,
    indexes: Indexes = NOMINAL,
    earlier: float = 0.0,
) -> alloc.Rules:
    """The rules at 25%, in a year that already realized ``earlier``."""
    year = Taxed([(TODAY, earlier, False)], [], [], None, 0.25, 0.25)

    def added(pieces: Sequence[alloc.SoldPiece]) -> float:
        return year.added(TODAY.year, [(TODAY, v, False) for _, v in pieces]).tax

    return alloc.Rules(min_trade, max_fee_share, indexes, added)


RULES = _rules()


def _plan(
    held: list[alloc.Position],
    targets: dict[str, float],
    *,
    mode: alloc.Mode = "with_sales",
    dimension: alloc.Dimension = "holding",
    new_money: float = 0.0,
    account: int | None = 1,
    terms: dict[int, alloc.Terms] | None = None,
    lots: dict[tuple[int, str], book.Holding] | None = None,
    rules: alloc.Rules = RULES,
    rate: float = 1.0,
    quote: alloc.Quote = lambda _: None,
) -> alloc.Plan:
    return alloc.plan(
        held,
        dimension,
        targets,
        mode,
        new_money,
        account,
        terms or {},
        lots or {},
        rules,
        rate,
        TODAY,
        NAMES,
        _kind,
        quote,
    )


def _after(p: alloc.Plan) -> dict[str, alloc.Group]:
    return {g.name: g for g in p.after}


def test_with_sales_every_holding_ends_within_one_unit_of_its_target() -> None:
    """2,000 in all: A 1,000 (10 each) is to be 20%, B 500 (70 each) and C 500 (25 each) 40%
    each. A sells 60 units; B buys 4 (280 of 300) and C 12 (300): each within one unit."""
    held = [_pos(1, "A", 100, 10), _pos(1, "B", 500 / 70, 70), _pos(1, "C", 20, 25)]
    targets = {"A": 0.2, "B": 0.4, "C": 0.4}
    p = _plan(held, targets)
    after = _after(p)
    total = sum(x.value for x in held)
    for name, price in {"A": 10, "B": 70, "C": 25}.items():
        assert abs(after[name].value - targets[name] * total) <= price + 1e-9, name
    trades = {(t.symbol, t.side): t.units for t in p.trades}
    assert trades == {("A", "sell"): 60, ("B", "buy"): 4, ("C", "buy"): 12}
    assert all(float(t.units).is_integer() for t in p.trades)


def test_new_money_only_never_sells_and_pays_no_tax() -> None:
    held = [_pos(1, "A", 100, 10), _pos(1, "B", 10, 10)]
    p = _plan(held, {"A": 0.5, "B": 0.5}, mode="new_money", new_money=1000)
    assert not [t for t in p.trades if t.side == "sell"]
    assert p.tax == 0
    bought = {t.symbol: t.units for t in p.trades}
    assert bought == {"A": 5, "B": 95}  # 1,050 each of 2,100
    assert sum(t.gross for t in p.trades) <= 1000


def test_a_sales_tax_is_capital_gains_on_its_first_in_first_out_lots() -> None:
    """60 of 100 units sold at 10 from two lots (50 for 250, 50 for 750): 50 of the first lot
    (cost 250) and 10 of the second (150); proceeds 600, a taxable 200 and a tax of 50."""
    held = [_pos(1, "A", 100, 10), _cash(1, 0)]
    lots = {(1, "A"): _lots(1, "A", (400, 50, 250), (300, 50, 750))}
    p = _plan(held, {"A": 0.4, alloc.CASH: 0.6}, lots=lots)
    (sale,) = p.trades
    assert sale.units == 60
    expected = taxable(np.array([600.0]), np.array([400.0]), np.array([400.0]))[0]
    assert sale.taxable == pytest.approx(expected) == pytest.approx(200)
    assert sale.tax == pytest.approx(50)
    assert p.tax_by_account == {1: pytest.approx(50)}


def test_by_the_law_a_shekel_lot_is_indexed_by_the_cpi() -> None:
    """The CPI up 10% since the buy: the indexed cost is 330 of 300, the taxable 270."""
    held = [_pos(1, "A", 100, 10)]
    lots = {(1, "A"): _lots(1, "A", (400, 100, 500))}
    buy, sale = day_number(TODAY - timedelta(days=400)), day_number(TODAY)
    # Two months before each day: published by then, whatever the day of the month.
    cpi = MacroSeries(np.array([buy - 62, sale - 62]), np.array([100.0, 110.0]))
    rules = _rules(indexes=Indexes(lambda _: 1.0, cpi, "law"))
    p = _plan([*held, _cash(1, 0)], {"A": 0.4, alloc.CASH: 0.6}, lots=lots, rules=rules)
    (sale_trade,) = p.trades
    assert sale_trade.taxable == pytest.approx(600 - 330)


def test_a_loss_pays_no_tax_and_nets_against_the_accounts_gains() -> None:
    held = [_pos(1, "A", 100, 10), _pos(1, "B", 100, 10), _cash(1, 0)]
    lots = {
        (1, "A"): _lots(1, "A", (100, 100, 2000)),  # a loss of 10 a unit
        (1, "B"): _lots(1, "B", (100, 100, 500)),  # a gain of 5 a unit
    }
    p = _plan(held, {"A": 0.25, "B": 0.25, alloc.CASH: 0.5}, lots=lots)
    sales = {t.symbol: t for t in p.trades}
    assert sales["A"].taxable == pytest.approx(-500)
    assert sales["B"].taxable == pytest.approx(250)
    assert sales["A"].tax + sales["B"].tax == 0
    assert p.tax_by_account[1] == 0  # -500 + 250 < 0


def test_a_sales_tax_counts_what_the_year_already_realized() -> None:
    """A gain of 250 after a loss of 200 in the year owes 25% of 50; after a gain, all of it. A
    loss after a gain of 1,000 saves its 25%, and the saving is never cash to spend."""
    held = [_pos(1, "A", 100, 10), _cash(1, 0)]
    gain, loss = ({(1, "A"): _lots(1, "A", (100, 100, cost))} for cost in (500, 2000))

    def sold(lots: dict[tuple[int, str], book.Holding], earlier: float) -> alloc.Plan:
        targets = {"A": 0.5, alloc.CASH: 0.5}
        return _plan(held, targets, lots=lots, rules=_rules(earlier=earlier))

    assert sold(gain, -200).tax == pytest.approx(0.25 * 50)
    assert sold(gain, 700).tax == pytest.approx(0.25 * 250)
    saved = sold(loss, 1000)
    assert saved.tax == pytest.approx(-0.25 * 500)
    assert _after(saved)[alloc.CASH].value == pytest.approx(500)


def test_an_exempt_account_sells_first_and_pays_no_tax() -> None:
    held = [_pos(1, "A", 100, 10), _pos(2, "A", 100, 10), _cash(1, 0)]
    lots = {(1, "A"): _lots(1, "A", (100, 100, 100)), (2, "A"): _lots(2, "A", (100, 100, 100))}
    terms = {2: alloc.Terms(exempt=True)}
    p = _plan(held, {"A": 0.75, alloc.CASH: 0.25}, lots=lots, terms=terms)
    (sale,) = p.trades
    assert (sale.account_id, sale.units) == (2, 50)
    assert sale.tax == 0
    assert p.tax == 0


def test_a_loss_sells_before_a_gain_across_two_taxable_accounts() -> None:
    held = [_pos(1, "A", 100, 10), _pos(4, "A", 100, 10), _cash(1, 0)]
    lots = {(1, "A"): _lots(1, "A", (100, 100, 100)), (4, "A"): _lots(4, "A", (100, 100, 3000))}
    p = _plan(held, {"A": 0.75, alloc.CASH: 0.25}, lots=lots)
    (sale,) = p.trades
    assert sale.account_id == 4


def test_a_fund_never_trades_and_the_brokerage_moves_around_it() -> None:
    """A fund holds 1,000 of A (fixed); the brokerage 1,000 of B. A 50% target on each is met
    as it is; 75% of B moves the brokerage's cash into B and leaves the fund alone."""
    fund = alloc.Position(
        3, "A", "ILS", 1000.0, alloc.groups_of("A", _kind("A"), (("ILS", 1.0),), "Fund")
    )
    held = [fund, _pos(1, "B", 50, 10), _cash(1, 500)]
    p = _plan(held, {"A": 0.25, "B": 0.75})
    assert all(t.symbol == "B" for t in p.trades)
    assert _after(p)["A"].value == pytest.approx(1000)
    assert p.unfilled == []


def test_a_target_nothing_tradable_can_fill_is_reported() -> None:
    fund = alloc.Position(
        3, "A", "ILS", 500.0, alloc.groups_of("A", _kind("A"), (("ILS", 1.0),), "Fund")
    )
    held = [fund, _pos(1, "B", 100, 10)]
    p = _plan(held, {"A": 0.5, "B": 0.5}, mode="new_money", new_money=1000)
    assert [g for g, _ in p.unfilled] == ["A"]


def test_a_target_on_a_symbol_not_held_buys_it_when_it_has_a_price() -> None:
    held = [_cash(1, 1000)]
    p = _plan(held, {"NEW": 1.0}, quote=lambda s: (100.0, "ILS") if s == "NEW" else None)
    assert [(t.symbol, t.units) for t in p.trades] == [("NEW", 10)]


def test_a_trade_below_the_smallest_or_too_costly_is_dropped() -> None:
    held = [_pos(1, "A", 100, 10), _cash(1, 300)]
    rules = _rules(1000.0, 0.01)
    p = _plan(held, {"A": 1.0}, rules=rules)
    assert p.trades == []
    assert [t.reason for t in p.dropped] == ["Below the smallest trade"]
    costly = _rules(0.0, 0.01)
    q = _plan(held, {"A": 1.0}, rules=costly, terms={1: alloc.Terms(fee_min=10)})
    assert [t.reason for t in q.dropped] == ["Its fee is above the largest share a trade may pay"]


def test_the_fee_is_the_minimum_or_the_percent_whichever_is_more() -> None:
    t = alloc.Terms("ILS", fee_min=15, fee_pct=0.001)
    assert t.fee(1000, "ILS", 3.5) == 15
    assert t.fee(100_000, "ILS", 3.5) == pytest.approx(100)
    assert t.fee(1000, "USD", 4.0) == pytest.approx(15 / 4)  # the minimum in dollars


def test_a_buy_with_its_fee_never_spends_more_than_the_money() -> None:
    held = [_cash(1, 1000)]
    p = _plan(
        held,
        {"A": 1.0},
        quote=lambda _: (99.0, "ILS"),
        terms={1: alloc.Terms(fee_min=5, fee_pct=0.01)},
    )
    (buy,) = p.trades
    assert buy.gross + buy.fee <= 1000
    assert (buy.units + 1) * 99 * 1.01 > 1000 or (buy.units + 1) * 99 + 5 > 1000


def test_a_dollar_buy_with_shekel_cash_is_converted() -> None:
    held = [_cash(1, 4000)]
    p = _plan(held, {"US": 1.0}, quote=lambda _: (100.0, "USD"), rate=4.0)
    (buy,) = p.trades
    assert buy.units == 10
    (conv,) = p.conversions
    assert (conv.sell, conv.buy) == ("ILS", "USD")
    assert conv.received == pytest.approx(1000)
    assert conv.amount == pytest.approx(4000)


def test_the_account_dimension_sells_nothing() -> None:
    held = [_pos(1, "A", 100, 10), _pos(4, "B", 10, 10)]
    p = _plan(held, {"Taxable": 0.5, "Other": 0.5}, dimension="account")
    assert not [t for t in p.trades if t.side == "sell"]
    assert p.warnings


def test_the_currency_dimension_moves_dollars_into_shekels() -> None:
    """3,000 of a dollar share and 1,000 of a shekel one, 50/50 by currency: the dollar share
    sells 1,000 and the shekel one buys it, through a conversion."""
    held = [_pos(1, "US", 7.5, 100, "USD", 4.0), _pos(1, "IL", 100, 10)]
    p = _plan(held, {"USD": 0.5, "ILS": 0.5}, dimension="currency", rate=4.0)
    sides = {(t.symbol, t.side) for t in p.trades}
    assert sides == {("US", "sell"), ("IL", "buy")}
    after = _after(p)
    assert after["USD"].value == pytest.approx(2000, abs=400)
    assert after["ILS"].value == pytest.approx(2000, abs=400)
    assert any(c.sell == "USD" for c in p.conversions)


# The positions of a ledger


_ids = iter(range(1, 10_000))


def _t(day: int, kind: Kind, currency: Currency = "ILS", account: int = 1, **kw: object) -> Txn:
    d = date(2026, 1, 1) + timedelta(days=day)
    return normalize(Txn(next(_ids), account, d, kind, currency, **kw))  # type: ignore[arg-type]


def test_the_positions_add_up_to_performances_last_day() -> None:
    days = [date(2026, 1, 1) + timedelta(days=k) for k in range(10)]
    x = np.full(10, 4.0)
    closes = np.linspace(10, 12, 10)
    ords = np.array([d.toordinal() for d in days])
    prices = {
        "A": perf.Prices(ords, closes, closes, "ILS"),
        "US": perf.Prices(ords, closes * 10, closes * 10, "USD"),
    }
    txns = [
        _t(0, "deposit", amount=5000),
        _t(0, "buy", symbol="A", units=100, amount=1000),
        _t(1, "deposit", "USD", amount=1000),
        _t(1, "buy", "USD", symbol="US", units=5, amount=500),
        _t(0, "balance", account=3, amount=2000),
    ]
    basket = perf.Basket((("A", 0.6),), cash=0.4)
    accounts = [perf.Account(1, "brokerage", "ILS"), perf.Account(3, "study_fund", "ILS", basket)]
    lines, _ = alloc.positions(accounts, NAMES, txns, days, prices.get, x, _kind)
    whole = perf.together((perf.values(a, txns, days, prices.get, x) for a in accounts), 10)
    value, _ = perf.in_view(whole, x, "ILS")
    assert sum(p.value for p in lines) == pytest.approx(value[-1])
    fund = [p for p in lines if p.account_id == 3]
    assert {p.symbol for p in fund} == {"A", None}
    assert not any(p.tradable for p in fund)
    groups = alloc.group_values(lines, "currency")
    assert groups["USD"] == pytest.approx((500 + 5 * closes[-1] * 10) * 4)  # cash and the share
    # By day (DH5): the same groups on the last day, and Performance's value on every one.
    for dimension in alloc.DIMENSIONS:
        got = alloc.by_day(accounts, NAMES, txns, days, prices.get, x, _kind, dimension)
        assert np.sum(list(got.values()), axis=0) == pytest.approx(value)
        last = {name: v[-1] for name, v in got.items()}
        assert last == pytest.approx(alloc.group_values(lines, dimension) | {
            name: 0 for name, v in last.items() if v == 0
        })  # fmt: skip


def test_a_dollar_share_bought_in_shekels_is_dollars_in_the_currency_dimension() -> None:
    """An Israeli bank records the buy in shekels; the exposure is the share's own currency, as
    a fund's member and the risk read it."""
    days = [date(2026, 1, 1) + timedelta(days=k) for k in range(3)]
    ords = np.array([d.toordinal() for d in days])
    us = perf.Prices(ords, np.full(3, 100.0), np.full(3, 100.0), "USD")
    txns = [_t(0, "deposit", amount=4000), _t(0, "buy", symbol="US", units=10, amount=4000)]
    accounts = [perf.Account(1, "brokerage", "ILS")]
    lines, _ = alloc.positions(accounts, NAMES, txns, days, {"US": us}.get, np.full(3, 4.0), _kind)
    assert alloc.group_values(lines, "currency") == {"USD": pytest.approx(4000)}
    x = np.full(3, 4.0)
    got = alloc.by_day(accounts, NAMES, txns, days, {"US": us}.get, x, _kind, "currency")
    assert got["USD"] == pytest.approx([4000] * 3)
    assert got["ILS"] == pytest.approx([0] * 3)


def test_the_largest_groups_are_the_ones_of_the_past_and_of_today() -> None:
    groups = {
        "gone": np.array([90.0, 90.0, 0.0]),
        "new": np.array([0.0, 0.0, 70.0]),
        "small": np.array([10.0, 10.0, 30.0]),
        "never": np.zeros(3),
    }
    # new: 0.23 + 0.7; small: 0.17 + 0.3; gone: 0.6 + 0.
    assert alloc.largest(groups) == ["new", "gone", "small"]
    assert alloc.largest({}) == []


def test_a_held_group_with_no_target_line_has_a_target_of_zero() -> None:
    held = [_pos(1, "A", 10, 10), _pos(1, "B", 10, 10)]
    rows = {g.name: g for g in alloc.table(held, "holding", {"A": 1.0})}
    assert rows["B"].target == 0
    assert rows["B"].drift == pytest.approx(0.5)
    assert rows["A"].drift_value == pytest.approx(-100)


# Invariants on random portfolios


@st.composite
def _portfolio(draw: st.DrawFn) -> tuple[list[alloc.Position], dict[str, float], float]:
    n = draw(st.integers(1, 4))
    held: list[alloc.Position] = []
    for k in range(n):
        price = draw(st.floats(1, 500))
        units = draw(st.integers(0, 300))
        held.append(_pos(draw(st.sampled_from([1, 4])), f"S{k}", units, price))
    held.append(_cash(1, draw(st.floats(0, 20_000))))
    raw = [draw(st.floats(0.01, 1)) for _ in range(n + 1)]
    names = [f"S{k}" for k in range(n)] + [alloc.CASH]
    targets = {name: w / sum(raw) for name, w in zip(names, raw, strict=True)}
    return held, targets, draw(st.floats(0, 10_000))


@given(_portfolio(), st.sampled_from(["new_money", "with_sales"]))
def test_a_plan_keeps_its_invariants(
    case: tuple[list[alloc.Position], dict[str, float], float], mode: alloc.Mode
) -> None:
    held, targets, money = case
    p = _plan(held, targets, mode=mode, new_money=money)
    units = {(x.account_id, x.symbol): x.units for x in held if x.symbol}
    cash: dict[tuple[int, str], float] = defaultdict(float)
    for x in held:
        if x.symbol is None:
            cash[(x.account_id, x.currency)] += x.value
    cash[(1, "ILS")] += money
    for t in p.trades:
        assert float(t.units).is_integer() or t.units == pytest.approx(
            units[(t.account_id, t.symbol)]
        )
        if t.side == "sell":
            assert mode == "with_sales"
            assert t.units <= units[(t.account_id, t.symbol)] + 1e-9
            cash[(t.account_id, t.currency)] += t.gross - t.fee
        else:
            cash[(t.account_id, t.currency)] -= t.gross + t.fee
    for a, tax in p.tax_by_account.items():
        cash[(a, "ILS")] -= max(tax, 0.0)
    assert math.isclose(p.tax, sum(t.tax for t in p.trades), abs_tol=1e-6)
    assert all(v >= -1e-6 for v in cash.values()), cash
    total = sum(x.value for x in held) + money
    before = {g.name: g.value for g in alloc.table(held, "holding", targets)}
    for g in p.after:
        if g.name == alloc.CASH:
            continue
        goal = targets.get(g.name, 0.0) * total
        was = before.get(g.name, 0.0)
        if was > goal:  # sold toward its target, never past it
            assert g.value >= goal - 1e-6
        else:  # bought toward its target, never past it
            assert g.value <= goal + 1e-6
    if mode == "new_money":
        assert p.tax == 0
        assert math.isclose(sum(t.gross for t in p.trades if t.side == "sell"), 0.0)


def test_the_account_dimension_buys_only_in_the_account_below_its_target() -> None:
    """Taxable and Other both hold S and are below 45%; the new money is Taxable's, so Taxable
    buys its own 790 of S (labelled Taxable) and Other, with no money, buys nothing."""
    held = [_pos(1, "S", 10, 10), _pos(4, "S", 10, 10), _pos(2, "X", 300, 10)]
    p = _plan(
        held,
        {"Taxable": 0.45, "Other": 0.45, "Exempt": 0.1},
        mode="new_money",
        dimension="account",
        new_money=1000,
        account=1,
    )
    buys = [(t.account_id, t.symbol, t.group, t.units) for t in p.trades]
    assert buys == [(1, "S", "Taxable", 79)]
    assert _after(p)["Other"].value == pytest.approx(100)


def test_new_money_never_buys_another_accounts_holding_in_the_account_dimension() -> None:
    held = [_pos(1, "A", 100, 10), _pos(4, "B", 10, 10)]
    p = _plan(
        held,
        {"Taxable": 0.5, "Other": 0.5},
        mode="new_money",
        dimension="account",
        new_money=1000,
    )
    assert not [t for t in p.trades if t.symbol == "B"]


def test_a_fund_named_cash_is_not_cash() -> None:
    days = [date(2026, 1, 1) + timedelta(days=k) for k in range(3)]
    txns = [_t(0, "deposit", amount=500), _t(0, "balance", account=3, amount=2000)]
    accounts = [perf.Account(1, "brokerage", "ILS"), perf.Account(3, "pension", "ILS")]
    lines, _ = alloc.positions(
        accounts, {**NAMES, 3: alloc.CASH}, txns, days, lambda _: None, np.ones(3), _kind
    )
    assert [p.value for p in lines if p.cash] == [500]
    assert alloc.group_values(lines, "holding")[alloc.CASH] == pytest.approx(500)


def test_the_currency_dimension_pays_a_dollar_buy_from_the_sales_not_the_dollar_cash() -> None:
    """100k of a shekel share, 20k of a dollar one and $10,000 (40k) of cash, 50/50 by currency:
    the shekel share sells 20k and the dollar buy is paid from it, converted, so the dollar side
    reaches 80k instead of staying at 60k."""
    held = [_pos(1, "IL", 100, 1000), _pos(1, "US", 50, 100, "USD", 4.0), _cash(1, 10000, "USD", 4)]
    p = _plan(held, {"USD": 0.5, "ILS": 0.5}, dimension="currency", rate=4.0)
    assert any(c.sell == "ILS" and c.buy == "USD" for c in p.conversions)
    assert _after(p)["USD"].value == pytest.approx(80_000, abs=1500)


@pytest.mark.parametrize("dimension", ["holding", "currency"])
def test_with_no_tax_withheld_it_stays_in_cash_and_buys_nothing(dimension: alloc.Dimension) -> None:
    """RM11's review: a broker abroad withholds nothing, yet the plan took the tax out at the sale
    and changed dollars to shekels for it. Half of 100 A at $10, bought at $5, is sold at 4 shekels
    a dollar: a gain of 1,000 and a tax of 250."""
    dollars = Indexes(lambda _: 4.0, None, "nominal")
    lot = book.Lot(TODAY - timedelta(days=400), 100, 500, 2000)
    lots = {(1, "A"): book.Holding(1, "A", "USD", [lot])}
    held = [_pos(1, "A", 100, 10, "USD", 4.0), _pos(1, "B", 4, 25)]
    of = {"holding": ("A", "B"), "currency": ("USD", "ILS")}[dimension]
    targets = dict(zip(of, (1999 / 4100, 2101 / 4100), strict=True))

    def plan(withholds: bool) -> alloc.Plan:
        return _plan(
            held,
            targets,
            dimension=dimension,
            lots=lots,
            rules=_rules(indexes=dollars),
            terms={1: alloc.Terms(withholds=withholds)},
            rate=4.0,
        )

    there, here = plan(withholds=False), plan(withholds=True)
    assert there.tax == here.tax == pytest.approx(250)
    # Both buy B with the 2,000 of the sale less its tax.
    assert [t.units for t in there.trades] == [t.units for t in here.trades] == [50, 70]
    assert [c.amount for c in there.conversions] == pytest.approx([1750 / 4])
    assert sum(c.amount for c in here.conversions) == pytest.approx(2000 / 4)
    [said] = there.warnings
    assert said.startswith("Taxable: no tax is withheld there, so ₪250.00 of its sales stays in ca")
    assert here.warnings == []
    assert sum(g.value for g in there.after) == pytest.approx(sum(p.value for p in held))
