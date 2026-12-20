"""Deposits that follow the path (TY4): value averaging, buy the dip and a glide path.

The typed schedule (``app.planner.deposits``) keeps its dates; a rule decides only the amounts of
its recurring deposits (the *rule's deposits*), and the one-off deposits are bought as typed.

**Value averaging** (Edleson 1991). The target path is what the typed schedule would be worth
growing at exactly :math:`r` a year: on the day :math:`d_j` of deposit :math:`j`,

.. math::
    T_j = \\sum_{i \\le j} A_i\\,(1 + r)^{(d_j - d_i)/365.25}\\,\\frac{I(d_j)}{I(d_i)}

over the typed amounts :math:`A_i` of every deposit on or before it, with :math:`I` the CPI
when :math:`r` is real (else :math:`I \\equiv 1`). The engine (``app.planner.market``) pays on
each of the rule's deposits :math:`\\operatorname{clip}(T_j - V_j, D_{min}, D_{max})`, where
:math:`V_j` is the account on the last close before the purchase (no look-ahead), and
:math:`D_{max}` is a multiple of the typed amount (none when 0). With selling,
:math:`D_{min} = -\\infty`: an account above the path sells the share
:math:`(V_j - T_j) / V_j` of itself at the month end it would have joined, taxed as it goes.

**Buy the dip.** The rule's deposits go to cash instead. On each of their days :math:`d_j` the
mix's total-return index in shekels, :math:`M_j = M_{j-1} \\sum_a w_a(d_j) R_a(d_j) /
R_a(d_{j-1})` with :math:`R_a` the adjusted close times the shekel rate on the last bar before the
day, is read beside its peak :math:`P_j` over all the history there is (monthly before the
plan's first saving day, from the day every asset has a shekel price; 1 until then); when
the fall :math:`1 - M_j / P_j` is at least :math:`X`, the share :math:`s` of the cash (this
day's saving included, less the tax due on the year's interest so far) buys the mix that day.
The cash earns the Bank of Israel's rate less a spread, never below 0, compounded over the
days between two savings at the rate of the first; the year's interest is taxed at
:math:`\\tau_c` on the first saving day of the next year, and what is left at the end on the
end day. :math:`X = 0` and :math:`s = 1` buy every saving on its day: the typed schedule.

**A glide path.** The mix's weights move from today's :math:`w_0` to the target :math:`w_1`:

.. math::
    w(t) = w_0 + (w_1 - w_0)\\,f(t), \\qquad
    f(t) = \\operatorname{clip}\\Big(\\frac{t - t_0}{t_1 - t_0}, 0, 1\\Big)

from the first deposit's day :math:`t_0` to the end :math:`t_1`, or by yearly steps,
:math:`f(t) = \\lfloor y(t) \\rfloor / \\lfloor y(t_1) \\rfloor` with :math:`y` the years since
:math:`t_0` (capped at 1). Each deposit buys at its day's weights; a yearly rebalance returns to
the weights of its year's end. :math:`w_1 = w_0` is today's mix.
"""

from __future__ import annotations

import bisect
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Literal

import numpy as np
import numpy.typing as npt

from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH, Deposit, Recurring, add_months, day_number, expand
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, PlanError

DAYS_PER_YEAR = 365.25


@dataclass(frozen=True, slots=True)
class Averaging:
    """Value averaging's terms on the plan's deposits (see the module docstring): the target
    :math:`T_j` on each deposit's day, which deposits the rule decides, and their bounds."""

    target: FloatArray
    decided: npt.NDArray[np.bool_]
    least: FloatArray
    most: FloatArray
    #: The deposits' day numbers, the yearly return and the CPI (None: nominal) of the path.
    days: IntArray
    rate: float
    cpi: CpiPath | None

    @property
    def sells(self) -> bool:
        return bool(np.any(self.least[self.decided] < 0))

    def growth(self, days: IntArray) -> FloatArray:
        index = 1.0 if self.cpi is None else self.cpi.at(days)
        return (1.0 + self.rate) ** ((days - self.days[0]) / DAYS_PER_YEAR) * index

    def on(self, days: Sequence[int]) -> list[float]:
        """The target path on ``days``: the last deposit's target grown on (0 before the
        first)."""
        at = np.asarray(days, dtype=np.int64)
        k = np.searchsorted(self.days, at, side="right") - 1
        last = np.maximum(k, 0)
        grown = self.target[last] * self.growth(at) / self.growth(self.days[last])
        return np.where(k >= 0, grown, 0.0).tolist()


def averaging(
    deposits: Sequence[Deposit],
    decided: Sequence[bool],
    rate: float,
    cpi: CpiPath | None,
    most_times: float,
    sell: bool,
) -> Averaging:
    """The target path of ``deposits`` growing at ``rate`` a year (real when ``cpi`` is given)
    and the bounds of the ``decided`` ones: 0 (or no floor with ``sell``) and ``most_times``
    their typed amount (no ceiling when 0)."""
    if rate <= -1.0 or most_times < 0:
        raise PlanError("Value averaging needs a return above -100% and a most of 0 or more")
    days = np.array([day_number(d.day) for d in deposits], dtype=np.int64)
    amounts = np.array([d.amount for d in deposits])
    mask = np.asarray(decided, dtype=np.bool_)
    least = np.full(len(days), -np.inf if sell else 0.0)
    most = np.where(mask & (most_times > 0), most_times * amounts, np.inf)
    path = Averaging(np.zeros(len(days)), mask, least, most, days, rate, cpi)
    # Each deposit's typed amount carried to every later day: T_j = sum_i<=j A_i g(d_j)/g(d_i).
    growth = path.growth(days)
    return replace(path, target=np.cumsum(amounts / growth) * growth)


@dataclass(frozen=True, slots=True)
class Glide:
    """A glide path's target weights (normalized), its span in day numbers and its shape."""

    last: FloatArray
    start: int
    end: int
    steps: bool = False

    def at(self, first: FloatArray, days: IntArray) -> FloatArray:
        """The weights on ``days`` (rows), from ``first`` (normalized)."""
        if len(first) != len(self.last):
            raise PlanError("A glide path needs a target weight for every asset of the mix")
        span = max(self.end - self.start, 1)
        done = np.clip((np.asarray(days) - self.start) / span, 0.0, 1.0)
        if self.steps:
            whole = max(int(span / DAYS_PER_YEAR), 1)
            done = np.minimum(np.floor(done * span / DAYS_PER_YEAR) / whole, 1.0)
        return first[None, :] + (self.last - first)[None, :] * done[:, None]


def glide(target: Sequence[float], start: date, end: date, *, steps: bool) -> Glide:
    """A glide path to the ``target`` weights (relative, any scale) between two days."""
    last = np.asarray(target, dtype=np.float64)
    if len(last) == 0 or np.any(last < 0) or last.sum() <= 0:
        raise PlanError("A glide path needs target weights of 0 or more, not all 0")
    return Glide(last / last.sum(), day_number(start), day_number(end), steps)


@dataclass(frozen=True, slots=True)
class Rates:
    """The Bank of Israel's rate (fractions) as steps: each value from its day on."""

    days: IntArray
    values: FloatArray

    def on(self, day: int) -> float:
        k = int(np.searchsorted(self.days, day, side="right")) - 1
        return float(self.values[max(k, 0)])


@dataclass(frozen=True, slots=True)
class Dipped:
    """Buy the dip on one path: the deposits the account gets (the one-off ones and each buy),
    the cash left at the end after its tax, and the cash's interest and tax in all."""

    deposits: list[Deposit]
    cash: float
    interest: float
    interest_tax: float
    #: The fall from the peak on each of the rule's days, and whether the cash went in.
    falls: list[float]
    bought: list[bool]
    #: On each of the rule's days: its day number, the cash after its buy, and the yearly rate
    #: the cash earns until the next.
    balance: list[tuple[int, float, float]] = field(default_factory=list[tuple[int, float, float]])

    def on(self, days: Sequence[int], end: int) -> list[float]:
        """The cash on ``days``, with its interest before the year's tax (0 before the first
        saving day; on ``end``, what is left after the tax)."""
        out: list[float] = []
        for day in days:
            k = bisect.bisect_right([b[0] for b in self.balance], day) - 1
            if day >= end:
                out.append(self.cash)
            elif k < 0:
                out.append(0.0)
            else:
                start, cash, yearly = self.balance[k]
                out.append(cash * (1.0 + yearly) ** ((day - start) / DAYS_PER_YEAR))
        return out


def _total_returns(assets: Sequence[AssetData], days: IntArray) -> FloatArray:
    """Each asset's adjusted close in shekels on the last bar before each of ``days`` (rows;
    NaN: no bar before it, or no shekel rate on it)."""
    out = np.full((len(days), len(assets)), np.nan)
    for a, asset in enumerate(assets):
        k = np.searchsorted(asset.days, days, side="left") - 1
        ok = k >= 0
        out[ok, a] = (asset.close * asset.factor * asset.fx)[k[ok]]
    return out


def _date(day: int) -> date:
    return EPOCH + timedelta(days=int(day))


def dip(  # noqa: PLR0915 - one pass over the saving days, as the module docstring reads
    assets: Sequence[AssetData],
    saving: Sequence[Deposit],
    one_off: Sequence[Deposit],
    end: date,
    *,
    rates: Rates,
    spread: float,
    tax: float,
    fall: float,
    share: float,
    glide_path: Glide | None = None,
    last_in: bool = False,
) -> Dipped:
    """Buy the dip (see the module docstring) with the ``saving`` deposits; ``last_in`` puts
    the cash left into the account on the last saving day (both phases hand the account on)."""
    if not 0.0 <= fall < 1.0 or not 0.0 < share <= 1.0 or not 0.0 <= tax <= 1.0:
        raise PlanError("Buy the dip needs a fall of 0 to 100% and a share above 0, up to 100%")
    first = np.array([a.weight for a in assets], dtype=np.float64)
    first /= first.sum()
    days = [day_number(d.day) for d in saving]
    # The months before the first saving day, from the day every asset has a shekel price, then
    # the saving days themselves: the index chained over them from the first with every price
    # (1 before it), and its running peak.
    opened = max(int(a.days[np.isfinite(a.fx)][0]) for a in assets)
    history: list[int] = []
    back = 1
    while saving and day_number(add_months(saving[0].day, -back)) > opened:
        history.append(day_number(add_months(saving[0].day, -back)))
        back += 1
    checks = [*reversed(history), *days]
    known = _total_returns(assets, np.array(checks, dtype=np.int64))
    weights = (
        np.broadcast_to(first, (len(checks), len(first)))
        if glide_path is None
        else glide_path.at(first, np.array(checks, dtype=np.int64))
    )
    level, peak, prices = 1.0, 1.0, None
    falls: list[float] = []
    bought: list[bool] = []
    balance: list[tuple[int, float, float]] = []
    out = list(one_off)
    cash = interest = paid = year_interest = 0.0
    previous: int | None = None
    for k, day in enumerate(checks):
        now = known[k]
        if np.all(np.isfinite(now)):
            if prices is not None:
                level *= float((weights[k] * now / prices).sum())
            prices = now
            peak = max(peak, level)
        if k < len(history):
            continue
        j = k - len(history)
        if previous is not None:
            yearly = max(rates.on(previous) - spread, 0.0)
            earned = cash * ((1.0 + yearly) ** ((day - previous) / DAYS_PER_YEAR) - 1.0)
            cash += earned
            interest += earned
            year_interest += earned
            if _date(day).year != _date(previous).year:
                cash -= tax * year_interest
                paid += tax * year_interest
                year_interest = 0.0
        previous = day
        cash += saving[j].amount
        down = 1.0 - level / peak
        falls.append(down)
        last = last_in and j == len(saving) - 1
        if last:  # the year's tax is paid before the cash goes in
            cash -= tax * year_interest
            paid += tax * year_interest
            year_interest = 0.0
        going = down >= fall - 1e-12 or last
        bought.append(going)
        if going:
            # The tax due on the year's interest so far stays in cash.
            spend = (1.0 if last else share) * (cash - tax * year_interest)
            if spend > 0:
                out.append(Deposit(saving[j].day, spend, saving[j].at))
                cash -= spend
        balance.append((day, cash, max(rates.on(day) - spread, 0.0)))
    if previous is not None and cash > 0:
        yearly = max(rates.on(previous) - spread, 0.0)
        earned = cash * ((1.0 + yearly) ** ((day_number(end) - previous) / DAYS_PER_YEAR) - 1.0)
        cash += earned
        interest += earned
        year_interest += earned
    cash -= tax * year_interest
    paid += tax * year_interest
    return Dipped(sorted(out, key=lambda d: d.day), cash, interest, paid, falls, bought, balance)


@dataclass(frozen=True, slots=True)
class DepositRule:
    """How a plan's recurring deposits are decided, and its glide path (fractions)."""

    kind: Literal["as_typed", "value_averaging", "dip"] = "as_typed"
    rate: float = 0.05
    real: bool = True
    most_times: float = 3.0
    sell: bool = False
    fall: float = 0.1
    share: float = 1.0
    spread: float = 0.005
    interest_tax: float = 0.15
    #: The target weights, in the mix's order (None: no glide path), and the yearly steps.
    glide: tuple[float, ...] | None = None
    steps: bool = False


@dataclass(frozen=True, slots=True)
class Ruled:
    """A schedule under a rule: every deposit before the end as typed, which of them the rule
    decides (the recurring ones), and what the account buys with the engine's terms."""

    typed: list[Deposit]
    decided: list[bool]
    deposits: list[Deposit]
    averaging: Averaging | None = None
    glide: Glide | None = None
    dipped: Dipped | None = None


def ruled(
    rule: DepositRule,
    one_off: Sequence[Deposit],
    recurring: Sequence[Recurring],
    cpi: CpiPath,
    end: date,
    assets: Sequence[AssetData],
    rates: Callable[[], Rates],
    *,
    last_in: bool = False,
) -> Ruled:
    """The deposits before ``end`` under ``rule`` (``rates`` read only by buy the dip;
    ``last_in`` as ``dip``'s)."""
    # In ``expand``'s order: one-off deposits first on equal dates.
    tagged = sorted(
        [(d, False) for d in one_off] + [(d, True) for d in expand([], recurring, cpi)],
        key=lambda t: t[0].day,
    )
    tagged = [t for t in tagged if t[0].day < end]
    typed, decided = [d for d, _ in tagged], [k for _, k in tagged]
    path = (
        None
        if rule.glide is None or not typed
        else glide(rule.glide, typed[0].day, end, steps=rule.steps)
    )
    if rule.kind == "value_averaging" and typed:
        real = cpi if rule.real else None
        got = averaging(typed, decided, rule.rate, real, rule.most_times, rule.sell)
        return Ruled(typed, decided, typed, averaging=got, glide=path)
    if rule.kind == "dip" and typed:
        dipped = dip(
            assets,
            [d for d, k in tagged if k],
            [d for d, k in tagged if not k],
            end,
            rates=rates(),
            spread=rule.spread,
            tax=rule.interest_tax,
            fall=rule.fall,
            share=rule.share,
            glide_path=path,
            last_in=last_in,
        )
        if not dipped.deposits:
            raise PlanError(
                "No fall came that buys: every deposit stayed in cash; lower the fall", "deposits"
            )
        return Ruled(typed, decided, dipped.deposits, glide=path, dipped=dipped)
    return Ruled(typed, decided, typed, glide=path)
