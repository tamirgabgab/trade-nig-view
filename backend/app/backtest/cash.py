r"""The interest idle cash earns (BT1, ADR 0259), one fixed rate a year (Settings > Calculations).

With the rate :math:`r` a year, one idle unit of money is worth, at the close of bar :math:`t`,

.. math:: G_t = (1 + r)^{(\tau_t - \tau_0) / Y}

:math:`\tau` the bars' times, :math:`Y` a year of 365.25 days, and :math:`\tau_0` the time of the
bar before the first one traded (the first one itself when the data starts there: no time has
passed). Between two closes idle cash earns :math:`a_t = G_t / G_{t-1} - 1`, so runs that follow
each other (a walk-forward's windows) lose no day between them.

**Who earns it.** Every account of a run: the engine's cash at each close, what buy-and-hold did
not spend, and the shared account's cash (``app.backtest.portfolio``). A short's proceeds are not
the account's money: with the cash :math:`c` and the equity :math:`E`, :math:`\max(\min(c, E), 0)`
earns.

**What it is taken off.** The Sharpe, the Sortino, the Deflated Sharpe and the rolling Sharpe read
the returns above it, :math:`x_t = r_t - a_t` (``metrics.excess_returns``): a rule that never trades
has an excess of exactly 0, and no Sharpe. Without the interest (``Calc.cash_interest`` false: every
run before BT1) nothing earns and a risk-free rate is a constant a bar, as before.
"""

from __future__ import annotations

import math

import numpy as np

from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.models.calc import Calc

YEAR_SECONDS = 365.25 * SECONDS_PER_DAY


def growth(times: IntArray, origin: int, calc: Calc) -> FloatArray | None:
    """:math:`G` at each of ``times`` from ``origin`` (epoch seconds); None: idle cash earns
    nothing."""
    if not calc.cash_interest or calc.risk_free_pct == 0:
        return None
    rate = math.log1p(calc.risk_free_pct / 100) / YEAR_SECONDS
    return np.exp(rate * (times - origin).astype(np.float64))


def since(times: IntArray, start: int) -> int:
    """:math:`\\tau_0` of a run from bar ``start`` of ``times``."""
    return int(times[max(start - 1, 0)])


def idle(times: IntArray, start: int, calc: Calc) -> FloatArray | None:
    """:math:`G` at each bar from ``start`` (module docstring)."""
    return growth(times[start:], since(times, start), calc)


def earned(g: FloatArray) -> FloatArray:
    """:math:`a_t` of :math:`G` (1 before its first)."""
    return g / np.concatenate(([1.0], g[:-1])) - 1.0
