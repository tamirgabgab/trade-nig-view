"""The tests on a family of strategies as the screens get them (QB3, ADR 0146).

A family is one scan's run: a sweep's points, one leaderboard run's rows on a symbol, one ETF lab
grid's settings. Each member's excess over the benchmark on the same bars goes through
``evaluation.run_family``: StepM decides "Survives the family", Benjamini-Hochberg's q-value and
Hansen's three SPA p-values stand beside it (the user's answers before QB3). Members that traded
alike are one hypothesis: they are tested once and share the result.
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from app.backtest import evaluation as ev
from app.models.bars import FloatArray
from app.models.calc import DRAWS, SEED, Draws, Seed
from app.models.settings import Quant

#: Fewer bars than this test nothing: the bootstrap's variance would be noise.
MIN_BARS = 30
TRADING_DAYS = 252
#: Draws x bars x (members + 1) above this is not tested inside a request (seconds, not minutes).
MAX_WORK = 5e10


class FamilyParams(BaseModel):
    """Settings > Quant's family fields and Settings > Calculations' draws and seed."""

    model_config = ConfigDict(extra="forbid")

    q: float = Field(default=0.10, ge=0.001, le=0.5, description="The false discovery rate")
    method: ev.FdrMethod = Field(default="bh", description="Benjamini-Hochberg or -Yekutieli")
    alpha: float = Field(default=0.05, ge=0.001, le=0.5, description="SPA's and StepM's level")
    block_days: int = Field(default=21, ge=1, le=252, description="The mean block, trading days")
    draws: Draws = DRAWS
    seed: Seed = SEED

    @classmethod
    def of(cls, quant: Quant, draws: int = DRAWS, seed: int = SEED) -> FamilyParams:
        return cls(
            q=quant.fdr_q,
            method=quant.fdr_method,
            alpha=quant.family_alpha,
            block_days=quant.family_block_days,
            draws=draws,
            seed=seed,
        )


class FamilyTestRow(BaseModel):
    t: float | None = Field(description="The mean excess, studentized; null: no variation")
    p: float = Field(description="Alone against the benchmark (bootstrap)")
    q: float = Field(description="Its q-value in the family (FDR)")
    survives: bool = Field(description="StepM: better than the benchmark, family-wise")
    fdr: bool = Field(description="A discovery at the FDR level")
    hlz: bool = Field(description="t above 3 (Harvey, Liu and Zhu): a note, not a test")


class FamilyTests(BaseModel):
    benchmark: Literal["buy_and_hold", "etf", "equal"]
    params: FamilyParams
    bars: int = Field(description="The bars every member was tested on")
    block_bars: int
    tested: int = Field(description="Distinct members (those that traded alike count once)")
    survivors: int = Field(description="Distinct members StepM keeps")
    discoveries: int = Field(description="Distinct members the FDR keeps")
    spa_lower: float
    spa_consistent: float = Field(description="Hansen's SPA p-value, the one to read")
    spa_upper: float = Field(description="White's Reality Check, studentized")
    rows: list[FamilyTestRow | None] = Field(description="One a member, in order; null: not tested")


def block_bars(days: int, per_year: float) -> int:
    """``days`` trading days in bars (a bar a day when the bars per year are not known)."""
    if not (math.isfinite(per_year) and per_year > 0):
        return days
    return max(1, round(days * per_year / TRADING_DAYS))


def family(
    excess: FloatArray,
    params: FamilyParams,
    per_year: float,
    benchmark: Literal["buy_and_hold", "etf", "equal"],
    members: list[bool] | None = None,
) -> FamilyTests | None:
    """The tests on ``excess`` (one column a member, one row a bar); ``members``: which of the
    output's rows have a column (the others are null), all by default. None under ``MIN_BARS``
    bars, without a member, or above ``MAX_WORK``. The mean block is at most a quarter of the
    bars: a block near the sample's length makes most draws a rotation of it, with the same mean,
    and the bootstrap's spread collapses."""
    n, k = excess.shape
    if n < MIN_BARS or k == 0 or params.draws * n * (k + 1) > MAX_WORK:
        return None
    distinct, inverse = np.unique(excess, axis=1, return_inverse=True)
    block = min(block_bars(params.block_days, per_year), n // 4)
    f = ev.run_family(
        distinct, block, params.alpha, params.q, params.method, params.draws, params.seed
    )
    rows = [
        FamilyTestRow(
            t=None if math.isnan(f.t[j]) else float(f.t[j]),
            p=float(f.p[j]),
            q=float(f.q[j]),
            survives=bool(f.stepm_kept[j]),
            fdr=bool(f.fdr_kept[j]),
            hlz=bool(f.t[j] > ev.HLZ_T),
        )
        for j in inverse.ravel()
    ]
    present = members if members is not None else [True] * k
    it = iter(rows)
    return FamilyTests(
        benchmark=benchmark,
        params=params,
        bars=n,
        block_bars=block,
        tested=distinct.shape[1],
        survivors=int(f.stepm_kept.sum()),
        discoveries=int(f.fdr_kept.sum()),
        spa_lower=f.spa_lower,
        spa_consistent=f.spa_consistent,
        spa_upper=f.spa_upper,
        rows=[next(it) if here else None for here in present],
    )
