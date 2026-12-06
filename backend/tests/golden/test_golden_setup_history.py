"""Golden model vs ``app.analysis.setup_history`` (DT1): every eligible bar of every data set played
to its exit, long and short, with and without costs, ``rtol=1e-9, atol=1e-12``; the counted
firings and the verdict's numbers too."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from app.analysis import setup_history as sh
from app.analysis.volatility import unit_volatility
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame
from tests.golden.conftest import Row
from tests.golden.realized_models import daily_from, five_minute_bars
from tests.golden.setup_history_model import (
    golden_counted,
    golden_eligible,
    golden_play,
    golden_summary,
)

RTOL, ATOL = 1e-9, 1e-12
CALENDAR = nyse_hours()
FIRST = int(np.searchsorted(CALENDAR[0], 18_995))  # 2022-01-03


def wicks(frame: BarFrame, seed: int) -> BarFrame:
    """``frame`` with wicks beyond the body (so bars touch both levels and gap through them)."""
    rng = np.random.default_rng(seed)
    up = np.exp(np.abs(rng.normal(0, 0.004, len(frame))))
    down = np.exp(-np.abs(rng.normal(0, 0.004, len(frame))))
    return replace(frame, high=frame.high * up, low=frame.low * down)


def five(seed: int) -> BarFrame:
    return wicks(five_minute_bars(CALENDAR, FIRST, 40, seed, drop=0.02), seed)


def daily(seed: int) -> BarFrame:
    return wicks(daily_from(five_minute_bars(CALENDAR, FIRST, 400, seed)), seed)


DATA = {"5m": five(31), "5m gaps": five(32), "1d": daily(33)}
#: (target in sigmas, stop in sigmas, horizon)
PLANS = [(1.0, 1.0, 12), (2.0, 0.7, 40), (0.4, 1.5, 5)]


def _costs(frame: BarFrame, on: bool) -> sh.Costs:
    if not on:
        return sh.Costs()
    rng = np.random.default_rng(len(frame))
    return sh.Costs(
        commission=0.0005,
        slippage=0.0002,
        half_open=rng.uniform(0, 4e-4, len(frame)),
        half_close=rng.uniform(0, 4e-4, len(frame)),
    )


def closes(frame: BarFrame) -> np.ndarray | None:
    return sh.session_closes(frame, CALENDAR[1], CALENDAR[2])


def _session(frame: BarFrame) -> list[int] | None:
    return None if frame.session is None else frame.session.tolist()


@pytest.mark.parametrize("plan", PLANS)
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("costs", [False, True])
@pytest.mark.parametrize("data", sorted(DATA))
def test_every_eligible_bar_plays_as_the_golden_model(
    data: str, costs: bool, side: sh.Side, plan: tuple[float, float, int], scoreboard: list[Row]
) -> None:
    frame = DATA[data]
    sigma = unit_volatility(frame)
    ok = sh.eligible(frame, sigma, closes(frame))
    window = (
        CALENDAR[1][FIRST - 1 : FIRST + 41].tolist(),
        CALENDAR[2][FIRST - 1 : FIRST + 41].tolist(),
    )
    assert ok.tolist() == golden_eligible(
        frame.time.tolist(), _session(frame), sigma.tolist(), window
    )
    bars = np.flatnonzero(ok).astype(np.int64)
    c = _costs(frame, costs)
    kt, ks, h = plan
    dut = sh.play(frame, sigma, bars, kt, ks, h, side, c)
    gold = golden_play(
        frame.open.tolist(),
        frame.high.tolist(),
        frame.low.tolist(),
        frame.close.tolist(),
        _session(frame),
        sigma.tolist(),
        bars.tolist(),
        kt,
        ks,
        h,
        side,
        c.commission,
        c.slippage,
        None if c.half_open is None else c.half_open.tolist(),
        None if c.half_close is None else c.half_close.tolist(),
    )
    assert len(gold) == len(bars) > 50
    for name in ("bar", "code", "exit"):
        assert getattr(dut, name).tolist() == [int(g[name]) for g in gold], name
    worst = 0.0
    for name in ("r_gross", "r_net", "p_up", "r_net_target", "mae", "mfe"):
        want = np.array([g[name] for g in gold])
        np.testing.assert_allclose(getattr(dut, name), want, rtol=RTOL, atol=ATOL, err_msg=name)
        worst = max(worst, float(np.abs(getattr(dut, name) - want).max()))
    codes = set(dut.code.tolist())
    assert {sh.TARGET, sh.STOP} <= codes  # the data exercise the exits
    scoreboard.append(
        {
            "check": "golden",
            "indicator": "setup_history",
            "params": f"{side} {plan} costs={costs}",
            "data": data,
            "bars_compared": len(bars),
            "max_abs_err": worst,
            "max_rel_err": 0.0,
        }
    )


def test_the_data_hold_both_bars_and_gaps() -> None:
    frame = DATA["1d"]
    sigma = unit_volatility(frame)
    bars = np.flatnonzero(sh.eligible(frame, sigma, closes(frame))).astype(np.int64)
    p = sh.play(frame, sigma, bars, 0.4, 0.4, 5, "long", sh.Costs())
    assert (p.code == sh.BOTH).any()
    assert (p.p_up[p.code == sh.BOTH] > 0).all()
    far = sh.play(frame, sigma, bars, 3.0, 3.0, 3, "long", sh.Costs())
    assert (far.code == sh.NEITHER).any()
    assert (far.code == sh.OPEN).any()  # the last bars' windows run past the data


@pytest.mark.parametrize("m", [1, 7])
@pytest.mark.parametrize("data", sorted(DATA))
def test_counted_firings_and_the_verdict_match_the_golden_model(data: str, m: int) -> None:
    frame = DATA[data]
    sigma = unit_volatility(frame)
    bars = np.flatnonzero(sh.eligible(frame, sigma, closes(frame))).astype(np.int64)
    c = _costs(frame, True)
    played = sh.play(frame, sigma, bars, 1.0, 1.0, 12, "long", c)
    mine, still_open = sh.counted(played)
    rows = golden_play(
        frame.open.tolist(),
        frame.high.tolist(),
        frame.low.tolist(),
        frame.close.tolist(),
        _session(frame),
        sigma.tolist(),
        bars.tolist(),
        1.0,
        1.0,
        12,
        "long",
        c.commission,
        c.slippage,
        None if c.half_open is None else c.half_open.tolist(),
        None if c.half_close is None else c.half_close.tolist(),
    )
    kept, gold_open = golden_counted(rows)
    assert mine.bar.tolist() == [int(r["bar"]) for r in kept]
    assert still_open == gold_open
    s = sh.summarise(mine, sh.sidak_z(0.95, m), 0.0)
    g = golden_summary(kept, 0.95, m)
    np.testing.assert_allclose(
        [s.hit, s.ci[0], s.ci[1], s.break_even, s.mean_net, s.mean_gross],
        [g["hit"], g["lo"], g["hi"], g["break_even"], g["mean_net"], g["mean_gross"]],
        rtol=RTOL,
        atol=ATOL,
    )
