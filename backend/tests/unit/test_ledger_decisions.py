"""RM7 (ADR 0234): the contributions against the period's profit on random ledgers, the same money
in an index and the index's lots against scalar models, the portfolio left untouched on ledgers
where the answer is known, and the evidence against the t table."""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.data.issuers import Issuer
from app.ledger import book, costs, tax
from app.ledger import decisions as dec
from app.ledger import performance as perf
from app.ledger.book import Currency, Kind, Txn, normalize
from app.planner.xirr import xirr

D0 = date(2024, 1, 1)
BROKER = perf.Account(1, "brokerage", "USD")
SECOND = perf.Account(2, "brokerage", "ILS")
FUND = perf.Account(3, "study_fund", "ILS")

_ids = iter(range(1, 1_000_000))


def _days(n: int) -> list[date]:
    return [D0 + timedelta(days=k) for k in range(n)]


def _t(day: int, kind: Kind, currency: Currency = "USD", account: int = 1, **kw: object) -> Txn:
    return normalize(Txn(next(_ids), account, D0 + timedelta(days=day), kind, currency, **kw))  # type: ignore[arg-type]


def _prices(
    closes: np.ndarray, currency: Currency = "USD", dividends: dict[int, float] | None = None
) -> perf.Prices:
    """Bars of every day; ``dividends`` a unit, by their ex day."""
    days = np.array([(D0 + timedelta(days=k)).toordinal() for k in range(len(closes))])
    step = np.ones(len(closes))
    step[1:] = closes[1:] / closes[:-1]
    for k, d in (dividends or {}).items():
        step[k] += d / closes[k - 1]
    return perf.Prices(days, closes, closes[0] * np.cumprod(step), currency)


def _none(_: str) -> perf.Prices | None:
    return None


def _walk(rng: np.random.Generator, n: int, start: float, vol: float = 0.02) -> np.ndarray:
    return start * np.cumprod(1 + rng.normal(0, vol, n))


# Contributions


def _random_ledger(rng: np.random.Generator, n: int) -> list[Txn]:
    """Two accounts of securities (one's symbol trades in dollars and is held in shekels) and a
    fund: buys (some with no deposit), sells down to nothing, a split, dividends, conversions,
    fees, interest and taxes, a late deposit, an unpriced holding, an opening lot."""
    txns = [
        _t(0, "deposit", amount=float(rng.uniform(1000, 9000))),
        _t(1, "opening_lot", symbol="OLD", units=7, amount=350, fee=3),
        _t(2, "buy", symbol="NOBARS", units=5, amount=100, fee=1),
        _t(3, "deposit", "ILS", 2, amount=float(rng.uniform(100, 9000))),
        _t(4, "buy", "ILS", 2, symbol="AAA", units=6, amount=2500, fee=9),
        _t(5, "deposit", "ILS", 3, amount=700),
        _t(int(rng.integers(6, n)), "balance", "ILS", 3, amount=900),
        _t(int(rng.integers(6, n)), "fee", "ILS", 2, amount=12),
        _t(int(rng.integers(6, n)), "interest", amount=float(rng.uniform(1, 20)), tax=0.5),
        _t(int(rng.integers(6, n)), "tax", amount=float(rng.uniform(-20, 20))),
        _t(int(rng.integers(6, n)), "deposit", amount=400),
        _t(
            int(rng.integers(6, n)),
            "fx",
            "ILS",
            2,
            amount=360,
            fee=2,
            to_currency="USD",
            to_amount=99.0,
        ),
        _t(int(rng.integers(6, n)), "withdrawal", amount=50),
    ]
    held = {"AAA": 0.0, "BBB": 0.0}
    split = int(rng.integers(6, n))
    for k in range(3, n):
        if k == split and held["AAA"] > 0:
            txns.append(_t(k, "split", symbol="AAA", ratio=2))
            held["AAA"] *= 2
        s = "AAA" if rng.random() < 0.5 else "BBB"
        if rng.random() < 0.35:
            units = float(rng.integers(1, 9))
            txns.append(_t(k, "buy", symbol=s, units=units, amount=units * 95, fee=1.5))
            held[s] += units
        elif held[s] > 0 and rng.random() < 0.5:
            units = held[s] if rng.random() < 0.5 else held[s] / 2
            txns.append(_t(k, "sell", symbol=s, units=units, amount=units * 105, fee=2))
            held[s] -= units
        elif rng.random() < 0.2:
            txns.append(_t(k, "dividend", symbol=s, amount=9, tax=2.25))
    return txns


@pytest.mark.parametrize("view", ["ILS", "USD"])
def test_the_contributions_add_up_to_the_profit_of_performance(view: perf.View) -> None:
    rng = np.random.default_rng(70)
    seen: set[str] = set()
    for _ in range(60):
        n = int(rng.integers(12, 50))
        days = _days(n)
        x = _walk(rng, n, 3.6, 0.006)
        prices = {
            "AAA": _prices(_walk(rng, n, 100)),
            "BBB": _prices(_walk(rng, n, 90)),
            "OLD": _prices(_walk(rng, n, 60), "ILS"),
        }
        txns = _random_ledger(rng, n)
        accounts = [BROKER, SECOND, FUND]
        parts = {a.id: perf.values(a, txns, days, prices.get, x) for a in accounts}
        whole = perf.together(parts.values(), n)
        first = perf.first_index(*perf.in_view(whole, x, view))
        assert first is not None
        for a in (first, int(rng.integers(first, n))):
            want = perf.period("", days, whole, x, view, None, a)
            got = dec.contributions(parts, frozenset({3}), txns, days, x, view, a)
            assert sum(c.total for c in got) == pytest.approx(want.profit, abs=1e-7)
            seen |= {c.kind for c in got}
            if view == "USD":
                assert all(c.price is None and c.dollar is None for c in got)
                continue
            assert want.dollar is not None
            assert sum(c.dollar or 0.0 for c in got) == pytest.approx(want.dollar, abs=1e-7)
            for c in got:
                apart = (c.price or 0.0) + (c.dollar or 0.0) + c.dividends + c.fees
                assert apart == pytest.approx(c.total, abs=1e-9)
    assert seen == {"holding", "fund", "cash", "costs"}


@pytest.mark.parametrize("view", ["ILS", "USD"])
def test_every_days_causes_add_up_to_its_square_and_read_nothing_after_it(view: perf.View) -> None:
    """WV6: a day's page cuts the days at its own, and says what the whole history's square says;
    the dollar's move stands once, in its own line."""
    rng = np.random.default_rng(76)
    for _ in range(12):
        n = int(rng.integers(12, 40))
        days = _days(n)
        x = _walk(rng, n, 3.6, 0.006)
        prices = {
            "AAA": _prices(_walk(rng, n, 100)),
            "BBB": _prices(_walk(rng, n, 90)),
            "OLD": _prices(_walk(rng, n, 60), "ILS"),
        }
        txns = _random_ledger(rng, n)
        for accounts in ([BROKER, SECOND, FUND], [BROKER], [SECOND], [FUND]):
            mine = [t for t in txns if t.account_id in {a.id for a in accounts}]
            every = {a.id: perf.values(a, mine, days, prices.get, x) for a in accounts}
            value, flow = perf.in_view(perf.together(every.values(), n), x, view)
            for i in range(n):
                cut, rate = days[: i + 1], x[: i + 1]
                parts = {a.id: perf.values(a, mine, cut, prices.get, rate) for a in accounts}
                funds = frozenset({3}) & parts.keys()
                lines = dec.contributions(parts, funds, mine, cut, rate, view, i)
                got = dec.causes(lines)
                made = value[i] - (value[i - 1] if i else 0.0) - flow[i]
                assert sum(c.amount for c in got) == pytest.approx(made, abs=1e-4)
                assert [abs(c.amount) for c in got] == sorted(
                    (abs(c.amount) for c in got), reverse=True
                )
                dollar = [c.amount for c in got if c.kind == "dollar"]
                if view == "USD":
                    assert dollar == []
                else:
                    whole = perf.together(parts.values(), i + 1)
                    want = perf.split(whole, rate, i, i)[1]
                    assert sum(dollar) == pytest.approx(want, abs=1e-5)


@pytest.mark.parametrize("view", ["ILS", "USD"])
def test_the_way_to_the_value_has_the_contributions_and_the_costs(view: perf.View) -> None:
    """The steps reach the value of ``performance``, and each is what the other tables say: the
    prices and the dollar the contributions' own, the fees those of What it costs."""
    rng = np.random.default_rng(71)
    for _ in range(60):
        n = int(rng.integers(12, 50))
        days = _days(n)
        x = _walk(rng, n, 3.6, 0.006)
        prices = {
            "AAA": _prices(_walk(rng, n, 100)),
            "BBB": _prices(_walk(rng, n, 90)),
            "OLD": _prices(_walk(rng, n, 60), "ILS"),
        }
        txns = _random_ledger(rng, n)
        accounts = [BROKER, SECOND, FUND]
        parts = {a.id: perf.values(a, txns, days, prices.get, x) for a in accounts}
        whole = perf.together(parts.values(), n)
        value, flow = perf.in_view(whole, x, view)
        first = perf.first_index(value, flow)
        assert first is not None
        for a in (first, int(rng.integers(first, n))):
            got = dec.way(whole, frozenset({3}), txns, days, x, view, a)
            lines = dec.contributions(parts, frozenset({3}), txns, days, x, view, a)
            steps = got.prices + (got.dollar or 0) + got.dividends + got.interest
            steps += got.fees + got.tax
            assert got.start + got.put_in + steps == pytest.approx(value[-1], abs=1e-7)
            assert got.value == value[-1]
            assert got.start == (value[a - 1] if a else 0.0)
            assert steps == pytest.approx(sum(c.total for c in lines), abs=1e-7)
            assert got.fees <= 0 <= min(got.dividends, got.interest)
            if view == "USD":
                assert got.dollar is None
                continue
            own = [c.price or 0.0 for c in lines if c.kind in ("holding", "fund")]
            assert got.prices == pytest.approx(sum(own), abs=1e-7)
            assert got.dollar == pytest.approx(sum(c.dollar or 0.0 for c in lines), abs=1e-7)
            if a == first:
                years = costs.by_year(days, x, accounts, parts, txns, {})
                paid = sum(y.commissions + y.conversions + y.account_fees for y in years)
                assert got.fees == pytest.approx(-paid, abs=1e-7)


def test_the_way_to_the_value_by_hand() -> None:
    """In shekels at 3.5 then 3.6: 1,005 dollars in, 10 bought at $100 with $5, a $20 dividend less
    $5, $4 of interest less $1, a $3 account fee and $2 of tax; $110 at the end."""
    txns = [
        _t(0, "deposit", amount=1005),
        _t(0, "buy", symbol="AAA", units=10, amount=1000, fee=5),
        _t(1, "dividend", symbol="AAA", amount=20, tax=5),
        _t(1, "interest", amount=4, tax=1),
        _t(1, "fee", amount=3),
        _t(1, "tax", amount=2),
    ]
    days, x = _days(2), np.array([3.5, 3.6])
    v = perf.values(BROKER, txns, days, {"AAA": _prices(np.array([100.0, 110.0]))}.get, x)
    got = dec.way(v, frozenset(), txns, days, x, "ILS", 0)
    assert (got.start, got.put_in) == (0.0, pytest.approx(3517.5))
    assert got.prices == pytest.approx(360)
    assert got.dollar == pytest.approx(100)
    assert (got.dividends, got.interest) == (pytest.approx(72), pytest.approx(14.4))
    assert got.fees == pytest.approx(-(5 * 3.5 + 3 * 3.6))
    assert got.tax == pytest.approx(-(5 + 1 + 2) * 3.6)
    assert got.value == pytest.approx((1100 + 15 + 3 - 3 - 2) * 3.6)


def test_a_holdings_contribution_by_hand() -> None:
    """10 at $100 with a $5 commission at 3.5; a $20 dividend less $5; $110 and 3.6 at the end:
    in shekels price 10*10*3.6, dollar 1,000*0.1, dividend 15*3.6 and commission -5*3.5."""
    txns = [
        _t(0, "deposit", amount=1005),
        _t(0, "buy", symbol="AAA", units=10, amount=1000, fee=5),
        _t(1, "dividend", symbol="AAA", amount=20, tax=5),
    ]
    days, x = _days(2), np.array([3.5, 3.6])
    v = perf.values(BROKER, txns, days, {"AAA": _prices(np.array([100.0, 110.0]))}.get, x)
    (held, cash) = dec.contributions({1: v}, frozenset(), txns, days, x, "ILS", 0)
    assert held.price == pytest.approx(360)
    assert held.dollar == pytest.approx(100)
    assert held.dividends == pytest.approx(54)
    assert held.fees == pytest.approx(-17.5)
    assert held.total == pytest.approx(360 + 100 + 54 - 17.5)
    assert held.value == pytest.approx(3960)
    assert (cash.kind, cash.total) == ("cash", pytest.approx(0.0, abs=1e-9))


def test_a_conversion_costs_what_it_lost_against_the_official_rate() -> None:
    txns = [
        _t(0, "deposit", "ILS", amount=3700),
        _t(1, "fx", "ILS", amount=3650, fee=20, to_currency="USD", to_amount=1000),
    ]
    days, x = _days(3), np.array([3.6, 3.6, 3.7])
    v = perf.values(BROKER, txns, days, _none, x)
    (cash,) = dec.contributions({1: v}, frozenset(), txns, days, x, "ILS", 0)
    assert cash.price == pytest.approx(3600 - 3670)
    assert cash.dollar == pytest.approx(100)


def test_what_was_sold_before_the_period_is_not_in_it() -> None:
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(1, "sell", symbol="AAA", units=10, amount=1100),
    ]
    days, x = _days(4), np.ones(4)
    v = perf.values(BROKER, txns, days, {"AAA": _prices(np.full(4, 100.0))}.get, x)
    kinds = [c.kind for c in dec.contributions({1: v}, frozenset(), txns, days, x, "USD", 2)]
    assert kinds == ["cash"]


# The same money in an index


def test_the_same_money_matches_a_scalar_model_of_units() -> None:
    rng = np.random.default_rng(71)
    for _ in range(100):
        n = int(rng.integers(3, 500))
        days = _days(n)
        growth = _walk(rng, n, 50)
        flow = np.where(rng.random(n) < 0.2, rng.uniform(-300, 900, n), 0.0)
        a = int(rng.integers(0, n))
        before = float(rng.uniform(100, 5000)) if a > 0 else 0.0
        mine = float(rng.uniform(100, 9000))
        got = dec.same_money(days, mine, [dec.Pool(before, flow, growth)], a, n - 1)
        assert got is not None
        units = before / growth[a - 1] if a > 0 else 0.0
        put, taken = units * growth[-1], 0.0
        when, cash = [days[max(a - 1, 0)].toordinal()], [-units * growth[-1]]
        for k in range(a, n):
            units += flow[k] / growth[k]
            at_end = flow[k] / growth[k] * growth[-1]
            put, taken = put + max(at_end, 0.0), taken + max(-at_end, 0.0)
            when.append(days[k].toordinal())
            cash.append(-at_end)
            assert got.path[k - a] == pytest.approx(units * growth[k], rel=1e-9, abs=1e-6)
        assert got.theirs == pytest.approx(units * growth[-1], rel=1e-9, abs=1e-6)
        assert got.ahead == pytest.approx(mine - got.theirs)
        if put > perf.EMPTY:
            assert got.per_one == pytest.approx((mine + taken) / put, rel=1e-9)
        if n - a > 366:
            want = xirr([*when, days[-1].toordinal()], [*cash, mine])
            assert (got.yearly is None) == (want is None)
            if want is not None:
                assert got.yearly == pytest.approx(want, abs=1e-9)
        else:
            assert got.yearly is None


def test_a_portfolio_that_is_the_index_is_level_with_it() -> None:
    """Every deposit bought the index at its close and every withdrawal sold it, dividends back in
    after the same tax."""
    rng = np.random.default_rng(72)
    n = 400
    closes = _walk(rng, n, 100)
    p = _prices(closes, dividends={90: 0.5, 200: 0.6, 300: 0.7})
    net = dec.after_dividend_tax(p, 0.25)
    txns: list[Txn] = []
    units = 0.0
    for k in range(n):
        dividend = {90: 0.5, 200: 0.6, 300: 0.7}.get(k, 0.0) * units
        if dividend:
            txns.append(_t(k, "dividend", symbol="IDX", amount=dividend, tax=dividend / 4))
            txns.append(
                _t(
                    k,
                    "buy",
                    symbol="IDX",
                    units=dividend * 0.75 / closes[k],
                    amount=dividend * 0.75,
                )
            )
            units += dividend * 0.75 / closes[k]
        if k % 60 == 0:
            txns.append(_t(k, "deposit", amount=1000))
            txns.append(_t(k, "buy", symbol="IDX", units=1000 / closes[k], amount=1000))
            units += 1000 / closes[k]
        if k % 60 == 45:
            txns.append(
                _t(k, "sell", symbol="IDX", units=0.9 * units, amount=0.9 * units * closes[k])
            )
            txns.append(_t(k, "withdrawal", amount=0.9 * units * closes[k]))
            units *= 0.1
    days, x = _days(n), _walk(rng, n, 3.6, 0.005)
    v = perf.values(BROKER, txns, days, {"IDX": p}.get, x)
    for view in ("ILS", "USD"):
        value, flow = perf.in_view(v, x, view)
        growth = perf.benchmark_growth(net, days, x, view)
        got = dec.same_money(days, value[-1], [dec.Pool(0.0, flow, growth)], 0, n - 1)
        assert got is not None
        assert got.ahead == pytest.approx(0.0, abs=1e-6)
        assert got.per_one == pytest.approx(1.0)
        assert got.yearly == pytest.approx(0.0, abs=1e-9)
        assert got.ran_out is None
        assert got.returns == pytest.approx(perf.daily_returns(value, flow), abs=1e-9)
        months = dec.monthly(days, 0, dec.invested_returns(value, flow), got.returns)
        assert len(months) >= 12
        assert all(m == pytest.approx(t, abs=1e-12) for m, t in months)


def test_the_day_all_is_taken_out_has_its_return() -> None:
    """The review of RM11: money out counted at the day's start left the day no return."""
    flow, growth = np.array([100.0, 0.0, -121.0, 0.0]), np.array([1.0, 1.1, 1.21, 1.3])
    value = np.array([100.0, 110.0, 0.0, 0.0])
    got = dec.same_money(_days(4), 0.0, [dec.Pool(0.0, flow, growth)], 0, 3)
    assert got is not None
    want = [0.0, 0.1, 0.1, math.nan]
    assert got.returns == pytest.approx(want, nan_ok=True)
    assert dec.invested_returns(value, flow) == pytest.approx(want, nan_ok=True)


def test_withdrawals_can_take_more_than_the_index_had() -> None:
    flow = np.array([100.0, 0.0, -150.0, 0.0])
    growth = np.array([1.0, 1.1, 1.1, 1.2])
    got = dec.same_money(_days(4), 50.0, [dec.Pool(0.0, flow, growth)], 0, 3)
    assert got is not None
    assert got.ran_out == D0 + timedelta(days=2)
    assert got.theirs == pytest.approx((100 - 150 / 1.1) * 1.2)
    assert got.per_one == pytest.approx((50 + 150 / 1.1 * 1.2) / 120)


def test_an_index_listed_after_a_flow_is_not_computed() -> None:
    growth = np.array([math.nan, 1.0, 1.1])
    early = dec.Pool(0.0, np.array([5.0, 0.0, 0.0]), growth)
    late = dec.Pool(0.0, np.array([0.0, 5.0, 0.0]), growth)
    assert dec.same_money(_days(3), 1.0, [early], 0, 2) is None
    assert dec.same_money(_days(3), 1.0, [dec.Pool(9.0, np.zeros(3), growth)], 1, 2) is None
    got = dec.same_money(_days(3), 1.0, [late], 0, 2)
    assert got is not None
    assert got.theirs == pytest.approx(5.5)


def test_the_dividends_are_read_off_the_two_closes_and_taxed() -> None:
    p = _prices(np.array([100.0, 99.0, 101.0]), dividends={1: 2.0})
    assert dec.dividend_yields(p) == pytest.approx([0, 0.02, 0])
    assert dec.after_dividend_tax(p, 0.0).adj == pytest.approx(p.adj)
    assert dec.after_dividend_tax(p, 0.25).adj[1] == pytest.approx(99 + 1.5)
    noisy = replace(p, adj=p.close * (1 + np.array([0.0, 4e-7, -4e-7])))
    assert dec.dividend_yields(noisy).tolist() == [0, 0, 0]


def test_the_indexs_lots_are_worth_the_formula() -> None:
    rng = np.random.default_rng(73)
    for currency in ("USD", "ILS"):
        for _ in range(30):
            n = 260
            days, x = _days(n), _walk(rng, n, 3.6, 0.005)
            p = _prices(_walk(rng, n, 100), currency, {60: 0.4, 150: 0.5, 240: 0.6})
            flow = np.where(rng.random(n) < 0.05, rng.uniform(-200, 2000, n), 0.0)
            flow[0] = 5000.0
            rows = dec.purchases(flow, p, days, x, "IDX", 0.25)
            growth = perf.benchmark_growth(dec.after_dividend_tax(p, 0.25), days, x, "ILS")
            want = dec.same_money(days, 0.0, [dec.Pool(0.0, flow, growth)], 0, n - 1)
            assert rows is not None
            assert want is not None
            held = book.run(rows, lambda _: 1.0).holdings[(0, "IDX")]
            worth = held.units * p.close[-1] * (x[-1] if currency == "USD" else 1.0)
            assert worth == pytest.approx(want.theirs, rel=1e-9)
            assert [t.day for t in rows if t.kind == "dividend"] == [days[60], days[150], days[240]]


def test_the_indexs_lots_cannot_be_oversold() -> None:
    p, x = _prices(np.full(3, 10.0)), np.ones(3)
    assert dec.purchases(np.array([100.0, -101.0, 0]), p, _days(3), x, "IDX", 0.25) is None
    assert dec.purchases(np.array([100.0, -100.0, 0]), p, _days(3), x, "IDX", 0.25) is not None


# Left untouched


def _untouched(
    txns: list[Txn],
    prices: dict[str, perf.Prices],
    a: int,
    n: int,
    x: np.ndarray | None = None,
    accounts: tuple[perf.Account, ...] = (BROKER,),
) -> tuple[dec.Same, perf.Values]:
    days, rate = _days(n), np.ones(n) if x is None else x
    parts = {c.id: perf.values(c, txns, days, prices.get, rate) for c in accounts}
    pool = dec.untouched(
        accounts,
        txns,
        parts,
        days,
        prices.get,
        rate,
        "ILS",
        a,
        n - 1,
        {c.id: 0.25 for c in accounts},
    )
    assert pool is not None
    whole = perf.together(parts.values(), n)
    value, _ = perf.in_view(whole, rate, "ILS")
    got = dec.same_money(days, value[-1], [pool], a, n - 1)
    assert got is not None
    return got, whole


def test_doing_nothing_leaves_no_gap() -> None:
    """Dividends typed as the bank paid them, a split, an account fee: not a decision among them."""
    rng = np.random.default_rng(74)
    for _ in range(20):
        n = 80
        x = _walk(rng, n, 3.6, 0.005)
        prices = {
            "AAA": _prices(_walk(rng, n, 100), dividends={50: 1.0}),
            "TLV": _prices(_walk(rng, n, 20), "ILS"),
        }
        txns = [
            _t(0, "deposit", amount=2500),
            _t(3, "buy", symbol="AAA", units=10, amount=1000, fee=4),
            _t(5, "deposit", "ILS", 2, amount=900),
            _t(5, "buy", "ILS", 2, symbol="TLV", units=30, amount=600),
            _t(9, "buy", symbol="NOBARS", units=4, amount=200),
            _t(40, "split", symbol="AAA", ratio=3),
            _t(50, "dividend", symbol="AAA", amount=30, tax=7.5),
            _t(55, "dividend", "ILS", 2, symbol="TLV", amount=5, tax=1),
            _t(60, "fee", "ILS", 2, amount=11),
            _t(65, "interest", amount=7, tax=1),
        ]
        got, _ = _untouched(txns, prices, 20, n, x, (BROKER, SECOND))
        assert got.ahead == pytest.approx(0.0, abs=1e-7)


def test_selling_before_a_fall_is_the_gap_with_the_dividend_missed() -> None:
    """10 at 100; all sold at 100 on day 3, the price 80 from day 5; a dividend of 2 on day 6 the
    ledger never saw: untouched is 800 and 15 after tax, the sale kept 1,000."""
    closes = np.array([100.0] * 5 + [80.0] * 5)
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(3, "sell", symbol="AAA", units=10, amount=1000),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(closes, dividends={6: 2.0})}, 2, 10)
    assert got.mine == pytest.approx(1000)
    assert got.theirs == pytest.approx(815)


def test_a_dividend_between_the_ex_day_and_its_payment_is_counted_once() -> None:
    """Held on the ex day (4), sold on day 5, paid on day 7: the ledger's row, not the bars'."""
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(3, "sell", symbol="AAA", units=5, amount=500),
        _t(5, "sell", symbol="AAA", units=5, amount=500),
        _t(7, "dividend", symbol="AAA", amount=10, tax=2.5),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(np.full(10, 100.0), dividends={4: 2.0})}, 2, 10)
    assert got.mine == pytest.approx(1007.5)
    assert got.theirs == pytest.approx(1015)  # twice the units, twice the dividend


@pytest.mark.parametrize(("kind", "theirs"), [("sell", 1015), ("buy", 1515)])
def test_a_trade_between_the_ex_day_and_the_payment_earned_nothing(
    kind: Kind, theirs: float
) -> None:
    """10 units on the ex day (4), 5 sold or bought on day 5; on day 7 the bank pays the 10."""
    txns = [
        _t(0, "deposit", amount=1500),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(1, "withdrawal", amount=500) if kind == "sell" else _t(1, "deposit", amount=1),
        _t(1, "withdrawal", amount=1) if kind == "buy" else _t(1, "deposit", amount=0.01),
        _t(5, kind, symbol="AAA", units=5, amount=500),
        _t(7, "dividend", symbol="AAA", amount=20, tax=5),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(np.full(10, 100.0), dividends={4: 2.0})}, 2, 10)
    assert got.theirs == pytest.approx(theirs, abs=0.02)
    assert got.ahead == pytest.approx(0, abs=0.02)


def test_a_dividend_earned_before_the_period_is_on_both_sides() -> None:
    """Sold before the period and paid in it."""
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(2, "sell", symbol="AAA", units=10, amount=1000),
        _t(6, "dividend", symbol="AAA", amount=20, tax=5),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(np.full(10, 100.0), dividends={2: 2.0})}, 4, 10)
    assert (got.mine, got.theirs) == (pytest.approx(1015), pytest.approx(1015))


@pytest.mark.parametrize("fee_day", [10, 20])
@pytest.mark.parametrize("start", [500, 10])
def test_a_fee_is_the_same_on_both_sides(start: float, fee_day: int) -> None:
    """Little is held at the start and much comes in later (a fee on the same day too): with no
    trade there is no gap, even where the fees are more than the start."""
    txns = [
        _t(0, "deposit", "ILS", amount=start),
        _t(10, "deposit", "ILS", amount=100_000),
        *(_t(k, "fee", "ILS", amount=15) for k in (fee_day, 30, 40)),
    ]
    got, _ = _untouched(txns, {}, 5, 60)
    assert got.mine == pytest.approx(100_000 + start - 45)
    assert got.ahead == pytest.approx(0, abs=1e-6)
    assert got.per_one == pytest.approx(1)


@pytest.mark.parametrize("fee_day", [5, 6])
@pytest.mark.parametrize("out", [990, 995])
def test_a_fee_near_a_withdrawal_of_almost_everything(out: float, fee_day: int) -> None:
    """The second leaves less than the fee: a part of the later deposit pays it."""
    txns = [
        _t(0, "deposit", "ILS", amount=1000),
        _t(5, "withdrawal", "ILS", amount=out),
        _t(fee_day, "fee", "ILS", amount=8),
        _t(8, "deposit", "ILS", amount=1000),
    ]
    got, _ = _untouched(txns, {}, 2, 12)
    assert (got.mine, got.theirs) == (pytest.approx(1992 - out), pytest.approx(1992 - out))


@pytest.mark.parametrize(
    ("currency", "deposit", "bought"),
    [("USD", 0, 0), ("ILS", 0, 0), ("USD", 20, 0), ("ILS", 20, 0), ("USD", 520, 5)],
)
def test_money_that_only_paid_a_fee_buys_nothing(
    currency: Currency, deposit: float, bought: float
) -> None:
    """10 AAA and no cash, an account fee of 20 on day 5, and AAA doubles by the end. The fee's
    money is the same on both sides, typed as a deposit or not, in AAA's currency or not; the 500
    deposited beside it buy 5 AAA on both."""
    closes = np.array([100.0] * 6 + [200.0] * 6)
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(5, "fee", currency, amount=20),
    ]
    if deposit:
        txns.append(_t(5, "deposit", currency, amount=deposit))
    if bought:
        txns.append(_t(5, "buy", symbol="AAA", units=bought, amount=bought * 100))
    got, _ = _untouched(txns, {"AAA": _prices(closes)}, 2, 12)
    assert (got.mine, got.theirs) == (pytest.approx(200 * (10 + bought)),) * 2
    assert (got.per_one, got.ran_out) == (pytest.approx(1), None)


@given(st.data())
def test_a_period_with_no_trade_has_no_gap(data: st.DataObject) -> None:
    """Whatever the prices, the rate, the cash at the start, the fees in either currency, covered
    by it or not, and the dividends, old and new: no gap, on any day."""
    n = 30
    seed = data.draw(st.integers(0, 10_000))
    rng = np.random.default_rng(seed)
    closes = 100 * np.exp(np.cumsum(rng.normal(0, 0.05, n)))
    x = 3.6 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    txns = [
        _t(0, "deposit", amount=1000 + data.draw(st.integers(0, 60))),
        _t(0, "deposit", "ILS", amount=1 + data.draw(st.integers(0, 60))),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
    ]
    currencies: list[Currency] = ["ILS", "USD"]
    for _ in range(data.draw(st.integers(0, 5))):
        day, currency = data.draw(st.integers(6, n - 1)), data.draw(st.sampled_from(currencies))
        txns.append(_t(day, "fee", currency, amount=data.draw(st.integers(1, 50))))
    paid = data.draw(st.lists(st.integers(6, n - 1), max_size=3, unique=True))
    txns += [_t(day, "dividend", symbol="AAA", amount=20, tax=5) for day in paid]
    ex_days = {data.draw(st.integers(1, 4)): 2.0, data.draw(st.integers(5, 20)): 2.0}
    got, whole = _untouched(txns, {"AAA": _prices(closes, dividends=ex_days)}, 5, n, x)
    value, flow = perf.in_view(whole, x, "ILS")
    assert got.path == pytest.approx(value[5:])
    assert got.returns == pytest.approx(perf.daily_returns(value, flow)[5:])
    assert got.per_one == pytest.approx(1)


def test_a_fee_above_what_was_left_is_no_return() -> None:
    """1,000 in AAA, sold at 100, and AAA falls to 1: 10 left untouched, and a fee of 20."""
    closes = np.array([100.0] * 5 + [1.0] * 7)
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(3, "sell", symbol="AAA", units=10, amount=1000),
        _t(9, "fee", amount=20),
        _t(10, "deposit", amount=1000),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(closes)}, 2, 12)
    assert (got.mine, got.theirs) == (pytest.approx(1980), pytest.approx(990))
    assert got.ran_out == _days(12)[9]
    assert np.isnan(got.returns[7])
    assert np.nanmin(got.returns) == pytest.approx(-0.99)


def test_a_fee_after_a_trade_is_paid_by_both_sides() -> None:
    """1,000 in AAA, sold on day 3, and AAA then falls to 80: 1,000 against 800. 1,000 more comes
    in, and a fee of 20 goes."""
    closes = np.array([100.0] * 5 + [80.0] * 15)
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(3, "sell", symbol="AAA", units=10, amount=1000),
        _t(10, "deposit", amount=1000),
        _t(15, "fee", amount=20),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(closes)}, 2, 20)
    assert (got.mine, got.theirs) == (pytest.approx(1980), pytest.approx(1780))


def test_an_old_dividend_does_not_multiply_the_little_that_was_left() -> None:
    """AAA sold and its money taken out before the period, but for 10; its dividend is paid a day
    after 10,000 came in."""
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(3, "sell", symbol="AAA", units=10, amount=1000),
        _t(4, "withdrawal", amount=990),
        _t(8, "deposit", amount=10_000),
        _t(9, "dividend", symbol="AAA", amount=60, tax=10),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(np.full(14, 100.0), dividends={2: 6.0})}, 6, 14)
    assert (got.mine, got.theirs) == (pytest.approx(10_060), pytest.approx(10_060))


def test_a_split_after_the_sale_moves_the_units_kept() -> None:
    """Sold at 400 on day 3, a 4:1 split on day 5 (the bars are 100 before it), 110 at the end."""
    closes = np.array([100.0] * 8 + [110.0] * 2)
    txns = [
        _t(0, "deposit", amount=4000),
        _t(0, "buy", symbol="AAA", units=10, amount=4000),
        _t(3, "sell", symbol="AAA", units=10, amount=4000),
        _t(5, "split", symbol="AAA", ratio=4),
    ]
    got, v = _untouched(txns, {"AAA": _prices(closes, dividends={4: 1.0})}, 2, 10)
    assert v.usd.tolist() == [4000] * 10
    # 40 units at 110, and 40 dividends of 1 after tax.
    assert got.theirs == pytest.approx(4400 + 30)


def test_money_put_in_later_buys_the_mix_that_was_kept() -> None:
    """Half AAA, half cash: worth 200, 300 on day 5 and 400 at the end. The 100 of day 5 grow by
    400 / 300."""
    closes = np.array([10.0] * 4 + [20.0] * 3 + [30.0] * 3)
    txns = [
        _t(0, "deposit", amount=200),
        _t(0, "buy", symbol="AAA", units=10, amount=100),
        _t(5, "deposit", amount=100),
    ]
    got, _ = _untouched(txns, {"AAA": _prices(closes)}, 2, 10)
    assert got.mine == pytest.approx(300 + 200)
    assert got.theirs == pytest.approx(400 + 100 * 400 / 300)


def test_a_transfer_between_two_accounts_is_not_a_decision() -> None:
    txns = [
        _t(0, "deposit", "ILS", 1, amount=1000),
        _t(4, "withdrawal", "ILS", 1, amount=400),
        _t(4, "deposit", "ILS", 2, amount=400),
    ]
    got, _ = _untouched(txns, {}, 2, 8, accounts=(BROKER, SECOND))
    assert got.ahead == pytest.approx(0.0, abs=1e-9)


def test_nothing_held_at_the_start_has_no_untouched_portfolio() -> None:
    txns = [_t(3, "deposit", amount=10)]
    days, x = _days(5), np.ones(5)
    parts = {1: perf.values(BROKER, txns, days, _none, x)}
    for a in (0, 2):
        got = dec.untouched([BROKER], txns, parts, days, _none, x, "ILS", a, 4, {1: 0.25})
        assert got is None


# Evidence


@pytest.mark.parametrize(
    ("df", "t"), [(11, 2.200985), (12, 2.178813), (23, 2.068658), (59, 2.000995), (119, 1.980100)]
)
def test_the_t_quantile_is_the_tables(df: int, t: float) -> None:
    assert dec.t_quantile(0.975, df) == pytest.approx(t, abs=2e-5)


@pytest.mark.parametrize(
    ("df", "t"), [(1, 12.7062), (2, 4.30265), (3, 3.18245), (4, 2.77645), (6, 2.44691)]
)
def test_the_t_quantile_of_few_degrees_of_freedom(df: int, t: float) -> None:
    assert dec.t_quantile(0.975, df) == pytest.approx(t, abs=1e-2)


def test_only_full_months_count() -> None:
    """From 10 January 2024 to 20 April: February and March; none with a day not invested."""
    n = (date(2024, 4, 20) - date(2024, 1, 10)).days + 1
    days = [date(2024, 1, 10) + timedelta(days=k) for k in range(n)]
    mine = np.zeros(n)
    mine[days.index(date(2024, 2, 5))] = 0.1
    mine[days.index(date(2024, 2, 6))] = 0.1
    ((feb, zero), march) = dec.monthly(days, 0, mine, np.zeros(n))
    assert feb == pytest.approx(0.21)
    assert (zero, march) == (0.0, (0.0, 0.0))
    mine[days.index(date(2024, 3, 9))] = math.nan
    assert len(dec.monthly(days, 0, mine, np.zeros(n))) == 1


def test_the_evidence_by_hand_and_the_years_it_takes() -> None:
    """Gaps of 1% and 0% in turn for 24 months: 6% a year, a tracking error of 1.77%."""
    months = [(0.02, 0.01), (0.01, 0.01)] * 12
    got = dec.evidence(months)
    sd = math.sqrt(24 / 23) * 0.005
    assert got.gap == pytest.approx(0.06)
    assert got.tracking == pytest.approx(sd * math.sqrt(12))
    half = 2.068658 * sd * math.sqrt(12) / math.sqrt(2)
    assert (got.low, got.high) == (pytest.approx(0.06 - half), pytest.approx(0.06 + half))
    assert got.told
    assert got.years == pytest.approx((2 * sd * math.sqrt(12) / 0.06) ** 2)
    few = dec.evidence(months[:11])
    assert (few.months, few.gap, few.told) == (11, None, False)
    level = dec.evidence([(0.01, 0.01)] * 12)
    assert (level.gap, level.years, level.told) == (0.0, None, False)


def test_a_gap_of_3_percent_at_10_percent_needs_44_years() -> None:
    level = np.array([1.0, -1.0] * 12)
    gaps = level / level.std(ddof=1) * 0.10 / math.sqrt(12) + 0.03 / 12
    assert dec.evidence([(float(g), 0.0) for g in gaps]).years == pytest.approx(44.4, abs=0.1)
    rng = np.random.default_rng(75)
    told = sum(
        dec.evidence([(float(g), 0.0) for g in rng.normal(0.0, 0.1 / math.sqrt(12), 60)]).told
        for _ in range(2000)
    )
    assert told / 2000 == pytest.approx(0.05, abs=0.015)  # luck alone: 1 in 20


# After tax


def _base(**kw: object) -> tax.Taxed:
    return tax.Taxed((), (), (), None, 0.25, 0.25, **kw)  # type: ignore[arg-type]


ABROAD = Issuer("fund", "US")


def test_the_indexs_tax_by_hand() -> None:
    """1,000 dollars at 3.5 buy 10 units at 100; a dividend of 2 a unit at 3.6 leaves 15 after tax,
    which buy 0.15 more. At 120 and 4.0 each lot's gain is over its cost at the sale's dollar:
    the dollar's rise is inflation."""
    closes = np.array([100.0, 100.0, 120.0])
    p = _prices(closes, dividends={1: 2.0})
    x = np.array([3.5, 3.6, 4.0])
    days = _days(3)
    ix = tax.Indexes(lambda d: float(x[(d - D0).days]), None, "law")
    rows = dec.purchases(np.array([3500.0, 0.0, 0.0]), p, days, x, "IDX", 0.25)
    assert rows is not None
    worth, due = dec.index_sold(rows, 120.0, ABROAD, _base(), ix, days[2])
    assert worth == pytest.approx(10.15 * 120 * 4)
    assert due == pytest.approx(0.25 * 10.15 * (120 - 100) * 4)


def test_a_loss_returns_dividend_tax_but_the_tax_is_never_below_0() -> None:
    p, x = _prices(np.array([100.0, 100.0, 50.0]), dividends={1: 2.0}), np.ones(3)
    rows = dec.purchases(np.array([1000.0, 0, 0]), p, _days(3), x, "IDX", 0.25)
    assert rows is not None
    ix = tax.Indexes(lambda _: 1.0, None, "law")
    worth, due = dec.index_sold(rows, 50.0, ABROAD, _base(), ix, _days(3)[2])
    assert (worth, due) == (pytest.approx(10.15 * 50), 0.0)


def test_a_carried_loss_is_the_indexs_too() -> None:
    p, x = _prices(np.array([100.0, 200.0])), np.ones(2)
    rows = dec.purchases(np.array([1000.0, 0]), p, _days(2), x, "IDX", 0.25)
    assert rows is not None
    ix = tax.Indexes(lambda _: 1.0, None, "law")
    day = _days(2)[1]
    plain = dec.index_sold(rows, 200.0, ABROAD, _base(), ix, day)[1]
    carried = replace(_base(), carried=(400.0, D0.year))
    assert plain == pytest.approx(250)
    # The ledger's interest on cash is not the index's.
    cash = _base(interest=[tax.Interest(D0, 1000, 0, 0.25)])
    assert dec.index_sold(rows, 200.0, ABROAD, cash, ix, day)[1] == plain
    assert dec.index_sold(rows, 200.0, ABROAD, carried, ix, day)[1] == pytest.approx(150)


def test_an_index_sold_whole_by_the_withdrawals_still_owes_its_tax() -> None:
    p, x, days = _prices(np.array([100.0, 200.0, 200.0])), np.ones(3), _days(3)
    ix = tax.Indexes(lambda _: 1.0, None, "law")
    for out, left in ((2000.0, 0.0), (1999.0, 1.0)):
        rows = dec.purchases(np.array([1000.0, -out, 0]), p, days, x, "IDX", 0.25)
        assert rows is not None
        worth, due = dec.index_sold(rows, 200.0, ABROAD, _base(), ix, days[2])
        assert (worth, due) == (pytest.approx(left), pytest.approx(250))


def test_nothing_put_in_the_index_is_worth_nothing() -> None:
    ix = tax.Indexes(lambda _: 1.0, None, "law")
    assert dec.index_sold([], 1.0, ABROAD, _base(), ix, D0) == (0.0, 0.0)
