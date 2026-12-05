r"""The Equity compare sweep (ES3c): one or two parameters stepped, every case computed.

A case is a purchase bar :math:`i` (:math:`t_0`), a sale bar :math:`j`, a marginal rate :math:`m`
and the RSU's vesting :math:`V`. The sale bar is the first daily bar at or after the sale date:
:math:`t_0` plus :math:`H` calendar months ("the same holding"), or one sale day for every
purchase. Each case's numbers are ``equity_compare``'s at :math:`j` (the same formulas, on arrays
of cases instead of arrays of bars; the tests hold the two equal):

* the net % of the regular buyer :math:`(1-c)(S_j - R_0)/R_0`, of the ESPP buyer
  :math:`\text{net}_e(S_j - E_0)/E_0` and of the RSU holder :math:`\text{net}_u(S_j)/A`, with the
  24 months' date of each from :math:`t_0` (the ESPP's from the offering start when chosen);
* the annual % from 30 days held, and the net in money (per share, or the same amount :math:`X`).

A case is skipped (NaN, counted) when the sale is after the last bar or not after :math:`t_0`,
when :math:`t_0` has no lookback's months before it (no :math:`E_0`), and for the RSU's metrics
when the sale is before the vest or :math:`t_0` has no grant value :math:`A`. Who won compares
the regular and the ESPP buyer only, on the net %: the RSU costs nothing, so it would win almost
every case; it has its own metrics.

The statistics are over the computed cases. Neighbouring purchases share most of their holding,
so the cases are far from independent: with :math:`t_0` swept and the holding fixed, about
:math:`K = \lfloor \text{span}/H \rfloor + 1` periods do not overlap.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.display import fmt
from app.indicators.espp_price import add_months
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.models.layouts import SweepMetric, SweepParam, SweepUnit
from app.planner.equity_compare import Terms, annual, espp_net, rsu_net
from app.planner.equity_rules import HOLDING_MONTHS

Param = SweepParam
Unit = SweepUnit
Metric = SweepMetric
#: The metrics that read the RSU (the vesting only moves these).
RSU_METRICS: frozenset[Metric] = frozenset({"rsu_vs_regular", "net_rsu", "money_rsu"})
#: The same amount of "RSU against regular" when the panel is per share.
DEFAULT_AMOUNT = 10_000.0
#: The most cases a sweep computes.
MAX_CASES = 20_000
BINS = 40
#: The months a holding and a vesting can take (the panel's own bounds).
MONTHS: dict[Param, tuple[int, int]] = {"holding": (1, 120), "vesting": (0, 48)}
#: The mean month, for the overlap estimate.
MONTH_DAYS = 365.25 / 12


class SweepError(ValueError):
    """A sweep that cannot run (too many cases, an empty axis)."""


@dataclass(frozen=True, slots=True)
class Axis:
    """One swept parameter: ``start`` to ``stop`` (inclusive) by ``step``. Dates (``t0``,
    ``sale``) are UTC epoch seconds stepped in ``unit``; ``holding`` and ``vesting`` are months;
    ``marginal`` a fraction."""

    param: Param
    start: float
    stop: float
    step: float
    unit: Unit = "trading"


@dataclass(frozen=True, slots=True)
class Base:
    """The values of the parameters not swept."""

    t0: int | None = None
    holding_months: int = HOLDING_MONTHS
    #: One sale day for every purchase; None: the same holding.
    sale: int | None = None


@dataclass(frozen=True, slots=True)
class Stats:
    count: int
    skipped: int
    median: float | None
    mean: float | None
    p10: float | None
    p90: float | None
    #: The worst and the best case (indices into the cases).
    worst: int | None
    best: int | None
    above_zero: float | None
    #: Periods that do not overlap (t0 swept, the holding fixed); None otherwise.
    independent: int | None


@dataclass(frozen=True, slots=True)
class Sweep:
    #: Each axis's values (dates as the bars' times), y empty with one parameter.
    x: FloatArray
    y: FloatArray
    #: Per case, x-major (case k = ix * len(y) + iy): the purchase and sale bars' times and
    #: the metric (NaN: skipped).
    t0: IntArray
    sale: IntArray
    value: FloatArray
    stats: Stats
    #: The histogram over the computed cases (winner: the regular and the ESPP's counts).
    edges: FloatArray
    counts: IntArray


def _dates(time: IntArray, axis: Axis) -> IntArray:
    """The bars' indices of a date axis: the first bar at or after each date, deduplicated."""
    start, stop, step = int(axis.start), int(axis.stop), max(int(axis.step), 1)
    if axis.unit == "trading":
        first = int(np.searchsorted(time, start, side="left"))
        last = int(np.searchsorted(time, stop, side="right"))
        return np.arange(first, last, step, dtype=np.int64)
    if axis.unit == "calendar":
        if (stop - start) / (step * SECONDS_PER_DAY) + 1 > MAX_CASES:
            raise _too_many((stop - start) / (step * SECONDS_PER_DAY) + 1)
        dates = np.arange(start, stop + 1, step * SECONDS_PER_DAY, dtype=np.int64)
    else:
        first = np.array([start], dtype=np.int64)
        months: list[int] = []
        while (d := int(add_months(first, len(months) * step)[0])) <= stop:
            if len(months) == MAX_CASES:
                raise _too_many(MAX_CASES + 1)
            months.append(d)
        dates = np.array(months, dtype=np.int64)
    idx = np.searchsorted(time, dates, side="left")
    idx = idx[idx < len(time)]
    return np.unique(idx).astype(np.int64)


def _too_many(n: float) -> SweepError:
    return SweepError(
        f"{fmt(n, 'count')} cases: at most {fmt(MAX_CASES, 'count')}; take a larger step or a "
        "shorter range"
    )


def _values(axis: Axis) -> FloatArray:
    """The values from ``start`` to ``stop`` by ``step``; months (holding, vesting) are whole and
    within ``MONTHS``."""
    step = axis.step if axis.step > 0 else 1.0
    n = int(np.floor((axis.stop - axis.start) / step + 1e-9)) + 1
    if n > MAX_CASES:
        raise _too_many(n)
    values = axis.start + step * np.arange(max(n, 0), dtype=np.float64)
    if axis.param == "marginal":
        return values
    lo, hi = MONTHS[axis.param]
    return np.unique(np.clip(np.round(values), lo, hi))


def axis_values(time: IntArray, axis: Axis) -> tuple[FloatArray, IntArray | None]:
    """An axis's values, and for a date axis the bars' indices they stand for."""
    if axis.param in ("t0", "sale"):
        idx = _dates(time, axis)
        return time[idx].astype(np.float64), idx
    return _values(axis), None


def _vested(t0: IntArray, sale: IntArray, months: IntArray) -> FloatArray:
    """1 where the sale is at or after the vest (months < 0: no vesting), NaN where before."""
    out = np.ones(len(t0), dtype=np.float64)
    for v in np.unique(months):
        if v < 0:
            continue
        at = months == v
        out[at & (sale < add_months(t0, int(v)))] = np.nan
    return out


def case_values(
    time: IntArray,
    source: FloatArray,
    price: FloatArray,
    rsu: FloatArray,
    i: IntArray,
    sale_date: IntArray,
    marginal: FloatArray,
    vesting: IntArray,
    terms: Terms,
    metric: Metric,
) -> tuple[IntArray, FloatArray]:
    """The sale bars and each case's metric (``vesting`` < 0: no vesting; NaN: skipped)."""
    n = len(time)
    j = np.searchsorted(time, sale_date, side="left").astype(np.int64)
    ok = (j < n) & (j > i) & np.isfinite(price[i])
    jj = np.where(ok, j, i)
    t_i, t_j = time[i], time[jj]
    r0, e0, a, st = source[i], price[i], rsu[i], source[jj]
    c, m = terms.capital_rate, marginal
    days = (t_j - t_i) / SECONDS_PER_DAY
    start = t_i if terms.start == "purchase" else add_months(t_i, -terms.lookback_months)
    after_e = t_j >= add_months(start, HOLDING_MONTHS)
    after_u = t_j >= add_months(t_i, HOLDING_MONTHS)
    regular = (1 - c) * (st - r0) / r0
    espp = espp_net(st - e0, r0 - e0, after_e, c, m) / e0
    with np.errstate(invalid="ignore", divide="ignore"):
        rsu_pct = rsu_net(st, a, after_u, c, m) / a * _vested(t_i, t_j, vesting)
    x = terms.amount
    values: dict[Metric, Callable[[], FloatArray]] = {
        "espp_vs_regular": lambda: espp - regular,
        "rsu_vs_regular": lambda: (x or DEFAULT_AMOUNT) * (rsu_pct - regular),
        "net_regular": lambda: regular,
        "net_espp": lambda: espp,
        "net_rsu": lambda: rsu_pct,
        "annual_regular": lambda: annual(regular, days),
        "annual_espp": lambda: annual(espp, days),
        "money_regular": lambda: regular * (r0 if x is None else x),
        "money_espp": lambda: espp * (e0 if x is None else x),
        "money_rsu": lambda: rsu_pct * (a if x is None else x),
        # 1 where the ESPP buyer won, 0 where the regular one did.
        "winner": lambda: np.where(np.isnan(espp - regular), np.nan, 1.0 * (espp > regular)),
    }
    value = values[metric]()
    return time[jj], np.where(ok, value, np.nan)


def _stats(value: FloatArray, independent: int | None) -> Stats:
    finite = np.isfinite(value)
    v = value[finite]
    if len(v) == 0:
        return Stats(0, len(value), None, None, None, None, None, None, None, independent)
    where = np.flatnonzero(finite)
    return Stats(
        count=len(v),
        skipped=len(value) - len(v),
        median=float(np.median(v)),
        mean=float(np.mean(v)),
        p10=float(np.percentile(v, 10)),
        p90=float(np.percentile(v, 90)),
        worst=int(where[np.argmin(v)]),
        best=int(where[np.argmax(v)]),
        above_zero=float(np.mean(v > 0)),
        independent=independent,
    )


def _histogram(value: FloatArray, metric: Metric) -> tuple[FloatArray, IntArray]:
    v = value[np.isfinite(value)]
    if metric == "winner":
        won = int(np.sum(v))
        return np.array([0.0, 0.5, 1.0]), np.array([len(v) - won, won], dtype=np.int64)
    if len(v) == 0:
        return np.zeros(0), np.zeros(0, dtype=np.int64)
    lo, hi = float(v.min()), float(v.max())
    if lo == hi:
        return np.array([lo, hi]), np.array([len(v)], dtype=np.int64)
    counts, edges = np.histogram(v, bins=BINS, range=(lo, hi))
    return edges.astype(np.float64), counts.astype(np.int64)


def _purchases(time: IntArray, swept: IntArray | None, base: Base, k: int) -> IntArray:
    """Each case's purchase bar: the swept one, else the first bar at or after ``base.t0``."""
    if swept is not None:
        return swept
    if base.t0 is None:
        raise SweepError("Pick the purchase day, or sweep it")
    i = int(np.searchsorted(time, base.t0, side="left"))
    if i >= len(time):
        raise SweepError("No bar at or after the purchase day")
    return np.full(k, i, dtype=np.int64)


def _sale_dates(
    time: IntArray,
    i: IntArray,
    held: tuple[FloatArray, IntArray | None] | None,
    sold: IntArray | None,
    base: Base,
) -> IntArray:
    """Each case's sale date: :math:`t_0 + H` months (swept or fixed), or one sale day."""
    if held is not None:
        sale = np.empty(len(i), dtype=np.int64)
        months = held[0].astype(np.int64)
        for h in np.unique(months):
            at = months == h
            sale[at] = add_months(time[i[at]], int(h))
        return sale
    if sold is not None:
        return time[sold]
    if base.sale is not None:
        return np.full(len(i), base.sale, dtype=np.int64)
    return add_months(time[i], base.holding_months)


def sweep(
    time: IntArray,
    source: FloatArray,
    price: FloatArray,
    rsu: FloatArray,
    x_axis: Axis,
    y_axis: Axis | None,
    base: Base,
    terms: Terms,
    metric: Metric,
) -> Sweep:
    """Every case of one or two swept parameters (``price``, ``rsu``: ``espp_price``'s
    :math:`P` and :math:`A` on the daily bars ``time``, ``source``)."""
    axes = [x_axis] if y_axis is None else [x_axis, y_axis]
    params = [a.param for a in axes]
    if len(set(params)) < len(params):
        raise SweepError("Pick two different parameters")
    if "holding" in params and "sale" in params:
        raise SweepError("Sweep the holding or the sale day, not both")
    xs, x_idx = axis_values(time, x_axis)
    ys, y_idx = (np.zeros(0), None) if y_axis is None else axis_values(time, y_axis)
    nx, ny = len(xs), max(len(ys), 1)
    if nx == 0 or (y_axis is not None and len(ys) == 0):
        raise SweepError("An axis has no values: widen its range")
    if nx * ny > MAX_CASES:
        raise _too_many(nx * ny)
    ix, iy = np.divmod(np.arange(nx * ny, dtype=np.int64), ny)

    def per_case(param: Param) -> tuple[FloatArray, IntArray | None] | None:
        for axis, values, idx, k in ((x_axis, xs, x_idx, ix), (y_axis, ys, y_idx, iy)):
            if axis is not None and axis.param == param:
                return values[k], None if idx is None else idx[k]
        return None

    k = nx * ny
    t0, held, sold = per_case("t0"), per_case("holding"), per_case("sale")
    i = _purchases(time, None if t0 is None else t0[1], base, k)
    sale_date = _sale_dates(time, i, held, None if sold is None else sold[1], base)
    rate = per_case("marginal")
    marginal = np.full(k, terms.marginal_rate) if rate is None else rate[0]
    vest = per_case("vesting")
    vesting = (
        np.full(k, -1 if terms.vesting_months is None else terms.vesting_months, dtype=np.int64)
        if vest is None
        else vest[0].astype(np.int64)
    )
    sale, value = case_values(time, source, price, rsu, i, sale_date, marginal, vesting, terms,
                              metric)  # fmt: skip
    independent = None
    if t0 is not None and held is None and sold is None and base.sale is None:
        bought = time[i][np.isfinite(value)]
        if len(bought) > 0:
            span = float(bought.max() - bought.min())
            independent = int(span / SECONDS_PER_DAY // (base.holding_months * MONTH_DAYS)) + 1
    edges, counts = _histogram(value, metric)
    return Sweep(xs, ys, time[i], sale, value, _stats(value, independent), edges, counts)
