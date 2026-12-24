"""RM8 (ADR 0238): each sale's money followed against a scalar model that holds units and cash, the
interval of the mean against one written out by hand and against the runs it should hold the truth
in, and the gains sold against every possible pick."""

from __future__ import annotations

import itertools
import math
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger import after_sale as aft
from app.ledger import performance as perf
from app.ledger.book import Currency, Kind, Txn, normalize
from app.planner.deposits import add_months

D0 = date(2024, 1, 1)
N = 800
DAYS = [D0 + timedelta(days=k) for k in range(N)]
_ids = itertools.count(1)


def _t(day: int, kind: Kind, currency: Currency = "USD", account: int = 1, **kw: object) -> Txn:
    return normalize(Txn(next(_ids), account, D0 + timedelta(days=day), kind, currency, **kw))  # type: ignore[arg-type]


def _bars(closes: np.ndarray, currency: Currency = "USD", first: int = 0) -> perf.Prices:
    days = np.array([D0.toordinal() + first + k for k in range(len(closes))])
    return perf.Prices(days, closes, closes, currency)


def _world(
    prices: dict[str, perf.Prices],
    x: np.ndarray | None = None,
    view: perf.View = "USD",
    days: list[date] = DAYS,
) -> aft.World:
    return aft.World(days, np.ones(len(days)) if x is None else x, prices.get, view)


def _walk(seed: int, n: int = N) -> np.ndarray:
    return 100 * np.cumprod(1 + np.random.default_rng(seed).normal(0, 0.02, n))


# What a sale's money bought


def test_the_money_goes_to_the_accounts_next_buys_until_it_is_used() -> None:
    txns = [
        _t(0, "deposit", amount=1e6),
        _t(0, "buy", symbol="A", units=10, amount=1000.0),
        _t(100, "sell", symbol="A", units=10, amount=1010.0, fee=10.0),
        _t(100, "buy", symbol="B", units=1, amount=245.0, fee=5.0),  # a quarter
        _t(120, "buy", account=2, symbol="Z", units=1, amount=500.0),  # another account's
        _t(130, "buy", symbol="C", units=1, amount=500.0),  # the 30th day: a half
        _t(131, "buy", symbol="D", units=1, amount=500.0),  # a day late
    ]
    [sale] = aft.sales(txns, _world({}))
    assert [(i.symbol, i.day, i.share) for i in sale.into] == [
        ("B", DAYS[100], pytest.approx(0.25)),
        ("C", DAYS[130], pytest.approx(0.5)),
    ]
    assert (sale.amount, sale.fee, sale.back) == (1010.0, 10.0, False)


def test_a_buy_is_paid_once_the_earlier_sale_first() -> None:
    txns = [
        _t(0, "opening_lot", symbol="A", units=1, amount=1.0),
        _t(0, "opening_lot", symbol="B", units=1, amount=1.0),
        _t(10, "sell", symbol="A", units=0.5, amount=300.0),
        _t(10, "sell", symbol="A", units=0.5, amount=300.0),  # one sale with the row above
        _t(20, "sell", symbol="B", units=1, amount=400.0),
        _t(25, "buy", symbol="C", units=1, amount=800.0),
    ]
    a, b = aft.sales(txns, _world({}))
    assert (a.symbol, a.amount, [i.share for i in a.into]) == ("A", 600.0, [pytest.approx(1.0)])
    assert (b.symbol, [i.share for i in b.into]) == ("B", [pytest.approx(0.5)])


def test_a_sale_whose_money_went_back_into_it() -> None:
    def back(again: float) -> bool:
        txns = [
            _t(0, "opening_lot", symbol="A", units=1, amount=1.0),
            _t(10, "sell", symbol="A", units=1, amount=100.0),
            _t(12, "buy", symbol="A", units=1, amount=again),
            _t(12, "buy", symbol="B", units=1, amount=100.0),
        ]
        return aft.sales(txns, _world({}))[0].back

    assert back(60.0)
    assert not back(40.0)


def test_units_sold_on_the_day_they_were_bought_are_no_sales() -> None:
    """By the day's close they are money again: only what the day's sales left of its buys took a
    sale's money."""

    def into(held: float, bought: float, sold: float) -> list[float]:
        txns = [
            _t(0, "opening_lot", symbol="A", units=max(held, 1e-6), amount=1.0),
            _t(10, "buy", symbol="A", units=bought / 2, amount=50.0 * bought),
            _t(10, "buy", symbol="A", units=bought / 2, amount=50.0 * bought),
            _t(10, "sell", symbol="A", units=sold, amount=100.0 * sold),
        ]
        return [i.share for i in aft.sales(txns, _world({}))[0].into]

    assert into(0, 10, 10) == [pytest.approx(1e-7, abs=1e-6)]  # in and out in a day
    assert sum(into(10, 10, 10)) == pytest.approx(1.0)  # the old units went, the new ones came
    assert sum(into(6, 10, 10)) == pytest.approx(0.6)  # 4 of the new ones went too
    # Two day trades did not pay for each other, nor another sale of the day for them.
    day = [
        _t(0, "opening_lot", symbol="C", units=1, amount=1.0),
        _t(10, "sell", symbol="C", units=1, amount=1000.0),
        *(_t(10, "buy", symbol=s, units=10, amount=1000.0) for s in "AB"),
        *(_t(10, "sell", symbol=s, units=10, amount=1010.0) for s in "AB"),
    ]
    assert [(s.symbol, s.into) for s in aft.sales(day, _world({}))] == [
        ("C", []),
        ("A", []),
        ("B", []),
    ]
    # An opening lot of the day goes first: what was bought after it is the money coming back.
    opened = [
        _t(10, "opening_lot", symbol="A", units=10, amount=500.0),
        _t(10, "sell", symbol="A", units=10, amount=1000.0),
        _t(10, "buy", symbol="A", units=10, amount=1000.0),
    ]
    assert aft.sales(opened, _world({}))[0].back


@given(st.integers(0, 10_000), st.sampled_from(["ILS", "USD"]), st.sampled_from(["ILS", "USD"]))
def test_the_returns_match_a_scalar_model_of_units_and_cash(
    seed: int, view: perf.View, currency: Currency
) -> None:
    """A sale of A in ``currency``, then B bought in dollars and C in shekels with a part of it each
    (converted at the day's rate). The model is a purse: units and cash, day by day."""
    rng = np.random.default_rng(seed)
    x = 3.6 * np.cumprod(1 + rng.normal(0, 0.005, N))
    a, b, c, index = (_walk(seed + k) for k in range(1, 5))
    prices = {"A": _bars(a), "B": _bars(b), "C": _bars(c, "ILS"), "I": _bars(index)}
    sold, first, second = 50, 50 + int(rng.integers(0, 31)), 50 + int(rng.integers(0, 31))
    money, fee = 1000.0, 7.0
    spent_b, spent_c = 200.0, 900.0  # dollars, shekels
    txns = [
        _t(0, "opening_lot", currency, symbol="A", units=5, amount=1.0),
        _t(sold, "sell", currency, symbol="A", units=5, amount=money + fee, fee=fee),
        _t(first, "buy", symbol="B", units=1, amount=spent_b - 2.0, fee=2.0),
        _t(second, "buy", "ILS", symbol="C", units=1, amount=spent_c),
    ]
    world = _world(prices, x, view)
    [sale] = aft.sales(txns, world)
    for got in aft.after(sale, world, "I"):
        end = (add_months(DAYS[sold], got.months) - D0).days
        cash, units_b, units_c = money, 0.0, 0.0
        for day in range(sold, end + 1):
            buys = [("B", spent_b, "USD")] if day == first else []
            if day == second:
                buys.append(("C", spent_c, "ILS"))
            for symbol, spent, paid in buys:
                rate = 1.0 if paid == currency else x[day] if currency == "ILS" else 1 / x[day]
                took = min(spent * rate, cash)
                cash -= took
                part = took / rate / spent
                if symbol == "B":
                    units_b = part * spent_b / b[day]
                else:
                    units_c = part * spent_c / c[day]
        dollars = units_b * b[end] + (units_c * c[end] + cash * (currency == "ILS")) / x[end]
        dollars += cash * (currency == "USD")
        before = money if currency == "USD" else money / x[sold]
        fx = x[end] / x[sold] if view == "ILS" else 1.0
        assert got.into == pytest.approx(dollars / before * fx - 1.0)
        assert got.sold == pytest.approx(a[end] / a[sold] * fx - 1.0)
        assert got.index == pytest.approx(index[end] / index[sold] * fx - 1.0)


def test_the_shares_are_the_same_in_either_view() -> None:
    x = np.linspace(3.0, 4.0, N)
    txns = [
        _t(0, "opening_lot", symbol="A", units=1, amount=1.0),
        _t(10, "sell", symbol="A", units=1, amount=1000.0),
        _t(40, "buy", symbol="B", units=1, amount=600.0),
    ]
    for view in ("ILS", "USD"):
        [sale] = aft.sales(txns, _world({}, x, view))
        assert [i.share for i in sale.into] == [pytest.approx(0.6)]


def test_nothing_bought_is_cash_and_moves_with_its_currency() -> None:
    x = np.linspace(3.0, 4.0, N)
    txns = [
        _t(0, "opening_lot", symbol="A", units=1, amount=1.0),
        _t(10, "sell", symbol="A", units=1, amount=100.0),
    ]
    flat = {"A": _bars(np.full(N, 100.0))}
    [sale] = aft.sales(txns, _world(flat, x))
    assert [a.into for a in aft.after(sale, _world(flat, x), None)] == [0.0] * 4
    year = aft.after(sale, _world(flat, x, "ILS"), None)[-1]
    end = (add_months(DAYS[10], 12) - D0).days
    assert year.into == pytest.approx(x[end] / x[10] - 1.0)
    assert year.index is None


def test_too_early_and_no_price() -> None:
    txns = [
        _t(0, "opening_lot", symbol="A", units=2, amount=1.0),
        _t(10, "sell", symbol="A", units=1, amount=100.0),
        _t(12, "buy", symbol="B", units=1, amount=100.0),
    ]
    # A stops trading 60 days in: a month on is known, three months on is not.
    prices = {"A": _bars(np.full(60, 10.0)), "B": _bars(np.full(N, 10.0))}
    world = _world(prices, days=DAYS[:120])
    [sale] = aft.sales(txns, world)
    month, quarter, half, _ = aft.after(sale, world, None)
    assert (month.sold, month.into) == (0.0, 0.0)
    assert (quarter.sold, quarter.into) == (None, 0.0)
    assert (half.sold, half.into) == (None, None)
    assert world.missing == {"A"}


def test_a_typed_price_of_before_a_split_is_a_unit_of_before_it() -> None:
    """100 typed until a 2:1 split and 50 after it: nothing was made; bars of the same closes are
    in the split's terms already, and halved."""
    split = _t(20, "split", symbol="A", ratio=2.0)
    txns = [
        _t(0, "opening_lot", symbol="A", units=1, amount=1.0),
        _t(10, "sell", symbol="A", units=0.5, amount=100.0),
        split,
    ]
    closes = np.where(np.arange(N) < 20, 100.0, 50.0)
    typed = perf.typed_prices(list(zip(DAYS, closes.tolist(), strict=True)), [split], "USD")
    [sale] = aft.sales(txns, _world({"A": typed}))
    assert aft.after(sale, _world({"A": typed}), None)[0].sold == pytest.approx(0.0)
    assert aft.after(sale, _world({"A": _bars(closes)}), None)[0].sold == pytest.approx(-0.5)


# The mean


def _far(gaps: list[float]) -> list[tuple[date, float]]:
    return [(D0 + timedelta(days=400 * k), g) for k, g in enumerate(gaps)]


def test_far_apart_the_interval_is_the_plain_one() -> None:
    gaps = [0.1, -0.2, 0.05, 0.3, -0.1, 0.0, 0.2, 0.15, -0.05, 0.12]
    got = aft.mean_of(_far(gaps), 12)
    assert (got.n, got.windows) == (10, 10)
    half = 2.262 * np.std(gaps, ddof=1) / math.sqrt(10)
    assert got.mean == pytest.approx(np.mean(gaps))
    assert got.high == pytest.approx(np.mean(gaps) + half, rel=1e-3)
    assert not got.told
    assert aft.mean_of(_far([0.1 + g / 100 for g in gaps]), 12).told


def test_under_ten_sales_there_is_no_mean_and_in_one_window_no_interval() -> None:
    assert aft.mean_of(_far([0.1] * 9), 12) == aft.Mean(9, 9)
    assert aft.mean_of([], 1) == aft.Mean(0, 0)
    together = aft.mean_of([(D0 + timedelta(days=k), k / 10) for k in range(10)], 1)
    assert (together.windows, together.mean, together.low) == (1, pytest.approx(0.45), None)
    assert not together.told


def test_the_overlap_by_hand() -> None:
    """Five pairs of sales a week apart, the pairs far from each other."""
    gaps = [(D0 + timedelta(days=400 * (k // 2) + 7 * (k % 2)), 0.01 * k * k) for k in range(10)]
    got = aft.mean_of(gaps, 3)
    e = np.array([g for _, g in gaps])
    r = e - e.mean()
    k = 1 - 7 / (365.25 / 4)
    total = sum(r**2) + 2 * k * sum(r[2 * i] * r[2 * i + 1] for i in range(5))
    assert got.windows == 5
    assert got.high is not None
    assert got.mean is not None
    # Student's t at 0.975 with 4 degrees of freedom: 2.776.
    assert got.high - got.mean == pytest.approx(2.776 * math.sqrt(total / 100 * 5 / 4), rel=2e-3)


@pytest.mark.parametrize("months", [1, 12])
def test_the_interval_holds_the_truth_when_sales_overlap(months: int) -> None:
    """30 sales over two years whose gaps share a factor: the true mean is 0."""
    rng = np.random.default_rng(8)
    span = 21 * months
    held = 0
    runs = 300
    for _ in range(runs):
        shared = np.cumsum(rng.normal(0, 0.1 / math.sqrt(252), 504 + span + 1))
        at = rng.integers(0, 504, 30)
        own = rng.normal(0, 0.3 * math.sqrt(months / 12), 30)
        gaps = [
            (D0 + timedelta(days=round(s * 365.25 / 252)), float(shared[s + span] - shared[s] + o))
            for s, o in zip(at.tolist(), own.tolist(), strict=True)
        ]
        got = aft.mean_of(gaps, months)
        assert got.low is not None
        assert got.high is not None
        held += got.low <= 0 <= got.high
    assert held / runs >= 0.92


# Gains and losses sold


def test_what_was_held_on_a_day_of_a_sale() -> None:
    """A sold at a gain; B, held at a gain; C at a loss; D has no price; E bought that day."""
    txns = [
        _t(0, "opening_lot", symbol="A", units=10, amount=1000.0),
        _t(0, "opening_lot", symbol="B", units=10, amount=500.0),
        _t(5, "buy", symbol="B", units=10, amount=1300.0),  # 90 a unit on average
        _t(0, "opening_lot", symbol="C", units=10, amount=2000.0),
        _t(0, "opening_lot", symbol="D", units=10, amount=2000.0),
        _t(50, "buy", symbol="E", units=1, amount=1.0),
        _t(50, "sell", symbol="A", units=4, amount=404.0),
        _t(50, "sell", symbol="E", units=1, amount=9.0),
        _t(60, "sell", symbol="C", units=10, amount=1000.0),
    ]
    flat = {s: _bars(np.full(N, 100.0)) for s in "BCE"} | {"A": _bars(np.full(N, 90.0))}
    first, second = aft.choices(txns, _world(flat))
    assert first == aft.Choice(DAYS[50], gains=2, losses=1, gains_sold=1, losses_sold=0)
    # A, still held, is below its cost by the close: a loss now.
    assert second == aft.Choice(DAYS[60], gains=1, losses=2, gains_sold=0, losses_sold=1)


def test_a_split_and_the_other_currency_do_not_make_a_gain() -> None:
    """Ten units at 100 split two for one on the day of the sale, sold at 50; a holding in shekels
    of dollar bars."""
    x = np.full(N, 4.0)
    txns = [
        _t(0, "opening_lot", symbol="A", units=10, amount=1010.0),
        _t(0, "opening_lot", "ILS", symbol="B", units=1, amount=399.0),
        _t(0, "opening_lot", symbol="C", units=1, amount=101.0),
        _t(50, "split", symbol="A", ratio=2.0),
        _t(50, "sell", symbol="A", units=2, amount=100.0),
        _t(70, "split", symbol="C", ratio=4.0),
    ]
    bars = {"B": _bars(np.full(N, 100.0)), "C": _bars(np.full(N, 25.0))}
    [c] = aft.choices(txns, _world(bars, x))
    assert c == aft.Choice(DAYS[50], gains=1, losses=2, gains_sold=0, losses_sold=1)


def test_a_day_with_one_holding_says_nothing() -> None:
    txns = [
        _t(0, "opening_lot", symbol="A", units=10, amount=1.0),
        _t(50, "sell", symbol="A", units=4, amount=404.0),
    ]
    assert aft.choices(txns, _world({})) == []
    got = aft.habit([])
    assert (got.days, got.expected, got.chance, got.verdict) == (0, 0.0, 1.0, "few")


def test_a_day_that_sold_only_what_it_bought_says_nothing() -> None:
    txns = [
        _t(0, "opening_lot", symbol="A", units=1, amount=50.0),
        _t(0, "opening_lot", symbol="B", units=1, amount=200.0),
        _t(50, "buy", symbol="E", units=1, amount=1.0),
        _t(50, "sell", symbol="E", units=1, amount=9.0),
    ]
    assert aft.choices(txns, _world({s: _bars(np.full(N, 100.0)) for s in "ABE"})) == []


def _every_pick(days: list[aft.Choice]) -> dict[int, float]:
    """The chance of each number of gains sold, by listing every pick of every day."""
    odds = {0: 1.0}
    for c in days:
        held = [1] * c.gains + [0] * c.losses
        picks = [sum(p) for p in itertools.combinations(held, c.sold)]
        after: dict[int, float] = {}
        for had, chance in odds.items():
            for p in picks:
                after[had + p] = after.get(had + p, 0.0) + chance / len(picks)
        odds = after
    return odds


@st.composite
def _choice(draw: st.DrawFn) -> aft.Choice:
    gains, losses = draw(st.integers(0, 5)), draw(st.integers(0, 5))
    return aft.Choice(D0, gains, losses, draw(st.integers(0, gains)), draw(st.integers(0, losses)))


@given(st.lists(_choice(), max_size=5))
def test_the_chance_is_every_picks(days: list[aft.Choice]) -> None:
    got = aft.habit(days)
    free = [c for c in days if c.gains and c.losses and c.sold < c.gains + c.losses]
    odds = _every_pick(free)
    picked = sum(c.gains_sold for c in free)
    up = sum(p for k, p in odds.items() if k >= picked)
    down = sum(p for k, p in odds.items() if k <= picked)
    assert (got.days, got.picked) == (len(free), picked)
    assert got.expected == pytest.approx(sum(k * p for k, p in odds.items()))
    assert got.chance == pytest.approx(min(1.0, 2 * min(up, down)))
    assert got.gains == sum(c.gains for c in days)
    assert got.losses_sold == sum(c.losses_sold for c in days)
    if got.chance < aft.TOLD:
        assert got.verdict == ("gains" if picked > got.expected else "losses")
    else:
        rarest = min(
            2 * min(sum(p for j, p in odds.items() if (j - k) * side >= 0) for side in (1, -1))
            for k in odds
        )
        # On the line itself (two days of 1 in 4 and one of 2 in 5) the sum's last bit decides.
        if rarest != pytest.approx(aft.TOLD, abs=1e-12):
            assert got.verdict == ("luck" if rarest < aft.TOLD else "few")


def test_a_seller_of_gains_is_told_from_luck() -> None:
    """Ten days, each with a gain and three losses, and the gain sold: by chance one in four."""
    day = aft.Choice(D0, gains=1, losses=3, gains_sold=1)
    got = aft.habit([day] * 10)
    assert (got.gains_sold, got.gains, got.losses_sold, got.losses) == (10, 10, 0, 30)
    assert got.expected == pytest.approx(2.5)
    assert got.chance == pytest.approx(2 * 0.25**10)
    assert got.verdict == "gains"
    assert aft.habit([aft.Choice(D0, 3, 1, 0, 1)] * 10).verdict == "losses"
