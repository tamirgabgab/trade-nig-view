"""DH2 (ADR 0292): a kept result is what a fresh computation gives, after any change of anything it
is computed from. The model is the computation itself, never kept (``__wrapped__``)."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import astuple, replace
from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger import performance as perf
from app.ledger.book import Txn
from app.ledger.kept import Kept

FIRST = date(2024, 1, 1)
N = 30
DAYS = perf.calendar(FIRST, FIRST + timedelta(days=N - 1))


def test_equal_inputs_are_computed_once_and_others_again() -> None:
    kept, made = Kept[int](2), list[int]()

    def ask(n: int, *more: object) -> int:
        # Built anew: equal, and not the same objects.
        return kept.get((["a" * 3, n], np.arange(n), *more), lambda: made.append(n) or n)

    assert [ask(1), ask(1), ask(2), ask(1)] == [1, 1, 2, 1]
    assert made == [1, 2]
    ask(3)  # the one used longest ago, 2, goes
    ask(1)
    ask(2)
    assert made == [1, 2, 3, 2]


def test_two_equal_texts_are_one_input_whether_or_not_they_are_one_object() -> None:
    """The prices of a download share their source's name and those read back do not."""
    kept, made = Kept[None](4), list[int]()
    one = "".join(["ya", "hoo"])
    for pair in ((one, one), (one, "".join(["ya", "hoo"]))):
        kept.get(pair, lambda: made.append(1))
    assert made == [1]


def test_requests_that_come_together_compute_once_and_a_failure_is_not_kept() -> None:
    kept, made, together = Kept[int](2), list[int](), threading.Barrier(4)

    def slow() -> int:
        made.append(1)
        time.sleep(0.05)
        return 7

    def ask(_: int) -> int:
        together.wait()
        return kept.get("x", slow)

    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(ask, range(4))) == [7] * 4
    assert made == [1]

    def fail() -> int:
        raise ValueError("no rate")

    with pytest.raises(ValueError, match="no rate"):
        kept.get("y", fail)
    assert kept.get("y", lambda: 5) == 5


def test_a_kept_value_cannot_be_written() -> None:
    v = perf.values(ACCOUNT, [row(1, 0, "buy")], DAYS, table(PRICES).get, RATES)
    for part in (v, v.holdings["A"]):
        with pytest.raises(ValueError, match="read-only"):
            part.ils[0] = 1.0


# Any change


ACCOUNT = perf.Account(1, "brokerage", "ILS")
BASKET = perf.Basket((("A", 0.6), ("B", 0.3)), 0.1)
FUND = perf.Account(2, "pension", "ILS", BASKET)
RATES = np.linspace(3.5, 3.8, N)
PRICES = {"A": (100.0, "ILS"), "B": (50.0, "USD")}


def row(i: int, day: int, kind: Any, symbol: str | None = "A", **more: Any) -> Txn:
    given: dict[str, Any] = {"units": 2.0, "amount": 200.0} | more
    return Txn(i, 1, DAYS[day], kind, "ILS", symbol, **given)


def table(levels: dict[str, tuple[float, Any]]) -> dict[str, perf.Prices]:
    days = np.array([d.toordinal() for d in DAYS], dtype=np.int64)
    return {
        s: perf.Prices(days, c := level * (1 + 0.01 * np.sin(np.arange(N))), c * 0.9, currency)
        for s, (level, currency) in levels.items()
    }


def plain(v: perf.Values) -> object:
    """Every number of it, holdings, anchors and path included."""

    def of(p: perf.Values) -> object:
        return [a.tolist() for a in (p.ils, p.usd, p.flow_ils, p.flow_usd)]

    path = None if v.path is None else astuple(v.path)
    return of(v), {s: of(h) for s, h in v.holdings.items()}, v.anchors, v.warnings, v.put_in, path


CHANGE = st.one_of(
    st.tuples(st.just("buy"), st.integers(0, N - 1), st.floats(1, 9)),
    st.tuples(st.just("deposit"), st.integers(0, N - 1), st.floats(1, 900)),
    st.tuples(st.just("balance"), st.integers(0, N - 1), st.floats(1, 900)),
    st.tuples(st.just("split"), st.integers(1, N - 1), st.sampled_from([2.0, 10.0])),
    st.tuples(st.just("delete"), st.integers(0, 9), st.just(0.0)),
    st.tuples(st.just("price"), st.integers(0, N - 1), st.floats(1, 200)),
    st.tuples(st.just("rate"), st.integers(0, N - 1), st.floats(3, 4)),
    st.tuples(st.just("read"), st.integers(0, N - 1), st.just(0.0)),
    st.tuples(st.just("days"), st.integers(2, N), st.just(0.0)),
    st.tuples(st.just("fee"), st.just(0), st.floats(0, 0.1)),
)


@given(st.lists(CHANGE, max_size=8))
def test_after_any_changes_it_is_what_a_fresh_computation_gives(
    changes: list[tuple[str, int, float]],
) -> None:
    txns, prices, x, n, fund = [row(1, 0, "buy")], table(PRICES), RATES.copy(), N, FUND
    for i, (what, at, size) in enumerate([("read", 0, 0.0), *changes], start=2):
        if what == "buy":
            txns = [*txns, row(i, at, "buy", units=size)]
        elif what in ("deposit", "balance"):
            txns = [*txns, row(i, at, what, None, units=None, amount=size)]
        elif what == "split":
            txns = [*txns, row(i, at, "split", units=None, amount=None, ratio=size)]
        elif what == "delete":
            txns = txns[:1] + [t for k, t in enumerate(txns[1:]) if k != at]
        elif what == "price":
            close = prices["A"].close.copy()
            close[at] = size
            prices = prices | {"A": replace(prices["A"], close=close, adj=close * 0.9)}
        elif what == "rate":
            x = x.copy()
            x[at] = size
        elif what == "read":  # the day the bars were read: which splits they count
            prices = prices | {"A": replace(prices["A"], read=DAYS[at])}
        elif what == "days":
            n = at
        else:
            fund = replace(FUND, basket=replace(BASKET, fee_balance=size))
        flows = [t for t in txns if t.kind in ("deposit", "balance")]
        for by, account, rows in ((perf.securities, ACCOUNT, txns), (perf.balances, fund, flows)):
            asked = (account, rows, DAYS[:n], prices.get, x[:n])
            fresh = plain(by.__wrapped__(*asked))  # type: ignore[attr-defined]
            assert plain(by(*asked)) == fresh
            assert plain(by(*asked)) == fresh  # and when it is asked again
