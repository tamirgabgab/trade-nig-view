r"""The robustness passport of a leaderboard row (BT3, ADR 0262): six tests on its own
out-of-sample account, before the holdout, one thing changed at a time and nothing chosen again
(but by ``start`` on a profile's board: its moved windows choose their own numbers).

With :math:`S` the account's Sharpe as it is replayed and :math:`S'` a changed run's, a run keeps
:math:`S'/S` of it. The first five tests pass when the median of their runs keeps at least
``keep_pct`` % (Settings > Calculations; kept with the passport); the worst run and how many runs
still do what the row's role asks are shown beside:

* ``costs``: every cost doubled (no costs: one default commission).
* ``late``: every signal acts one bar later.
* ``numbers``: each number the row chose moved by 10, 25 and 50% down and up, one at a time.
* ``start``: the windows, or the portfolio's decision days, a quarter, a half and three quarters
  of a period later.
* ``best_part``: the account's days without the best of their four equal parts (the one that made
  the most above cash).

``shuffled``: the same trading on ``COPIES`` copies of the prices whose days (in blocks of
``BLOCK_DAYS``) come in another order, one order for all the symbols. A trend or a reversal longer
than a block is gone from them, so it passes when its Sharpe is above at least ``BEATS`` of the
copies': a tie counts half. The numbers are not chosen again on a copy: out of sample they were
chosen before the days they trade, so on days without a pattern any numbers are as good.

A test that cannot run says why and is not counted. The runs are not counted among the trials, and
none is named: a passport is not a search for better numbers.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from statistics import median
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.models.bars import FloatArray, IntArray
from app.models.calc import COST_PCT

from .account import AgainstHolding
from .cash import YEAR_SECONDS
from .engine import Settings
from .metrics import Metrics, bar_returns, compute
from .research import COPIES

TestId = Literal["costs", "late", "numbers", "start", "best_part", "shuffled"]
STEPS = (-0.5, -0.25, -0.1, 0.1, 0.25, 0.5)
STARTS = (0.25, 0.5, 0.75)
PARTS = 4
BEATS = 0.95


class PassportTest(BaseModel):
    id: TestId
    passed: bool | None = Field(description="null: it could not run (`why`)")
    why: str | None = None
    runs: int = 0
    kept: float | None = Field(default=None, description="The median run's share of the Sharpe")
    worst: float | None = Field(default=None, description="The worst run's")
    roles: int | None = Field(
        default=None, description="Runs that still do what the row's role asks; null: no role"
    )
    beaten: float | None = Field(
        default=None, description="shuffled: the share of the copies its Sharpe is above"
    )


class Passport(BaseModel):
    made: date
    keep_pct: int = Field(description="The share of the Sharpe a test needed, %")
    sharpe: float = Field(description="The account's Sharpe, as replayed")
    tests: list[PassportTest]


def passed(passport: Passport) -> bool:
    """No test it could run failed."""
    return all(t.passed is not False for t in passport.tests)


@dataclass(frozen=True, slots=True)
class Change:
    """What one run changes (nothing: the row's own account)."""

    costs: bool = False
    late: int = 0
    axis: int | None = None  # the number moved, by ``step`` of it
    step: float = 0.0
    start: float = 0.0  # the part of a period it starts later
    seed: int | None = None  # the shuffled copy


@dataclass(frozen=True, slots=True, eq=False)
class Replayed:
    """An account replayed, and holding its symbols over the same bars."""

    account: AgainstHolding
    times: IntArray
    equity: FloatArray
    held: FloatArray
    idle: FloatArray | None


#: The changes of the tests that replay (``best_part`` cuts the row's own account), or why not.
Plan = Mapping[TestId, Sequence[Change] | str]
SHUFFLES = [Change(seed=k) for k in range(COPIES)]


def plan_of(axes: Sequence[int], shuffled: Sequence[Change] | str) -> Plan:
    """The tests in order; ``axes``: the numbers that move."""
    return {
        "costs": [Change(costs=True)],
        "late": [Change(late=1)],
        "numbers": [Change(axis=k, step=s) for k in axes for s in STEPS],
        "start": [Change(start=s) for s in STARTS],
        "best_part": [],
        "shuffled": shuffled,
    }


def runs_of(plan: Plan) -> int:
    return 1 + sum(0 if isinstance(c, str) else len(c) for c in plan.values())


def passport(
    replay: Callable[[Change], Replayed | None],
    plan: Plan,
    keeps_role: Callable[[AgainstHolding], bool] | None,
    keep_pct: int,
    capital: float,
    made: date,
) -> Passport:
    """The tests of ``plan`` (module docstring); ``replay``: the row's account with one change
    (None: it changes nothing, or cannot run)."""
    base = replay(Change())
    sharpe = None if base is None else base.account.strategy.sharpe
    if base is None or sharpe is None or sharpe <= 0:
        raise ValueError("Its Sharpe out of sample is not above zero: nothing to keep")
    tests: list[PassportTest] = []
    for name, changes in plan.items():
        if isinstance(changes, str):
            tests.append(PassportTest(id=name, passed=None, why=changes))
            continue
        accounts = (
            [without_best(base, capital)]
            if name == "best_part"
            else [r.account for c in changes if (r := replay(c)) is not None]
        )
        if not accounts:
            tests.append(PassportTest(id=name, passed=None, why="Nothing of it could be changed"))
            continue
        sharpes = [a.strategy.sharpe or 0.0 for a in accounts]
        if name == "shuffled":
            beaten = float(np.mean([(s < sharpe) + 0.5 * (s == sharpe) for s in sharpes]))
            passed = beaten >= BEATS
            tests.append(PassportTest(id=name, passed=passed, runs=len(sharpes), beaten=beaten))
            continue
        kept = [s / sharpe for s in sharpes]
        tests.append(
            PassportTest(
                id=name,
                passed=median(kept) >= keep_pct / 100,
                runs=len(kept),
                kept=median(kept),
                worst=min(kept),
                roles=None if keeps_role is None else sum(map(keeps_role, accounts)),
            )
        )
    return Passport(made=made, keep_pct=keep_pct, sharpe=sharpe, tests=tests)


def without_best(r: Replayed, capital: float) -> AgainstHolding:
    """The account and holding on the days outside the best of ``PARTS`` equal parts."""
    n = len(r.equity)
    paid = np.zeros(n) if r.idle is None else bar_returns(r.idle, 1.0)
    mine, held = bar_returns(r.equity, capital), bar_returns(r.held, capital)
    best = max(np.array_split(np.arange(n), PARTS), key=lambda p: float((mine - paid)[p].sum()))
    left = np.delete(np.arange(n), best)
    years = float(r.times[-1] - r.times[0]) / YEAR_SECONDS
    idle = np.cumprod(1 + paid[left])

    def metrics(x: FloatArray) -> Metrics:
        equity = capital * np.cumprod(1 + x[left])
        always = np.ones(len(left), dtype=np.bool_)
        part = years * len(left) / n
        return compute(equity, [], always, part, (n - 1) / years, capital, idle=idle)

    return AgainstHolding(
        strategy=metrics(mine), buy_and_hold=metrics(held), after_tax=None, hold_after_tax=None
    )


def doubled(s: Settings) -> Settings:
    """``s`` with every cost doubled; without any, one default commission.
    shortcut: a measured spread stays as it is; double its curve when a board can turn it on."""
    if not any((s.cost, s.per_unit, s.per_fill, s.slippage, s.slippage_range)):
        return replace(s, cost=COST_PCT / 100, borrow=2 * s.borrow)
    return replace(
        s,
        cost=2 * s.cost,
        per_unit=2 * s.per_unit,
        per_fill=2 * s.per_fill,
        slippage=2 * s.slippage,
        slippage_range=2 * s.slippage_range,
        borrow=2 * s.borrow,
    )
