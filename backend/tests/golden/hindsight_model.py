"""A scalar golden model of the hindsight search (MX1, ``app.hindsight``), written apart from the
vectorised code: a leg is a walk over calendar days with units, a list of purchases and a fee on
each month's last day; the dates are found day by day; and the search tries **every** route, with
no memory and no recursion on values. The law's taxable result is written out again here."""

from __future__ import annotations

import calendar
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import date, timedelta
from functools import cache
from typing import Any

import numpy as np

from app.hindsight.spec import DEPOSIT_TAX, Plan, Rhythm
from app.planner.deposits import EPOCH, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, TaxBase


def day_of(number: int | np.integer[Any]) -> date:
    return EPOCH + timedelta(days=int(number))


def cut(asset: AssetData, first: int | None, last: int | None) -> AssetData:
    """The asset with the bars from ``first`` to ``last`` alone: it starts late or stops early."""
    kept = slice(first, last)
    return replace(
        asset,
        days=asset.days[kept],
        open=asset.open[kept],
        high=asset.high[kept],
        low=asset.low[kept],
        close=asset.close[kept],
        factor=asset.factor[kept],
        fx=asset.fx[kept],
    )


def _month_end(number: int) -> bool:
    day = day_of(number)
    return day.day == calendar.monthrange(day.year, day.month)[1]


def world(
    seed: int, count: int, first: date, years: float, *, holidays: bool = True
) -> tuple[list[AssetData], CpiPath]:
    """Invented stocks: random walks, quarterly dividends, every other one in dollars; the shekel
    ones are closed on other days than the dollar ones; and a CPI that wanders."""
    rng = np.random.default_rng(seed)
    start, length = day_number(first), int(365.25 * years)
    days = [d for d in range(start - 5, start + length) if day_of(d).weekday() < 5]
    fx = 3.6 * np.exp(np.cumsum(rng.normal(0, 0.004, len(days))))
    out: list[AssetData] = []
    for a in range(count):
        foreign = a % 2 == 0
        closed = rng.random(len(days)) < 0.03 if holidays else np.zeros(len(days), dtype=bool)
        if a >= 2:  # each market closes as one: the third stock is closed when the first is
            closed = ~np.isin(days, out[a % 2].days)
        drift = rng.normal(rng.uniform(-0.0004, 0.001), rng.uniform(0.008, 0.025), len(days))
        close = 100 * np.exp(np.cumsum(drift))
        paid = np.zeros(len(days))
        paid[int(rng.integers(60)) :: 63] = rng.uniform(0, 0.01)
        paid[[_month_end(d) and day_of(d).month % 3 == 0 for d in days]] = 0.004
        factor = np.exp(np.cumsum(paid) - paid.sum())
        rate = fx if foreign else np.ones(len(days))
        at = ~closed
        c = close[at]
        out.append(
            AssetData(
                f"S{a}", 1.0, np.array(days, dtype=np.int64)[at], c, c, c, c, factor[at],
                rate[at], foreign=foreign,
            )
        )  # fmt: skip
    months = np.arange(start - 40, start + length + 40, 30, dtype=np.int64)
    return out, CpiPath(months, 100 * np.exp(np.cumsum(rng.normal(0.002, 0.003, len(months)))))


def golden_leg(
    asset: AssetData, bought: int, sold: int, *, end: int, buy: float, sell: float,
    management: float, gains: float, dividend: float, base: TaxBase, cpi: CpiPath,
) -> tuple[float, float]:  # fmt: skip
    """(what one shekel put in on ``bought`` leaves on ``sold``, its taxable loss); (0, 0) when
    it cannot be done."""
    bars = {int(d): k for k, d in enumerate(asset.days)}
    if bought not in bars or sold <= bought:
        return 0.0, 0.0
    last = max((d for d in bars if d <= sold), default=-1)
    if last != sold and (sold != end or sold - last > 7):
        return 0.0, 0.0

    def index(day: int) -> float:
        if base is TaxBase.REAL or (base is TaxBase.LAW and not asset.foreign):
            return float(cpi.at(day))
        if base in (TaxBase.CURRENCY, TaxBase.LAW):
            return float(asset.fx[bars[day]])
        return 1.0

    monthly = 1 - (1 - management) ** (1 / 12)
    k = bars[bought]
    units = 1 / ((1 + buy) * float(asset.close[k] * asset.fx[k]))
    purchases = [(1.0, index(bought))]
    fees = 0.0
    price = float(asset.close[k] * asset.fx[k])
    for d in range(bought, sold + 1):
        if d > bought and d in bars:
            k = bars[d]
            price = float(asset.close[k] * asset.fx[k])
            gross = float(asset.factor[k] / asset.factor[k - 1])
            net = units * (1 - max(dividend, asset.withheld)) * (gross - 1)
            purchases.append((net * price, index(d)))
            units += net
        if d < sold and _month_end(d):
            fees += units * monthly * price
            units *= 1 - monthly
    proceeds = units * price * (1 - sell)
    cost = sum(p for p, _ in purchases)
    linked = sum(p / i for p, i in purchases) * index(last)
    gain = proceeds + fees - linked
    if base is TaxBase.LAW:
        nominal, rise = proceeds + fees - cost, linked - cost
        gain = nominal - min(max(rise, 0), nominal) if nominal >= 0 else nominal - min(rise, 0)
        gain = gain if nominal >= 0 else min(gain, 0)
    return proceeds - gains * max(gain, 0), max(-gain, 0)


@dataclass(frozen=True)
class Dates:
    """The days one may act on, and the day the calendar named for each."""

    first: int
    end: int
    buys: dict[int, int]
    sells: dict[int, int]
    stops: dict[int, list[int]]


def golden_dates(plan: Plan) -> Dates:
    paid = [day_number(d.day) for d in plan.deposits]
    first, end = min(paid), day_number(plan.end)
    held = [set(a.days.tolist()) for a in plan.assets]
    spans = [(min(h), max(h), h) for h in held]

    @cache
    def is_open(d: int) -> bool:
        around = [h for low, high, h in spans if low <= d <= high]
        return bool(around) and all(d in h for h in around)

    @cache
    def anchor(month: int) -> date:
        """The first such month on or after the first day."""
        days = (day_of(d) for d in range(first, first + 400))
        return next(x for x in days if x.day == 1 and x.month == month)

    def named(rhythm: Rhythm, day: int) -> bool:
        if day == first or (rhythm.deposits and day in paid):
            return True
        if not rhythm.every:
            return False
        if rhythm.month is None:
            return _anniversary(day_of(first), day, rhythm.every)
        x, near = day_of(day), anchor(rhythm.month)
        away = (x.year - near.year) * 12 + x.month - near.month  # both ways
        return x.day == 1 and away % rhythm.every == 0

    def decisions(rhythm: Rhythm) -> dict[int, int]:
        """A named day waits, day by day, for one on which every market is open."""
        out: dict[int, int] = {}
        waiting: int | None = None
        for d in range(first, end):
            waiting = d if named(rhythm, d) else waiting
            if waiting is not None and is_open(d):
                out[d], waiting = waiting, None
        out[end] = end if waiting is None else waiting
        return out

    buys = decisions(plan.buy)
    del buys[end]
    stops = {
        d: [a for a, h in enumerate(held) if max(h) == d]
        for d in {max(h) for h in held if first < max(h) < end - 7}
    }
    return Dates(first, end, buys, decisions(plan.switch), stops)


def _anniversary(start: date, number: int, every: int) -> bool:
    day = day_of(number)
    months = (day.year - start.year) * 12 + day.month - start.month
    length = calendar.monthrange(day.year, day.month)[1]
    return months % every == 0 and day.day == min(start.day, length)


def golden_search(plan: Plan, cpi: CpiPath) -> float:
    """What is left at the end by trying every route of every deposit."""
    at = golden_dates(plan)
    keep = 1 - plan.conversion
    t = plan.taxes
    rate = plan.cash.rate
    assert isinstance(rate, float)

    @cache
    def leg(a: int, i: int, j: int) -> float:
        f = plan.fees
        return golden_leg(
            plan.assets[a], i, j, end=at.end, buy=f.buy, sell=f.sell, management=f.management,
            gains=t.gains, dividend=t.dividend, base=t.base, cpi=cpi,
        )[0]  # fmt: skip

    span = np.arange(at.first, at.end + 1)
    fee = plan.fees.management if plan.cash.managed else 0
    price = max((1 + rate) * (1 - fee), 1) ** ((span - at.first) / 365.25)
    ones = np.ones(len(span))
    fund = AssetData("Cash", 1.0, span, price, price, price, price, ones, ones)

    @cache
    def waits(i: int, j: int) -> float:
        return golden_leg(
            fund, i, j, end=at.end, buy=0, sell=0, management=0,
            gains=DEPOSIT_TAX if plan.cash.deposit else t.gains, dividend=0,
            base=cash_base, cpi=cpi,
        )[0]  # fmt: skip

    cash_base = TaxBase.LAW if t.base is TaxBase.REAL else t.base
    if plan.cash.deposit:
        cash_base = TaxBase.NOMINAL
    paid = {day_number(d.day) for d in plan.deposits}
    every = sorted({*paid, *at.buys, *at.sells, *at.stops, at.end})

    def months_after(d: int, months: int) -> int:
        day = day_of(d)
        year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
        length = calendar.monthrange(year, month + 1)[1]
        return day_number(date(year, month + 1, min(day.day, length)))

    def sales(a: int, i: int) -> Iterator[int]:
        for j in sorted({*at.sells, *at.stops, at.end}):
            must = j == at.end or a in at.stops.get(j, []) or j == plan.assets[a].days[-1]
            to = at.sells.get(j, j)
            long = to >= months_after(at.buys[i], plan.least_months)
            short = not plan.most_months or to <= months_after(at.buys[i], plan.most_months)
            if j > i and short and (must or (j in at.sells and long)):
                yield j

    def routes(i: int, dollars: bool, worth: float) -> Iterator[float]:
        """What ``worth`` in hand on day ``i`` can become, on every route."""
        if i == at.end:
            yield worth * (keep if dollars else 1)
            return
        if dollars:
            yield from routes(i, False, worth * keep)
        else:
            for j in (d for d in every if d > i):
                yield from routes(j, False, worth * waits(i, j))
        if i not in at.buys:
            return
        for a, asset in enumerate(plan.assets):
            if dollars and not asset.foreign:
                continue
            fee = keep if asset.foreign and not dollars else 1
            for j in sales(a, i):
                if (got := leg(a, i, j)) > 0:
                    yield from routes(j, asset.foreign, worth * fee * got)

    return sum(
        max(routes(day_number(d.day), False, d.amount * (1 - plan.fees.deposit)))
        for d in plan.deposits
    )
