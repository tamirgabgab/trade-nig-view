r"""What a crisis would do to today's real portfolio, in shekels (RM5, ADR 0229).

**One path a holding.** Every weekday has a growth factor :math:`g_t = P_t / P_{t-1}` of the
holding's dividend-adjusted close in its own currency, the last close carried over a holiday.
Before the holding's first bar (or its last hole of more than :data:`MAX_GAP` days) the factor is
its **stand-in's**: the user's, else the first of ``suggestions`` with prices then,

* ``asis``: the stand-in's own factor, in the holding's currency (times the dollar's for a shekel
  fund of an index in dollars);
* ``hedged``: the same with no dollar in it;
* ``beta``: :math:`1 + \beta (g - 1)`, :math:`\beta` the holding's on the stand-in over the months
  they share (:data:`MIN_ROWS` at least).

In shekels a day is :math:`g_t (1 + k (x_t - 1))`, :math:`x` the dollar's factor (the Bank of
Israel's rate) and :math:`k` the share of it the holding carries, as in ``app.ledger.risk``.

**An episode** holds today's shekels :math:`v_j` untouched through the window:
:math:`V_t = c + \sum_j v_j H_{j,t}`, :math:`H` the product of the factors since its first day and
:math:`c` the shekel cash (no interest). The change is :math:`V_T / V_0 - 1`; the deepest fall is
:math:`\min_t V_t / \max_{s \le t} V_s - 1`. No sale, deposit or tax. A holding with no price then,
nor a stand-in's, is left out; with less than :data:`MIN_COVER` of the securities measured the
episode is not computed.

**A shock** is of SPY in dollars, of the dollar, or of both, over a month. With :math:`F` the
shocked factors at :math:`s`, a holding's month in its own currency is

.. math:: E[r \mid r_F = s] = \mu + \Sigma_{\cdot F} \Sigma_{FF}^{-1} (s - \mu_F),

and the dollar's the same way when only SPY is shocked; the switch off, the other factor is in
:math:`F` at 0. The moments are of the overlapping months (:data:`MONTH` weekdays) of the last
:data:`YEARS` years. **Months, not days:** Tel Aviv closes before New York opens, so a day's
returns there miss most of New York's and a daily beta is far too low. The second estimate is by
the months of SPY's worst fifth alone; it is given when SPY is shocked down.

**Hedging.** With :math:`P` the portfolio's month in shekels and :math:`e` the share of it that
carries the dollar's move, hedging a share :math:`h` of the dollars leaves :math:`P - h e x`, whose
variance is least at :math:`h^* = \operatorname{Cov}(P, x) / (e \operatorname{Var}(x))`. The
dollar's share of the variance is :math:`e \operatorname{Cov}(P, x) / \operatorname{Var}(P)`; both
can be below 0, when the dollar rises as the portfolio falls. The hedge's cost is not counted.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

import numpy as np

from app.indicators.residual_mr import MARKET, benchmark_of
from app.ledger.allocation import Position
from app.ledger.book import Currency
from app.ledger.performance import EMPTY, FloatArray, PriceOf, Prices
from app.ledger.risk import USD_CASH
from app.models.symbols import SymbolInfo
from app.planner.crises import CRISES
from app.planner.deposits import add_months

How = Literal["asis", "hedged", "beta"]
#: Weekdays in a month and in a year of the grid.
MONTH, YEAR = 21, 261
YEARS = 20
#: The fewest overlapping months a relation is read from: two years.
MIN_ROWS = 2 * YEAR
#: A hole of more days than this in a history: what is before it is not used. Tel Aviv's autumn
#: holidays take 8.
MAX_GAP = 14
MIN_COVER = 0.5
WORST = 0.2
TA125 = "^TA125.TA"


@dataclass(frozen=True, slots=True)
class StandIn:
    symbol: str
    how: How


_TA125 = StandIn(TA125, "asis")
_SP500 = StandIn(MARKET, "asis")
#: The index a fund tracks, for the funds of the universe and the usual S&P 500 and Nasdaq-100 ones.
TRACKS: dict[str, StandIn] = {
    "KSM-F74.TA": _TA125,
    "HRL-F2.TA": _TA125,
    "TCH-F1.TA": StandIn("TA35.TA", "asis"),
    **dict.fromkeys(["TCH-F76.TA", "MTF-F23.TA", "HRL-F25.TA", "IBI-F65.TA"], _SP500),
    "MTF-F52.TA": StandIn(MARKET, "hedged"),
    **dict.fromkeys(["VOO", "IVV"], _SP500),
    "QQQM": StandIn("QQQ", "asis"),
}
#: The crises a portfolio of securities can go through: not the dwelling prices' fall.
EPISODES = tuple(c for c in CRISES if c.id != "il-1997")


def suggestions(symbol: str, info: SymbolInfo | None, currency: Currency) -> list[StandIn]:
    """What stands for ``symbol`` before it had prices, best first: the index it tracks, a US
    share's sector ETF, the TA-125 at its beta for a shekel security, SPY at its beta."""
    etf = None if info is None else benchmark_of(info)
    found = [
        TRACKS.get(symbol),
        None if etf is None else StandIn(etf, "asis"),
        StandIn(TA125, "beta") if currency == "ILS" else None,
        StandIn(MARKET, "beta"),
    ]
    return [s for s in found if s is not None and s.symbol != symbol]


@dataclass(frozen=True, slots=True)
class Part:
    """Whose prices a holding's path takes from ``first`` to ``last``; ``how`` None: its own."""

    symbol: str
    how: How | None
    beta: float | None
    first: date
    last: date


@dataclass(frozen=True, slots=True)
class Column:
    """A holding (a symbol held directly and through a basket is two), or the dollar cash."""

    name: str
    value: float
    #: The factor of each weekday in its own currency; NaN before its path starts.
    growth: FloatArray
    #: The share of the dollar's move its shekel return adds to ``growth``.
    k: float
    #: The share of the dollar's move in it, its own price's included: what a hedge takes out.
    dollars: float
    parts: tuple[Part, ...] = ()

    @property
    def cash(self) -> bool:
        return self.name == USD_CASH


@dataclass(slots=True)
class Portfolio:
    #: The weekdays, as ordinals.
    grid: np.ndarray
    dollar: FloatArray
    spy: FloatArray | None
    riskless: float
    columns: list[Column]
    #: (name, shekels, why) of what has no path at all.
    excluded: list[tuple[str, float, str]] = field(default_factory=list[tuple[str, float, str]])


def _factors(prices: Prices | None, grid: np.ndarray, *, old: bool = False) -> FloatArray | None:
    """The growth factor of each weekday, NaN up to the first usable bar; None: no daily prices up
    to the grid's end (``old``: the last one is carried however old)."""
    if prices is None:
        return None
    good = np.isfinite(prices.adj) & (prices.adj > 0)
    days, closes = prices.days[good], prices.adj[good]
    if not len(days) or (grid[-1] - days[-1] > MAX_GAP and not old):
        return None
    holes = np.flatnonzero(np.diff(days) > MAX_GAP)
    if len(holes):
        days, closes = days[holes[-1] + 1 :], closes[holes[-1] + 1 :]
    at = np.searchsorted(days, grid, side="right") - 1
    level = np.where(at >= 0, closes[np.maximum(at, 0)], np.nan)
    out = np.full(len(grid), np.nan)
    out[1:] = level[1:] / level[:-1]
    return out if np.isfinite(out).any() else None


def month(growth: FloatArray) -> FloatArray:
    """The return of the :data:`MONTH` weekdays ending each day; NaN while one has no factor (they
    are missing only at the start)."""
    known = np.isfinite(growth)
    total = np.cumsum(np.log(np.where(known, growth, 1.0)))
    out = np.full(len(growth), np.nan)
    out[MONTH:] = np.exp(total[MONTH:] - total[:-MONTH]) - 1
    out[MONTH:][~known[1 : len(growth) - MONTH + 1]] = np.nan
    return out[-YEARS * YEAR :]


def expected(y: FloatArray, factors: FloatArray, at: Sequence[float]) -> float:
    """:math:`E[y \\mid F = s]` by the moments of the rows (the module docstring)."""
    centred = factors - factors.mean(axis=0)
    slopes = np.linalg.lstsq(centred, y - y.mean(), rcond=None)[0]
    return float(y.mean() + slopes @ (np.asarray(at) - factors.mean(axis=0)))


def _beta(own: FloatArray | None, other: FloatArray) -> float | None:
    if own is None:
        return None
    y, x = month(own), month(other)
    both = np.isfinite(y) & np.isfinite(x)
    if both.sum() < MIN_ROWS or np.ptp(x[both]) == 0:
        return None
    x, y = x[both] - x[both].mean(), y[both]
    return float(x @ y / (x @ x))


class _Paths:
    """Each symbol's path, built once."""

    def __init__(
        self,
        grid: np.ndarray,
        price_of: PriceOf,
        dollar: FloatArray,
        chain_of: Callable[[str, Currency], Sequence[StandIn]],
    ) -> None:
        self.grid, self.price_of, self.dollar, self.chain_of = grid, price_of, dollar, chain_of
        self.seen: dict[str, FloatArray | None] = {}

    def factors(self, symbol: str) -> FloatArray | None:
        if symbol not in self.seen:
            self.seen[symbol] = _factors(self.price_of(symbol), self.grid)
        return self.seen[symbol]

    def _part(self, symbol: str, how: How | None, beta: float | None, on: np.ndarray) -> Part:
        first, last = (date.fromordinal(int(self.grid[i])) for i in np.flatnonzero(on)[[0, -1]])
        return Part(symbol, how, beta, first, last)

    def of(self, symbol: str, currency: Currency) -> tuple[FloatArray, tuple[Part, ...], bool]:
        """(the factors, whose they are, latest first, and whether a shekel security is a fund of
        an index in dollars, so its price has the dollar's move in it)."""
        own = self.factors(symbol)
        out = np.full(len(self.grid), np.nan) if own is None else own.copy()
        parts = [] if own is None else [self._part(symbol, None, None, np.isfinite(own))]
        fund: bool | None = None  # as the first stand-in that is not at its beta says
        for s in self.chain_of(symbol, currency):
            other = self.price_of(s.symbol)
            factors = self.factors(s.symbol)
            if other is None or factors is None:
                continue
            if fund is None and s.how != "beta":
                fund = s.how == "asis" and currency == "ILS" and other.currency == "USD"
            beta = None
            if s.how == "beta":
                beta = _beta(own, factors)
                if beta is None:
                    continue
                factors = np.maximum(1 + beta * (factors - 1), 0.01)
            elif s.how == "asis" and other.currency != currency:
                factors = factors * self.dollar if currency == "ILS" else factors / self.dollar
            fill = np.isnan(out) & np.isfinite(factors)
            if fill.any():
                out[fill] = factors[fill]
                parts.append(self._part(s.symbol, s.how, beta, fill))
        return out, tuple(parts), bool(fund)


def portfolio(
    lines: Sequence[Position],
    price_of: PriceOf,
    fx: Prices | None,
    chain_of: Callable[[str, Currency], Sequence[StandIn]],
    end: date,
) -> Portfolio:
    """Today's positions with their paths up to ``end``, or to SPY's last bar when it is older (the
    app was offline); ``fx`` the Bank of Israel's rate as prices (None: none, so what carries the
    dollar is left out); ``chain_of`` a symbol's stand-ins, best first."""
    market = price_of(MARKET)
    if market is not None and len(market.days):
        end = min(end, date.fromordinal(int(market.days[-1])))
    every = np.arange((EPISODES[0].start - timedelta(7)).toordinal(), end.toordinal() + 1)
    grid = every[every % 7 % 6 != 0]  # Monday is ordinal 1: 0 and 6 are the weekend
    rate = _factors(fx, grid, old=True)
    dollar = np.full(len(grid), np.nan) if rate is None else rate
    paths = _Paths(grid, price_of, dollar, chain_of)
    out = Portfolio(grid, dollar, paths.factors(MARKET), 0.0, [])
    values: dict[tuple[str, Currency, float], float] = {}
    for p in lines:
        if abs(p.value) <= EMPTY:
            continue
        if p.cash and p.currency == "ILS":
            out.riskless += p.value
            continue
        if p.symbol is None and not p.cash:
            out.excluded.append((p.groups["holding"][0][0], p.value, "A fund with no basket"))
            continue
        # A basket's member carries what its fund does not hedge.
        held = p.cash or p.tradable
        k = float(p.currency == "USD") if held else dict(p.groups["currency"]).get("USD", 0.0)
        key = (p.symbol or USD_CASH, p.currency, k)
        values[key] = values.get(key, 0.0) + p.value
    for (name, currency, k), value in values.items():
        if k > 0 and rate is None:
            out.excluded.append((name, value, "No dollar rate"))
            continue
        if name == USD_CASH:
            out.columns.append(
                Column(name, value, np.where(np.isfinite(dollar), 1.0, np.nan), k, k)
            )
            continue
        growth, parts, fund = paths.of(name, currency)
        if not parts:
            out.excluded.append((name, value, "No daily prices and no stand-in: choose one"))
            continue
        out.columns.append(Column(name, value, growth, k, 1.0 if fund else k, parts))
    return out


# Episodes


@dataclass(frozen=True, slots=True)
class Line:
    name: str
    value: float
    change: float
    #: Whose prices stood for it in the window (none: its own).
    stand_ins: tuple[Part, ...] = ()


@dataclass(frozen=True, slots=True)
class Played:
    """The fractions are of ``covered``, the shekels measured."""

    covered: float
    change: float
    low: float
    low_day: date
    #: The shekels that leaned on a stand-in.
    stood_in: float
    lines: list[Line]
    #: Held today, with no price then.
    missing: list[str]


def bounds(start: date, months: int) -> tuple[date, date]:
    """A crisis's closes: the last before its first month and the last of its last month."""
    return start - timedelta(1), add_months(start, months) - timedelta(1)


def _merged(lines: Sequence[Line]) -> list[Line]:
    """A line a name (a symbol held directly and through a basket), the largest loss first."""
    by: dict[str, Line] = {}
    for x in lines:
        a = by.get(x.name, Line(x.name, 0.0, 0.0))
        v = a.value + x.value
        by[x.name] = Line(x.name, v, (a.value * a.change + x.value * x.change) / v, x.stand_ins)
    return sorted(by.values(), key=lambda x: (x.value * x.change, x.name))


def _covers(p: Portfolio, c: Column, i: int) -> bool:
    """Whether ``c`` has a shekel factor from the weekday after ``i`` on."""
    return bool(np.isfinite(c.growth[i + 1]) and (c.k == 0 or np.isfinite(p.dollar[i + 1])))


def _share(p: Portfolio, i: int) -> float:
    """The part of the securities with a path from ``i`` on (1 with dollar cash alone)."""
    held = [c for c in p.columns if not c.cash]
    total = sum(c.value for c in held)
    if total <= EMPTY:
        return float(any(_covers(p, c, i) for c in p.columns))
    return sum(c.value for c in held if _covers(p, c, i)) / total


def starts(p: Portfolio) -> date | None:
    """The first day from which an episode can be computed."""
    lo, hi = 0, len(p.grid) - 2
    if _share(p, hi) < MIN_COVER:
        return None
    while lo < hi - 1:  # a path never ends once started, so the share only grows
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if _share(p, mid) >= MIN_COVER else (mid, hi)
    return date.fromordinal(int(p.grid[lo if _share(p, lo) >= MIN_COVER else hi]))


def play(p: Portfolio, start: date, end: date) -> Played | None:
    """Today's positions from the close of ``start`` to the close of ``end`` (module docstring);
    None: too little of them has prices."""
    i, j = (int(np.searchsorted(p.grid, d.toordinal(), side="right")) - 1 for d in (start, end))
    if i < 0 or j <= i or _share(p, i) < MIN_COVER:
        return None
    path = np.full(j - i + 1, p.riskless)
    lines: list[Line] = []
    missing: list[str] = []
    stood = 0.0
    for c in p.columns:
        if not _covers(p, c, i):
            missing.append(c.name)
            continue
        day = slice(i + 1, j + 1)
        growth = c.growth[day] if c.k == 0 else c.growth[day] * (1 + c.k * (p.dollar[day] - 1))
        held = c.value * np.concatenate([[1.0], np.cumprod(growth)])
        path += held
        used = tuple(
            x for x in c.parts if x.how and x.last.toordinal() > p.grid[i] and x.first <= end
        )
        stood += c.value if used else 0.0
        lines.append(Line(c.name, c.value, float(held[-1] / c.value) - 1, used))
    if path[0] <= EMPTY:
        return None
    fall = path / np.maximum.accumulate(path) - 1
    at = int(np.argmin(fall))
    return Played(
        covered=float(path[0]),
        change=float(path[-1] / path[0]) - 1,
        low=float(fall[at]),
        low_day=date.fromordinal(int(p.grid[i + at])),
        stood_in=stood,
        lines=_merged(lines),
        missing=missing,
    )


# Shocks


@dataclass(frozen=True, slots=True)
class Shocked:
    """A month in which the factors move ``spy`` and ``dollar`` (one not shocked: as it follows the
    other, or 0)."""

    covered: float
    spy: float
    dollar: float
    change: float
    lines: list[Line]


def _measured(p: Portfolio) -> tuple[list[tuple[Column, FloatArray]], list[str]]:
    """The columns with enough months, each with its months in its own currency; the others."""
    got = [(c, month(c.growth)) for c in p.columns]
    ok = [(c, y) for c, y in got if np.isfinite(y).sum() >= MIN_ROWS]
    names = {id(c) for c, _ in ok}
    return ok, [c.name for c in p.columns if id(c) not in names]


def shock(
    p: Portfolio, spy: float | None, dollar: float | None, *, together: bool, worst: bool = False
) -> Shocked | None:
    """A month with SPY at ``spy`` and the dollar at ``dollar`` (None: not shocked; module
    docstring); ``worst``: by SPY's worst fifth of the months alone. None: nothing to shock, or no
    history to read it from."""
    if (spy is None and dollar is None) or p.spy is None:
        return None
    f = np.column_stack([month(p.spy), month(p.dollar)])
    typed = [spy, dollar]
    on = [m for m, s in enumerate(typed) if s is not None or not together]
    at = [typed[m] or 0.0 for m in on]

    def of(y: FloatArray) -> float | None:
        rows = np.isfinite(y) & np.isfinite(f).all(axis=1)
        if rows.sum() < MIN_ROWS:
            return None
        if worst:
            rows &= f[:, 0] <= np.quantile(f[rows, 0], WORST)
        return expected(y[rows], f[np.ix_(rows, on)], at)

    moved = [s if m in on else of(f[:, m]) for m, s in enumerate((spy or 0.0, dollar or 0.0))]
    if moved[0] is None or moved[1] is None:
        return None
    lines: list[Line] = []
    for c, y in _measured(p)[0]:
        own = 0.0 if c.cash else of(y)
        if own is not None:
            lines.append(Line(c.name, c.value, (1 + own) * (1 + c.k * moved[1]) - 1))
    covered = p.riskless + sum(x.value for x in lines)
    if covered <= EMPTY or not lines:
        return None
    change = sum(x.value * x.change for x in lines) / covered
    return Shocked(covered, moved[0], moved[1], change, _merged(lines))


# Hedging


@dataclass(frozen=True, slots=True)
class Hedge:
    """The yearly volatility in shekels with none of the dollars hedged, all, and the share
    ``best`` (0 to 1) that makes it least; ``ratio`` is that share before it is cut to 0 to 1."""

    name: str
    value: float
    dollars: float
    none: float
    full: float
    ratio: float
    best: float
    least: float
    dollar_share: float


def _hedge(name: str, value: float, dollars: float, r: FloatArray, x: FloatArray) -> Hedge | None:
    cov = np.cov(r, x, bias=True)
    if dollars <= 0 or cov[1, 1] <= 0 or cov[0, 0] <= 0:
        return None

    def vol(h: float) -> float:
        v = cov[0, 0] - 2 * h * dollars * cov[0, 1] + (h * dollars) ** 2 * cov[1, 1]
        return float(np.sqrt(max(v, 0.0) * YEAR / MONTH))

    ratio = float(cov[0, 1] / (dollars * cov[1, 1]))
    best = min(max(ratio, 0.0), 1.0)
    share = float(dollars * cov[0, 1] / cov[0, 0])
    return Hedge(name, value, dollars, vol(0), vol(1), ratio, best, vol(best), share)


def hedges(p: Portfolio) -> tuple[Hedge | None, list[Hedge], int]:
    """(the whole portfolio's, each security's that carries the dollar, the months they are read
    from)."""
    kept, _ = _measured(p)
    x = month(p.dollar)
    if not kept:
        return None, [], 0
    rows = np.isfinite(x) & np.isfinite(np.column_stack([y for _, y in kept])).all(axis=1)
    if rows.sum() < MIN_ROWS:
        return None, [], 0
    # (shekels, shekels times the month, shekels carrying the dollar) of each name.
    by: dict[str, tuple[float, FloatArray, float]] = {}
    for c, y in kept:
        r = (1 + y[rows]) * (1 + c.k * x[rows]) - 1
        v, total, d = by.get(c.name, (0.0, np.zeros(int(rows.sum())), 0.0))
        by[c.name] = (v + c.value, total + c.value * r, d + c.value * c.dollars)
    covered = p.riskless + sum(v for v, _, _ in by.values())
    if covered <= EMPTY:
        return None, [], 0
    whole = _hedge(
        "",
        covered,
        sum(d for _, _, d in by.values()) / covered,
        np.sum([t for _, t, _ in by.values()], axis=0) / covered,
        x[rows],
    )
    each = [
        h
        for name, (v, t, d) in by.items()
        if name != USD_CASH and (h := _hedge(name, v, d / v, t / v, x[rows])) is not None
    ]
    return whole, sorted(each, key=lambda h: (-h.value, h.name)), int(rows.sum())


def chains(
    saved: Mapping[str, StandIn], info_of: Callable[[str], SymbolInfo | None]
) -> Callable[[str, Currency], list[StandIn]]:
    """Each symbol's stand-ins: the user's first, then the suggestions."""

    def of(symbol: str, currency: Currency) -> list[StandIn]:
        mine = saved.get(symbol)
        rest = suggestions(symbol, info_of(symbol), currency)
        return rest if mine is None else [mine, *(s for s in rest if s != mine)]

    return of
