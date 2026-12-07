"""Golden models vs DT12 (``app.analysis.why`` and ``app.api.size_why``; ADR 0132): the terms sum
to the model's own log-odds (``design @ beta``), Platt's inverse is exact, each sizing limit's
arithmetic and the stop where the binding limit changes; ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import calibration as cb
from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.analysis import why as wy
from app.api import size_why
from app.models.settings import CheckSettings, SizingSettings
from tests.golden.test_golden_odds import COLUMNS, data
from tests.golden.why_models import (
    golden_limits,
    golden_log_odds,
    golden_platt_star,
    golden_stop_flip,
    golden_terms,
)

RTOL, ATOL = 1e-9, 1e-12


def close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=RTOL, abs_tol=ATOL)


@pytest.mark.parametrize("seed", range(6))
def test_the_terms_add_up_to_the_models_log_odds(seed: int) -> None:
    raw, y = data(600, seed)
    stack = cb.fit_stack(raw, y, COLUMNS, (0, 1, 2))
    for row in raw[:40]:
        t = wy.terms(stack, row)
        intercept, terms, flags = golden_terms(
            stack.beta.tolist(),
            [c.tolist() for c in stack.columns],
            list(stack.flagged),
            [m.tolist() for m in stack.mean],
            [s.tolist() for s in stack.scale],
            row.tolist(),
        )
        assert close(t.intercept, intercept)
        assert all(close(a.value, b) for a, b in zip(t.terms, terms, strict=True))
        assert all(close(a.value, b) for a, b in zip(t.flags, flags, strict=True))
        model = float((stack.design(row[None, :]) @ stack.beta)[0])  # the model's own sum
        assert close(t.log_odds, model)
        assert close(t.log_odds, golden_log_odds(intercept, terms, flags))


@pytest.mark.parametrize("seed", range(20))
def test_platts_inverse_is_exact(seed: int) -> None:
    rng = np.random.default_rng(seed)
    a, b = float(rng.uniform(0.2, 3)), float(rng.normal())
    cal = cb.Calibrator("platt", cb.Platt(a, b))
    threshold = float(rng.uniform(0.1, 0.9))
    c = wy.crossing(cal, threshold)
    assert c.kind == "point"
    assert close(c.lo, golden_platt_star(a, b, threshold))
    p = float(cal(np.array([1 / (1 + math.exp(-c.lo))]))[0])
    assert close(p, threshold)


@pytest.mark.parametrize("seed", range(30))
def test_each_limits_arithmetic(seed: int) -> None:
    rng = np.random.default_rng(seed)
    side = 1 if rng.random() < 0.5 else -1
    price = float(rng.uniform(5, 500))
    stop = price * (1 - side * float(rng.uniform(0.002, 0.1)))
    target = price * (1 + side * float(rng.uniform(0.05, 0.3)))
    account, cash = float(rng.uniform(1e4, 1e6)), float(rng.uniform(1e3, 1e6))
    s = SizingSettings(
        account=account,
        max_loss_pct=float(rng.uniform(0.1, 3)),
        max_loss_usd=None if rng.random() < 0.5 else float(rng.uniform(50, 5000)),
        position_cap_usd=None if rng.random() < 0.5 else float(rng.uniform(1e3, 1e5)),
        min_reward_risk=1.0,
    )
    edge = ps.Edge(80, 60, 10, 0.5, 0.62, 1.8, -1.05, 20, 12)
    open_ = [ps.OpenRisk("MSFT", side, float(rng.uniform(10, 500)))]
    rho = [float(rng.uniform(-1, 1))]
    sized = ps.size(
        side=side,
        entry=price,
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
    )
    card = size_why.explain(
        sized=sized,
        screen=sized,
        stop=stop,
        target=target,
        side=side,
        s=s,
        check=CheckSettings(),
        account=account,
        cash=cash,
        edge=edge,
        open_=open_,
        rho=rho,
        ticket=pt.Ticket(
            "AAPL", side, price, stop, target=target, units=sized.units, price_age=None
        ),
        entries=[],
        window="always",
        verdict=pt.Verdict(True, False, (), 0.0, 0.0, 0.0),
    )
    correlated = sum(max(0.0, r * side * o.side) * o.loss for o, r in zip(open_, rho, strict=True))
    want = golden_limits(
        price=price,
        stop=stop,
        account=account,
        cash=cash,
        max_loss_pct=s.max_loss_pct,
        max_loss_usd=s.max_loss_usd,
        cap_pct=s.position_cap_pct,
        cap_usd=s.position_cap_usd,
        largest=s.largest_order_usd,
        buffer_pct=s.cash_buffer_pct,
        kelly=sized.kelly,
        mean_loss=abs(edge.loss or 0),
        ladder_cap=sized.ladder.cap,
        correlated=correlated,
    )
    assert {m.id for m in card.limits} == set(want)
    for m in card.limits:
        money, units = want[m.id]
        assert (m.money is None) == (money is None)
        if money is not None and m.money is not None and units is not None:
            assert close(m.money, money)
            assert m.units_raw is not None
            assert close(m.units_raw, units)
            assert m.units == ps.whole(units, False)


@pytest.mark.parametrize("seed", range(30))
def test_the_stop_where_the_binding_limit_changes(seed: int) -> None:
    rng = np.random.default_rng(seed)
    side = 1 if rng.random() < 0.5 else -1
    price = float(rng.uniform(5, 500))
    stop = price * (1 - side * float(rng.uniform(0.002, 0.1)))
    s = SizingSettings(account=1e5, max_loss_pct=float(rng.uniform(0.2, 3)))
    sized = ps.size(
        side=side,
        entry=price,
        stop=stop,
        target=price * (1 + side),
        fresh=None,
        immediate=False,
        account=1e5,
        cash=float(rng.uniform(1e3, 1e5)),
        s=s,
        edge=None,
        fractional=True,
    )
    flip = wy.stop_flip(sized, stop, side)
    want = golden_stop_flip([(r.id, r.money) for r in sized.rows], set(wy.RISK_ROWS), price, side)
    if want is None or want <= 0:
        assert flip.stop is None
    else:
        assert flip.stop is not None
        assert close(flip.stop, want)
