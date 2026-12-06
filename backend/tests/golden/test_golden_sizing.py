"""DT4/DT5 against the scalar golden models (``sizing_model``), on random inputs, at rtol 1e-9."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import budget_split as bs
from app.analysis import position_size as ps
from app.models.settings import SizingSettings
from tests.golden import sizing_model as gm
from tests.golden.harness import ATOL, RTOL

SEEDS = range(40)


def _maybe(rng: np.random.Generator, lo: float, hi: float) -> float | None:
    return None if rng.random() < 0.3 else float(rng.uniform(lo, hi))


@pytest.mark.parametrize("seed", SEEDS)
def test_size_is_the_smallest_limit(seed: int) -> None:
    rng = np.random.default_rng(seed)
    side = 1 if rng.random() < 0.5 else -1
    entry = float(rng.uniform(5, 500))
    stop = entry * (1 - side * rng.uniform(0.002, 0.08))
    target = entry * (1 + side * rng.uniform(0.01, 0.3))
    account = float(rng.uniform(1_000, 1_000_000))
    cash = float(rng.uniform(0, account))
    fractional = bool(rng.random() < 0.2)
    s = SizingSettings(
        account=account,
        max_loss_pct=_maybe(rng, 0.1, 5),
        max_loss_usd=_maybe(rng, 10, 5_000),
        position_cap_pct=_maybe(rng, 1, 100),
        position_cap_usd=_maybe(rng, 100, 100_000),
        largest_order_usd=_maybe(rng, 100, 100_000),
        cash_buffer_pct=float(rng.uniform(0, 20)),
        min_reward_risk=0,
    )
    edge = ps.Edge(
        target=int(rng.integers(0, 200)),
        stop=int(rng.integers(1, 200)),
        neither=int(rng.integers(0, 50)),
        low=float(rng.uniform(0, 0.7)),
        high=float(rng.uniform(0.7, 1)),
        win=float(rng.uniform(0.5, 4)),
        loss=-float(rng.uniform(0.9, 1.3)),
        recent_target=int(rng.integers(0, 30)),
        recent_stop=int(rng.integers(0, 30)),
        pbo=_maybe(rng, 0, 1),
    )
    open_ = [
        ps.OpenRisk(f"S{i}", int(rng.choice([-1, 1])), float(rng.uniform(0, 500)))
        for i in range(int(rng.integers(0, 4)))
    ]
    rho = [float(rng.uniform(-1, 1)) for _ in open_]
    got = ps.size(
        side=side,
        entry=entry,
        stop=stop,
        target=target,
        fresh=None,
        immediate=False,
        account=account,
        cash=cash,
        s=s,
        edge=edge,
        open_=open_,
        rho=rho,
        fractional=fractional,
    )
    risk = abs(entry - stop)
    max_loss = gm.stricter(s.max_loss_pct, s.max_loss_usd, account)
    assert edge.low is not None
    assert edge.win is not None
    assert edge.loss is not None
    k = gm.kelly(edge.low, edge.win, edge.loss, s.kelly_fraction)
    t = s.model_dump()
    lvl = gm.level(
        edge.sides,
        None if edge.high is None else edge.high - edge.low,
        edge.recent_hit,
        edge.recent_target + edge.recent_stop,
        edge.low,
        edge.high,
        edge.pbo,
        t,
    )
    cap = {"thin": s.cap_thin, "moderate": s.cap_moderate, "strong": s.cap_strong}[lvl]
    limits: list[tuple[float | None, bool]] = [
        (max_loss, True),
        (gm.stricter(s.position_cap_pct, s.position_cap_usd, account), False),
        (s.largest_order_usd, False),
        (max(0.0, cash - s.cash_buffer_pct / 100 * account), False),
        (k * account / abs(edge.loss), True),
        (None if max_loss is None else cap * max_loss, True),
    ]
    if open_ and max_loss is not None:
        extra = gm.correlated(side, [o.side for o in open_], [o.loss for o in open_], rho)
        limits.append((max(0.0, max_loss - extra), True))
    units, at = gm.units_by_limits(risk, entry, limits, fractional)
    assert got.ladder.level == lvl
    assert got.kelly == pytest.approx(k, rel=RTOL, abs=ATOL)
    assert got.units == pytest.approx(units, rel=RTOL, abs=ATOL)
    assert at is not None
    assert got.binding == got.rows[at].id


@pytest.mark.parametrize("seed", SEEDS)
def test_split_matches_the_water_level(seed: int) -> None:
    rng = np.random.default_rng(seed)
    n = int(rng.integers(1, 9))
    weights = [0.0 if rng.random() < 0.15 else float(rng.uniform(0.1, 5)) for _ in range(n)]
    budget = float(rng.uniform(1_000, 100_000))
    cap = None if rng.random() < 0.3 else float(rng.uniform(budget / 20, budget / 2))
    minimum = float(rng.uniform(0, budget / 8))
    buffer = float(rng.uniform(0, 10))
    got = bs.split(budget, weights, buffer, cap, minimum)
    want = gm.split(budget, weights, buffer, cap, minimum)
    np.testing.assert_allclose([x.amount for x in got.slices], want, rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize("seed", SEEDS)
def test_correlation_is_pearsons(seed: int) -> None:
    rng = np.random.default_rng(seed)
    x = rng.normal(size=int(rng.integers(3, 80)))
    y = 0.5 * x + rng.normal(size=len(x))
    assert ps.correlation(x, y) == pytest.approx(gm.pearson(list(x), list(y)), rel=RTOL)
