r"""A model's symbols on one account, judged against holding them all (BT1, ADR 0259).

A model is chosen and saved as one set of numbers for all its symbols, and lives as one account, so
it is judged as one: its symbols' runs in equal shares of one capital (``portfolio.combine``, a
share of :math:`1/N` of the equity at each entry) beside buying and holding them all with the same
money (``portfolio.held_equally``), at the same costs and with the same interest on idle cash.

**The role**, declared before the run, says what the model has to do, out of sample and again on
the holdout:

* ``beat`` ("beats the index"): its account returns more a year than holding.
* ``risk`` ("cuts risk"): its Sharpe is above holding's, and its deepest fall is at most
  ``fall_pct`` % of holding's. It is not expected to return more than holding.

**After tax** (an estimate, shown and never judged by; it reads no ledger): 25% of each calendar
year's realised gains and interest, a year's loss carried to the next ones, paid from the account
when the year ends, so later years earn on less. With :math:`E` the account before tax,
:math:`g_y` what it realised in year :math:`y` and :math:`k` the part of it left by the tax,

.. math::
    T_y = 25\% \cdot \max(k g_y - L, 0), \quad k \leftarrow k - T_y / E_y, \quad
    L \leftarrow \max(L - k g_y, 0)

Holding is taxed once, on its whole gain, when it is sold at the end. Both returns a year are over
the years the CAGR reads (``metrics.span_years``, ADR 0271).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.models.bars import FloatArray, IntArray
from app.models.calc import Calc

from .cash import YEAR_SECONDS
from .holdout import annual_return
from .metrics import Metrics, compute, span_years
from .portfolio import Combined, Sleeve, combine, held_equally

Role = Literal["beat", "risk"]
TAX = 0.25


class AgainstHolding(BaseModel):
    """The model's account beside holding the same symbols."""

    strategy: Metrics
    buy_and_hold: Metrics
    after_tax: float | None = Field(
        description="The account's return a year after an estimated 25% tax each year"
    )
    hold_after_tax: float | None = Field(description="Holding's, taxed once at the end")


@dataclass(frozen=True, slots=True, eq=False)
class Share:
    """One symbol's run in the account, and holding it over the same bars."""

    sleeve: Sleeve
    held: FloatArray


def account_of(shares: Sequence[Share], capital: float, calc: Calc) -> AgainstHolding | None:
    """The account over ``shares`` (module docstring); None: no time passed."""
    curves = curves_of(shares, capital, calc)
    return None if curves is None else against(*curves, capital)


def curves_of(
    shares: Sequence[Share], capital: float, calc: Calc
) -> tuple[Combined, FloatArray] | None:
    """The account over ``shares`` and the equity of holding them all; None: no time passed."""
    if not shares:
        return None
    n = len(shares)
    c = combine([s.sleeve for s in shares], capital, lambda _i, _k: 1 / n, calc=calc)
    if c.times[-1] <= c.times[0]:
        return None
    return c, held_equally([(s.sleeve.times, s.held) for s in shares], capital, c.times, c.idle)


def against(c: Combined, held: FloatArray, capital: float) -> AgainstHolding:
    years = float(c.times[-1] - c.times[0]) / YEAR_SECONDS
    per_year = (len(c.times) - 1) / years
    always = np.ones(len(held), dtype=np.bool_)
    gain, span = float(held[-1]) - capital, span_years(years, len(c.times))
    return AgainstHolding(
        strategy=compute(c.equity, c.trades, c.in_market, years, per_year, capital, idle=c.idle),
        buy_and_hold=compute(held, [], always, years, per_year, capital, idle=c.idle),
        after_tax=annual(after_tax(c) / capital, span),
        hold_after_tax=annual((float(held[-1]) - TAX * max(gain, 0.0)) / capital, span),
    )


def after_tax(c: Combined) -> float:
    """``taxed`` of the shared account: a trade's gain is realised when it closes."""
    realised = c.interest.copy()
    for t in c.trades:
        realised[t.exit_index] += t.pnl
    return taxed(c.times, c.equity, realised)


def taxed(times: IntArray, equity: FloatArray, realised: FloatArray) -> float:
    """An account's money at the end, the yearly tax on what each bar ``realised`` paid on the way
    (module docstring)."""
    year = times.astype("datetime64[s]").astype("datetime64[Y]").astype(np.int64)
    ends = np.flatnonzero(np.append(np.diff(year) != 0, True))
    left, loss, start = 1.0, 0.0, 0
    for end in ends.tolist():
        gain = left * float(realised[start : end + 1].sum()) - loss
        worth = float(equity[end])
        loss = max(-gain, 0.0)
        if gain > 0 and worth > 0:
            left = max(left - TAX * gain / worth, 0.0)
        start = end + 1
    return left * float(equity[-1])


def annual(growth: float, years: float) -> float | None:
    """The return a year of a ``growth`` over ``years``; None: nothing left."""
    return growth ** (1 / years) - 1 if growth > 0 else None


def passes(role: Role, fall_pct: float, account: AgainstHolding) -> bool:
    """Whether ``account`` does what its ``role`` asks (module docstring)."""
    mine, held = account.strategy, account.buy_and_hold
    if role == "beat":
        return annual_return(mine) > annual_return(held)
    if mine.sharpe is None or held.sharpe is None or mine.sharpe <= held.sharpe:
        return False
    return -mine.max_drawdown <= fall_pct / 100 * -held.max_drawdown
