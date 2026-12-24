"""XY13 (ADR 0191): the real portfolio's daily value and returns against hand portfolios, a scalar
model of the time-weighted return, ``xirr`` and the split into the prices and the dollar's move."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from app.ledger import book
from app.ledger import performance as perf
from app.ledger.book import Currency, Kind, Txn, normalize
from app.planner.xirr import xirr

D0 = date(2026, 1, 1)
#: A dollar at one shekel on two days.
ONE = np.ones(2)


def _days(n: int) -> list[date]:
    return [D0 + timedelta(days=k) for k in range(n)]


def _prices(
    closes: list[float], currency: Currency = "USD", adj: list[float] | None = None
) -> perf.Prices:
    days = np.array([(D0 + timedelta(days=k)).toordinal() for k in range(len(closes))])
    c = np.array(closes, dtype=float)
    return perf.Prices(days, c, c if adj is None else np.array(adj, dtype=float), currency)


_ids = iter(range(1, 10_000))


def _t(day: int, kind: Kind, currency: Currency = "USD", account: int = 1, **kw: object) -> Txn:
    return normalize(Txn(next(_ids), account, D0 + timedelta(days=day), kind, currency, **kw))  # type: ignore[arg-type]


def _scalar_twr(value: list[float], flow: list[float]) -> list[float]:
    """The golden model: one day at a time, money in at the day's start and out at its end."""
    out: list[float] = []
    prev = 0.0
    for v, f in zip(value, flow, strict=True):
        invested = prev + f if f > 0 else prev
        made = v - f if f < 0 else v
        out.append(made / invested - 1.0 if invested > perf.EMPTY else 0.0)
        prev = v
    return out


def test_daily_returns_match_the_scalar_model_on_random_ledgers() -> None:
    rng = np.random.default_rng(13)
    for _ in range(200):
        n = int(rng.integers(1, 60))
        value = np.where(rng.random(n) < 0.15, 0.0, rng.uniform(1, 1000, n))
        flow = np.where(rng.random(n) < 0.3, rng.uniform(-500, 500, n), 0.0)
        got = perf.daily_returns(value, flow)
        np.testing.assert_allclose(got, _scalar_twr(value.tolist(), flow.tolist()), 1e-12, 1e-12)


def _run(
    txns: list[Txn],
    prices: dict[str, perf.Prices],
    n: int,
    x: list[float] | None = None,
    account: perf.Account | None = None,
) -> tuple[perf.Values, np.ndarray, list[date]]:
    days = _days(n)
    rate = np.array(x if x is not None else [1.0] * n)
    acc = account or perf.Account(1, "brokerage", "USD")
    return perf.values(acc, txns, days, prices.get, rate), rate, days


def test_a_deposit_mid_period_leaves_the_twr_alone_and_moves_the_mwr() -> None:
    """Day 0: 1,000 in, 10 at 100. Day 1: 110. Day 100: 1,100 in, 10 at 110. Day 199: 121.
    TWR = 1.1 * 1.1 - 1 = 21%; MWR is xirr of the same flows."""
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(100, "deposit", amount=1100),
        _t(100, "buy", symbol="AAA", units=10, amount=1100),
    ]
    closes = [100.0] + [110.0] * 198 + [121.0]
    v, x, days = _run(txns, {"AAA": _prices(closes)}, 200)
    value, flow = perf.in_view(v, x, "USD")
    assert (value[0], value[1], value[99], value[100], value[199]) == (1000, 1100, 1100, 2200, 2420)
    assert flow.sum() == 2100
    (since, *_) = perf.periods(days, v, x, "USD", None)
    assert since.twr == pytest.approx(0.21, rel=1e-12)
    want = xirr([d.toordinal() for d in (days[0], days[100], days[199])], [-1000, -1100, 2420])
    assert want is not None
    assert since.mwr == pytest.approx(want, rel=1e-12)
    assert since.profit == pytest.approx(2420 - 2100)


def test_a_dividend_is_cash_and_its_net_is_return() -> None:
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(1, "dividend", symbol="AAA", amount=60, tax=10),
    ]
    v, x, days = _run(txns, {"AAA": _prices([100, 100])}, 2)
    (since, *_) = perf.periods(days, v, x, "USD", None)
    assert since.twr == pytest.approx(0.05, rel=1e-12)


def test_a_dollar_move_with_flat_prices_is_all_the_dollars() -> None:
    """A dollar holding, the price flat, the dollar from 3.5 to 3.85: +10% in shekels, 0 in dollars;
    the prices made nothing and the dollar made 1,000 * 0.35."""
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
    ]
    v, x, days = _run(txns, {"AAA": _prices([100, 100])}, 2, x=[3.5, 3.85])
    (shekels, *_) = perf.periods(days, v, x, "ILS", None)
    (dollars, *_) = perf.periods(days, v, x, "USD", None)
    assert shekels.twr == pytest.approx(0.10, rel=1e-12)
    assert dollars.twr == pytest.approx(0.0, abs=1e-15)
    assert shekels.prices == pytest.approx(0.0, abs=1e-9)
    assert shekels.dollar == pytest.approx(350.0)
    assert dollars.prices is None


def test_the_prices_and_the_dollar_add_up_to_the_profit() -> None:
    rng = np.random.default_rng(7)
    n = 40
    closes = (100 * np.cumprod(1 + rng.normal(0, 0.02, n))).tolist()
    x = (3.6 * np.cumprod(1 + rng.normal(0, 0.005, n))).tolist()
    txns = [
        _t(0, "deposit", amount=5000),
        _t(0, "deposit", "ILS", amount=2000),
        _t(1, "buy", symbol="AAA", units=20, amount=20 * closes[1]),
        _t(9, "deposit", amount=700),
        _t(15, "sell", symbol="AAA", units=5, amount=5 * closes[15], fee=2),
        _t(20, "withdrawal", "ILS", amount=300),
    ]
    v, rate, days = _run(txns, {"AAA": _prices(closes)}, n, x=x)
    for p in perf.periods(days, v, rate, "ILS", None):
        assert p.prices is not None
        assert p.dollar is not None
        assert p.prices + p.dollar == pytest.approx(p.profit, rel=1e-9)


def test_units_before_a_recorded_split_are_worth_the_split_adjusted_close() -> None:
    """10 bought at 400 before a 4:1 split on day 2: Yahoo's split-adjusted closes are 100 every
    day, the value 4,000 throughout."""
    txns = [
        _t(0, "opening_lot", symbol="AAA", units=10, amount=4000),
        _t(2, "split", symbol="AAA", ratio=4),
    ]
    v, x, _ = _run(txns, {"AAA": _prices([100, 100, 100, 100])}, 4)
    value, _ = perf.in_view(v, x, "USD")
    np.testing.assert_allclose(value, [4000, 4000, 4000, 4000])


def test_a_holding_before_its_first_bar_counts_at_its_cost() -> None:
    """Bought on day 0 at 1,000 (with a fee of 5); its bars start on day 2 at 110."""
    days = np.array([(D0 + timedelta(days=k)).toordinal() for k in (2, 3)])
    late = perf.Prices(days, np.array([110.0, 121.0]), np.array([110.0, 121.0]), "USD")
    txns = [_t(0, "opening_lot", symbol="AAA", units=10, amount=1000, fee=5)]
    v, x, days_ = _run(txns, {"AAA": late}, 4)
    value, flow = perf.in_view(v, x, "USD")
    np.testing.assert_allclose(value, [1005, 1005, 1100, 1210])
    np.testing.assert_allclose(flow, [1005, 0, 0, 0])
    assert v.warnings == ["AAA: at its cost before its first bar (2026-01-03)"]
    (since, *_) = perf.periods(days_, v, x, "USD", None)
    assert since.twr == pytest.approx(1210 / 1005 - 1, rel=1e-12)


def test_a_symbol_with_no_price_counts_at_cost_and_a_stale_close_is_carried() -> None:
    txns = [
        _t(0, "opening_lot", symbol="ZZZ", units=1, amount=50),
        _t(0, "opening_lot", symbol="AAA", units=1, amount=100),
    ]
    v, x, _ = _run(txns, {"AAA": _prices([100])}, 10)
    value, _ = perf.in_view(v, x, "USD")
    assert value[-1] == 150
    assert v.warnings == [
        "ZZZ: no price, counted at its cost",
        "AAA: price carried from 2026-01-01",
    ]


def test_a_balance_in_an_account_with_securities_is_a_check() -> None:
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(1, "balance", amount=1150),
    ]
    v, x, _ = _run(txns, {"AAA": _prices([100, 110])}, 2)
    value, _ = perf.in_view(v, x, "USD")
    assert value[-1] == 1100
    assert v.anchors == [perf.Anchor(1, D0 + timedelta(days=1), 1150, 1100, "USD", False)]


def test_replay_ends_where_run_does() -> None:
    txns = [
        _t(0, "deposit", amount=1000),
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(3, "sell", symbol="AAA", units=4, amount=480),
        _t(5, "split", symbol="AAA", ratio=2),
    ]
    last = None
    for _, state in book.replay(txns, lambda _: None):
        last = (state.cash.copy(), {k: h.units for k, h in state.holdings.items() if h.lots})
    whole = book.run(txns, lambda _: None)
    assert last == (whole.cash, {k: h.units for k, h in whole.holdings.items()})


def _fund(basket: perf.Basket | None, currency: Currency = "ILS") -> perf.Account:
    return perf.Account(1, "study_fund", currency, basket)


def test_a_fund_without_a_basket_steps_from_balance_to_balance() -> None:
    txns = [
        _t(0, "balance", "ILS", amount=100_000),
        _t(2, "deposit", "ILS", amount=1_000),
        _t(4, "balance", "ILS", amount=103_000),
    ]
    v, x, days = _run(txns, {}, 6, account=_fund(None))
    value, flow = perf.in_view(v, x, "ILS")
    np.testing.assert_allclose(value, [100_000, 100_000, 101_000, 101_000, 103_000, 103_000])
    np.testing.assert_allclose(flow, [100_000, 0, 1_000, 0, 0, 0])
    assert v.anchors == [perf.Anchor(1, days[4], 103_000, 101_000, "ILS", True)]
    (since, *_) = perf.periods(days, v, x, "ILS", None)
    assert since.twr == pytest.approx(103_000 / 101_000 - 1, rel=1e-12)


def test_a_basket_moves_a_fund_between_balances_with_its_fees_and_the_dollar() -> None:
    """A shekel fund on 60% a dollar index (half hedged), 40% cash, 0.5% a year and 1% of each
    deposit (at the day's start): each day against a scalar model, then the next balance
    re-anchors it."""
    adj = [100.0, 102.0, 101.0, 105.0, 104.0]
    x = [3.5, 3.6, 3.55, 3.7, 3.7]
    basket = perf.Basket((("IDX", 0.6),), cash=0.4, fee_balance=0.005, fee_deposit=0.01, hedged=0.5)
    txns = [
        _t(0, "balance", "ILS", amount=100_000),
        _t(2, "deposit", "ILS", amount=2_000),
        _t(4, "balance", "ILS", amount=106_000),
    ]
    v, rate, _ = _run(txns, {"IDX": _prices(adj, adj=adj)}, 5, x=x, account=_fund(basket))
    value, _ = perf.in_view(v, rate, "ILS")
    fee = (1 - 0.005) ** (1 / 365.25)
    want = [100_000.0]
    for t in range(1, 4):
        local = adj[t] / adj[t - 1] - 1
        fx = x[t] / x[t - 1] - 1
        member = (1 + local) * (1 + 0.5 * fx) - 1
        start = want[-1] + (2_000 * 0.99 if t == 2 else 0)  # a deposit at the day's start
        want.append(start * (1 + 0.6 * member) * fee)
    np.testing.assert_allclose(value[:4], want, rtol=1e-12)
    assert value[4] == 106_000
    (anchor,) = v.anchors
    assert anchor.anchored
    local = adj[4] / adj[3] - 1
    assert anchor.estimate == pytest.approx(want[3] * (1 + 0.6 * local) * fee, rel=1e-12)


def test_interest_is_a_return_and_not_money_put_in() -> None:
    """RM11: 1,000 in cash that earned 30 less 4 of tax is 1,026, in an account and in a fund."""
    interest = _t(2, "interest", "ILS", amount=30, tax=4)
    broker = perf.Account(1, "brokerage", "ILS")
    deposit, balance = (_t(0, k, "ILS", amount=1_000) for k in ("deposit", "balance"))
    for account, start in ((broker, deposit), (_fund(perf.Basket((), cash=1)), balance)):
        v, x, _ = _run([start, interest], {}, 4, account=account)
        value, flow = perf.in_view(v, x, "ILS")
        np.testing.assert_allclose(value, [1_000, 1_000, 1_026, 1_026])
        np.testing.assert_allclose(flow, [1_000, 0, 0, 0])


def test_a_basket_member_with_no_bar_yet_adds_nothing_and_is_flagged() -> None:
    days = np.array([(D0 + timedelta(days=k)).toordinal() for k in (2, 3)])
    late = perf.Prices(days, np.array([10.0, 11.0]), np.array([10.0, 11.0]), "ILS")
    basket = perf.Basket((("NEW", 1.0),))
    txns = [_t(0, "balance", "ILS", amount=1000)]
    v, x, _ = _run(txns, {"NEW": late}, 4, account=_fund(basket))
    value, _ = perf.in_view(v, x, "ILS")
    np.testing.assert_allclose(value, [1000, 1000, 1000, 1100])
    assert v.warnings == ["NEW: no bar before 2026-01-02, 0 in the basket until then"]


def test_a_model_portfolio_is_never_in_the_real_total() -> None:
    items = {
        1: perf.Account(1, "brokerage", "ILS"),
        2: perf.Account(2, "model", "ILS", perf.Basket((("IDX", 1.0),))),
    }
    assert [a.id for a in perf.accounts_of(items, None)] == [1]
    assert [a.id for a in perf.accounts_of(items, 2)] == [2]


def test_periods_start_at_the_later_of_their_own_start_and_the_portfolios() -> None:
    n = 500
    first = D0 - timedelta(days=n - 1)
    days = [first + timedelta(days=k) for k in range(n)]
    value = np.linspace(100, 200, n)
    flow = np.zeros(n)
    flow[0] = 100
    v = perf.Values(value, np.zeros(n), flow, np.zeros(n))
    got = {p.name: p for p in perf.periods(days, v, np.ones(n), "ILS", None)}
    assert got["Since start"].start == first
    assert got["Year to date"].start == D0
    assert got["1 year"].start == D0 - timedelta(days=364)
    assert got["Since start"].twr == pytest.approx(1.0, rel=1e-12)
    assert got["Since start"].twr_yearly == pytest.approx(2.0 ** (365.25 / n) - 1, rel=1e-12)
    assert got["Year to date"].twr_yearly is None


def test_the_benchmark_is_in_the_views_currency() -> None:
    bench = _prices([100, 110], "USD")
    days = _days(2)
    x = np.array([3.5, 3.85])
    growth = perf.benchmark_growth(bench, days, x, "ILS")
    np.testing.assert_allclose(growth, [350, 423.5])
    v = perf.Values(np.array([100.0, 121.0]), np.zeros(2), np.array([100.0, 0]), np.zeros(2))
    (since, *_) = perf.periods(days, v, x, "ILS", growth)
    assert since.benchmark == pytest.approx(423.5 / 350 - 1, rel=1e-12)


def test_a_holding_recorded_in_shekels_is_valued_at_its_dollar_close_in_shekels() -> None:
    """10 AAA (priced in dollars) bought in shekels: worth 10 * $100 * 3.7 on day 1."""
    txns = [_t(0, "opening_lot", "ILS", symbol="AAA", units=10, amount=3_500)]
    v, _, _ = _run(txns, {"AAA": _prices([100, 100])}, 2, x=[3.5, 3.7])
    np.testing.assert_allclose(v.ils, [3_500, 3_700])
    assert v.usd.tolist() == [0, 0]


def test_a_fee_typed_after_a_balance_on_its_day_is_in_the_balance() -> None:
    """A balance is the end of its day: the day's fee, whatever its id, is already in it."""
    txns = [
        _t(0, "balance", "ILS", amount=100_000),
        _t(5, "balance", "ILS", amount=99_000),
        _t(5, "fee", "ILS", amount=500),
    ]
    v, x, _ = _run(txns, {}, 6, account=_fund(None))
    value, _ = perf.in_view(v, x, "ILS")
    assert value[5] == 99_000
    assert v.anchors[0].estimate == 99_500


def test_a_deposit_day_in_a_fund_returns_the_baskets_return() -> None:
    """A deposit at the day's start grows with the basket that day: the time-weighted return of
    the day is the basket's 10%."""
    basket = perf.Basket((("IDX", 1.0),))
    txns = [_t(0, "balance", "ILS", amount=100), _t(1, "deposit", "ILS", amount=100)]
    v, x, _ = _run(txns, {"IDX": _prices([10, 11], "ILS")}, 2, account=_fund(basket))
    value, flow = perf.in_view(v, x, "ILS")
    assert value[1] == pytest.approx(220)
    assert perf.daily_returns(value, flow)[1] == pytest.approx(0.10, rel=1e-12)


@pytest.mark.parametrize("to", [1, 2])
def test_money_moved_between_funds_earns_its_day_once(to: int) -> None:
    """The review of RM11: 1,000 moved on a day of +10% to a fund of the same basket, or out and
    back into the same one, are 1,100 and +10% (the money out at the day's end read +20%)."""
    basket = perf.Basket((("IDX", 1.0),))
    txns = [
        _t(0, "balance", "ILS", amount=1_000),
        _t(1, "withdrawal", "ILS", amount=1_000),
        _t(1, "deposit", "ILS", account=to, amount=1_000),
    ]
    prices = {"IDX": _prices([10, 11], "ILS")}
    parts = [
        perf.values(perf.Account(i, "study_fund", "ILS", basket), txns, _days(2), prices.get, ONE)
        for i in (1, 2)
    ]
    value, flow = perf.in_view(perf.together(parts, 2), ONE, "ILS")
    assert value[1] == pytest.approx(1_100)
    assert perf.daily_returns(value, flow)[1] == pytest.approx(0.10, rel=1e-12)


@pytest.mark.parametrize("close", [9, 11])
def test_a_fund_taken_out_whole_is_worth_nothing(close: float) -> None:
    """The review of RM11: at the day's end the basket's move of the day stayed behind for good,
    100 below 0 or above it."""
    txns = [_t(0, "balance", "ILS", amount=1_000), _t(1, "withdrawal", "ILS", amount=1_000)]
    basket = perf.Basket((("IDX", 1.0),))
    v, _, _ = _run(txns, {"IDX": _prices([10, close, 12], "ILS")}, 3, account=_fund(basket))
    assert v.ils.tolist() == [1_000, 0, 0]


def test_a_balance_in_the_other_currency_is_anchored_in_its_own() -> None:
    txns = [_t(0, "balance", "ILS", amount=37_000), _t(1, "balance", "USD", amount=10_000)]
    v, _, _ = _run(txns, {}, 2, x=[3.7, 3.7], account=_fund(None))
    (anchor,) = v.anchors
    assert (anchor.balance, anchor.estimate, anchor.currency) == (10_000, 10_000, "USD")
    assert v.ils[1] == pytest.approx(37_000)


def test_a_split_after_the_last_unit_was_sold_puts_right_the_days_before_it() -> None:
    """10 bought and sold at 400, a 4:1 split a day later: Yahoo's closes before it are 100."""
    trades = [
        _t(0, "deposit", amount=4000),
        _t(0, "buy", symbol="AAA", units=10, amount=4000),
        _t(2, "sell", symbol="AAA", units=10, amount=4000),
    ]
    prices = {"AAA": _prices([100.0] * 5)}
    without, _, _ = _run(trades, prices, 5)
    assert without.usd.tolist() == [1000, 1000, 4000, 4000, 4000]
    v, _, _ = _run([*trades, _t(3, "split", symbol="AAA", ratio=4)], prices, 5)
    assert v.usd.tolist() == [4000] * 5


@pytest.mark.parametrize("again", [False, True])
def test_a_typed_price_is_a_units_of_its_day_across_a_split(again: bool) -> None:
    """100 units at a typed 50 on day 0, a 2:1 split on day 1 and 25 typed on day 2, or no price
    after the split: worth 5,000 every day (RM11's review: carried over the split it was 10,000)."""
    split = _t(1, "split", "ILS", symbol="OWN", ratio=2)
    rows = [(D0, 50.0), (D0 + timedelta(days=2), 25.0)]
    typed = perf.typed_prices(rows if again else rows[:1], [split], "ILS")
    txns = [_t(0, "opening_lot", "ILS", symbol="OWN", units=100, amount=4_000), split]
    v, _, _ = _run(txns, {"OWN": typed}, 4)
    assert v.ils.tolist() == [5_000] * 4


def test_a_typed_price_holds_in_an_account_that_sold_before_the_split() -> None:
    """The review of RM11: 100 units at a typed 100, sold on day 2; the 10:1 split of day 3 is
    typed in another account, and divided this one's past by ten."""
    split = _t(3, "split", "ILS", account=2, symbol="OWN", ratio=10)
    typed = perf.typed_prices([(D0, 100.0), (D0 + timedelta(days=4), 10.0)], [split], "ILS")
    txns = [
        _t(0, "opening_lot", "ILS", symbol="OWN", units=100, amount=10_000),
        _t(2, "sell", "ILS", symbol="OWN", units=100, amount=10_000),
    ]
    v, _, _ = _run(txns, {"OWN": typed}, 5)
    assert v.ils.tolist() == [10_000] * 5


def test_a_typed_price_holds_in_an_account_that_booked_the_split_on_another_day() -> None:
    """The review of RM11: the 10:1 split of day 1 is booked here on day 3, and the days between
    were a tenth. The 2:1 one of day 4 came after the last unit was sold."""
    splits = [
        _t(1, "split", "ILS", account=2, symbol="OWN", ratio=10),
        _t(4, "split", "ILS", account=2, symbol="OWN", ratio=2),
    ]
    typed = perf.typed_prices([(D0, 100.0)], splits, "ILS")
    txns = [
        _t(0, "opening_lot", "ILS", symbol="OWN", units=10, amount=900),
        _t(3, "split", "ILS", symbol="OWN", ratio=10),
        _t(3, "sell", "ILS", symbol="OWN", units=100, amount=1_000),
    ]
    v, _, _ = _run(txns, {"OWN": typed}, 6)
    assert v.ils.tolist() == [1_000] * 6


def test_a_split_the_bars_do_not_count_yet_changes_no_value() -> None:
    """Bars read on day 1 at 40, a 4:1 split typed for day 3: 10 units are 400 before it, and 40 of
    a carried 40 / 4 after it (RM11's review: every day before it was four times its value)."""
    bars = replace(_prices([40.0, 40.0]), read=D0 + timedelta(days=1))
    txns = [
        _t(0, "opening_lot", symbol="AAA", units=10, amount=400),
        _t(3, "split", symbol="AAA", ratio=4),
    ]
    v, _, _ = _run(txns, {"AAA": bars}, 5)
    assert v.usd.tolist() == [400] * 5


def test_taking_the_money_out_is_no_loss() -> None:
    """RM11's review: 10,000 dollars all taken out on a day the dollar fell 2% read as -100%, and
    the growth stayed at 0 after it."""
    txns = [_t(0, "deposit", amount=10_000), _t(1, "withdrawal", amount=10_000)]
    v, x, _ = _run(txns, {}, 3, x=[4.0, 3.92, 3.92])
    value, flow = perf.in_view(v, x, "ILS")
    np.testing.assert_allclose(perf.daily_returns(value, flow), [0, -0.02, 0], atol=1e-12)
    # Half of it out on a day of +1% is a day of +1%.
    assert perf.daily_returns(np.array([100.0, 51.0]), np.array([0.0, -50.0]))[1] == (
        pytest.approx(0.01)
    )


def test_buys_with_no_deposit_count_their_cost_as_money_put_in() -> None:
    """Trades alone (a broker's file with no deposits): the cash shortfall is a flow, so the
    time-weighted return is the price's 101 -> 102."""
    txns = [_t(0, "buy", symbol="AAA", units=10, amount=1010)]
    v, x, days = _run(txns, {"AAA": _prices([101, 102])}, 2)
    value, flow = perf.in_view(v, x, "USD")
    np.testing.assert_allclose(value, [1010, 1020])
    np.testing.assert_allclose(flow, [1010, 0])
    (since, *_) = perf.periods(days, v, x, "USD", None)
    assert since.twr == pytest.approx(102 / 101 - 1, rel=1e-12)
    assert v.warnings == [
        "USD cash below 0 (no deposit typed): the shortfall counted as money put in"
    ]


def test_a_deposit_typed_after_the_buy_it_paid_for_is_not_counted_twice() -> None:
    """The shortfall of a buy before its deposit is money put in; the deposit, when it comes, is
    that money, not another 1,000 of cash: the value stays the holding's."""
    txns = [
        _t(0, "buy", symbol="AAA", units=10, amount=1000),
        _t(2, "deposit", amount=1000),
    ]
    v, x, _ = _run(txns, {"AAA": _prices([100] * 4)}, 4)
    value, flow = perf.in_view(v, x, "USD")
    np.testing.assert_allclose(value, [1000] * 4)
    np.testing.assert_allclose(flow, [1000, 0, 0, 0])
    assert not v.warnings


def test_a_deposit_after_a_sale_covered_the_shortfall_and_an_opening_lot_add_their_money() -> None:
    """Only a deposit fills a shortfall, and only what the book's cash lacked before it: after a
    sale covered it, a deposit and an opening lot are new money, all of it."""
    txns = [
        _t(0, "buy", symbol="AAA", units=1, amount=100),
        _t(1, "sell", symbol="AAA", units=1, amount=200),
        _t(2, "deposit", amount=500),
        _t(3, "opening_lot", symbol="BBB", units=1, amount=50),
    ]
    v, x, _ = _run(txns, {"AAA": _prices([100] * 5), "BBB": _prices([50] * 5)}, 5)
    value, flow = perf.in_view(v, x, "USD")
    np.testing.assert_allclose(flow, [100, 0, 500, 50, 0])
    np.testing.assert_allclose(value, [100, 200, 700, 750, 750])


def test_cash_in_dollars_with_no_trade_moves_with_the_dollar() -> None:
    """A shekel account with $10,000 and no trade: +10% in shekels as the dollar goes 3.5 -> 3.85,
    all of it the dollar's; a conversion keeps its commission."""
    acc = perf.Account(1, "cash", "ILS")
    txns = [_t(0, "deposit", amount=10_000)]
    v, x, days = _run(txns, {}, 2, x=[3.5, 3.85], account=acc)
    (since, *_) = perf.periods(days, v, x, "ILS", None)
    assert since.twr == pytest.approx(0.10, rel=1e-12)
    assert since.dollar == pytest.approx(3_500)
    fx = [*txns, _t(1, "fx", amount=1_000, fee=10, to_currency="ILS", to_amount=3_850)]
    v2, _, _ = _run(fx, {}, 2, x=[3.5, 3.85], account=acc)
    assert v2.usd[1] == pytest.approx(8_990)
    assert v2.ils[1] == pytest.approx(3_850)


def test_a_funds_first_balance_on_a_deposit_day_is_money_put_in() -> None:
    """An empty fund: 1,000 deposited and its first report of 100,000 on the same day: all of it
    came in (no return that day), and no balance is an anchor."""
    txns = [_t(0, "deposit", "ILS", amount=1_000), _t(0, "balance", "ILS", amount=100_000)]
    v, x, _ = _run(txns, {}, 1, account=_fund(None))
    value, flow = perf.in_view(v, x, "ILS")
    assert (value[0], flow[0]) == (100_000, 100_000)
    assert perf.daily_returns(value, flow)[0] == 0
    assert v.anchors == []


def test_a_benchmark_listed_after_the_start_counts_from_its_first_close() -> None:
    days = _days(3)
    bench = np.array([np.nan, 50.0, 55.0])
    v = perf.Values(np.array([100.0, 100, 100]), np.zeros(3), np.array([100.0, 0, 0]), np.zeros(3))
    (since, *_) = perf.periods(days, v, np.ones(3), "ILS", bench)
    assert since.benchmark == pytest.approx(0.10, rel=1e-12)
