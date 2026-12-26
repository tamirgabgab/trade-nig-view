r"""The employee's equity plans over many worlds (ES5, ADR 0116): hold against diversify, the
concentration in the employer's stock, and the spread of both.

A **realization** is one history the plans run on: each employer stock's daily bars, the index's,
the dollar's and the CPI. The plans (``equity_lots``: the ESPP's offerings, the RSU's grants,
their sale rules and the year's tax over every lot) run on it from their start :math:`s` (the
earlier of the first offering and the first grant) for :math:`Y` years, and are read at each
anniversary :math:`t_k = s + 12k` months, :math:`k = 1..Y`, on the bars up to it; the bars go on
past :math:`t_Y` for as long as an ESPP offering lasts, so the one running at :math:`t_Y` ends and
its shekels so far are counted.

**Every start** (history): the plans moved by whole months over the shared history, each start in
its own real years (the salary moved by its growth, those years' tax tables), every start whose
:math:`Y` years and the offering running at their end end by the last bar.

**Simulated worlds**: history until the splice day :math:`D` (the last bar every series has) and
drawn months after it, :math:`D` plus whole months, the levels growing evenly between them on the
weekdays (``paths.daily``). A month's growth :math:`g` of every series (each stock, the index, the
dollar, the CPI) is drawn together:

* **bootstrap** (``paths.block_index``): blocks of consecutive months of the shared history, the
  same months for every series, so their correlation is history's;
* **model**: correlated lognormals, the monthly log steps :math:`m + A z`, :math:`z \sim N(0, I)`,
  with :math:`m` and :math:`AA^\top = \Sigma` the mean and covariance of the history's monthly log
  growths.

**The stock's mean is the index's** (the user's answer): its expected growth, so a stock's
monthly log growths are moved by
:math:`(\bar{\ell}_\text{index} + v_\text{index}/2) - (\bar{\ell}_\text{stock} + v_\text{stock}/2)`
(:math:`\bar{\ell}` the mean, :math:`v` the variance of the monthly log growths) before they are
resampled or modelled. A stock that won does not keep winning by construction; its volatility and
its co-movement stay. A typed yearly mean :math:`\mu` and volatility
:math:`\sigma` replace the model's: :math:`m = \ln(1 + \mu)/12 - \sigma^2/24`, its row and column
of :math:`\Sigma` scaled to :math:`\sigma`. World :math:`i` is drawn from ``(seed, i)`` alone, on
streams of its own, always for ``paths.MAX_MONTHS`` months: a longer horizon or more worlds leave
the earlier ones as they were. Each world's CPI moves the tax tables of the years after the known
ones (ES1's ``index``) and deflates its real values to the anchor's day (today's shekels).

**At a point** :math:`t` (the bars up to it, the later sales not yet made):

* **hold**: every lot acquired is kept; the wealth is what selling all of them on :math:`t` would
  leave (``tax_lots``: a layer on :math:`t`'s year);
* **diversify**: each lot sold by its plan's rule on or before :math:`t` puts its net into the
  index on its sale bar, valued on :math:`t` after 25% on its gain in the index's currency at
  :math:`t`'s rate (as ``equity_lots.index_net``); the lots not yet sold are valued as in hold.

Both add the ESPP's cash not yet spent (the contributions so far less what the lots bought by
:math:`t` cost, the refunds included) and the other savings :math:`S_0\,I_t / I_a`, the index's
shekel level :math:`I` moved from its anchor :math:`a` (the last bar of history in a world; in
every start the same place in the plan). **The concentration** is the vested, unsold employer
shares' value over the shares, the index holding, the cash and the savings, all gross of tax.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, replace
from functools import cache
from typing import Literal

import numpy as np

from app.indicators.espp_price import add_months
from app.models import equity as eq
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.planner.equity_lots import (
    EsppPlan,
    Lots,
    RsuPlan,
    Salary,
    Sale,
    Split,
    espp_lots,
    join,
    put_aside,
    rsu_lots,
    sale_bars,
    split,
    tax_lots,
)
from app.planner.equity_rules import CAPITAL_RATE
from app.planner.inflation import CpiPath
from app.planner.market import PlanError
from app.planner.paths import MAX_MONTHS, block_index, daily, drawn_dates
from app.planner.scenario_data import panel_of

#: The streams of an equity world's generator, apart from M3's (``paths``), so no world there
#: moves.
BLOCKS, SHOCKS = 10, 11
HOLD, DIVERSIFY = 0, 1
DepositKind = Literal["sold", "end", "refund"]
INDEX, FX, CPI = "index", "fx", "cpi"


def stock_key(symbol: str) -> str:
    return f"stock/{symbol}"


@dataclass(frozen=True, slots=True)
class Bars:
    """One series' daily bars: UTC epoch seconds, the close, and shekels per unit of its currency
    (the dollar's when ``dollar``, else 1)."""

    time: IntArray
    close: FloatArray
    rate: FloatArray
    dollar: bool = False

    def upto(self, t: int) -> Bars:
        n = int(np.searchsorted(self.time, t, side="right"))
        return replace(self, time=self.time[:n], close=self.close[:n], rate=self.rate[:n])

    @property
    def days(self) -> IntArray:
        return self.time // SECONDS_PER_DAY


@dataclass(frozen=True, slots=True)
class History:
    """The real series: the employer stocks by symbol, the index, the dollar (day numbers,
    shekels; None with no dollar series) and the CPI."""

    stocks: Mapping[str, Bars]
    index: Bars
    fx: tuple[IntArray, FloatArray] | None
    cpi: CpiPath


@dataclass(frozen=True, slots=True)
class PlanTerms:
    """One plan: its stock, its terms (``start`` the real one) and how its lots are sold."""

    symbol: str
    plan: EsppPlan | RsuPlan
    sale: Sale
    hold_years: int


@dataclass(frozen=True, slots=True)
class Terms:
    plans: tuple[PlanTerms, ...]
    salary: Salary
    #: The anniversaries read (the worlds'; none for the Market plan's proceeds).
    years: int = 0
    #: Other savings on the anchor day, shekels.
    savings: float = 0.0
    insurance: bool = True
    #: What a lot's cost is linked to until its sale: a realization's own CPI, or nothing.
    linkage: eq.Linkage = eq.LINKAGE

    @property
    def start(self) -> int:
        return min(p.plan.start for p in self.plans)

    @property
    def tail(self) -> int:
        """The months after the last anniversary an ESPP offering running at it may last."""
        return max((p.plan.lookback_months for p in self.plans if isinstance(p.plan, EsppPlan)),
                   default=0)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Realization:
    """One history the plans run on, their starts moved by ``shift`` months; ``anchor`` is the
    savings' day."""

    stocks: Mapping[str, Bars]
    index: Bars
    cpi: CpiPath
    shift: int = 0
    anchor: int = 0


@dataclass(frozen=True, slots=True)
class Outcome:
    """At each anniversary, hold's and diversify's: the wealth (nominal shekels) and the
    concentration (``(2, Y)``), and the CPI over the anchor's (``(Y,)``: today's shekels)."""

    wealth: FloatArray
    concentration: FloatArray
    deflator: FloatArray


def aligned(time: IntArray, other: Bars) -> tuple[FloatArray, FloatArray]:
    """``other``'s close and rate on each of ``time``'s days (its last bar on or before; 0
    before its first)."""
    j = np.searchsorted(other.days, time // SECONDS_PER_DAY, side="right") - 1
    ok = j >= 0
    k = np.maximum(j, 0)
    return np.where(ok, other.close[k], 0.0), np.where(ok, other.rate[k], 0.0)


def points(start: int, years: int) -> IntArray:
    s = np.array([start], dtype=np.int64)
    return np.array([int(add_months(s, 12 * k)[0]) for k in range(1, years + 1)], dtype=np.int64)


@dataclass(frozen=True, slots=True)
class _Held:
    """One plan's lots in a realization on its stock's bars, with the index on them."""

    bars: Bars
    lots: Lots
    sale: IntArray
    index_close: FloatArray
    index_rate: FloatArray
    paid_time: IntArray
    paid: FloatArray
    #: The realization's CPI on each bar, for lots linked to it.
    cpi: FloatArray | None


def _held(p: PlanTerms, r: Realization, terms: Terms) -> _Held:
    b = r.stocks[p.symbol]
    plan = replace(p.plan, start=int(add_months(np.array([p.plan.start]), r.shift)[0]))
    paid_time, paid = np.zeros(0, dtype=np.int64), np.zeros(0)
    if isinstance(plan, EsppPlan):
        e = espp_lots(b.time, b.close, b.rate, plan, terms.salary, dollars=b.dollar)
        lots, paid_time, paid = e.lots, e.paid_time, e.paid
    else:
        lots = rsu_lots(b.time, b.close, plan).lots
    return _Held(
        b, lots, sale_bars(b.time, lots, p.sale, p.hold_years), *aligned(b.time, r.index),
        paid_time, paid, r.cpi.at(b.days) if terms.linkage == "cpi" else None,
    )  # fmt: skip


def _in_index(
    h: _Held, sold_on: IntArray, net: FloatArray, b: int
) -> tuple[FloatArray, FloatArray]:
    """The net of lots sold on ``sold_on`` in the index from then, on bar ``b``: its gross value
    and its net after 25% on its gain (kept as cash where the index has no price yet)."""
    buy = h.index_close[sold_on] * h.index_rate[sold_on]
    ok = buy > 0
    units = np.divide(net, buy, out=np.zeros(len(net)), where=ok)
    gross = np.where(ok, units * h.index_close[b] * h.index_rate[b], net)
    gain = units * (h.index_close[b] - h.index_close[sold_on]) * h.index_rate[b]
    return gross, gross - CAPITAL_RATE * gain


def _at(held: list[_Held], t: int, terms: Terms, diversify: bool) -> tuple[float, float, float]:
    """At ``t``: the wealth (without the savings), the employer shares' value, and the rest
    (the index holding and the cash), the later sales not yet made."""
    cash = 0.0
    parts: list[Split] = []
    kept: list[tuple[_Held, Lots, int]] = []
    for h in held:
        cash += float(h.paid[h.paid_time <= t].sum())
        b = int(np.searchsorted(h.bars.time, t, side="right")) - 1
        mine = h.lots.bar <= b
        if b < 0 or not mine.any():
            continue
        sub = h.lots.take(mine)
        cash -= float(sub.spent.sum())
        sale = h.sale[mine]
        cut = np.where(diversify & (sale >= 0) & (sale <= b), sale, -1)
        upto = h.bars.upto(int(h.bars.time[b]))
        cpi = None if h.cpi is None else h.cpi[: b + 1]
        parts.append(split(upto.time, upto.close, upto.rate, sub, cut, cpi))
        kept.append((h, sub, b))
    wealth, stock, rest = cash, 0.0, cash
    if not parts:
        return wealth, stock, rest
    net = tax_lots(join(*parts), terms.salary, insurance=terms.insurance).net
    i = 0
    for (h, sub, b), sp in zip(kept, parts, strict=True):
        n = net[i : i + len(sub)]
        i += len(sub)
        sold = sp.sold
        stock += float(sp.proceeds[~sold].sum())
        wealth += float(n[~sold].sum())
        if sold.any():
            gross, after = _in_index(h, sp.bar[sold], n[sold], b)
            wealth += float(after.sum())
            rest += float(gross.sum())
    return wealth, stock, rest


def evaluate(r: Realization, terms: Terms) -> Outcome:
    """Hold and diversify at each anniversary of the plans on ``r`` (the module docstring)."""
    start = int(add_months(np.array([terms.start]), r.shift)[0])
    at = points(start, terms.years)
    held = [_held(p, r, terms) for p in terms.plans]
    level = r.index.close * r.index.rate

    def savings(t: int) -> float:
        j = max(int(np.searchsorted(r.index.time, t, side="right")) - 1, 0)
        a = max(int(np.searchsorted(r.index.time, r.anchor, side="right")) - 1, 0)
        return terms.savings * float(level[j] / level[a]) if level[a] > 0 else terms.savings

    wealth = np.zeros((2, len(at)))
    concentration = np.zeros((2, len(at)))
    for k, t in enumerate(at.tolist()):
        other = savings(t)
        for way in (HOLD, DIVERSIFY):
            w, stock, rest = _at(held, t, terms, way == DIVERSIFY)
            wealth[way, k] = w + other
            total = stock + rest + other
            concentration[way, k] = stock / total if total > 0 else 0.0
    days = at // SECONDS_PER_DAY
    deflator = r.cpi.at(days) / r.cpi.at(r.anchor // SECONDS_PER_DAY)
    return Outcome(wealth, concentration, np.asarray(deflator, dtype=np.float64))


# --- every start -----------------------------------------------------------------------------


def _common(h: History) -> tuple[int, int]:
    """The first and the last day every series has (day numbers)."""
    first = max(int(b.days[0]) for b in [*h.stocks.values(), h.index])
    last = splice_day(h)
    if h.fx is not None:
        first, last = max(first, int(h.fx[0][0])), min(last, int(h.fx[0][-1]))
    return max(first, int(h.cpi.days[0])), last


#: A start leaves this many days of bars before it: an RSU grant's 30 trading days.
LEAD_DAYS = 45


def shifts(h: History, terms: Terms) -> list[int]:
    """The months every start moves the plans by: its first day at least ``LEAD_DAYS`` into the
    shared history, its ``terms.years`` and the offering running at their end (``terms.tail``)
    ending by the last day."""
    first, last = _common(h)
    start = np.array([terms.start], dtype=np.int64)
    day = SECONDS_PER_DAY
    out: list[int] = []
    month = (first + LEAD_DAYS) * day
    k = int(np.floor((month - terms.start) / (30.4375 * day))) - 1
    while True:
        s = int(add_months(start, k)[0])
        if s < month:
            k += 1
            continue
        # A purchase at midnight needs that day's bar.
        if int(add_months(start, k + 12 * terms.years + terms.tail)[0]) > last * day:
            return out
        out.append(k)
        k += 1


def every_start(h: History, terms: Terms) -> Iterator[Realization]:
    last = _common(h)[1] * SECONDS_PER_DAY
    start = np.array([terms.start], dtype=np.int64)
    for k in shifts(h, terms):
        # The savings sit where they would in the real plan: as far from the start as today is,
        # within the plan's years.
        moved = int(add_months(start, k)[0])
        anchor = min(moved + max(last - terms.start, 0), int(points(moved, terms.years)[-1]))
        yield Realization(h.stocks, h.index, h.cpi, k, anchor)


# --- simulated worlds ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Model:
    """The drawn months' model: each series' monthly log mean and the matrix :math:`A`
    (:math:`AA^\\top = \\Sigma`), on ``keys``; with the estimates it was made from, yearly."""

    keys: tuple[str, ...]
    mean: FloatArray
    root: FloatArray
    yearly_mean: FloatArray
    yearly_sd: FloatArray
    correlation: FloatArray


@dataclass(frozen=True, slots=True)
class Panel:
    """The shared history's month starts (day numbers) and each series' growth over every month
    (``(K, n)``), every stock's expected growth moved to the index's."""

    keys: tuple[str, ...]
    ratios: FloatArray
    months: IntArray


def history_series(h: History) -> dict[str, tuple[IntArray, FloatArray]]:
    series = {stock_key(s): (b.days, b.close) for s, b in h.stocks.items()}
    series[INDEX] = (h.index.days, h.index.close)
    if h.fx is not None:
        series[FX] = h.fx
    series[CPI] = (h.cpi.days, h.cpi.values)
    return series


def panel(h: History) -> Panel:
    months, ratios = panel_of(history_series(h))
    keys = tuple(ratios)
    logs = np.log(np.array([ratios[k] for k in keys]))

    def expected(row: FloatArray) -> float:
        return float(row.mean() + row.var(ddof=1) / 2.0)

    index = expected(logs[keys.index(INDEX)])
    for i, k in enumerate(keys):
        if k.startswith("stock/"):
            logs[i] += index - expected(logs[i])
    return Panel(keys, np.exp(logs), months)


def model(p: Panel, mean_pct: float | None = None, sd_pct: float | None = None) -> Model:
    """The correlated lognormals of ``p`` (the stocks' expected growth already the index's); a typed
    yearly mean or volatility replaces every stock's (a volatility alone keeps the expected
    growth)."""
    logs = np.log(p.ratios)
    mean = logs.mean(axis=1)
    cov = np.atleast_2d(np.cov(logs))
    for i, k in enumerate(p.keys):
        if not k.startswith("stock/"):
            continue
        sd = float(np.sqrt(12.0 * cov[i, i]))
        if sd_pct is not None:
            f = sd_pct / 100 / sd if sd > 0 else 0.0
            # The expected growth (mean + var/2) stays where it was.
            mean[i] += cov[i, i] * (1.0 - f * f) / 2.0
            cov[i, :] *= f
            cov[:, i] *= f
            sd = sd_pct / 100
        if mean_pct is not None:
            mean[i] = np.log1p(mean_pct / 100) / 12 - sd * sd / 24
    spread, axes = np.linalg.eigh(cov)
    root = axes * np.sqrt(np.clip(spread, 0.0, None))
    var = np.diag(cov)
    sd = np.sqrt(var)
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = np.nan_to_num(cov / np.outer(sd, sd))
    return Model(p.keys, mean, root, np.expm1(12.0 * (mean + var / 2.0)), np.sqrt(12.0 * var), corr)


def growths(p: Panel, m: Model | None, seed: int, i: int, block: int, months: int) -> FloatArray:
    """World ``i``'s growth of every series (``(K, months)``) over its first ``months`` drawn
    months: resampled from ``p`` in blocks, or drawn from ``m``."""
    if m is None:
        came = block_index(np.random.default_rng([seed, i, BLOCKS]), p.ratios.shape[1], block)
        return p.ratios[:, came[:months]]
    z = np.random.default_rng([seed, i, SHOCKS]).standard_normal((MAX_MONTHS, len(m.keys)))
    return np.exp(m.mean[:, None] + m.root @ z[:months].T)


def _weekdays(after: int, last: int) -> IntArray:
    days = np.arange(after + 1, last + 1, dtype=np.int64)
    return days[np.is_busday(days.astype("datetime64[D]"))]


def world(h: History, keys: tuple[str, ...], g: FloatArray, splice: int, last: int) -> Realization:
    """History until the day ``splice`` and the growths ``g`` after it (on its month dates) to
    the day ``last``."""
    grid = drawn_dates(splice, last)
    days = _weekdays(splice, int(grid[-1]))
    rise = np.concatenate([np.ones((len(keys), 1)), np.cumprod(g[:, : len(grid) - 1], axis=1)], 1)

    def drawn(key: str, value: float) -> FloatArray:
        return daily(grid, value * rise[keys.index(key)], days)

    fx = (
        None
        if h.fx is None
        else drawn(FX, float(h.fx[1][np.searchsorted(h.fx[0], splice, "right") - 1]))
    )

    def extended(key: str, b: Bars) -> Bars:
        cut = b.upto((splice + 1) * SECONDS_PER_DAY - 1)
        offset = int(cut.time[-1]) % SECONDS_PER_DAY
        rate = fx if b.dollar and fx is not None else np.ones(len(days))
        return replace(
            cut,
            time=np.concatenate([cut.time, days * SECONDS_PER_DAY + offset]),
            close=np.concatenate([cut.close, drawn(key, float(cut.close[-1]))]),
            rate=np.concatenate([cut.rate, rate]),
        )

    known = h.cpi.days <= splice
    cpi = CpiPath(
        np.concatenate([h.cpi.days[known & (h.cpi.days < grid[0])], grid]),
        np.concatenate(
            [h.cpi.values[known & (h.cpi.days < grid[0])],
             float(h.cpi.at(splice)) * rise[keys.index(CPI)]]
        ),
    )  # fmt: skip
    stocks = {s: extended(stock_key(s), b) for s, b in h.stocks.items()}
    return Realization(
        stocks, extended(INDEX, h.index), cpi, anchor=(splice + 1) * SECONDS_PER_DAY - 1
    )


def splice_day(h: History) -> int:
    """The last day every price series has."""
    return min(int(b.days[-1]) for b in [*h.stocks.values(), h.index])


def simulated(
    h: History, terms: Terms, p: Panel, m: Model | None, *, seed: int, block: int, runs: int
) -> Iterator[Realization]:
    splice = splice_day(h)
    horizon = points(terms.start, terms.years)[-1:]
    if int(horizon[0]) // SECONDS_PER_DAY <= splice:
        raise PlanError(
            "The plan's years end before the last bar: every world would be the history"
        )
    end = int(add_months(horizon, terms.tail)[0]) // SECONDS_PER_DAY + 7
    months = len(drawn_dates(splice, end)) - 1
    for i in range(runs):
        yield world(h, p.keys, growths(p, m, seed, i, block, months), splice, end)


def with_cpi(terms: Terms, r: Realization) -> Terms:
    """The terms whose tax tables move by ``r``'s CPI (each year's 1 January)."""

    @cache
    def index(year: int) -> float:
        day = int(np.datetime64(f"{year}-01-01", "D").astype(np.int64))
        return float(r.cpi.at(day))

    return replace(terms, salary=replace(terms.salary, index=index))


def run(
    realizations: Iterator[Realization], terms: Terms, count: int,
    tick: Callable[[float], None] = lambda _: None,
) -> list[Outcome]:  # fmt: skip
    """Every realization's outcome, its own CPI moving the tax tables."""
    out: list[Outcome] = []
    for n, r in enumerate(realizations):
        tick(n / max(count, 1))
        out.append(evaluate(r, with_cpi(terms, r)))
    return out


# --- into the Market plan --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Proceeds:
    """Money the plans hand over before a day, in time order: each lot's net on its sale bar
    (``sold``), the lots still held sold on the last bar before the day (``end``), and the
    ESPP's refunds (``refund``; the contributions of an offering still running are refunded on
    the last bar), shekels."""

    time: IntArray
    amount: FloatArray
    kind: tuple[DepositKind, ...]


def proceeds(
    stocks: Mapping[str, Bars], terms: Terms, end: int, cpi: CpiPath | None = None
) -> Proceeds:
    """The plans' proceeds on ``stocks`` before the time ``end`` (ES5, the Market plan's deposits):
    every lot acquired before it sold by its plan's rule, or on the last bar before it, all of
    them taxed together a year at a time (``tax_lots``); ``cpi``: the index their cost is linked
    to (None: the share's currency)."""
    parts: list[Split] = []
    sold: list[bool] = []
    refunds: list[tuple[int, float]] = []
    for p in terms.plans:
        b = stocks[p.symbol].upto(end - 1)
        if len(b.time) == 0:
            continue
        if isinstance(p.plan, EsppPlan):
            # On every bar, as the worlds run it: a purchase day that is no trading day buys on
            # the bar before it, which may be before ``end`` while the day is not.
            full = stocks[p.symbol]
            e = espp_lots(full.time, full.close, full.rate, p.plan, terms.salary,
                          dollars=full.dollar)  # fmt: skip
            n = len(b.time)
            done = [o for o in e.offerings if o.bar < n]
            lots = e.lots.take(e.lots.bar < n)
            refunds += [(int(b.time[o.bar]), o.refunded) for o in done if o.refunded > 0]
            # The offering running at ``end``: what was paid into it by then (within the bars)
            # and the cash carried into it, refunded on the last bar.
            paid_by = min(end, (int(full.days[-1]) + 1) * SECONDS_PER_DAY)
            left = put_aside(p.plan, terms.salary, len(done) + e.skipped, paid_by)
            if len(done) < len(e.offerings):
                left += e.offerings[len(done)].carried_in
            if left > 0:
                refunds.append((int(b.time[-1]), left))
        else:
            lots = rsu_lots(b.time, b.close, p.plan).lots
        if len(lots) == 0:
            continue
        sale = sale_bars(b.time, lots, p.sale, p.hold_years)
        last = np.where(sale >= 0, sale, len(b.time) - 1)
        parts.append(
            split(b.time, b.close, b.rate, lots, last, None if cpi is None else cpi.at(b.days))
        )
        sold += (sale >= 0).tolist()
    time = [t for t, _ in refunds]
    amount = [a for _, a in refunds]
    kind: list[DepositKind] = ["refund"] * len(refunds)
    if parts:
        sp = join(*parts)
        time += sp.time.tolist()
        amount += tax_lots(sp, terms.salary, insurance=terms.insurance).net.tolist()
        kind.extend("sold" if s else "end" for s in sold)
    order = np.argsort(np.array(time, dtype=np.int64), kind="stable")
    return Proceeds(
        np.array(time, dtype=np.int64)[order],
        np.array(amount, dtype=np.float64)[order],
        tuple(kind[int(i)] for i in order),
    )
