"""The spread from SIP quotes (A2b): hand vectors, a golden scalar model, any split of a range."""

from __future__ import annotations

import itertools
import math

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data.quotes import Quotes, SpreadSums, paid, spread_bars, spread_sums
from app.data.seconds import NS

T0 = 1_795_446_000 * NS  # 2026-11-24 14:20 UTC, a whole second
Row = tuple[int, float, float]  # ns after T0, bid, ask


def quotes(rows: list[Row]) -> Quotes:
    rows = sorted(rows, key=lambda r: r[0])
    return Quotes(
        np.array([T0 + r[0] for r in rows], dtype=np.int64),
        np.array([r[1] for r in rows]),
        np.array([r[2] for r in rows]),
    )


def golden(rows: list[Row], lo: int, hi: int, step: int) -> dict[int, tuple[float, float]]:
    """One second at a time: each row's time inside it, as the module docstring writes it (times
    after T0, whose second is a multiple of every step)."""
    rows = sorted(rows, key=lambda r: r[0])
    q: dict[int, float] = {}
    r: dict[int, float] = {}
    d: dict[int, float] = {}
    for k in range(lo // NS, -(-hi // NS)):
        a, b = max(lo, k * NS), min(hi, (k + 1) * NS)
        for i, (t, bid, ask) in enumerate(rows):
            end = rows[i + 1][0] if i + 1 < len(rows) else math.inf
            held = max(0.0, min(b, end) - max(a, t)) / NS
            if held <= 0 or not (bid > 0 and ask > 0 and bid <= ask + 1e-9):
                continue
            s, m = max(ask - bid, 0.0), (ask + bid) / 2
            key = k // step * step
            q[key] = q.get(key, 0.0) + s * held
            r[key] = r.get(key, 0.0) + s / m * held
            d[key] = d.get(key, 0.0) + held
    return {k: (100 * q[k] / d[k], 1e4 * r[k] / d[k]) for k in d if d[k] > 0}


def bars(rows: list[Row], lo: int, hi: int, step: int) -> dict[int, tuple[float, float]]:
    time, cents, bps = spread_bars(spread_sums(quotes(rows), T0 + lo, T0 + hi), step)
    return {
        int(t) - T0 // NS: (float(c), float(b))
        for t, c, b in zip(time, cents, bps, strict=True)
        if np.isfinite(c)
    }


def test_each_second_is_weighted_by_the_time_each_quote_holds_in_it() -> None:
    rows = [
        (-NS // 2, 99.99, 100.01),  # in force at the start: 2 c
        (NS // 2, 99.98, 100.02),  # 4 c from 0.5 s
        (3 * NS // 2, 100.02, 100.01),  # crossed from 1.5 s: does not count
    ]
    sums = spread_sums(quotes(rows), T0, T0 + 2 * NS)
    np.testing.assert_allclose(sums.quoted, [0.02 * 0.5 + 0.04 * 0.5, 0.04 * 0.5])
    np.testing.assert_allclose(sums.held, [1.0, 0.5])
    _, cents, bps = spread_bars(sums, 1)
    np.testing.assert_allclose(cents, [3.0, 4.0])
    np.testing.assert_allclose(bps, [1e4 * (0.02 / 100 + 0.04 / 100) / 2, 1e4 * 0.04 / 100])
    _, cents, _ = spread_bars(sums, 2)
    np.testing.assert_allclose(cents, [100 * 0.05 / 1.5])


def test_nothing_counts_before_the_first_quote_or_on_a_one_sided_one() -> None:
    rows = [(NS // 4, 0.0, 100.01), (NS // 2, 99.99, 100.01)]  # no bid, then 2 c
    sums = spread_sums(quotes(rows), T0, T0 + NS)
    np.testing.assert_allclose(sums.held, [0.5])
    [(cents, bps)] = bars(rows, 0, NS, 1).values()
    np.testing.assert_allclose([cents, bps], [2.0, 2.0], rtol=1e-12)
    empty = spread_sums(Quotes.concat([]), T0, T0 + 2 * NS)
    np.testing.assert_array_equal(empty.held, [0.0, 0.0])
    assert np.isnan(spread_bars(empty, 1)[1]).all()


def joined_sums(parts: list[SpreadSums]) -> SpreadSums:
    """Sums of adjacent ranges in time order as one; a second split between two parts adds up."""
    parts = [p for p in parts if len(p.second)]
    if not parts:
        return SpreadSums.empty()
    second = np.concatenate([p.second for p in parts])
    starts = np.flatnonzero(np.concatenate(([True], second[1:] != second[:-1])))
    return SpreadSums(
        second=second[starts],
        quoted=np.add.reduceat(np.concatenate([p.quoted for p in parts]), starts),
        rel=np.add.reduceat(np.concatenate([p.rel for p in parts]), starts),
        held=np.add.reduceat(np.concatenate([p.held for p in parts]), starts),
    )


def test_a_second_split_between_two_parts_adds_up() -> None:
    rows = [(-NS, 99.99, 100.01), (NS // 3, 99.98, 100.02)]
    q = quotes(rows)
    cut = T0 + NS // 2
    whole = spread_sums(q, T0, T0 + NS)
    parts = joined_sums([spread_sums(q, T0, cut), spread_sums(q, cut, T0 + NS)])
    np.testing.assert_array_equal(parts.second, whole.second)
    np.testing.assert_allclose(parts.quoted, whole.quoted, rtol=1e-12)


def test_what_a_trade_paid_is_twice_its_distance_from_the_mid() -> None:
    q = quotes([(0, 99.98, 100.02), (NS, 100.02, 100.01)])  # 4 c, then crossed
    times = np.array([T0 - 1, T0, T0 + 10, T0 + NS + 1], dtype=np.int64)
    off, share = paid(q, times, np.array([100.0, 100.02, 100.0, 100.0]))
    assert np.isnan(off[0])
    assert np.isnan(off[3])
    np.testing.assert_allclose(off[1:3], [0.04, 0.0], atol=1e-12)
    np.testing.assert_allclose(share[1], 0.04 / 100)


price = st.sampled_from([0.0, 99.97, 99.98, 99.99, 100.0, 100.01, 100.02, 100.03])
moment = st.integers(min_value=-2 * NS, max_value=6 * NS).map(lambda ns: ns // 250_000 * 250_000)
row = st.tuples(moment, price, price)  # zeros, locked and crossed rows, equal times, edges


@settings(max_examples=150, deadline=None)
@given(st.lists(row, max_size=60), st.sampled_from([1, 2, 5]))
def test_every_bar_matches_the_scalar_model(rows: list[Row], step: int) -> None:
    got, want = bars(rows, 0, 5 * NS, step), golden(rows, 0, 5 * NS, step)
    assert got.keys() == want.keys()
    for k, (c, b) in want.items():
        assert math.isclose(got[k][0], c, rel_tol=1e-9, abs_tol=1e-12)
        assert math.isclose(got[k][1], b, rel_tol=1e-9, abs_tol=1e-12)


@settings(max_examples=150, deadline=None)
@given(
    st.lists(row, max_size=60),
    st.lists(st.integers(min_value=1, max_value=5 * NS - 1), max_size=6),
)
def test_any_split_of_the_range_gives_the_same_bars(rows: list[Row], cuts: list[int]) -> None:
    # Each part gets only what a slice download has: the last row before it, then its own rows
    # (a part may hold none: the quote in force carries through it).
    q = quotes(rows)
    edges = [0, *sorted(set(cuts)), 5 * NS]
    parts: list[SpreadSums] = []
    for lo, hi in itertools.pairwise(edges):
        before = np.flatnonzero(q.time_ns <= T0 + lo)[-1:]
        inside = np.flatnonzero((q.time_ns > T0 + lo) & (q.time_ns < T0 + hi))
        keep = np.concatenate([before, inside])
        part = Quotes(q.time_ns[keep], q.bid[keep], q.ask[keep])
        parts.append(spread_sums(part, T0 + lo, T0 + hi))
    whole = spread_sums(q, T0, T0 + 5 * NS)
    joined = joined_sums(parts)
    np.testing.assert_array_equal(joined.second, whole.second)
    for name in ("quoted", "rel", "held"):
        np.testing.assert_allclose(getattr(joined, name), getattr(whole, name), atol=1e-12)
