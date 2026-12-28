r"""The final numbers of a replay (MX2, ADR 0280).

**The equivalent yearly return** is the fixed return that leaves the same final sum on the same
deposits (``xirr``). **The time-weighted return** leaves the deposits' size and timing out: with
:math:`W_d` the net line of day :math:`d`, :math:`B_d` the same before that day's deposit
:math:`D_d`, which comes in at the close, one shekel grows as

.. math:: T_d = \prod_{k \le d} \frac{B_k}{W_{k-1}} \cdot \frac{W_k}{B_k + D_k}

and with one deposit the two returns are the same number. The falls, the years and the months are
read on :math:`T`: on the money itself a deposit would hide a fall.

**Real** numbers are in shekels of the first day, by the CPI. **Before tax** adds the taxes the
replay took back to the final sum; it is not the plan run again without them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise

import numpy as np

from app.hindsight.replay import Action, Replay
from app.hindsight.spec import CASH
from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH
from app.planner.inflation import CpiPath
from app.planner.market import DAYS_PER_YEAR
from app.planner.xirr import xirr

TAXES = ("dividend_tax", "gains_tax", "set_off", "surtax")
#: What moves the money before any cost or tax.
GROWTH = ("price", "dollar", "dividends", "cash")


@dataclass(frozen=True, slots=True)
class Fall:
    """The deepest fall of a shekel's growth, a share of its peak, and its days."""

    share: float
    peak: date
    bottom: date
    #: The day it was made up; None: not by the end.
    over: date | None


@dataclass(frozen=True, slots=True)
class Summary:
    deposited: float
    final: float
    profit: float
    #: The final sum in shekels of the first day, and before tax.
    real: float
    before_tax: float
    #: The equivalent yearly return: net, net of inflation too, before tax, and before every cost.
    #: None: there is none (nothing left, or no time).
    yearly: float | None
    yearly_real: float | None
    yearly_before_tax: float | None
    yearly_before_costs: float | None
    #: The time-weighted return a year.
    weighted: float
    #: None: the growth never fell.
    fall: Fall | None
    #: Of the whole calendar years inside the plan (the year, its return); None: there is none.
    best_year: tuple[int, float] | None
    worst_year: tuple[int, float] | None
    #: The share of the whole calendar months with a gain; None: there is none.
    months_up: float | None
    purchases: int
    sales: int
    #: The days a stock was held, by the money put in it; None: none was bought, or they were sold
    #: a part at a time.
    days_held: float | None
    #: The share of the time the money was in cash, by the money.
    in_cash: float
    #: The stock that made the most, and its share of what all of them and cash made.
    best: tuple[int, float] | None


def growth(done: Replay) -> FloatArray:
    """:math:`T` on every day."""
    earlier = np.concatenate(([0.0], done.net[:-1]))

    def ratio(a: FloatArray, b: FloatArray) -> FloatArray:
        return np.divide(a, b, out=np.ones(len(a)), where=b > 0.0)

    return np.cumprod(ratio(done.before, earlier) * ratio(done.net, done.before + done.deposits))


def yearly(done: Replay, final: float, real: CpiPath | None = None) -> float | None:
    """The one yearly return that leaves ``final`` on the deposits; ``real``: after this index."""
    put = done.deposits > 0.0
    days = np.append(done.days[put], done.days[-1])
    flows = np.append(-done.deposits[put], final)
    return xirr(days, flows if real is None else flows / (real.at(days) / real.at(int(days[0]))))


def summarise(done: Replay, cpi: CpiPath) -> Summary:
    level = float(cpi.at(int(done.days[-1])) / cpi.at(int(done.days[done.deposits > 0.0][0])))
    total = {name: float(done.steps[name].sum()) for name in done.steps}
    before_tax = done.final - sum(total[name] for name in TAXES)
    deposited = float(done.deposits.sum())

    def rate(final: float, real: CpiPath | None = None) -> float | None:
        return yearly(done, final, real)

    line = growth(done)
    years = _periods(done.days, line, "Y")
    months = _periods(done.days, line, "M")
    buys = [x for x in done.actions if x.kind == "buy"]
    values = done.values.sum(axis=0)
    some = values > 0.0
    waiting: FloatArray = done.values[CASH][some] / values[some]
    # Of each stock and of cash; the account's own costs are of none.
    own = ("deposit_fee", "monthly", "set_off", "surtax")
    each: list[FloatArray] = [x for name, x in done.steps.items() if name not in own]
    made = np.stack(each).sum(axis=0)
    top = int(np.argmax(made[:CASH])) if buys else CASH
    return Summary(
        deposited=deposited,
        final=done.final,
        profit=done.final - deposited,
        real=done.final / level,
        before_tax=before_tax,
        yearly=rate(done.final),
        yearly_real=rate(done.final, cpi),
        yearly_before_tax=rate(before_tax),
        yearly_before_costs=rate(deposited + sum(total[name] for name in GROWTH)),
        weighted=float(line[-1]) ** (DAYS_PER_YEAR / max(len(line) - 1, 1)) - 1.0,
        fall=_fall(done.days, line),
        best_year=max(years, key=lambda y: y[1], default=None),
        worst_year=min(years, key=lambda y: y[1], default=None),
        months_up=float(np.mean([m[1] > 0.0 for m in months])) if months else None,
        purchases=len(buys),
        sales=sum(x.kind == "sell" and x.asset != CASH for x in done.actions),
        days_held=days_held(buys),
        in_cash=float(waiting.mean()) if len(waiting) else 0.0,
        best=(top, float(made[top] / made.sum())) if buys and made.sum() > 0.0 else None,
    )


def days_held(buys: Sequence[Action]) -> float | None:
    """How long purchases were held, by their money (``Summary.days_held``)."""
    if not buys or any(x.until < 0 for x in buys):
        return None
    return sum(x.amount * (x.until - x.day) for x in buys) / sum(x.amount for x in buys)


def _periods(days: IntArray, line: FloatArray, unit: str) -> list[tuple[int, float]]:
    """The return of every whole calendar year or month inside the plan, by its number; none for
    one that starts with nothing left."""
    # A day before the plan and a day after it too: a period may start or end with the plan.
    around = np.arange(int(days[0]) - 1, int(days[-1]) + 2, dtype=np.int64)
    of = around.astype("datetime64[D]").astype(f"datetime64[{unit}]").astype(np.int64)
    whole = np.concatenate(([1.0], line))
    epoch = EPOCH.year if unit == "Y" else 0
    ends = pairwise(np.flatnonzero(np.diff(of)))  # the last day of every period
    return [(int(of[b]) + epoch, float(whole[b] / whole[a] - 1.0)) for a, b in ends if whole[a] > 0]


def _fall(days: IntArray, line: FloatArray) -> Fall | None:
    whole = np.concatenate(([1.0], line))  # a shekel before its first costs
    peaks = np.maximum.accumulate(whole)
    falls = 1.0 - whole / peaks
    bottom = int(np.argmax(falls))
    if falls[bottom] <= 0.0:
        return None

    def on(k: int) -> date:
        return EPOCH + timedelta(days=int(days[max(k - 1, 0)]))

    after = np.flatnonzero(whole[bottom:] >= peaks[bottom])
    return Fall(
        share=float(falls[bottom]),
        peak=on(int(np.argmax(whole[: bottom + 1]))),
        bottom=on(bottom),
        over=on(bottom + int(after[0])) if len(after) else None,
    )
