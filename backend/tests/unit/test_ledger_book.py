"""XY12 (ADR 0190): the ledger's lots against a scalar first-in-first-out model, its cost against
the Planner's ``first_in``, its cash, and the shekel cost at each buy day's rate."""

from __future__ import annotations

import random
from datetime import date, timedelta

import numpy as np
import pytest

from app.ledger.book import (
    LedgerError,
    OversoldError,
    Txn,
    cash_moves,
    normalize,
    run,
)
from app.macro.series import MacroSeries
from app.planner.capital_gains import first_in
from app.planner.data import FxSeries, rate_on
from app.planner.deposits import day_number

D0 = date(2026, 1, 5)


def _no_rate(_: date) -> float | None:
    return None


def t(n: int, kind: str, day: int = 0, **kw: object) -> Txn:
    fields: dict[str, object] = {"currency": "USD", "symbol": "AAA"} | kw
    return normalize(Txn(n, 1, D0 + timedelta(days=day), kind, **fields))  # pyright: ignore[reportArgumentType]


def scalar_fifo(events: list[tuple[str, float, float]]) -> list[list[float]]:
    """The golden model: one loop, one lot at a time. ``(kind, units or ratio, cost)``."""
    lots: list[list[float]] = []
    for kind, x, cost in events:
        if kind == "buy":
            lots.append([x, cost])
        elif kind == "split":
            for lot in lots:
                lot[0] *= x
        else:
            left = x
            kept: list[list[float]] = []
            for units, c in lots:
                take = min(left, units)
                left -= take
                if units - take > 1e-12 * units:
                    kept.append([units - take, c * (units - take) / units])
            if left > 1e-9:
                raise AssertionError(f"oversold by {left}")
            lots = kept
    return lots


def test_a_partial_sell_keeps_the_newer_lots_and_a_share_of_the_oldest() -> None:
    txns = [
        t(1, "buy", 0, units=10, amount=1000, fee=10),
        t(2, "buy", 1, units=5, amount=600),
        t(3, "sell", 2, units=4, amount=520, fee=5),
    ]
    h = run(txns, _no_rate).holdings[(1, "AAA")]
    assert [(lot.units, lot.cost) for lot in h.lots] == [(6, pytest.approx(606)), (5, 600)]
    assert h.units == 11
    assert h.cost == pytest.approx(1206)


def test_a_sell_across_several_lots_empties_the_older_ones() -> None:
    txns = [
        t(1, "buy", 0, units=3, amount=30),
        t(2, "buy", 1, units=3, amount=45),
        t(3, "buy", 2, units=3, amount=60),
        t(4, "sell", 3, units=7, amount=140),
    ]
    h = run(txns, _no_rate).holdings[(1, "AAA")]
    assert [(lot.day, lot.units) for lot in h.lots] == [(D0 + timedelta(days=2), 2)]
    assert h.cost == pytest.approx(40)


def test_a_split_between_a_buy_and_a_sell_moves_the_units_not_the_cost() -> None:
    txns = [
        t(1, "buy", 0, units=10, amount=1000),
        t(2, "split", 5, ratio=4),
        t(3, "sell", 6, units=20, amount=600),
    ]
    h = run(txns, _no_rate).holdings[(1, "AAA")]
    assert h.units == 20
    assert h.cost == pytest.approx(500)


def test_a_split_after_everything_was_sold_changes_nothing_and_one_before_any_buy_is_refused() -> (
    None
):
    txns = [
        t(1, "buy", 0, units=10, amount=1000),
        t(2, "sell", 3, units=10, amount=1200),
        t(3, "split", 5, ratio=4),
        t(4, "buy", 7, units=8, amount=300),
    ]
    h = run(txns, _no_rate).holdings[(1, "AAA")]
    assert (h.units, h.cost) == (8, 300)
    with pytest.raises(LedgerError, match="before any is held"):
        run([t(1, "split", 0, ratio=4), t(2, "buy", 1, units=1, amount=1)], _no_rate)


def test_a_split_on_a_sells_day_comes_first() -> None:
    txns = [
        t(1, "buy", 0, units=10, amount=100),
        t(3, "sell", 5, units=40, amount=0),
        t(2, "split", 5, ratio=4),
    ]
    assert run(txns, _no_rate).holdings == {}


def test_a_sell_of_more_than_held_is_refused_naming_it() -> None:
    txns = [t(1, "buy", 0, units=10, amount=100), t(2, "sell", 1, units=10.5, amount=10)]
    with pytest.raises(OversoldError) as found:
        run(txns, _no_rate)
    assert found.value.txn_id == 2
    with pytest.raises(OversoldError):
        run([t(1, "sell", 0, units=1, amount=1)], _no_rate)
    # Rounding is not an oversell.
    run(
        [t(1, "buy", 0, units=10, amount=100), t(2, "sell", 1, units=10 + 1e-12, amount=1)],
        _no_rate,
    )


def test_a_sell_dated_before_its_buy_is_an_oversell() -> None:
    with pytest.raises(OversoldError):
        run([t(1, "buy", 5, units=1, amount=1), t(2, "sell", 1, units=1, amount=1)], _no_rate)


def test_random_ledgers_match_the_scalar_model() -> None:
    rng = random.Random(12)
    for _ in range(300):
        txns: list[Txn] = []
        events: list[tuple[str, float, float]] = []
        held = 0.0
        for n in range(1, rng.randint(2, 25)):
            roll = rng.random()
            if held > 0 and roll < 0.35:
                units = held * rng.uniform(0.01, 1.0)
                txns.append(t(n, "sell", n, units=units, amount=rng.uniform(1, 500)))
                events.append(("sell", units, 0.0))
                held -= units
            elif held > 0 and roll < 0.45:
                ratio = rng.choice([2.0, 3.0, 0.5, 0.1, 10.0])
                txns.append(t(n, "split", n, ratio=ratio))
                events.append(("split", ratio, 0.0))
                held *= ratio
            else:
                units, amount, fee = rng.uniform(0.1, 100), rng.uniform(1, 1e4), rng.uniform(0, 9)
                txns.append(t(n, "buy", n, units=units, amount=amount, fee=fee))
                events.append(("buy", units, amount + fee))
                held += units
        want = scalar_fifo(events)
        got = run(txns, _no_rate).holdings.get((1, "AAA"))
        lots = [] if got is None else [[lot.units, lot.cost] for lot in got.lots]
        assert len(lots) == len(want)
        np.testing.assert_allclose(lots, want, rtol=1e-9, atol=1e-9)


def test_the_units_a_sell_takes_are_the_planners_first_in() -> None:
    """The ledger's sell is ``capital_gains.first_in`` on the lots, each lot's cost taken in
    proportion (``tax_years.pieces``): the sold piece's cost is what the Planner would tax."""
    buys = [(10.0, 1000.0), (4.0, 520.0), (6.0, 900.0)]
    txns = [t(i + 1, "buy", i, units=u, amount=c) for i, (u, c) in enumerate(buys)]
    before = run(txns, _no_rate).holdings[(1, "AAA")]
    after = run([*txns, t(9, "sell", 9, units=12.5, amount=0)], _no_rate).holdings[(1, "AAA")]
    units = np.array([[u for u, _ in buys]])
    taken = first_in(units, np.array([12.5]))[0]
    cost = np.array([c for _, c in buys])
    sold_cost = float((taken / units[0] * cost).sum())
    assert before.cost - after.cost == pytest.approx(sold_cost, rel=1e-12)
    assert after.units == pytest.approx(units.sum() - 12.5)


def test_cash_moves_by_kind_and_currency() -> None:
    txns = [
        t(1, "deposit", 0, amount=10_000, symbol=None),
        t(2, "buy", 1, units=10, amount=1000, fee=7),
        t(3, "sell", 2, units=5, amount=600, fee=3),
        t(4, "dividend", 3, amount=20, tax=5),
        t(5, "fee", 4, amount=2, symbol=None),
        t(6, "tax", 5, amount=-4, symbol=None),
        t(7, "fx", 6, amount=1000, fee=1, to_currency="ILS", to_amount=3600, symbol=None),
        t(8, "withdrawal", 7, amount=100, symbol=None),
        t(9, "opening_lot", 0, units=1, amount=50),
        t(10, "balance", 9, amount=12345, symbol=None),
        t(11, "interest", 8, amount=30, tax=4, symbol=None),
    ]
    book = run(txns, _no_rate)
    usd = 10_000 - 1007 + 597 + 15 - 2 + 4 - 1001 - 100 + 26
    assert book.cash == {(1, "USD"): pytest.approx(usd), (1, "ILS"): 3600}
    assert book.balances[1].amount == 12345
    assert cash_moves(txns[8]) == []


def test_the_shekel_cost_is_each_lots_rate_of_its_buy_day() -> None:
    series = MacroSeries.from_pairs(
        {day_number(date(2026, 1, 2)): 3.2, day_number(date(2026, 1, 5)): 3.1}
    )
    fx = FxSeries(series.days, series.values, None)

    def rate(d: date) -> float | None:
        return rate_on(fx, day_number(d))

    # Saturday 2026-01-03: Friday's rate; Monday's its own; before the first: unknown.
    assert rate(date(2026, 1, 3)) == 3.2
    assert rate(date(2026, 1, 4)) == 3.2
    assert rate(date(2026, 1, 1)) is None
    sat = normalize(Txn(1, 1, date(2026, 1, 3), "buy", "USD", "AAA", units=1, amount=100))
    mon = normalize(Txn(2, 1, date(2026, 1, 5), "buy", "USD", "AAA", units=1, amount=100))
    h = run([sat, mon], rate).holdings[(1, "AAA")]
    assert h.cost_ils == pytest.approx(320 + 310)
    early = normalize(Txn(3, 1, date(2026, 1, 1), "buy", "USD", "AAA", units=1, amount=100))
    assert run([early, mon], rate).holdings[(1, "AAA")].cost_ils is None
    ils = normalize(Txn(4, 1, date(2026, 1, 1), "buy", "ILS", "BBB.TA", units=1, amount=100))
    assert run([ils], rate).holdings[(1, "BBB.TA")].cost_ils == 100


def test_normalize_refuses_what_a_kind_needs_and_completes_a_trade() -> None:
    assert normalize(Txn(1, 1, D0, "buy", "USD", " aaa ", units=4), price=2.5).amount == 10
    assert normalize(Txn(1, 1, D0, "buy", "USD", "AAA", units=4, amount=11), price=2.5).amount == 11
    # Interest on cash is of no security.
    assert normalize(Txn(1, 1, D0, "interest", "USD", "AAA", amount=3)).symbol is None
    bad = [
        Txn(1, 1, D0, "buy", "USD", None, units=1, amount=1),
        Txn(1, 1, D0, "buy", "USD", "A", units=0, amount=1),
        Txn(1, 1, D0, "buy", "USD", "A", units=1),
        Txn(1, 1, D0, "dividend", "USD", "A", amount=1, tax=2),
        Txn(1, 1, D0, "interest", "USD", amount=1, tax=2),
        Txn(1, 1, D0, "interest", "USD", amount=0),
        Txn(1, 1, D0, "fx", "USD", amount=1, to_currency="USD", to_amount=1),
        Txn(1, 1, D0, "split", "USD", "A", ratio=0),
        Txn(1, 1, D0, "tax", "USD", amount=0),
        Txn(1, 1, D0, "deposit", "USD", amount=-5),
        Txn(1, 1, D0, "buy", "USD", "A", units=1, amount=1, fee=-1),
    ]
    for txn in bad:
        with pytest.raises(LedgerError):
            normalize(txn)


def test_a_symbol_held_in_one_currency_is_not_bought_in_another() -> None:
    with pytest.raises(LedgerError, match="held in USD"):
        run(
            [t(1, "buy", 0, units=1, amount=1), t(2, "buy", 1, units=1, amount=1, currency="ILS")],
            _no_rate,
        )


def test_a_year_typed_short_is_refused() -> None:
    """RM11's review: 0202 for 2020 made every day since then one of the ledger's."""
    with pytest.raises(LedgerError, match="before 1900"):
        normalize(Txn(0, 1, date(202, 1, 5), "deposit", "ILS", amount=1))
