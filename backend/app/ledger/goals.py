r"""The odds of a goal: an amount by a day, from the accounts that serve it (RM10, ADR 0244).

**The past.** Each account's mix of today, restored every month, had in the calendar month
:math:`j` the shekel growth :math:`R_j = \phi\,(s_0 + \sum_i s_i\,g_{ij}(1 + k_i(x_j - 1)))`, with
:math:`g` RM5's paths (dividends in them, a stand-in before a holding had prices), :math:`x` the
dollar's growth, :math:`k` the share of it the holding carries, :math:`s_0` the shekel cash and what
has no path (both earn nothing) and :math:`\phi = (1 - f)^{1/12}` a fund's yearly fee. The CPI's
growth :math:`c_j` is of the same month. Whole months only, from :data:`stress.FIRST` on.

**A world** strings blocks of those months together, the same months for every account, the dollar
and the CPI, up to the goal's day :math:`H` months from today. A block starts in any month of the
past, and one that passes the last month goes on from the first: every month is as likely as any
other, so the worlds grow on average as the past did. World :math:`i` is drawn from (seed,
:math:`i`) alone.

**Two means.** With :math:`M_j` the growth of everything the goal has, by its values today,
:math:`\mu = \frac1n\sum_j \ln(M_j / c_j)` is history's, :math:`e^{12\mu} - 1` a year above prices.
The cautious odds add to every month's log growth, of every account, the same
:math:`\delta = \min(0, \ln(1 + r)/12 - \mu)`, :math:`r` the user's (3% at first): the same swings
with a lower mean, never a higher one. The employer's share is moved first to the index's mean
expected growth (ES5's rule): one that won is not taken to go on winning.

**The money.** A deposit :math:`d` a month, at each month's end, split between the accounts by their
values and rising with prices when the goal does; with :math:`L_m` the CPI's level in month
:math:`m` (1 when it does not rise) and :math:`q` the deposit's part after a fund's fee, an
account's value on the day is

.. math:: P = V\prod_{m \le H} R_m + d\,s\,q\sum_{m=1}^{H} L_m \prod_{m < j \le H} R_j

and its cost :math:`C` and indexed cost :math:`\hat C` the same with 1 and with the index's growth
in place of :math:`R`: the dollar's for the part in dollars, the CPI's for the rest.

**The tax on the day**: nothing in an exempt account; else the gains rate on
``capital_gains.taxable`` of each account's :math:`(P, C, \hat C)`, the losses of one against the
others by the user's rules, and the surtax with a yearly income (the employer's work part on top
of it), in shekels of today. The employer's units pay section 102's (``employer.parts``): the work
part at the rate it would pay today, and the capital part, less the loss the accounts leave unused,
at that section's own 25%. Restoring the mix is not taxed on the way, and dividends are
counted before their tax.

**Reached**: what is left, in shekels of today (or as it is, for a goal in fixed shekels), is at
least the amount.

**On the way** (:func:`path`, RM11): the same worlds stopped after :math:`m` months and sold then,
taxed by the same rules, in at most :data:`POINTS` steps from today to the goal's day. Its last
point is what the odds are counted from.

**The deposit a goal needs**: what is left only rises with :math:`d` (the tax takes less than all of
a gain), so each world has the least deposit that reaches the goal, found by halving; the one that
is enough in a share :math:`p` of the worlds is the :math:`\lceil pW \rceil`-th smallest.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
from numpy.typing import NDArray

from app.ledger.stress import FIRST, Portfolio
from app.models.bars import FloatArray, IntArray
from app.planner.capital_gains import taxable
from app.planner.deposits import add_months
from app.planner.equity_lots import linked_parts
from app.planner.equity_rules import CAPITAL_RATE
from app.planner.income_tax import tax_year
from app.planner.inflation import CpiPath

#: The fewest whole months a goal's worlds are drawn from.
MIN_MONTHS = 60
#: The worlds, their seed (the same goal has the same odds) and the months of a block. An odds of
#: 80% is within two points of it.
WORLDS, SEED, BLOCK = 2000, 1, 12
#: The deposit a goal needs is found to this many shekels, then rounded up to a whole one.
CLOSE = 0.01
#: What the odds and the way tell of the worlds: the lowest tenth's end, the middle, the highest's.
RANGE = (0.1, 0.5, 0.9)
#: The steps of a goal's way.
POINTS = 24


@dataclass(frozen=True, slots=True)
class Goal:
    """``amount`` is in today's shekels when ``linked`` (the deposit rises with prices too), else in
    the day's own; ``deposit`` a month, into ``accounts`` together."""

    id: int
    name: str
    day: date
    amount: float
    linked: bool = True
    deposit: float = 0.0
    accounts: tuple[int, ...] = ()
    employer: bool = False


@dataclass(frozen=True, slots=True)
class Months:
    """Whole calendar months (counted from year 0), one after another, and in each the growth of the
    dollar, the CPI and every series asked for."""

    first: int
    dollar: FloatArray
    cpi: FloatArray

    def __len__(self) -> int:
        return len(self.cpi)


@dataclass(frozen=True, slots=True)
class Pot:
    """An account: its value today, its cost and indexed cost, its mix's growth in each month of the
    past (its fees taken), and the share of its securities in dollars (their cost's index)."""

    value: float
    cost: float
    indexed: float
    growth: FloatArray
    dollars: float = 0.0
    exempt: bool = False
    #: Of a deposit, what a fund's fee leaves.
    kept: float = 1.0
    #: Of the monthly deposit.
    share: float = 1.0


@dataclass(frozen=True, slots=True)
class Stock:
    """The employer's units, a row a tranche still held, and the share's price today with its growth
    in each month of the past, both in its own currency."""

    units: FloatArray
    paid: FloatArray
    #: The 102 reference value; infinite when it is unknown: all of the gain is work income. Under
    #: no trustee ``paid`` is it too, the discount having been taxed as salary at the purchase.
    reference: FloatArray
    #: The day (its ordinal) from which the gain above the reference is capital: the 24 months' end.
    capital_from: IntArray
    price: float
    rate: float
    growth: FloatArray
    dollar: bool
    #: What a shekel of the work part pays.
    work_rate: float
    #: Rows linked to the CPI (Settings > Equity): their shekel rate on their day (NaN: a row in
    #: the share's currency), and the CPI's rise since. None: every row is in the currency.
    link: tuple[FloatArray, FloatArray] | None = None

    @property
    def value(self) -> float:
        return float(self.units.sum()) * self.price * self.rate


@dataclass(frozen=True, slots=True)
class Taxes:
    gains_rate: float
    #: Losses are set against gains.
    set_off: bool
    #: The yearly income the surtax stands on (None: not typed, no surtax), and its year's table.
    income: float | None
    year: int
    #: A cost is indexed (``tax.Indexes``' base).
    indexed: bool = True


@dataclass(frozen=True, slots=True)
class Odds:
    """Over the worlds, in the amount's own shekels."""

    reached: float
    low: float
    median: float
    high: float
    #: The least monthly deposit that is enough in the wanted share of the worlds (None: no month is
    #: left to deposit in).
    deposit: float | None


@dataclass(frozen=True, slots=True)
class Outlook:
    months: int
    first: date
    past: int
    #: The past's yearly growth above prices, and the cautious one.
    real: float
    cautious_real: float
    history: Odds
    cautious: Odds


def month_of(day: date) -> int:
    return 12 * day.year + day.month - 1


def months_until(today: date, day: date) -> int:
    """The whole months from ``today`` to ``day``."""
    n = month_of(day) - month_of(today)
    return n if add_months(today, n) <= day else n - 1


def by_month(grid: IntArray, factors: FloatArray) -> tuple[int, FloatArray]:
    """The first calendar month of the weekdays ``grid`` and every month's product of the daily
    ``factors`` (NaN where one is)."""
    day = (grid - date(1970, 1, 1).toordinal()).astype("datetime64[D]")
    month = day.astype("datetime64[M]").astype(np.int64) + month_of(date(1970, 1, 1))
    starts = np.flatnonzero(np.diff(month, prepend=month[0] - 1))
    return int(month[0]), np.multiply.reduceat(factors, starts)


def mix_growth(p: Portfolio, fee: float = 0.0) -> tuple[int, FloatArray]:
    """The first month and :math:`R` of the lines ``p`` was built from, restored every month to
    today's weights (module docstring); NaN in a month one of them has no path in. What ``p`` left
    out stays at its value."""
    first, dollar = by_month(p.grid, p.dollar)
    still = p.riskless + sum(v for _, v, _ in p.excluded)
    total = still + sum(c.value for c in p.columns)
    grown = np.full(len(dollar), still)
    for c in p.columns:
        g = by_month(p.grid, c.growth)[1]
        grown += c.value * (g if c.k == 0 else g * (1 + c.k * (dollar - 1)))
    return first, (grown / total if total > 0 else grown * 0 + 1) * (1 - fee) ** (1 / 12)


def cpi_growth(cpi: CpiPath, first: int, n: int) -> FloatArray:
    """The CPI's growth in ``n`` calendar months from ``first``; NaN outside what is published."""
    starts = np.arange(first, first + n + 1) - month_of(date(1970, 1, 1))
    days = starts.astype("datetime64[M]").astype("datetime64[D]").astype(np.int64)
    level = np.where((days >= cpi.days[0]) & (days <= cpi.days[-1]), cpi.at(days), np.nan)
    return level[1:] / level[:-1]


def whole(first: int, end: date, series: Sequence[FloatArray]) -> slice:
    """The months every one of ``series`` (from ``first``) has, after the last hole: from
    :data:`stress.FIRST` to the month before ``end``'s."""
    n = max(month_of(end) - first, 0)
    good = np.logical_and.reduce([np.isfinite(s[:n]) for s in series])
    good[: max(month_of(FIRST) - first, 0)] = False
    if not good.any():
        return slice(0, 0)
    last = int(np.flatnonzero(good)[-1])
    holes = np.flatnonzero(~good[: last + 1])
    return slice(int(holes[-1]) + 1 if len(holes) else 0, last + 1)


def drawn(n: int, block: int, months: int, worlds: int, seed: int) -> IntArray:
    """The past's month each world takes in each of its ``months``: (worlds, months)."""
    blocks = -(-months // block)
    starts = np.array(
        [np.random.default_rng((seed, i)).integers(0, n, blocks) for i in range(worlds)]
    ).reshape(worlds, blocks, 1)
    return ((starts + np.arange(block)) % n).reshape(worlds, -1)[:, :months]


def _carried(steps: FloatArray) -> tuple[FloatArray, FloatArray]:
    """The growth over all the months, and from each month's end to the last one's."""
    back = np.cumprod(steps[:, ::-1], axis=1)[:, ::-1]
    ones = np.ones((len(steps), 1))
    onward = np.concatenate([back[:, 1:], ones], axis=1)[:, : steps.shape[1]]
    return (back[:, 0] if steps.shape[1] else ones[:, 0]), onward


@dataclass(frozen=True, slots=True)
class Ends:
    """Each world's end as a line in the monthly deposit: ``(start, slope)`` of the value, the cost
    and the indexed cost, a row an account; the employer's part and the CPI's level."""

    value: tuple[FloatArray, FloatArray]
    cost: tuple[FloatArray, FloatArray]
    indexed: tuple[FloatArray, FloatArray]
    exempt: FloatArray
    stock: FloatArray
    #: The work income, and what it pays.
    work: FloatArray
    work_tax: FloatArray
    capital: FloatArray
    level: FloatArray

    def left(self, d: FloatArray | float, taxes: Taxes, *, linked: bool) -> FloatArray:
        """What each world has on the day after tax, with ``d`` a month."""
        p, c, i = (a + d * b for a, b in (self.value, self.cost, self.indexed))
        result = np.where(self.exempt[:, None], 0.0, taxable(p, c, i))
        gains = np.maximum(result, 0.0).sum(axis=0)
        losses = np.minimum(result, 0.0).sum(axis=0) if taxes.set_off else 0.0
        pool = np.maximum(gains + losses, 0.0)
        unused = np.minimum(gains + losses, 0.0)
        shares = np.maximum(np.maximum(self.capital, 0.0) + unused, 0.0)
        owed = taxes.gains_rate * pool + CAPITAL_RATE * shares + self.work_tax
        if taxes.income is not None:
            income = taxes.income + self.work / self.level
            owed = owed + surtax((pool + shares) / self.level, income, taxes.year) * self.level
        net = p.sum(axis=0) + self.stock - owed
        return net / self.level if linked else net


def surtax(capital: FloatArray, income: FloatArray, year: int) -> FloatArray:
    """``tax.surtax`` of many amounts: what ``capital`` income adds to the surtax of ``year``."""
    t = tax_year(year)
    room = np.maximum(t.surtax_threshold - income, 0.0)
    return t.surtax_rate * np.maximum(capital - room, 0.0) + t.capital_surtax_rate * np.maximum(
        capital - t.surtax_threshold, 0.0
    )


def ends(
    pots: Sequence[Pot],
    stocks: Sequence[Stock],
    past: Months,
    index: IntArray,
    shift: float,
    day: date,
    *,
    linked: bool,
    indexed: bool,
) -> Ends:
    """The worlds' ends on ``day``, each month of ``index`` with ``shift`` added to every log
    growth."""
    lift = math.exp(shift)
    dollar, cpi = past.dollar[index], past.cpi[index]
    level = np.prod(cpi, axis=1)
    rises = np.cumprod(cpi, axis=1) if linked else np.ones_like(cpi)
    rows: list[list[FloatArray]] = [[] for _ in range(6)]
    for pot in pots:
        into = pot.share * pot.kept
        by = pot.dollars * dollar + (1 - pot.dollars) * cpi if indexed else np.ones_like(cpi)
        for at, today, steps in (
            (0, pot.value, pot.growth[index] * lift),
            (2, pot.cost, np.ones_like(cpi)),
            (4, pot.indexed, by),
        ):
            whole_way, onward = _carried(steps)
            rows[at].append(today * whole_way)
            rows[at + 1].append(into * (rises * onward).sum(axis=1))
    value, value_d, cost, cost_d, idx, idx_d = (
        np.array(r).reshape(len(pots), len(index)) for r in rows
    )
    held, work, work_tax, capital = np.zeros((4, len(index)))
    for stock in stocks:
        price = stock.price * np.prod(stock.growth[index] * lift, axis=1)[:, None]
        x = stock.rate * (np.prod(dollar, axis=1) if stock.dollar else 1.0)
        gain = price - stock.paid
        after = stock.capital_from <= day.toordinal()
        cap = np.where(after, np.maximum(stock.reference - stock.paid, 0.0), np.inf)
        w = np.clip(gain, 0.0, cap)
        k = gain - w
        if stock.link is not None:
            then, rise = stock.link
            sold_at = price * np.reshape(x, (-1, 1))
            work_, capital_ = linked_parts(
                sold_at, stock.paid * then, cap * then, rise * level[:, None], after
            )
            # Back in the share's currency, as the other rows are.
            own = np.isnan(then)
            w = np.where(own, w, work_ / np.reshape(x, (-1, 1)))
            k = np.where(own, k, capital_ / np.reshape(x, (-1, 1)))
        held += price[:, 0] * stock.units.sum() * x
        earned = (w @ stock.units) * x
        work += earned
        work_tax += earned * stock.work_rate
        capital += (k @ stock.units) * x
    return Ends(
        (value, value_d),
        (cost, cost_d),
        (idx, idx_d),
        np.array([p.exempt for p in pots], dtype=bool),
        held,
        work,
        work_tax,
        capital,
        level,
    )


def needed(e: Ends, amount: float, taxes: Taxes, wanted: float, *, linked: bool) -> float:
    """The least monthly deposit, in whole shekels, that is enough in a share ``wanted`` of the
    worlds."""

    def enough(d: FloatArray | float) -> NDArray[np.bool_]:
        return e.left(d, taxes, linked=linked) >= amount

    low, high = np.zeros(len(e.level)), np.ones(len(e.level))
    while not (reached := enough(high)).all():
        high = np.where(reached, high, 2 * high)
    while (high - low).max() > CLOSE:
        middle = (low + high) / 2
        reached = enough(middle)
        low, high = np.where(reached, low, middle), np.where(reached, middle, high)
    least = np.sort(np.where(enough(0.0), 0.0, high))
    at = math.ceil(wanted * len(least) - 1e-9) - 1
    return float(math.ceil(float(least[at])))


@dataclass(frozen=True, slots=True)
class Drawn:
    """A goal's worlds: the months each takes, and what every month of them grows by."""

    goal: Goal
    today: date
    pots: Sequence[Pot]
    stocks: Sequence[Stock]
    past: Months
    taxes: Taxes
    index: IntArray
    #: History's mean log growth above prices, a month, and what the cautious one adds to it.
    mean: float
    shift: float

    def ends(self, by: float, day: date, months: int | None = None) -> Ends:
        """The worlds' ends on ``day``, stopped after their first ``months`` (None: all)."""
        return ends(
            self.pots,
            self.stocks,
            self.past,
            self.index[:, :months],
            by,
            day,
            linked=self.goal.linked,
            indexed=self.taxes.indexed,
        )


def draw(
    goal: Goal,
    today: date,
    pots: Sequence[Pot],
    stocks: Sequence[Stock],
    index_growth: FloatArray,
    past: Months,
    taxes: Taxes,
    *,
    cautious: float,
    worlds: int = WORLDS,
) -> Drawn | str:
    """The goal's worlds, or why there are none. ``cautious``: a yearly growth above prices;
    ``index_growth``: the index's shekel growth in the past's months, for the employer's share."""
    if goal.day <= today:
        return "Its day has come: move it ahead to see its odds"
    n = len(past)
    if n < MIN_MONTHS:
        return (
            f"Only {n} whole months in which all of it has prices, and {MIN_MONTHS} are needed: "
            "choose a stand-in in Stress for what is young"
        )
    if any((p.growth <= 0).any() for p in pots):
        return "What an account owes would have taken all of it in the past"
    moved: list[Stock] = []
    parts = [(p.value, p.growth) for p in pots]
    for stock in stocks:
        x = past.dollar if stock.dollar else np.ones(n)
        logs = [np.log(index_growth), np.log(stock.growth * x)]
        to, of = (float(v.mean() + v.var() / 2) for v in logs)
        moved.append(replace(stock, growth=stock.growth * math.exp(to - of)))
        parts.append((stock.value, moved[-1].growth * x))
    if sum(v for v, _ in parts) <= 0:  # nothing yet: as the deposits are split
        parts = [(p.share, p.growth) for p in pots]
    total = sum(v for v, _ in parts)
    if total <= 0:
        return "No account serves it"
    mix = sum((v * g for v, g in parts), np.zeros(n)) / total
    mean = float(np.log(mix / past.cpi).mean())
    index = drawn(n, BLOCK, months_until(today, goal.day), worlds, SEED)
    shift = min(0.0, math.log1p(cautious) / 12 - mean)
    return Drawn(goal, today, pots, moved, past, taxes, index, mean, shift)


def outlook(w: Drawn, wanted: float) -> Outlook:
    """The goal's odds by history and with the lower mean; ``wanted``: the share of the worlds its
    deposit is enough in."""
    goal, months, n = w.goal, w.index.shape[1], len(w.past)

    def odds(by: float) -> Odds:
        e = w.ends(by, goal.day)
        got = e.left(goal.deposit, w.taxes, linked=goal.linked)
        low, median, high = np.quantile(got, RANGE).tolist()
        return Odds(
            float((got >= goal.amount).mean()),
            low,
            median,
            high,
            needed(e, goal.amount, w.taxes, wanted, linked=goal.linked)
            if months > 0 and w.pots
            else None,
        )

    return Outlook(
        months,
        date(w.past.first // 12, w.past.first % 12 + 1, 1),
        n,
        math.expm1(12 * w.mean),
        math.expm1(12 * (w.mean + w.shift)),
        odds(0.0),
        odds(w.shift),
    )


@dataclass(frozen=True, slots=True)
class Path:
    """What is left after tax if all is sold on each of ``days``, from today to the goal's: a tenth
    of the worlds is below ``low`` and a tenth above ``high``, in the amount's own shekels."""

    days: list[date]
    low: list[float]
    median: list[float]
    high: list[float]


def path(w: Drawn, *, cautious: bool) -> Path:
    """The way to the goal by history, or with the lower mean."""
    goal, last = w.goal, w.index.shape[1]
    n = max(min(last, POINTS), 1)
    steps = [round(last * i / n) for i in range(n)]
    ways = [*((m, add_months(w.today, m)) for m in steps), (last, goal.day)]
    rows = [
        np.quantile(
            w.ends(w.shift if cautious else 0.0, day, m).left(
                goal.deposit, w.taxes, linked=goal.linked
            ),
            RANGE,
        ).tolist()
        for m, day in ways
    ]
    low, median, high = (list(q) for q in zip(*rows, strict=True))
    return Path([day for _, day in ways], low, median, high)
