"""RM6 (ADR 0236): the likeliest way to lose an amount, against a scalar golden model, RM5's own
shock and episodes, and properties."""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from datetime import date
from statistics import NormalDist

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as hst

from app.ledger import reverse as rv
from app.ledger import stress
from app.ledger.allocation import Position
from app.ledger.performance import PriceOf
from tests.unit.test_ledger_stress import (
    END,
    FX,
    RATE,
    SPY,
    Closes,
    cash,
    golden_factor,
    held,
    months_of,
    none,
    prices,
    table,
    walk,
    weekdays,
)

FIRST = date(1999, 1, 4)
US = {d: SPY[d] ** 1.3 * v for d, v in walk(21, FIRST, sd=0.006).items()}
BANK = walk(22, FIRST, sd=0.012)
PRICES = table(SPY=prices(SPY), US=prices(US), BANK=prices(BANK, "ILS"))
LINES = [held("US", 5000), held("BANK", 3000, "ILS"), cash(1000, "USD"), cash(1000, "ILS")]


def build(lines: Sequence[Position] = LINES, price_of: PriceOf = PRICES) -> stress.Portfolio:
    return stress.portfolio(lines, price_of, FX, none, END)


def solved(p: stress.Portfolio, loss: float, days: int = stress.YEAR) -> rv.Reverse:
    got = rv.reverse(p, loss, days)
    assert isinstance(got, rv.Reverse), got
    return got


def golden_months(closes: Closes) -> list[float]:
    days = weekdays(FIRST, END)
    factors = [golden_factor([(closes, 1.0)], b, a) for a, b in itertools.pairwise(days)]
    return [m for m in months_of([None, *factors]) if m is not None]


@pytest.mark.parametrize(("loss", "days"), [(0.05, 21), (0.1, 63), (0.2, 261)])
def test_the_likeliest_scenario_is_the_golden_models(loss: float, days: int) -> None:
    rate, spy = golden_months(RATE), golden_months(SPY)
    us = [(1 + a) * (1 + x) - 1 for a, x in zip(golden_months(US), rate, strict=True)]
    columns = [us, golden_months(BANK), rate, spy, rate]
    weights = [0.5, 0.3, 0.1, 0.0, 0.0]
    n, length = len(rate), days / 21
    mean = [length * sum(c) / n for c in columns]
    whole = [sum(w * c[t] for w, c in zip(weights, columns, strict=True)) for t in range(n)]
    mw = sum(whole) / n
    variance = length * sum((v - mw) ** 2 for v in whole) / n
    # Sigma w is each column's covariance with the whole.
    with_whole = [
        length * sum((v - sum(c) / n) * (u - mw) for v, u in zip(c, whole, strict=True)) / n
        for c in columns
    ]
    step = (length * mw + loss) / variance
    want = [m - step * s for m, s in zip(mean, with_whole, strict=True)]
    got = solved(build(), loss, days)
    lines = {x.name: x.change for x in got.lines}
    assert [lines["US"], lines["BANK"], lines["USD cash"]] == pytest.approx(want[:3], rel=1e-9)
    assert [got.likeliest.spy, got.likeliest.dollar] == pytest.approx(want[3:], rel=1e-9)
    assert got.deviations == pytest.approx(step * math.sqrt(variance), rel=1e-9)
    assert got.chance == pytest.approx(NormalDist().cdf(-got.deviations))
    assert (got.months, got.covered) == (n, 10_000)


@pytest.mark.parametrize("loss", [0.05, 0.3, 0.7, 0.89])
def test_it_loses_what_was_typed_and_nothing_loses_more_than_its_worth(loss: float) -> None:
    """From 0.7 US' part is held at -1 and the rest solved again."""
    got = solved(build(), loss)
    assert sum(x.value * x.change for x in got.lines) == pytest.approx(-loss * got.covered)
    assert min(x.change for x in got.lines) >= -1
    if loss >= 0.7:
        assert min(x.change for x in got.lines) == -1


@settings(max_examples=60, deadline=None)
@given(
    hst.integers(0, 10_000),
    hst.floats(0.05, 0.85),
    hst.lists(hst.floats(-1, 1), min_size=5, max_size=5),
)
def test_no_other_scenario_with_that_loss_is_likelier(
    seed: int, loss: float, step: list[float]
) -> None:
    rng = np.random.default_rng(seed)
    a = rng.normal(0, 0.15, (7, 5))
    cov, mu = a.T @ a + 1e-4 * np.eye(5), rng.normal(0.05, 0.05, 5)
    w = np.array([0.4, 0.3, 0.3, 0.0, 0.0])
    x = rv.likeliest(w, mu, cov, loss)
    assert x is not None
    assert w @ x == pytest.approx(-loss)
    assert x.min() >= -1
    d = np.array(step)
    d -= w * (w @ d) / (w @ w)  # keeps the loss
    other = x + 0.1 * d
    if other.min() < -1:
        return
    inverse = np.linalg.inv(cov)

    def distance(v: np.ndarray) -> float:
        return float((v - mu) @ inverse @ (v - mu))

    assert distance(other) >= distance(x) - 1e-9


def golden_likeliest(w: np.ndarray, mu: np.ndarray, cov: np.ndarray, loss: float) -> np.ndarray:
    """Every choice of what is held at -1, solved by the KKT system; the least distant one."""
    n, best, least = len(w), np.zeros(0), math.inf
    precision = np.linalg.inv(cov)
    for size in range(n):
        for on in itertools.combinations(range(n), size):
            rows = np.vstack([w, np.eye(n)[list(on)]])
            system = np.block([[precision, rows.T], [rows, np.zeros((size + 1, size + 1))]])
            right = np.concatenate([precision @ mu, [-loss], [-1.0] * size])
            if size and not w[[j for j in range(n) if j not in on]].any():
                continue  # everything held: no loss but that one
            x = np.linalg.solve(system, right)[:n]
            far = float((x - mu) @ precision @ (x - mu))
            if x.min() >= -1 - 1e-9 and far < least:
                best, least = x, far
    return best


@pytest.mark.parametrize("seed", range(40))
def test_which_are_held_at_minus_one_is_the_golden_models(seed: int) -> None:
    """Large losses of six holdings, some of which are held at -1 and then let go."""
    rng = np.random.default_rng(seed)
    a = rng.normal(0, rng.uniform(0.05, 0.5, 6), (12, 6))
    cov, mu = a.T @ a / 12 + 1e-4 * np.eye(6), rng.normal(0.05, 0.08, 6)
    w = np.array([*rng.dirichlet(np.ones(5)), 0.0])
    loss = float(rng.uniform(0.4, 0.95))
    assert rv.likeliest(w, mu, cov, loss) == pytest.approx(
        golden_likeliest(w, mu, cov, loss), abs=1e-6
    )


def test_two_holdings_on_the_same_prices_and_one_that_never_moved() -> None:
    a = np.random.default_rng(3).normal(0.01, 0.1, (50, 2))
    twice = np.column_stack([a, a[:, 0], np.zeros(50)])
    mu, cov = twice.mean(axis=0), np.cov(twice, rowvar=False, bias=True)
    x = rv.likeliest(np.array([0.4, 0.2, 0.4, 0.0]), mu, cov, 0.9)
    assert x is not None
    assert x[0] == pytest.approx(x[2], abs=1e-6)
    # Half of it never moved: 60% cannot be lost.
    assert rv.likeliest(np.array([0.3, 0.2, 0.0, 0.5]), mu, cov, 0.6) is None


@pytest.mark.parametrize(("loss", "days"), [(0.05, 21), (0.2, 261)])
def test_alone_is_rm5s_own_shock(loss: float, days: int) -> None:
    p = build()
    got = solved(p, loss, days)
    assert got.spy_alone is not None
    assert got.dollar_alone is not None
    for typed in ((got.spy_alone, None), (None, got.dollar_alone)):
        shock = stress.shock(p, *typed, together=False, months=days / 21)
        assert shock is not None
        assert shock.covered == got.covered
        assert shock.change == pytest.approx(-loss, abs=1e-6)


def test_no_move_of_the_dollar_alone_does_it_to_shekels() -> None:
    got = solved(build([held("BANK", 5000, "ILS"), cash(100, "ILS")]), 0.5)
    assert got.dollar_alone is None


@pytest.mark.parametrize("days", [21, 63, 261])
def test_what_happened_is_every_start_played(days: int) -> None:
    p = build()
    changes: list[float] = []
    first = int(np.searchsorted(p.grid, date(2000, 1, 1).toordinal()))
    for i in range(first, len(p.grid) - days):
        a, b = (date.fromordinal(int(p.grid[j])) for j in (i, i + days))
        if i % 37 == 0:
            played = stress.play(p, a, b)
            assert played is not None
            changes.append(played.change)
    loss = -sorted(changes)[len(changes) // 5]
    got = rv.happened(p, loss, days)
    assert got is not None
    assert got.since == date(2000, 1, 1)
    assert got.starts == len(p.grid) - days - first
    assert got.worst <= min(changes)
    assert 0.1 < got.share < 0.35
    # The starts themselves, one by one.
    every = [
        c.change
        for i in range(first, first + 60)
        if (
            c := stress.play(
                p,
                date.fromordinal(int(p.grid[i])),
                date.fromordinal(int(p.grid[i + days])),
            )
        )
    ]
    level = -sorted(every)[10] - 1e-12
    short = stress.Portfolio(
        p.grid[: first + 60 + days],
        p.dollar[: first + 60 + days],
        None,
        p.riskless,
        [
            stress.Column(c.name, c.value, c.growth[: first + 60 + days], c.k, c.dollars, c.parts)
            for c in p.columns
        ],
    )
    small = rv.happened(short, level, days)
    assert small is not None
    lost = [i for i, v in enumerate(every) if v <= -level]
    times = free = 0
    for i in lost:
        if i >= free:
            times, free = times + 1, i + days
    assert (small.starts, small.times) == (60, times)
    assert small.share == pytest.approx(len(lost) / 60)
    assert small.worst == pytest.approx(min(every))


def test_shekels_are_a_share_of_what_is_measured() -> None:
    p = build()
    assert rv.reverse(p, 2000, 261, shekels=True) == rv.reverse(p, 0.2, 261)


def test_why_it_is_not_computed() -> None:
    p = build()
    assert rv.reverse(p, 0.9, 261) == "More than everything that can fall is worth"
    assert isinstance(rv.reverse(build([cash(1000, "ILS")]), 0.1, 261), str)
    young = {d: v for d, v in US.items() if d.year >= 2025}
    alone = build([held("US", 1000)], table(SPY=prices(SPY), US=prices(young)))
    assert isinstance(rv.reverse(alone, 0.1, 261), str)
    assert rv.reverse(build(price_of=table(US=prices(US))), 0.1, 261) == "No history of SPY"
    flat = build(
        [held("FLAT", 1000, "ILS")],
        table(SPY=prices(SPY), FLAT=prices(dict.fromkeys(US, 1.0), "ILS")),
    )
    assert rv.reverse(flat, 0.1, 261) == "Nothing moved in its history"


@pytest.mark.parametrize(
    ("power", "loss", "days"), [(-2.5, 0.2, 261), (-1.07, 0.05, 21), (-1.07, 0.0005, 21)]
)
def test_the_dollar_alone_when_a_share_falls_as_it_rises(
    power: float, loss: float, days: int
) -> None:
    """A share in dollars whose price falls by more than the dollar rises: both ends lose more than
    the loss, and the smallest move that loses it is found, whichever way."""
    us = {d: 100 * (RATE[d] / 3.5) ** power * v for d, v in walk(31, FIRST, sd=0.002).items()}
    p = build([held("US", 1000)], table(SPY=prices(SPY), US=prices(us)))

    def lost(s: float) -> float:
        shock = stress.shock(p, None, s, together=False, months=days / 21)
        assert shock is not None
        return -shock.change

    assert lost(rv.FLOOR) > loss
    assert lost(1.0) > loss
    got = solved(p, loss, days).dollar_alone
    assert got is not None
    assert lost(got) == pytest.approx(loss, abs=1e-6)
    nearer = np.linspace(-abs(got) + 1e-3, abs(got) - 1e-3, 101)
    assert max(lost(float(s)) for s in nearer) < loss


def test_no_move_is_needed_for_what_the_drift_alone_loses() -> None:
    """RM11's review: a holding that fell for years while SPY rose loses 5% in a year of no move;
    "SPY alone" then showed a rise as what loses it. A larger loss still needs its fall."""
    down = {d: v * math.exp(-0.0006 * i) for i, (d, v) in enumerate(US.items())}
    p = build([held("US", 5000)], table(SPY=prices(SPY), US=prices(down)))
    still = stress.shock(p, 0.0, None, together=False, months=stress.YEAR / 21)
    assert still is not None
    assert still.change < -0.05
    small, large = solved(p, 0.05), solved(p, 0.4)
    assert (small.spy_alone, small.dollar_alone) == (0.0, 0.0)
    assert large.spy_alone is not None
    assert large.spy_alone < 0
