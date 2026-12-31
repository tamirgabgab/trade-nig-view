r"""The real portfolio's VaR a week and a month ahead, and its past tested (RM6, ADR 0236).

**The paths** are RM5's (``app.ledger.stress``): each holding's shekel level by weekday, its
stand-in's before its first bar. A period of :math:`h` weekdays (5, 21) is
:math:`R_t = \sum_i w_i (S_{i,t} / S_{i,t-h} - 1)`: today's shekels held through it.

**A week and a month** are read from their own overlapping periods, never from the day's number by
:math:`\sqrt h`, by the two methods of the day's (``app.ledger.risk``):

* Normal: :math:`-\bar R + z\sigma_R` over the window's periods, the ES as there;
* filtered historical: the window's daily log returns rescaled to today's EWMA volatility, then
  added up to periods; the VaR is their loss quantile and the ES the mean at or beyond it.

The window is 2 years for a week and 8 for a month, or since the youngest path (2 years at
least): about 100 periods that do not overlap in each.

**A walk** tests a number on the past. At a close it is forecast as the number on screen is, from
that close and before; the loss is what those shekels made in the next period, and the next forecast
is at that period's end. The day's walk is on the days every holding traded, as the day's number is
(a Sunday joins the Monday after it). Its weights are today's shekels at every close, or the
shekels held at each (:func:`held`: the portfolio as it was, a fund by today's basket). A holding
with too short a past is left out until it has one, and the weights are the shares of what is
measured, the shekel cash with them; a close with less than half of all the shekels measured (what
no price moves counts too) is not tested.
``real``: only outcomes of each holding's own prices; a day's window has nothing else in it either,
so the last forecast is the number of the Risk tab (which has a day of its own for a Sunday in Tel
Aviv: there were none after 4 January 2026).

**The tests** (``app.analysis.risk``): Kupiec's of how many losses passed the VaR against
:math:`n(1 - \alpha)`; Christoffersen's of whether they come together; Acerbi and Szekely's
:math:`Z_2 = 1 - \frac{1}{n(1-\alpha)} \sum_t \frac{L_t \mathbf 1\{L_t > \mathrm{VaR}_t\}}
{\mathrm{ES}_t}`, below 0 when the losses beyond the VaR are deeper than the ES, its p the share of
:data:`SIMULATIONS` histories drawn from the forecasts themselves that come out as low. Fewer than
:data:`MIN_EXPECTED` expected passes say nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from itertools import pairwise
from statistics import NormalDist
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from app.analysis import portfolio_risk
from app.analysis.covariance import Estimator
from app.analysis.risk import acerbi_szekely, christoffersen, kupiec
from app.ledger import allocation as alloc
from app.ledger import performance as perf
from app.ledger import risk, stress
from app.ledger.book import Currency, Txn
from app.ledger.kept import Kept
from app.ledger.performance import EMPTY, FloatArray, PriceOf, Prices

IntArray = NDArray[np.int64]
Ahead = Literal["day", "week", "month"]
Method = Literal["normal", "historical"]
METHODS: tuple[Method, ...] = ("normal", "historical")
Verdict = Literal["holds", "low", "high", "few"]
SIGNIFICANT = 0.05
MIN_EXPECTED = 5
SIMULATIONS = 500


@dataclass(frozen=True, slots=True)
class Model:
    """The day's number as the settings have it (its window in trading days); a week and a month
    read its level and its decay."""

    level: float
    window: int
    estimator: Estimator
    lam: float


#: (weekdays in a period, the window, the least of it).
PERIODS: Mapping[Ahead, tuple[int, int, int]] = {
    "week": (5, 2 * stress.YEAR, 2 * stress.YEAR),
    "month": (stress.MONTH, 8 * stress.YEAR, 2 * stress.YEAR),
}


@dataclass(frozen=True, slots=True)
class Paths:
    """The columns of a ``stress.Portfolio`` in shekels, a row a weekday."""

    grid: IntArray
    #: 1 at the close a path starts from, NaN before it.
    level: FloatArray
    #: The days a price was printed, and the dollar's where the column carries it.
    printed: NDArray[np.bool_]
    #: The weekday each path starts from, and each one's own prices (``len(grid)``: it has none).
    start: IntArray
    own: IntArray
    #: The columns whose own prices the user typed: days apart, so in no day's number.
    typed: NDArray[np.bool_]


def paths(p: stress.Portfolio, price_of: PriceOf, fx: Prices | None) -> Paths:
    rows, n = len(p.grid), len(p.columns)
    level, printed = np.full((rows, n), np.nan), np.zeros((rows, n), dtype=np.bool_)
    start, own = np.zeros(n, dtype=np.int64), np.full(n, rows)
    typed = np.zeros(n, dtype=np.bool_)

    def days(prices: Prices | None) -> NDArray[np.bool_]:
        if prices is None:
            return np.zeros(rows, dtype=np.bool_)
        return np.isin(p.grid, prices.days[np.isfinite(prices.adj) & (prices.adj > 0)])

    dollar = days(fx)
    for j, c in enumerate(p.columns):
        i = start[j] = c.start
        factor = c.growth if c.k == 0 else c.growth * (1 + c.k * (p.dollar - 1))
        level[i, j] = 1.0
        level[i + 1 :, j] = np.cumprod(factor[i + 1 :])
        if c.cash:
            own[j], printed[:, j] = i, True
        for part in c.parts:
            on = (p.grid >= part.first.toordinal()) & (p.grid <= part.last.toordinal())
            prices = price_of(part.symbol)
            printed[:, j] |= on & days(prices)
            typed[j] |= prices is not None and prices.typed
            if part.how is None:
                own[j] = max(i, int(np.argmax(on)) - 1)
        if c.k > 0:
            printed[:, j] &= dollar
        printed[i, j] = True  # a path starts from a close
    return Paths(p.grid, level, printed, start, own, typed)


def restored(p: stress.Portfolio, level: FloatArray, first: date) -> tuple[IntArray, FloatArray]:
    """(weekdays, level): 1 at the close of ``first`` in the securities of ``p`` by their shekels
    today, brought back to them at each month's last close, on their paths ``level``
    (:class:`Paths`). A security joins at the first month's end its path has; until then the others
    have its part."""
    i = max(int(np.searchsorted(p.grid, first.toordinal(), side="right")) - 1, 0)
    days = p.grid[i:]
    month = (days - date(1970, 1, 1).toordinal()).astype("datetime64[D]").astype("datetime64[M]")
    ends = np.flatnonzero(month[1:] != month[:-1])
    value = np.array([0.0 if c.cash else c.value for c in p.columns])
    out = np.ones(len(days))
    for a, b in pairwise(sorted({0, *ends.tolist(), len(days) - 1})):
        on = np.isfinite(level[i + a]) & (value > 0)
        grown = level[i + a + 1 : i + b + 1, on] / level[i + a, on]
        out[a + 1 : b + 1] = out[a] * (grown @ value[on]) / value[on].sum()
    return days, out


@dataclass(frozen=True, slots=True)
class Held:
    """The shekels in each column at each weekday's close, the riskless ones, and all of them
    (what no column measures too)."""

    values: FloatArray
    riskless: FloatArray
    total: FloatArray


def today(p: stress.Portfolio) -> Held:
    """Today's shekels at every close."""
    rows, v = len(p.grid), np.array([c.value for c in p.columns])
    total = p.riskless + v.sum() + sum(value for _, value, _ in p.excluded)
    return Held(np.broadcast_to(v, (rows, len(v))), np.full(rows, p.riskless), np.full(rows, total))


Series = tuple[alloc.Position, FloatArray]


def lines(
    accounts: Sequence[perf.Account],
    txns: Sequence[Txn],
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
    classify: alloc.Classify,
) -> list[Series]:
    """Every line the accounts ever held, with its shekels on each of ``days`` (XY13's)."""
    out: list[Series] = []
    for a in accounts:
        mine = [t for t in txns if t.account_id == a.id]
        if not mine:
            continue
        v, name = perf.values(a, mine, days, price_of, x), str(a.id)
        if perf.by_balances(a, mine):
            whole = v.ils + v.usd * x
            out += [(p, whole * p.value) for p in alloc.fund(a, name, 1.0, 1.0, price_of, classify)]
            continue
        cash = {"ILS": v.ils.copy(), "USD": v.usd * x}
        for symbol, h in v.holdings.items():
            cash["ILS"] -= h.ils
            cash["USD"] -= h.usd * x
            prices = price_of(symbol)
            currency: Currency = "USD" if prices is None else prices.currency
            groups = alloc.groups_of(symbol, classify(symbol), ((currency, 1.0),), name)
            line = alloc.Position(a.id, symbol, currency, 0.0, groups, tradable=True)
            out.append((line, h.ils + h.usd * x))
        for currency in ("ILS", "USD"):
            groups = alloc.groups_of(alloc.CASH, None, ((currency, 1.0),), name)
            out.append((alloc.Position(a.id, None, currency, 0.0, groups), cash[currency]))
    return out


def held(
    series: Sequence[Series],
    first: date,
    price_of: PriceOf,
    build: Callable[[Sequence[alloc.Position]], stress.Portfolio],
) -> tuple[stress.Portfolio, Held]:
    """(the paths of all that ``series`` ever held, from the day ``first``; its shekels at each
    weekday's close)."""
    p = build([replace(line, value=float(np.abs(v).max())) for line, v in series])
    at = p.grid - first.toordinal()
    rows = np.flatnonzero(at >= 0)
    column = {(c.name, c.k): j for j, c in enumerate(p.columns)}
    out = Held(
        np.zeros((len(p.grid), len(p.columns))), np.zeros(len(p.grid)), np.zeros(len(p.grid))
    )
    for line, v in series:
        out.total[rows] += v[at[rows]]
        if line.cash and line.currency == "ILS":
            out.riskless[rows] += v[at[rows]]
        elif line.cash or line.symbol is not None:
            name, _, k = stress.exposure(line, price_of)
            if (j := column.get((name, k))) is not None:
                out.values[rows, j] += v[at[rows]]
    return p, out


@dataclass(frozen=True, slots=True)
class Forecast:
    """A period's VaR and ES by each of :data:`METHODS` (fractions of ``covered``)."""

    var: FloatArray
    es: FloatArray
    #: The losses of the filtered historical's scenarios.
    losses: FloatArray
    covered: float
    #: The window's first and last closes (rows of the grid) and its overlapping periods.
    first: int
    last: int
    periods: int


def _periods(
    x: FloatArray, w: FloatArray, h: int, m: Model
) -> tuple[FloatArray, FloatArray, FloatArray] | None:
    """(VaR, ES, the scenarios' losses) of ``h`` weekdays from the levels ``x`` of the window."""
    one = np.ones(1)
    made = (x[h:] / x[:-h] - 1) @ w
    variance = float(made.var())
    if variance <= 0:
        return None
    a = portfolio_risk.normal(one, np.array([made.mean()]), np.array([[variance]]), m.level)
    logs = portfolio_risk.scenarios(np.diff(np.log(x), axis=0), m.lam)
    path = np.vstack([np.zeros(len(w)), np.cumsum(logs, axis=0)])
    past = np.expm1(path[h:] - path[:-h]) @ w
    b = portfolio_risk.historical(one, past[:, None], m.level)
    return np.array([a.var, b.var]), np.array([a.es, b.es]), -past


class Walk:
    """The forecasts of ``ahead`` at the closes of ``p`` (module docstring)."""

    def __init__(self, p: Paths, held: Held, ahead: Ahead, m: Model, *, real: bool) -> None:
        self.p, self.held, self.m = p, held, m
        self.daily = ahead == "day"
        self.h, self.window, self.least = (
            (1, m.window, risk.MIN_PERIODS) if self.daily else PERIODS[ahead]
        )
        self.enters = p.own if real else p.start
        if self.daily:
            self.enters = np.where(p.typed, len(p.grid), self.enters)
        self.since = p.own if real and self.daily else p.start
        self._rows: dict[tuple[int, ...], IntArray] = {}

    def rows(self, live: Sequence[int]) -> IntArray:
        """The closes the columns ``live`` are read on, since the youngest's first."""
        key = tuple(live)
        if key not in self._rows:
            first = int(self.since[live].max())
            on = self.p.printed[first:, live].all(axis=1) if self.daily else slice(None)
            self._rows[key] = np.arange(first, len(self.p.grid))[on]
        return self._rows[key]

    def live(self, t: int) -> tuple[list[int], IntArray, int] | None:
        """(the columns measured at the close ``t``, their closes, the last of them by then): the
        youngest are left out while the window is too short. None: less than half is measured."""
        v, idle = self.held.values[t], self.held.riskless[t]
        live = [int(j) for j in np.flatnonzero(np.abs(v) > EMPTY) if self.enters[j] <= t]
        while live and idle + v[live].sum() >= stress.MIN_COVER * (idle + v.sum()):
            rows = self.rows(live)
            i = int(np.searchsorted(rows, t, side="right")) - 1
            if i >= self.least:
                return live, rows, i
            live.remove(max(live, key=lambda j: self.since[j]))
        return None

    def forecast(self, live: Sequence[int], rows: IntArray, i: int) -> Forecast | None:
        """From the closes ``rows[: i + 1]``; None: nothing moved."""
        t, used = rows[i], rows[max(0, i - self.window) : i + 1]
        v = self.held.values[t, live]
        covered = float(self.held.riskless[t] + v.sum())
        if covered <= EMPTY:
            return None
        w, x = v / covered, self.p.level[np.ix_(used, live)]
        if self.daily:
            m = self.m
            day = risk.estimates(w, x[1:] / x[:-1] - 1, m.level, m.estimator, m.lam)
            if day is None:
                return None
            a, b, losses = day
            got = np.array([a.var, b.var]), np.array([a.es, b.es]), losses
        else:
            got = _periods(x, w, self.h, self.m)
            if got is None:
                return None
        return Forecast(*got, covered, int(used[0]), int(used[-1]), len(got[2]))

    def last(self) -> tuple[list[int], Forecast] | None:
        """(the columns, the forecast) of the last close they were all read on."""
        found = self.live(len(self.p.grid) - 1)
        if found is None or (got := self.forecast(*found)) is None:
            return None
        return found[0], got


@dataclass(frozen=True, slots=True)
class Tested:
    method: Method
    periods: int
    broken: int
    expected: float
    #: p-values; NaN: not computed (no break, or none that could follow one).
    kupiec: float
    christoffersen: float
    z2: float
    z2_p: float
    #: On how many; and with enough of them, whether they come together and are deeper than the ES.
    verdict: Verdict
    together: bool
    deep: bool


@dataclass(frozen=True, slots=True)
class Walked:
    ahead: Ahead
    start: date
    end: date
    #: The share of the portfolio measured, and of that what a stand-in moved, on average.
    measured: float
    stood_in: float
    tested: tuple[Tested, ...]


def verdict(broken: int, expected: float, p: float) -> Verdict:
    if expected < MIN_EXPECTED:
        return "few"
    if p >= SIGNIFICANT:
        return "holds"
    return "low" if broken > expected else "high"


def tested_by(
    method: Method,
    loss: FloatArray,
    var: FloatArray,
    es: FloatArray,
    drawn: FloatArray,
    tail: float,
) -> Tested:
    """The three tests; ``drawn``: each simulated history's sum of the losses beyond its VaR over
    its ES."""
    hits, expected = loss > var, len(loss) * tail
    broken = int(hits.sum())
    many, apart = kupiec(broken, len(loss), tail), christoffersen(hits)
    z2 = acerbi_szekely(loss, var, es, tail) if (es > 0).all() else np.nan
    z2_p = float(np.mean(1 - drawn / expected <= z2)) if np.isfinite(z2) else np.nan
    said = verdict(broken, expected, many)
    enough = said != "few"
    after, before = hits[1:], hits[:-1]
    return Tested(
        method,
        len(loss),
        broken,
        expected,
        many,
        apart,
        z2,
        z2_p,
        said,
        # Its p is low also when a break makes the next one rarer: that is no fault.
        together=enough
        and apart < SIGNIFICANT
        and bool(after[before].mean() > after[~before].mean()),
        deep=enough and z2_p < SIGNIFICANT,
    )


#: A page's are six: three horizons of today's holdings, and of the portfolio as it was.
_KEPT = Kept[Walked | None](24)


def walk(p: Paths, held: Held, ahead: Ahead, m: Model, *, real: bool, begin: int) -> Walked | None:
    """The walk from the close ``begin`` on; None: no period could be tested. Kept until something
    it is computed from changes (DH2)."""
    return _KEPT.get(
        (p, held, ahead, m, real, begin),
        lambda: _walk(p, held, ahead, m, real=real, begin=begin),
    )


def _walk(p: Paths, held: Held, ahead: Ahead, m: Model, *, real: bool, begin: int) -> Walked | None:
    w = Walk(p, held, ahead, m, real=real)
    rng, n, tail = np.random.default_rng(0), len(p.grid), 1 - m.level
    z = NormalDist().inv_cdf(m.level)
    beyond = NormalDist().pdf(z) / tail  # the ES's deviations from the mean, as z is the VaR's
    deep = np.zeros((SIMULATIONS, len(METHODS)))
    losses: list[float] = []
    var: list[FloatArray] = []
    es: list[FloatArray] = []
    first = end = begin
    shares: list[tuple[float, float]] = []
    t = begin
    while t < n:
        found = w.live(t)
        if found is None or found[2] + w.h >= len(found[1]):
            t += 1  # too little measured, or no next close that they all traded
            continue
        live, rows, i = found
        if rows[i] != t:  # not a day they all traded
            t = int(rows[i + 1])
            continue
        if held.riskless[t] + held.values[t, live].sum() < stress.MIN_COVER * held.total[t]:
            t += 1  # what no column measures counts too
            continue
        e = int(rows[i + w.h])
        got = w.forecast(live, rows, i)
        if got is not None:
            v = held.values[t, live]
            losses.append(-float(v @ (p.level[e, live] / p.level[t, live] - 1)) / got.covered)
            var.append(got.var)
            es.append(got.es)
            first, end = t if len(losses) == 1 else first, e
            stood = float(v[p.own[live] > t].sum())
            shares.append((got.covered / held.total[t], stood / got.covered))
            sd = (got.es[0] - got.var[0]) / (beyond - z)
            drawn = np.column_stack(
                [
                    got.var[0] + sd * (rng.standard_normal(SIMULATIONS) - z),
                    got.losses[rng.integers(len(got.losses), size=SIMULATIONS)],
                ]
            )
            deep += np.where(drawn > got.var, drawn / got.es, 0.0)
        t = e
    if not losses:
        return None
    loss, v, s = np.array(losses), np.array(var), np.array(es)
    measured, stood_in = np.mean(shares, axis=0)
    return Walked(
        ahead,
        date.fromordinal(int(p.grid[first])),
        date.fromordinal(int(p.grid[end])),
        float(measured),
        float(stood_in),
        tuple(
            tested_by(method, loss, v[:, k], s[:, k], deep[:, k], tail)
            for k, method in enumerate(METHODS)
        ),
    )
