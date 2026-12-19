r"""What counts as better (TY0, ``docs/TY_PLAN.md``): one number per realization of a plan, so
every study can rank, count and draw it.

A realization is its **real** net worth on the way, :math:`W_0..W_K` at times
:math:`t_0 = 0 < t_1 < \dots < t_K = T` in years from its start (shekels of the first day), and,
for a withdrawal plan, the real net income of each month :math:`n_1..n_K` paid at
:math:`t_1..t_K`. The path is before any exit cost or tax; the net end value :math:`E` (after
them, the end value every screen already shows) is given apart, :math:`W_K` when it is not. The
exit costs and the tax are not a fall: the drawdown and the slope read the path alone.

* **End value**: :math:`E`. The default: every study reads as it did before TY0.
* **Average net worth** (the area under the net worth): the trapezoid area
  :math:`A = \sum_{k=1}^{K} \tfrac12 (W_{k-1} + W_k)(t_k - t_{k-1})` in shekel-years, with
  :math:`W_K` replaced by :math:`E` (the net worth one ends with), given as :math:`A / T`, the
  time-averaged net worth in shekels. On a shared horizon the area and the average rank alike;
  with one point the average is :math:`W_0`.
* **Total withdrawals**: :math:`\sum_k n_k`.
* **Present value of the income and a bequest**: at a real yearly discount rate :math:`r` and a
  bequest weight :math:`\beta`, :math:`\sum_k n_k (1 + r)^{-t_k} + \beta E (1 + r)^{-T}`.
* **Certainty equivalent of consumption**: the year's consumption :math:`c_y` is the mean real
  monthly income of year :math:`y` (whole years only; under a year, the months there are, as
  one); under CRRA utility :math:`u(c) = c^{1-\gamma}/(1-\gamma)` (:math:`\ln c` at
  :math:`\gamma = 1`), :math:`CE = u^{-1}(\overline{u(c_y)})`: the steady monthly income worth as
  much as the uneven one. A year with nothing has :math:`u = -\infty` once :math:`\gamma \ge 1`,
  so :math:`CE = 0` there (the limit); below 1 it counts as :math:`c = 0`.
* **Worst year**: :math:`\min_y c_y`, on the same years.
* **Goal reached**: :math:`\mathbb{1}[E \ge G]`; its mean over the realizations is
  :math:`P(E \ge G)`. It is not continuous: the breakeven rates do not follow it.
* **End value less a drawdown penalty**: :math:`E \max(1 - \lambda D, 0)` when :math:`E > 0`,
  else :math:`E` (a deeper fall never raises a score), with :math:`D` the deepest fall of the
  path from its running peak (a net worth below zero counts as zero, so the whole peak is lost,
  as ``risk.max_drawdown`` reads it).
* **Slope at the end**: the least-squares slope of :math:`W` on :math:`t` over the points of the
  last :math:`N` years (all of them when fewer than two fall there), in shekels a year: is it
  still growing at the end.

Every function works along the last axis, so one call scores a batch of realizations that share
their times (a withdrawal study), and the same call scores one path.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from app.models.bars import FloatArray


class Kind(StrEnum):
    END_VALUE = "end_value"
    AVERAGE = "average"
    WITHDRAWALS = "withdrawals"
    PRESENT_VALUE = "present_value"
    CONSUMPTION = "consumption"
    WORST_YEAR = "worst_year"
    GOAL = "goal"
    DRAWDOWN = "drawdown"
    SLOPE = "slope"


#: Objectives of a plan's income: only a withdrawal plan has one.
INCOME = frozenset({Kind.WITHDRAWALS, Kind.PRESENT_VALUE, Kind.CONSUMPTION, Kind.WORST_YEAR})
#: Objectives a breakeven rate can follow: continuous in the plan's inputs.
CONTINUOUS = frozenset(Kind) - {Kind.GOAL}

MONTHS = 12
#: Points a slope needs.
LINE = 2


@dataclass(frozen=True, slots=True)
class Objective:
    kind: Kind = Kind.END_VALUE
    #: The real yearly discount rate, and the weight of what is left (present value).
    discount: float = 0.02
    bequest: float = 0.5
    #: CRRA risk aversion (certainty equivalent of consumption).
    gamma: float = 2.0
    #: The share of the end value a full drawdown takes (drawdown penalty).
    penalty: float = 1.0
    #: The last years the slope is fitted on.
    years: float = 5.0
    #: The goal in real shekels (None: the caller's default).
    goal: float | None = None


def yearly(income: FloatArray) -> FloatArray:
    """The mean monthly income of each whole year (the last part of a year left out); under a
    year, the months there are as one year."""
    months = income.shape[-1]
    whole = months // MONTHS
    if whole == 0:
        return income.mean(axis=-1, keepdims=True)
    cut = income[..., : whole * MONTHS]
    return cut.reshape(*income.shape[:-1], whole, MONTHS).mean(axis=-1)


def consumption_ce(income: FloatArray, gamma: float) -> FloatArray:
    """The certainty equivalent of the yearly consumption (see the module docstring)."""
    c = np.maximum(yearly(income), 0.0)
    if gamma >= 1.0:
        empty = np.any(c <= 0.0, axis=-1)
        safe = np.where(c > 0.0, c, 1.0)
        if gamma == 1.0:
            ce = np.exp(np.log(safe).mean(axis=-1))
        else:
            ce = np.power(np.power(safe, 1.0 - gamma).mean(axis=-1), 1.0 / (1.0 - gamma))
        return np.where(empty, 0.0, ce)
    return np.power(np.power(c, 1.0 - gamma).mean(axis=-1), 1.0 / (1.0 - gamma))


def drawdown(worth: FloatArray) -> FloatArray:
    """The deepest fall from a running peak, a share of that peak, below zero read as zero."""
    path = np.maximum(worth, 0.0)
    peak = np.maximum.accumulate(path, axis=-1)
    falls = np.divide(peak - path, peak, out=np.zeros_like(path), where=peak > 0)
    return falls.max(axis=-1)


def average(times: FloatArray, worth: FloatArray) -> FloatArray:
    """The trapezoid area under the net worth over its horizon (``worth[..., 0]`` alone)."""
    span = float(times[-1] - times[0])
    if span <= 0:
        return worth[..., 0].copy()
    return np.asarray(np.trapezoid(worth, times, axis=-1)) / span


def slope(times: FloatArray, worth: FloatArray, years: float) -> FloatArray:
    """The least-squares slope over the points of the last ``years`` (all when under two)."""
    keep = times >= times[-1] - years
    if np.count_nonzero(keep) < LINE:
        keep = np.ones(len(times), dtype=bool)
    t = times[keep]
    if len(t) < LINE:
        return np.zeros(worth.shape[:-1])
    dt = t - t.mean()
    w = worth[..., keep]
    return (w * dt).sum(axis=-1) / float((dt * dt).sum())


def score(  # noqa: PLR0911 - one branch per objective, kept together on purpose
    objective: Objective,
    times: FloatArray,
    worth: FloatArray,
    income: FloatArray | None = None,
    goal: float | FloatArray = 0.0,
    end: FloatArray | None = None,
) -> FloatArray:
    """Each realization's value under ``objective``: ``times`` ``(K + 1,)`` in years, ``worth``
    ``(..., K + 1)`` real before the exit, ``income`` ``(..., K)`` real (paid at ``times[1:]``;
    needed by the income objectives); ``goal`` (``(...)`` or one) when the objective names none;
    ``end`` ``(...)`` the net end value (``worth[..., -1]`` when None)."""
    kind = objective.kind
    net = worth[..., -1].copy() if end is None else np.asarray(end, dtype=float)
    if kind is Kind.END_VALUE:
        return net.copy()
    if kind is Kind.AVERAGE:
        return average(times, np.concatenate([worth[..., :-1], net[..., None]], axis=-1))
    if kind is Kind.GOAL:
        target = goal if objective.goal is None else objective.goal
        return (net >= target).astype(float)
    if kind is Kind.DRAWDOWN:
        kept = np.maximum(1.0 - objective.penalty * drawdown(worth), 0.0)
        return np.where(net > 0, net * kept, net)
    if kind is Kind.SLOPE:
        return slope(times, worth, objective.years)
    if income is None:
        raise ValueError(f"The objective {kind} needs the plan's income")
    if kind is Kind.WITHDRAWALS:
        return income.sum(axis=-1)
    if kind is Kind.PRESENT_VALUE:
        grow = 1.0 + objective.discount
        paid = (income * np.power(grow, -times[1:])).sum(axis=-1)
        return paid + objective.bequest * net * grow ** -float(times[-1])
    if kind is Kind.CONSUMPTION:
        return consumption_ce(income, objective.gamma)
    return yearly(income).min(axis=-1)


def monthly(
    objective: Objective,
    worth: FloatArray,
    end: FloatArray,
    income: FloatArray,
    goal: float | FloatArray,
) -> FloatArray:
    """A Withdraw plan's value under ``objective``: ``worth`` ``(..., T + 1)`` its real net worth
    on each month date, ``end`` ``(...)`` what is left net; ``income`` ``(..., T)`` the real
    income of months 1 .. T."""
    times = np.arange(worth.shape[-1], dtype=float) / MONTHS
    return score(objective, times, worth, income, goal, end)
