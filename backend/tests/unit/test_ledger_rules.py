"""RM9 (ADR 0242): each rule's number against a scalar model that keeps lots by hand, what breaking
a rule cost against an interval written out by hand and against the runs it should hold the truth
in, and which limit a trade is judged by."""

from __future__ import annotations

import itertools
import math
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger import after_sale as aft
from app.ledger import book
from app.ledger import performance as perf
from app.ledger import rules as own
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


def _walk(seed: int, n: int = N) -> np.ndarray:
    return 100 * np.cumprod(1 + np.random.default_rng(seed).normal(0, 0.02, n))


def _world(prices: dict[str, perf.Prices], view: perf.View = "USD") -> aft.World:
    return aft.World(DAYS, np.linspace(3, 4, N), prices.get, view)


def _facts(
    prices: dict[str, perf.Prices] | None = None,
    share: dict[tuple[str, date], float] | None = None,
    written: dict[str, date] | None = None,
) -> own.Facts:
    known = prices or {}

    def world(symbol: str) -> aft.World:
        return _world(known, known[symbol].currency if symbol in known else "USD")

    return own.Facts(world, lambda s, d: (share or {}).get((s, d)), written or {})


def _read(txns: list[Txn], facts: own.Facts | None = None) -> dict[own.Key, dict[str, float]]:
    read = own.numbers(txns, facts or _facts())
    return {t.key: {k: v for k, v in got.items() if v is not None} for t, got in read}


# The numbers


def test_a_trade_is_a_days_rows_together() -> None:
    txns = [
        _t(5, "buy", symbol="A", units=1, amount=100.0, fee=1.0),
        _t(5, "buy", symbol="A", units=2, amount=200.0, fee=2.0),
        _t(5, "buy", account=2, symbol="A", units=1, amount=100.0),
        _t(9, "sell", symbol="A", units=1, amount=90.0),
        _t(9, "dividend", symbol="A", amount=5.0),
    ]
    first, other, sale = own.trades(txns)
    assert (first.amount, first.fee, first.units, first.gone) == (300.0, 3.0, 3.0, False)
    assert (other.account_id, sale.side, sale.key) == (2, "sell", (1, DAYS[9], "A", "sell"))


@st.composite
def _ledger(draw: st.DrawFn) -> list[Txn]:
    """Buys, sales of what is held and opening lots, of two symbols in two accounts."""
    out: list[Txn] = []
    held: dict[tuple[int, str], float] = {}
    for day in sorted(draw(st.lists(st.integers(40, 200), min_size=1, max_size=14))):
        account, symbol = draw(st.sampled_from([(1, "A"), (1, "B"), (2, "A")]))
        have = held.get((account, symbol), 0.0)
        kinds: list[Kind] = ["buy", "opening_lot", *(["sell", "sell"] if have else [])]
        kind = draw(st.sampled_from(kinds))
        units = float(draw(st.integers(1, int(have) if kind == "sell" else 6)))
        fee = 0.0 if kind == "opening_lot" else float(draw(st.integers(0, 3)))
        out.append(
            _t(day, kind, account=account, symbol=symbol, units=units, amount=100 * units, fee=fee)
        )
        held[account, symbol] = have + (-units if kind == "sell" else units)
    return out


def _units(t: Txn) -> int:
    return int(t.units or 0)


def _left(txns: list[Txn]) -> list[tuple[date, str]]:
    """The model: the sales that sold a unit the account had before the day's buys."""
    out: list[tuple[date, str]] = []
    for t in (t for t in txns if t.kind == "sell"):
        mine = [o for o in txns if (o.account_id, o.symbol) == (t.account_id, t.symbol)]
        before = sum(_units(o) * (-1 if o.kind == "sell" else 1) for o in mine if o.day < t.day)
        opened = sum(_units(o) for o in mine if o.day == t.day and o.kind == "opening_lot")
        if before + opened > 0:
            out.append((t.day, t.symbol or ""))
    return out


def _newest(txns: list[Txn], key: own.Key) -> date:
    """The model: single units in a queue; the last one the day's sales took."""
    account, day, symbol, _ = key
    mine = [t for t in txns if (t.account_id, t.symbol) == (account, symbol)]
    came = [t for t in mine if t.kind != "sell" and t.day <= day]
    came.sort(key=lambda t: (t.day, t.kind != "opening_lot"))
    queue = [t.day for t in came for _ in range(_units(t))]
    return queue[sum(_units(t) for t in mine if t.kind == "sell" and t.day <= day) - 1]


def _by_hand(txns: list[Txn], prices: dict[str, np.ndarray]) -> dict[own.Key, dict[str, float]]:
    """The model: each trade read alone, from the whole ledger."""

    def month(symbol: str, day: date) -> float:
        end = day - timedelta(days=1)
        a, b = (prices[symbol][(d - D0).days] for d in (add_months(end, -1), end))
        return 100 * (b / a - 1)

    out: dict[own.Key, dict[str, float]] = {}
    buys: list[own.Key] = []
    for t in sorted(txns, key=lambda t: (t.day, t.id)):
        if t.kind not in ("buy", "sell"):
            continue
        day, symbol = t.day, t.symbol or ""
        key: own.Key = (t.account_id, day, symbol, t.kind)
        rows = [o for o in txns if (o.account_id, o.day, o.symbol, o.kind) == key]
        got = {"fee": 100 * sum(o.fee for o in rows) / sum(o.amount or 0 for o in rows)}
        if t.kind == "buy":
            if key not in buys:
                buys.append(key)
            same = [k for k in buys if k[1].replace(day=1) == day.replace(day=1)]
            since = [(day - d).days for d, s in _left(txns) if s == symbol and d <= day]
            got |= {"pace": same.index(key) + 1, "back": min(since, default=math.inf)}
            got["rise"] = month(symbol, day)
        else:
            got |= {"held": (day - _newest(txns, key)).days, "fall": -month("SPY", day)}
        out[key] = got
    return out


def test_a_sale_after_a_part_of_a_lot_takes_nothing_of_the_next_one() -> None:
    """1 and 5 units, then 1 more the day after: 5 sold and then 1 are the first day's six. The
    lot of 5 kept 0.9999999999999998 of a unit, and the last sale took 1e-16 of the next day's."""
    txns = [
        _t(5, "opening_lot", symbol="A", units=1, amount=100.0),
        _t(5, "buy", symbol="A", units=5, amount=500.0),
        _t(6, "buy", symbol="A", units=1, amount=100.0),
        _t(6, "sell", symbol="A", units=5, amount=500.0),
        _t(6, "sell", symbol="A", units=1, amount=100.0),
    ]
    played = book.run(txns, lambda _: None)
    assert [(p.buy_day, p.units) for p in played.sold] == [
        (DAYS[5], 1.0),
        (DAYS[5], 4.0),
        (DAYS[5], 1.0),
    ]
    assert played.holdings[1, "A"].units == 1.0


@given(_ledger(), st.integers(0, 1000))
def test_the_numbers_match_a_model_of_single_units(txns: list[Txn], seed: int) -> None:
    prices = {s: _walk(seed + k) for k, s in enumerate(("A", "B", "SPY"))}
    got = _read(txns, _facts({s: _bars(p) for s, p in prices.items()}))
    model = _by_hand(txns, prices)
    assert got.keys() == model.keys()
    for key, numbers in got.items():
        if key[3] == "buy":
            assert numbers.pop("thesis") == 1.0
        assert numbers == pytest.approx(model[key])


def test_a_split_keeps_the_day_a_lot_was_bought_on() -> None:
    txns = [
        _t(0, "opening_lot", symbol="A", units=10, amount=1.0),
        _t(50, "split", symbol="A", ratio=2.0),
        _t(60, "buy", symbol="A", units=5, amount=100.0),
        _t(100, "sell", symbol="A", units=20, amount=100.0),
        _t(101, "sell", symbol="A", units=1, amount=100.0),
    ]
    got = _read(txns)
    assert got[1, DAYS[100], "A", "sell"]["held"] == 100
    assert got[1, DAYS[101], "A", "sell"]["held"] == 41


def test_the_months_rise_is_in_the_symbols_own_currency_and_ends_before_the_day() -> None:
    """A Tel Aviv share up 25% in shekels while the dollar moved, and 10 times over on the day."""
    closes = np.full(N, 100.0)
    closes[80:] = 125.0
    closes[100:] = 1000.0
    txns = [_t(100, "buy", "ILS", symbol="T.TA", units=1, amount=1000.0)]
    got = _read(txns, _facts({"T.TA": _bars(closes, "ILS")}))
    assert got[1, DAYS[100], "T.TA", "buy"]["rise"] == pytest.approx(25.0)
    # No close within a week of the month's start: not known, and not a rise of 0.
    late = _read(txns, _facts({"T.TA": _bars(closes[90:], "ILS", first=90)}))
    assert "rise" not in late[1, DAYS[100], "T.TA", "buy"]


def test_the_thesis_must_be_there_on_the_day() -> None:
    txns = [_t(k, "buy", symbol="A", units=1, amount=1.0) for k in (9, 10, 11)]
    got = _read(txns, _facts(written={"A": DAYS[10]}))
    assert [got[1, DAYS[k], "A", "buy"]["thesis"] for k in (9, 10, 11)] == [1.0, 0.0, 0.0]


def test_the_share_and_a_trade_with_no_amount() -> None:
    txns = [_t(9, "buy", symbol="A", units=1, amount=0.0)]
    [(_, got)] = own.numbers(txns, _facts(share={("A", DAYS[9]): 31.5}))
    assert (got["weight"], got["fee"]) == (31.5, None)


# Kept or broken


@pytest.mark.parametrize(
    ("rule", "limit", "kept", "broke"),
    [
        ("weight", 20, 20.0, 20.1),
        ("pace", 3, 3, 4),
        ("held", 90, 90, 89),
        ("back", 30, 31, 30),
        ("back", 30, math.inf, 0),
        ("thesis", 0, 0, 1),
        ("fee", 0.5, 0.5, 0.51),
        ("fee", 0.5, 0.5 * (1 + 1e-15), 1),
        ("rise", 20, 20.0, 20.5),
        ("fall", 10, 10.0, 10.5),
    ],
)
def test_the_limit_itself_is_kept(
    rule: own.RuleName, limit: float, kept: float, broke: float
) -> None:
    assert not own.broken(rule, kept, limit)
    assert own.broken(rule, broke, limit)


def _judged(history: list[own.Version], number: float | None = 25.0) -> list[own.Judged]:
    buy = [own.Trade(1, DAYS[k], "A", "buy", "USD", amount=1.0, units=1.0) for k in (5, 15, 25, 35)]
    return own.judge([(t, {"weight": number}) for t in buy], {"weight": history})


def test_a_trade_is_judged_by_the_rule_of_its_day() -> None:
    """On at 20 from day 10, at 30 from day 20, off from day 30, on at 24 from day 40."""
    steps = ((10, 20.0), (20, 30.0), (30, None), (40, 24.0))
    got = _judged([own.Version(DAYS[d], v) for d, v in steps])
    assert [(j.limit, j.since, j.broke) for j in got] == [
        (24.0, False, True),
        (20.0, True, True),
        (30.0, True, False),
        (24.0, False, True),
    ]
    # The day it is switched on counts; two changes in a day leave the last.
    day = [own.Version(DAYS[5], 20.0), own.Version(DAYS[5], 30.0)]
    assert next((j.limit, j.since) for j in _judged(day)) == (30.0, True)


def test_a_rule_that_is_off_judges_nothing_and_an_unread_number_neither_way() -> None:
    assert _judged([]) == []
    assert _judged([own.Version(DAYS[0], 20.0), own.Version(DAYS[9], None)]) == []
    assert {j.broke for j in _judged([own.Version(DAYS[0], 20.0)], None)} == {None}


# What it cost


def test_a_trade_against_the_index_and_its_sign() -> None:
    a, spy = _walk(1), _walk(2)
    world = _world({"A": _bars(a), "SPY": _bars(spy)})
    buy = own.Trade(1, DAYS[100], "A", "buy", "USD", amount=1.0, units=1.0)
    end = (add_months(DAYS[100], 6) - D0).days
    ahead = a[end] / a[100] - spy[end] / spy[100]
    assert own.paid(buy, 6, "SPY", world) == pytest.approx(ahead)
    buy.side = "sell"
    assert own.paid(buy, 6, "SPY", world) == pytest.approx(-ahead)
    assert own.paid(buy, 6, "A", world) is None  # the index itself
    assert own.paid(buy, 6, None, world) is None
    assert own.paid(buy, 60, "SPY", world) is None  # too early
    assert own.paid(buy, 6, "SPY", _world({"A": _bars(a)})) is None
    buy.gone = True
    assert own.paid(buy, 6, "SPY", world) is None


def _far(gaps: np.ndarray, first: int = 0) -> list[tuple[date, float]]:
    return [(D0 + timedelta(days=800 * k + first), float(g)) for k, g in enumerate(gaps)]


def test_far_apart_the_interval_is_two_plain_samples() -> None:
    rng = np.random.default_rng(3)
    kept, broke = rng.normal(0.02, 0.1, 14), rng.normal(-0.05, 0.2, 10)
    got = own.cost_of(_far(kept), _far(broke, 400), 12)
    assert (got.kept, got.broke) == (14, 10)
    assert got.gap == pytest.approx(broke.mean() - kept.mean())
    assert (got.kept_mean, got.broke_mean) == pytest.approx((kept.mean(), broke.mean()))
    # Ten windows on the shorter side: Student's t at 0.975 with 9 degrees of freedom is 2.262.
    half = 2.262 * math.sqrt((np.var(kept) / 14 + np.var(broke) / 10) * 10 / 9)
    assert got.high is not None
    assert got.gap is not None
    assert got.high - got.gap == pytest.approx(half, rel=1e-3)
    assert got.told == (abs(got.gap) > half)


def test_what_a_kept_and_a_broken_trade_shared_is_no_difference_between_them() -> None:
    """Pairs a week apart, one kept and one broken, whose gaps moved together; then the same gaps
    far apart, which shared nothing."""
    x = np.array([0.1, -0.1] * 5)
    kept, broke = _far(x), _far(x + 0.01 * np.arange(10), 7)
    got = own.cost_of(kept, broke, 3)
    k = 1 - 7 / (365.25 / 4)
    rk, rb = x - x.mean(), np.array([g for _, g in broke]) - np.mean([g for _, g in broke])
    apart = own.cost_of(kept, _far(x + 0.01 * np.arange(10), 400), 3)
    for cost, shared in ((got, 2 * k * rk @ rb), (apart, 0.0)):
        half = 2.262 * math.sqrt((rk @ rk + rb @ rb - shared) / 100 * 10 / 9)
        assert cost.high is not None
        assert cost.gap is not None
        assert cost.high - cost.gap == pytest.approx(half, rel=1e-3)


def test_under_ten_on_a_side_there_is_no_mean_and_in_one_window_no_interval() -> None:
    many, few = _far(np.zeros(30)), _far(np.ones(9))
    assert own.cost_of(many, few, 1) == own.Cost(30, 9)
    assert own.cost_of(few, many, 1) == own.Cost(9, 30)
    close = [(D0 + timedelta(days=k), 1.0) for k in range(10)]
    got = own.cost_of(many, close, 1)
    assert (got.gap, got.low, got.told) == (1.0, None, False)


@pytest.mark.parametrize("months", [1, 12])
def test_the_interval_holds_the_truth_when_trades_overlap(months: int) -> None:
    """30 kept and 12 broken trades over four years that share a factor, the broken ones in a row:
    the true gap is 0."""
    rng = np.random.default_rng(9)
    span, held, runs = 21 * months, 0, 0
    for _ in range(300):
        shared = np.cumsum(rng.normal(0, 0.1 / math.sqrt(252), 1008 + span + 1))
        at = np.sort(rng.integers(0, 1008, 42))
        first = int(rng.integers(0, 31))
        noise = rng.normal(0, 0.3 * math.sqrt(months / 12), 42)
        gaps = [
            (D0 + timedelta(days=round(s * 365.25 / 252)), float(shared[s + span] - shared[s] + o))
            for s, o in zip(at.tolist(), noise.tolist(), strict=True)
        ]
        broke = gaps[first : first + 12]
        got = own.cost_of(gaps[:first] + gaps[first + 12 :], broke, months)
        if got.low is not None and got.high is not None:
            runs += 1
            held += got.low <= 0 <= got.high
    assert runs > 150
    assert held / runs >= 0.92
