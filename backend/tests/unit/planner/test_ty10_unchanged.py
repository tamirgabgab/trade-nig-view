"""TY10 (the plan against reality) opens the withdrawal engine's loop to stop and resume: every run
that neither stops nor resumes reads as before.

``fixtures/ty10_engine_before.npz`` was recorded on the code before TY10 (``TY10_RECORD=1``):
every field of ``Many`` for each caller of the loop, every rule, known lots, an apartment, the
needs' money, and several parts. Every value is equal now within ``1e-12`` (the same machine gives
the same bits; another CPU's vector maths may move the last one).
"""

from __future__ import annotations

import os
from dataclasses import fields, replace
from pathlib import Path

import numpy as np
import pytest

from app.planner.withdraw import Grid, Home, Lots, Many, Plan, Rule, Sale, run_many, run_parts
from tests.unit.planner.test_withdraw import world
from tests.unit.planner.test_withdraw_lots import some_lots
from tests.unit.planner.test_withdraw_needs import needs
from tests.unit.planner.test_withdraw_parts import vehicle

FIXTURE = Path(__file__).parents[2] / "fixtures" / "ty10_engine_before.npz"
MONTHS = 40
SEEDS = (11, 12, 13)


def worlds() -> Grid:
    """Three realizations of two assets, with dividends and inflation."""
    each = [world(seed, months=MONTHS, assets=2) for seed in SEEDS]
    return Grid(*(np.stack([getattr(g, f.name) for g in each]) for f in fields(Grid)))


def apartment() -> Home:
    rng = np.random.default_rng(5)
    cash = rng.uniform(-3_000, 4_000, (len(SEEDS), MONTHS + 1))
    cash[:, 0] = 0.0
    worth = 900_000 + np.cumsum(rng.normal(0, 8_000, (len(SEEDS), MONTHS + 1)), axis=1)
    return Home(cash, worth, Sale.ON_DATE, 25)


BASE = Plan(
    1_200_000, (6, 4), 0.4, Rule.FIXED, 6_500, sell=0.003, management=0.005, monthly_fee=12,
    buy=0.002, carried=20_000,
)  # fmt: skip
NEEDS = needs(MONTHS, spend={14: 40_000, 30: 25_000}, inflow={8: 60_000}, pension={20: 1_500})


def cases() -> dict[str, Many]:
    grid = worlds()
    lots = some_lots(4, Grid(grid.unit[0], grid.reinvested[0], grid.level[0], grid.cpi[0]))
    batch = Lots(np.repeat(lots.units[None], 3, 0), np.repeat(lots.basis[None], 3, 0))
    plan, parts = vehicle(2, MONTHS)
    return {
        "fixed": run_many(BASE, grid),
        "percent": run_many(replace(BASE, rule=Rule.PERCENT, percent=0.05), grid),
        "guardrails": run_many(replace(BASE, rule=Rule.GUARDRAILS, rate=0.06, rail=0.1), grid),
        "vpw": run_many(replace(BASE, rule=Rule.VPW, bequest=200_000), grid),
        "dynamic": run_many(replace(BASE, rule=Rule.DYNAMIC, percent=0.05), grid),
        "target": run_many(
            replace(BASE, rule=Rule.TARGET, target=1_100_000, low=-3_000, high=9_000, cap=2_000),
            grid,
        ),
        "target_monthly": run_many(
            replace(BASE, rule=Rule.TARGET, low=0.0, high=8_000, monthly=True, floor=500_000),
            grid,
        ),
        "lots": run_many(replace(BASE, capital=0.0), grid, lots=batch),
        "home": run_many(BASE, grid, apartment()),
        "needs_fixed": run_many(replace(BASE, needs=NEEDS), grid),
        "needs_percent": run_many(
            replace(BASE, rule=Rule.PERCENT, percent=0.04, needs=replace(NEEDS, extra=0.01)), grid
        ),
        "parts": run_parts(plan, parts),
    }


def arrays(name: str, many: Many) -> dict[str, np.ndarray]:
    out = {f"{name}.{f.name}": np.asarray(getattr(many, f.name)) for f in fields(Many)}
    held = out.pop(f"{name}.held")
    del held  # a Lots: its two arrays below
    out[f"{name}.held.units"], out[f"{name}.held.basis"] = many.held.units, many.held.basis
    return out


def test_the_engine_reads_as_before() -> None:
    got: dict[str, np.ndarray] = {}
    for name, many in cases().items():
        got.update(arrays(name, many))
    if os.environ.get("TY10_RECORD") == "1" and not FIXTURE.exists():
        np.savez_compressed(FIXTURE, allow_pickle=False, **got)
    with np.load(FIXTURE) as before:
        assert sorted(before.files) == sorted(got)
        for key, value in got.items():
            if value.dtype.kind in "U":
                assert np.array_equal(before[key], value), key
            else:
                np.testing.assert_allclose(value, before[key], rtol=1e-12, atol=1e-9, err_msg=key)


@pytest.mark.skipif(os.environ.get("TY10_EXACT") != "1", reason="the recording machine only")
def test_the_engine_reads_as_before_bit_for_bit() -> None:
    with np.load(FIXTURE) as before:
        for name, many in cases().items():
            for key, value in arrays(name, many).items():
                assert np.array_equal(before[key], value), key
