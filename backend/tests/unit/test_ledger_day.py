"""QW4 (ADR 0252): the day's change of the real portfolio against hand portfolios, and its two
invariants: the parts add up to the value's move, and the days' changes to the profit."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from app.ledger import day as last
from app.ledger import performance as perf
from app.ledger.book import Currency, Kind, Txn, normalize

#: A Monday.
D0 = date(2026, 1, 5)


def _day(k: int) -> date:
    return D0 + timedelta(days=k)


def _prices(closes: dict[int, float], currency: Currency = "USD", *, typed: bool = False):  # noqa: ANN202
    days = np.array([_day(k).toordinal() for k in closes])
    c = np.array(list(closes.values()), dtype=float)
    return perf.Prices(days, c, c, currency, typed=typed)


_ids = iter(range(1, 10_000))


def _t(day: int, kind: Kind, currency: Currency = "USD", **kw: object) -> Txn:
    return normalize(Txn(next(_ids), 1, _day(day), kind, currency, **kw))  # type: ignore[arg-type]


def _moves(
    txns: list[Txn],
    prices: dict[str, perf.Prices],
    today: int,
    x: dict[int, float] | None = None,
    account: perf.Account | None = None,
) -> dict[str | None, last.Move]:
    """``x``: the days the dollar's rate was published (carried between them)."""
    account = account or perf.Account(1, "brokerage", "USD")
    dollar = _prices(x or {0: 1.0}, "ILS")
    days = perf.calendar(D0, _day(today))
    rate, _ = perf.rates(days, lambda d: float(dollar.close[dollar.at(d.toordinal())]))
    by = last.newest(prices.values(), days[-1])
    v = perf.values(account, [t for t in txns if t.day <= days[-1]], days, prices.get, rate)
    return {m.symbol: m for m in last.moves(account, v, days, prices.get, rate, dollar, by)}


def _change(*moves: last.Move) -> float:
    return sum(m.prices + m.dollar for m in moves)


def _percent(m: last.Move) -> float | None:
    base = last.base(m.before, m.flow)
    return _change(m) / base if base else None


def test_a_holding_against_the_close_before_its_last_one_with_the_dollar() -> None:
    """10 units: Tuesday 100 at 3.6, Wednesday 102 at 3.7. 10 x 102 x 3.7 less 10 x 100 x 3.6 is
    174: 10 x 2 x 3.7 = 74 by the price, 1,000 x 0.1 = 100 by the dollar, of 3,600."""
    txns = [_t(0, "opening_lot", symbol="A", units=10, amount=900)]
    got = _moves(txns, {"A": _prices({0: 90, 1: 100, 2: 102})}, 2, {0: 3.5, 1: 3.6, 2: 3.7})
    a = got["A"]
    assert (a.prices, a.dollar) == pytest.approx((74, 100))
    assert (a.value, a.day) == (pytest.approx(3774), _day(2))
    assert _percent(a) == pytest.approx(174 / 3600)
    assert _change(got[None]) == pytest.approx(0)


def test_a_weekend_shows_fridays_session() -> None:
    """And so does Monday before the open, whatever the dollar did since."""
    txns = [_t(0, "opening_lot", symbol="A", units=10, amount=900)]
    prices = {"A": _prices({0: 90, 3: 100, 4: 103})}
    for today in (4, 5, 6, 7):
        got = _moves(txns, prices, today, {0: 3.0, 3: 3.0, 4: 3.1, 7: 3.3})["A"]
        assert (_change(got), got.day) == (pytest.approx(10 * 103 * 3.1 - 10 * 100 * 3.0), _day(4))


def test_units_bought_and_sold_in_the_day_count_from_their_own_price() -> None:
    """10 held at 100, closes at 110. 5 more bought at 104 with a fee of 2: 100 + 30 - 2. Or 4 sold
    at 108 with a fee of 1: 6 x 10 + 4 x 8 - 1, of the 1,000 that were there."""
    held = [_t(0, "deposit", amount=2000), _t(0, "buy", symbol="A", units=10, amount=1000)]
    prices = {"A": _prices({0: 100, 1: 100, 2: 110})}
    more = _moves([*held, _t(2, "buy", symbol="A", units=5, amount=520, fee=2)], prices, 2)
    assert _change(more["A"]) == pytest.approx(128)
    assert _percent(more["A"]) == pytest.approx(128 / 1522)
    less = _moves([*held, _t(2, "sell", symbol="A", units=4, amount=432, fee=1)], prices, 2)
    assert _change(less["A"]) == pytest.approx(91)
    assert _percent(less["A"]) == pytest.approx(0.091)
    out = _moves([*held, _t(2, "sell", symbol="A", units=10, amount=1080)], prices, 2)
    assert (out["A"].value, _change(out["A"])) == pytest.approx((0, 80))
    for got in (more, less, out):  # inside the account: nothing came from outside
        assert _change(got[None]) == pytest.approx(0)
        assert (got[None].before, got[None].flow) == (2000, 0)


def test_markets_that_trade_on_other_days_each_have_their_own_session() -> None:
    """Thursday: A closed on Wednesday (100 to 101), the Israeli B today (50 to 49)."""
    txns = [
        _t(0, "opening_lot", symbol="A", units=1, amount=1),
        _t(0, "opening_lot", "ILS", symbol="B", units=1, amount=1),
    ]
    prices = {"A": _prices({1: 100, 2: 101}), "B": _prices({2: 50, 3: 49}, "ILS")}
    got = _moves(txns, prices, 3, {0: 4.0})
    assert (_change(got["A"]), got["A"].day) == (pytest.approx(4), _day(2))
    assert (_change(got["B"]), got["B"].day) == (pytest.approx(-1), _day(3))


def test_a_split_in_the_day_changes_nothing() -> None:
    """2 for 1 with the closes already in its terms: 10 units of 100 are 20 of 50, then 51."""
    txns = [
        _t(0, "opening_lot", symbol="A", units=10, amount=1000),
        _t(2, "split", symbol="A", ratio=2.0),
    ]
    got = _moves(txns, {"A": _prices({0: 50, 1: 50, 2: 51})}, 2)["A"]
    assert (got.value, _change(got)) == pytest.approx((1020, 20))


def test_a_typed_or_an_old_price_has_no_session() -> None:
    txns = [_t(0, "opening_lot", symbol="A", units=10, amount=1000)]
    typed = _moves(txns, {"A": _prices({0: 100, 2: 150}, typed=True)}, 2)["A"]
    assert (typed.value, _change(typed), typed.day) == (1500, 0, None)
    none = _moves(txns, {}, 2)["A"]
    assert (none.value, _change(none), none.day) == (1000, 0, None)
    one = _moves(txns, {"A": _prices({0: 100})}, 2)["A"]
    assert (_change(one), one.day) == (0, None)
    # Old beside the portfolio's newest close, not beside today: a month offline shows the last
    # session, with its date.
    old = _prices({0: 100, 1: 150})
    week = {"A": old, "B": _prices({1 + perf.STALE_DAYS: 1})}
    assert _change(_moves(txns, week, 9)["A"]) == pytest.approx(500)
    later = {"A": old, "B": _prices({2 + perf.STALE_DAYS: 1})}
    assert _moves(txns, later, 9)["A"].day is None
    assert _change(_moves(txns, {"A": old}, 40)["A"]) == pytest.approx(500)


def test_units_bought_after_the_last_close_had_no_session() -> None:
    txns = [_t(4, "opening_lot", symbol="A", units=10, amount=1000)]
    got = _moves(txns, {"A": _prices({0: 90, 1: 100})}, 4)["A"]
    assert (got.value, _change(got), _percent(got)) == (1000, 0, None)


def test_dollars_in_cash_move_with_the_rate_and_a_dividend_is_its_holdings() -> None:
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="A", units=1, amount=100),
        _t(2, "dividend", symbol="A", amount=8, tax=2),
        _t(2, "interest", amount=5),
        _t(2, "withdrawal", amount=300),
    ]
    got = _moves(txns, {"A": _prices({0: 100, 1: 100, 2: 100})}, 2, {0: 3.0, 1: 3.0, 2: 3.5})
    assert (got["A"].prices, got["A"].dollar) == pytest.approx((6 * 3.5, 50))
    assert (got[None].prices, got[None].dollar) == pytest.approx((5 * 3.5, 450))
    assert sum(m.value for m in got.values()) == pytest.approx((1000 + 6 + 5 - 300) * 3.5)
    # The account's percent is of the 1,000 dollars that were there, at 3.
    assert (got[None].before, got[None].flow) == pytest.approx((3000, -300 * 3.5))


def test_a_fund_moves_by_its_basket_and_not_by_a_balance_typed() -> None:
    """10,000 in a fund of B, which made 2% and then 1% (and no fee). The balance typed today says
    10,500: the estimate was 10,302, and the day made 102."""
    fund = perf.Account(1, "study_fund", "ILS", perf.Basket((("B", 1.0),)))
    prices = {"B": _prices({0: 100, 1: 102, 2: 103.02}, "ILS")}
    txns = [_t(0, "balance", "ILS", amount=10_000), _t(2, "balance", "ILS", amount=10_500)]
    got = _moves(txns, prices, 2, account=fund)[None]
    assert (got.value, _change(got), got.day) == (10_500, pytest.approx(102), _day(2))
    # With no basket only what is typed is known, and the day made nothing.
    bare = _moves(txns, prices, 2, account=perf.Account(1, "pension", "ILS"))[None]
    assert (bare.value, _change(bare), bare.day) == (10_500, 0, None)


def test_a_fund_of_two_markets_moves_on_the_day_of_its_newest_close() -> None:
    """Tel Aviv, shut on Tuesday and Wednesday, makes 10% on Thursday; New York 1% on Tuesday and
    on Wednesday. The basket is kept at half each, so Thursday's change is 5% of the 10,000 x
    1.005 x 1.005 that were there: New York's days are not in it again."""
    half = perf.Basket((("A", 0.5), ("B", 0.5)))
    prices = {
        "A": _prices({0: 100, 1: 101, 2: 102.01}),
        "B": _prices({0: 100, 3: 110}, "ILS"),
    }
    txns = [_t(0, "balance", "ILS", amount=10_000)]
    fund = perf.Account(1, "study_fund", "ILS", half)
    got = _moves(txns, prices, 3, {0: 3.0}, account=fund)[None]
    assert (_change(got), got.day) == (pytest.approx(505.0125), _day(3))


def test_the_first_day_of_a_ledger() -> None:
    txns = [_t(0, "deposit", amount=1000), _t(0, "buy", symbol="A", units=9, amount=900, fee=1)]
    got = _moves(txns, {"A": _prices({-1: 80, 0: 102})}, 0)
    assert _change(got["A"]) == pytest.approx(9 * 102 - 901)
    assert (got[None].before, got[None].flow) == (0, 1000)


def test_the_days_changes_add_up_to_the_profit_since_the_start() -> None:
    """Whatever is traded, with a session every day, the days make Performance's profit."""
    rng = np.random.default_rng(4)
    for _ in range(40):
        n = int(rng.integers(3, 15))
        prices = {
            "A": _prices(dict(enumerate(rng.uniform(50, 150, n)))),
            "B": _prices(dict(enumerate(rng.uniform(50, 150, n))), "ILS"),
        }
        x = dict(enumerate(rng.uniform(3, 4, n)))
        txns: list[Txn] = [_t(0, "deposit", amount=5000)]
        for k in range(n):
            s, c = ("A", "USD") if rng.random() < 0.5 else ("B", "ILS")
            units = int(rng.integers(1, 9))
            txns.append(_t(k, "buy", c, symbol=s, units=units, amount=100.0 * units, fee=1.5))
            if rng.random() < 0.5:
                txns.append(_t(k, "sell", c, symbol=s, units=units, amount=101.0 * units))
            if rng.random() < 0.3:
                txns.append(_t(k, "withdrawal", amount=float(rng.integers(1, 90))))
        days = perf.calendar(D0, _day(n - 1))
        rate = np.array(list(x.values()))
        v = perf.values(perf.Account(1, "brokerage", "USD"), txns, days, prices.get, rate)
        by_day = [_change(*_moves(txns, prices, k, x).values()) for k in range(1, n)]
        profit = perf.period("", days, v, rate, "ILS", None, 1).profit
        assert sum(by_day) == pytest.approx(profit)
