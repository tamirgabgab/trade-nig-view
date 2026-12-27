"""What many realizations of one withdrawal plan say (J2, ``docs/WITHDRAWAL_PLAN.md``): pure
functions on the batches of ``app.planner.withdraw.run_many``.

* **What is left** of a realization: without an apartment the account's balance at the end,
  against the starting capital; with one, what selling the account and the apartment would
  leave (the liquidation), against the same on the first day:
  :math:`V_0 (1 - \\sigma) - \\tau \\max(V_0 (1 - \\sigma) - c V_0, 0) + W_0`.
* **Still paying** at month :math:`k`: the realization is not depleted, or is only later. The
  curve is read at the start, at every year's end and on the last month.
* **The income fan**: for every year of the plan, the 5th, 25th, 50th, 75th and 95th
  percentiles over the realizations of the year's mean monthly income, in shekels of the first
  day.
* **The sustainable amount** (a fixed rule): the largest monthly amount with which at least a
  share :math:`s` of the realizations last, by bisection to half a shekel. Lasting falls as the
  amount rises (an apartment's sale can move it by a month, not turn it around).
* **The targets that last** (a target rule, TY1): the smallest and the largest target with which
  at least a share :math:`s` last, each by bisection to a thousandth of it (half a shekel at
  least). A target too low empties the account (the excess over it is withdrawn); one too high
  asks for injections above the cap, which only a least below minus the cap can do; between them
  lasting is taken to rise, then fall, with the target. Without that least the smallest is found
  by doubling from 1,000; with it the window can be narrower than a doubling, so it is looked for
  outward from the median starting value in steps of :math:`2^{1/4}` (an eighth of it to eight
  times it), then each end by doubling past it: a window narrower than one such step can be
  missed.
* **The horizon** (TY3): the longest term, in months, that at least a share :math:`s` of the
  realizations pay through: the realization that lasts :math:`L_i` months (all of them when
  never depleted, else its depleted month less one), sorted from the longest, read at
  :math:`\\lceil sN \\rceil`. It comes from one run.
* **The capital needed** (TY3): the smallest starting capital with which at least a share
  :math:`s` last, by doubling from the entered capital (or halving it while it still lasts),
  then bisection to a ten-thousandth of it (half a shekel at least). Lasting is taken to rise
  with the capital: a rule of a share sells the same fraction of any capital, so only its needs
  and its fixed fees make the capital matter.
* **The return needed** (CR3, ADR 0278): the lowest constant yearly return :math:`r` with which a
  plan's withdrawals last, its rules, costs, tax, lots and index as they are: every asset's price
  becomes :math:`u_0 (1 + r)^{k/12}`, with no dividends. With a fixed amount lasting rises with
  :math:`r`: what a unit brings after its tax is :math:`p - \\tau t` with a taxed gain :math:`t`
  that rises by at most what :math:`p` does (its cost does not move; the law's median moves with
  :math:`p` or not at all), so it rises by at least :math:`1 - \\tau` of it, every month sells
  fewer units, and more of them are left for the next. A rule whose amount follows the account
  can turn it around, so the returns are read on a grid, each change between two of them is
  divided again (``PARTS`` parts at once, one realization a return) down to ``RETURN_TOLERANCE``,
  and every stretch is told.
* **The months in reverse**: the market's monthly growths in reverse order,
  :math:`u'_k = u_0 \\prod_{j \\le k} u_{T+1-j} / u_{T-j}`. A month's reinvested dividends keep
  their share of the value, :math:`\\rho'_k = \\rho_{T+1-k}\\,\\ell_{T+1-k}/u_{T+1-k} \\cdot
  u'_k / \\ell_k` (as paid: the same share, with no index); the CPI and the cost's index stay as
  they were (the dividends' cost is then
  indexed from the month date).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import replace
from itertools import pairwise

import numpy as np

from app.models.bars import FloatArray, IntArray
from app.planner.capital_gains import taxable
from app.planner.study import Lead
from app.planner.withdraw import OWING, Grid, Home, Lots, Many, Plan, Rule, run_many

#: The percentiles of the income fan.
FAN = (5, 25, 50, 75, 95)
#: The bisection stops within this many shekels, and looks no higher than ``HIGHEST`` a month.
NEAREST = 0.5
HIGHEST = 1e12
#: A target search's first step above 0, in shekels.
SMALLEST_STEP = 1_000.0
#: The constant returns a plan is first tried at, and how each change between two is divided.
RETURNS = (-0.5, -0.3, -0.15, -0.05, 0.0, 0.03, 0.06, 0.09, 0.12, 0.2, 0.4, 0.7, 1.0)
PARTS = 16
RETURN_TOLERANCE = 1e-5


def stack(grids: Sequence[Grid]) -> Grid:
    """Realizations of the same months and assets as one batch."""
    if len({g.unit.shape for g in grids}) != 1:
        raise ValueError("The realizations must have the same months and assets")
    return Grid(
        np.stack([g.unit for g in grids]),
        np.stack([g.reinvested for g in grids]),
        np.stack([g.level for g in grids]),
        np.stack([g.cpi for g in grids]),
        None if grids[0].plain is None else np.stack([_plain(g) for g in grids]),
    )


def _plain(grid: Grid) -> FloatArray:
    if grid.plain is None:
        raise ValueError("The realizations must all be by the law, or none")
    return grid.plain


def stack_homes(homes: Sequence[Home]) -> Home:
    """The apartment of every realization (one role and one sale month for all)."""
    return replace(
        homes[0],
        cash=np.stack([h.cash for h in homes]),
        worth=np.stack([h.worth for h in homes]),
    )


def start_worth(plan: Plan, home: Home | None, count: int, *, law: bool = False) -> FloatArray:
    """What there was on the first day, on the basis ``left`` uses (a single run's ``home`` has
    one path); ``law``: its tax with the law's caps."""
    if home is None:
        return np.full(count, plan.capital)
    proceeds = plan.capital * (1.0 - plan.sell)
    gain = proceeds - plan.cost_share * plan.capital
    if plan.risen is not None:  # the cost was linked before the first day: an asset at a time
        shares = np.asarray(plan.weights, dtype=np.float64)
        shares = shares / shares.sum()
        paid = plan.cost_share * plan.capital * shares
        indexed = paid * plan.risen
        gains = taxable(proceeds * shares, paid, indexed) if law else proceeds * shares - indexed
        gain = float(gains.sum())
    tax = plan.gains_tax * max(gain, 0.0)
    return np.full(count, proceeds - tax) + home.worth[..., 0]


def left(many: Many, home: Home | None) -> FloatArray:
    """What is left at the end of each realization (see the module docstring)."""
    return many.balance[:, -1] if home is None else many.liquidation


def checkpoints(months: int) -> list[int]:
    """The months a curve is read on: the start, every year's end, and the last month."""
    return sorted({*range(0, months, 12), months})


def survival(depleted: IntArray, months: int) -> FloatArray:
    """The share of the realizations still paying on each checkpoint."""
    lasting = depleted == 0
    return np.array(
        [np.count_nonzero(lasting | (depleted > k)) for k in checkpoints(months)]
    ) / len(depleted)


def income_fan(net: FloatArray, prices: FloatArray) -> FloatArray:
    """``(years, 5)``: the percentiles of each year's mean monthly income, in first-day shekels
    (``prices`` is the CPI's rise since the first day, as ``net`` is: ``(N, T + 1)``)."""
    real = net[:, 1:] / prices[:, 1:]
    months = real.shape[1]
    fan = np.empty((-(-months // 12), len(FAN)))
    for year in range(len(fan)):
        fan[year] = np.percentile(real[:, 12 * year : 12 * year + 12].mean(axis=1), FAN)
    return fan


def sustainable(plan: Plan, grid: Grid, home: Home | None, share: float) -> float:
    """The largest fixed amount with which at least ``share`` of the realizations last."""
    return largest(plan, lambda tried: run_many(tried, grid, home), share)


def largest(plan: Plan, run: Callable[[Plan], Many], share: float) -> float:
    """``sustainable`` for any batch ``run`` (the parts of a two-phase plan, M6)."""
    if plan.rule is not Rule.FIXED:
        raise ValueError("Only a fixed rule has an amount to look for")

    def lasts(amount: float) -> bool:
        many = run(replace(plan, amount=amount))
        # 0.55 * 100 is 55.00000000000001: the share is met a hair early, never a world late.
        return int(np.count_nonzero(many.depleted == 0)) >= share * len(many.depleted) - 1e-9

    low, high = 0.0, 1_000.0
    while lasts(high) and high < HIGHEST:
        low, high = high, high * 2.0
    while high - low > NEAREST:
        middle = (low + high) / 2.0
        low, high = (middle, high) if lasts(middle) else (low, middle)
    return low


def targets(
    plan: Plan, run: Callable[[Plan], Many], share: float
) -> tuple[float | None, float | None]:
    """A target rule's smallest and largest target that last in ``share`` of the realizations
    (see the module docstring). (None, None): none lasts where it is looked for; a largest of
    None: every larger target lasts too."""
    if plan.rule is not Rule.TARGET:
        raise ValueError("Only a target rule has a target to look for")

    def lasts(aim: float) -> bool:
        many = run(replace(plan, target=aim))
        return int(np.count_nonzero(many.depleted == 0)) >= share * len(many.depleted) - 1e-9

    def edge(failing: float, lasting: float) -> float:
        """The lasting end of a bracket narrowed until it is a thousandth of it wide."""
        while abs(lasting - failing) > max(NEAREST, 1e-3 * max(lasting, failing)):
            middle = (failing + lasting) / 2.0
            failing, lasting = (failing, middle) if lasts(middle) else (middle, lasting)
        return lasting

    if plan.low >= -plan.cap:  # the cap never binds: a higher target only withdraws less
        below, found = 0.0, 0.0
        while not lasts(found):
            if found >= HIGHEST:
                return None, None
            below, found = found, max(found * 2.0, SMALLEST_STEP)
        return (edge(below, found) if found > 0 else 0.0), None
    # The window may be narrower than a doubling: look outward from the median starting value.
    start = max(float(np.median(run(replace(plan, target=None)).balance[:, 0])), SMALLEST_STEP)
    found = next(
        (aim for i in sorted(range(-12, 13), key=abs) if lasts(aim := start * 2.0 ** (i / 4))),
        None,
    )
    if found is None:
        return None, None
    low_end, below = found, found / 2.0
    while below > 0.0 and lasts(below):
        low_end, below = below, below / 2.0 if below > SMALLEST_STEP else 0.0
    high_end, above = found, found * 2.0
    while lasts(above):
        if above >= HIGHEST:
            return edge(below, low_end), None
        high_end, above = above, above * 2.0
    return edge(below, low_end), edge(above, high_end)


def horizon(depleted: IntArray, months: int, share: float) -> int:
    """The longest term at least ``share`` of the realizations pay through (see the module
    docstring)."""
    lasting = np.sort(np.where(depleted == 0, months, depleted - 1))[::-1]
    need = math.ceil(share * len(lasting) - 1e-9)
    return months if need <= 0 else int(lasting[need - 1])


def capital_matters(plan: Plan) -> bool:
    """Whether lasting can turn on the starting capital: an amount owed in shekels (a fixed one,
    a typed target) or a dated need. A rule of a share, guardrails and a target of the first
    day's value scale with the capital, so any capital lasts as well as another."""
    return (
        plan.rule is Rule.FIXED
        or (plan.rule is Rule.TARGET and plan.target is not None)
        or (plan.needs is not None and bool(plan.needs.spend.any()))
    )


def capital_for(plan: Plan, run: Callable[[Plan], Many], share: float) -> float | None:
    """The smallest capital with which at least ``share`` of the realizations last (see the
    module docstring); None: none up to ``HIGHEST``."""

    def lasts(capital: float) -> bool:
        many = run(replace(plan, capital=capital))
        return int(np.count_nonzero(many.depleted == 0)) >= share * len(many.depleted) - 1e-9

    low, high = 0.0, max(plan.capital, SMALLEST_STEP)
    if lasts(high):
        while high > SMALLEST_STEP and lasts(high / 2.0):
            high /= 2.0
        low = high / 2.0 if high > SMALLEST_STEP else 0.0
    else:
        while not lasts(high * 2.0):
            if high >= HIGHEST:
                return None
            high *= 2.0
        low, high = high, high * 2.0
    while high - low > max(NEAREST, 1e-4 * high):
        middle = (low + high) / 2.0
        low, high = (low, middle) if lasts(middle) else (middle, high)
    return high


def at_returns(grid: Grid, rates: Sequence[float]) -> Grid:
    """``grid`` with every asset growing at one constant yearly rate and no dividends, a
    realization for each of ``rates``."""
    years = np.arange(len(grid.unit)) / 12.0
    unit = np.power.outer(1.0 + np.array(rates), years)[:, :, None] * grid.unit[0]
    none = np.zeros_like(unit)
    return Grid(
        unit,
        none,
        np.broadcast_to(grid.level, unit.shape),
        np.broadcast_to(grid.cpi, unit.shape[:2]),
        None if grid.plain is None else none,
    )


def needed_return(plan: Plan, grid: Grid, home: Home | None, lots: Lots | None) -> list[Lead]:
    """On which constant yearly returns one realization's withdrawals last (leader 1) or not
    (-1), from ``RETURNS``' lowest to its highest (see the module docstring)."""
    found: dict[float, bool] = {}

    def add(rates: Sequence[float]) -> None:
        n = len(rates)
        many = run_many(
            plan,
            at_returns(grid, rates),
            None if home is None else stack_homes([home] * n),
            None if lots is None else lots.each(lambda v: np.stack([v[0]] * n)),
        )
        found.update(zip(rates, (many.depleted == 0).tolist(), strict=True))

    add(RETURNS)
    while between := [
        r
        for a, b in pairwise(sorted(found))
        if found[a] != found[b] and b - a > RETURN_TOLERANCE
        for r in np.linspace(a, b, PARTS + 1)[1:-1].tolist()
    ]:
        add(between)
    out: list[Lead] = []
    for rate in sorted(found):
        leader = 1 if found[rate] else -1
        if out and out[-1].leader != leader:
            edge = (out[-1].high + rate) / 2.0
            out[-1] = replace(out[-1], high=edge)
            out.append(Lead(edge, rate, leader))
        elif out:
            out[-1] = replace(out[-1], high=rate)
        else:
            out.append(Lead(rate, rate, leader))
    return out


def return_matters(plan: Plan) -> bool:
    """Whether a return can be too low: an amount is owed (a rule's, or a dated need). A rule of a
    share pays less instead."""
    return plan.rule in OWING or (plan.needs is not None and bool(plan.needs.spend.any()))


def reverse(grid: Grid) -> Grid:
    """One realization (``(T + 1, assets)`` arrays) with its market months in reverse order."""
    growth = grid.unit[1:] / grid.unit[:-1]
    unit = grid.unit[0] * np.vstack([np.ones_like(grid.unit[0]), np.cumprod(growth[::-1], axis=0)])
    share = grid.reinvested * grid.level / grid.unit
    reinvested = np.zeros_like(share)
    reinvested[1:] = share[:0:-1] * unit[1:] / grid.level[1:]
    plain = None
    if grid.plain is not None:
        plain = np.zeros_like(share)
        plain[1:] = (grid.plain / grid.unit)[:0:-1] * unit[1:]
    return Grid(unit, reinvested, grid.level, grid.cpi, plain)
