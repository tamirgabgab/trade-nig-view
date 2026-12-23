r"""The real portfolio's risk and its warnings (XY15, ADR 0194).

**The weights** (the user's answer 15), in shekels: every position of the allocation
(``app.ledger.allocation``) on the last day. A security's shekel return each day is
:math:`(1 + r_s)(1 + k\,r_X) - 1`, with :math:`r_s` its dividend-adjusted close's return in its own
currency, :math:`r_X` the dollar's (the Bank of Israel's rate) and :math:`k` the share of the
dollar's move it carries: 1 for a dollar security, 0 for a shekel one, :math:`1 - h` for a fund's
foreign member hedged :math:`h`. Dollar cash returns :math:`r_X`; shekel cash is riskless (its
weight counts, with no column). A holding with no bars, one whose bars ended over
``performance.MAX_GAP`` days before the newest one's (its last common year is not today's), one
with only prices the user typed (they are days or weeks apart, and their moves no day's), a fund
with no basket, or a history too short for the window is left out and listed; the weights are its
share of what is covered.

**VaR and ES** are QB2's (``app.analysis.portfolio_risk``) at the level of Settings > Portfolio,
a day ahead: the Normal one with the window's mean and the covariance of Settings > Quant's
estimator (the hybrid's volatilities need highs and lows, which a portfolio's shekel days have
not: here it is Ledoit-Wolf's), and the filtered historical simulation (EWMA with Settings >
Quant's :math:`\lambda`).
The returns are on the days every column has (``covariance.grid``): a symbol whose history would
leave fewer than :data:`MIN_PERIODS` of them is left out, the one cutting the most days first. A
symbol held directly and through a basket is two columns; their components are added for the
table.

**Warnings** (answer 13): the largest holding, currency and sector (not Cash, not Unclassified)
against their thresholds; the largest component VaR (Normal) as a share of the VaR; and the five
largest holdings together. Each is shown with its number, crossed or not; the ones that speak are
``app.ledger.guard``'s (RM4).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

import numpy as np
from numpy.typing import NDArray

from app.analysis import covariance, portfolio_risk
from app.analysis.covariance import Estimator
from app.ledger.allocation import CASH, UNCLASSIFIED, Dimension, Position, group_values
from app.ledger.performance import EMPTY, MAX_GAP, FloatArray, PriceOf, Prices
from app.models.settings import GuardRule

#: Fewer common daily returns than this and the youngest symbol is left out.
MIN_PERIODS = 60
USD_CASH = "USD cash"
TOP_N = 5  # the "five largest together" warning


@dataclass(frozen=True, slots=True)
class RiskLine:
    """A holding's (or the dollar cash's) weight and its part of each VaR (fractions of the
    covered value)."""

    name: str
    value: float
    weight: float
    normal: float
    historical: float


@dataclass(slots=True)
class PortfolioRisk:
    level: float
    covered: float
    riskless: float
    periods: int = 0
    start: date | None = None
    end: date | None = None
    var_normal: float | None = None
    es_normal: float | None = None
    var_historical: float | None = None
    es_historical: float | None = None
    lines: list[RiskLine] = field(default_factory=list[RiskLine])
    #: (name, shekels, why) of what is left out.
    excluded: list[tuple[str, float, str]] = field(default_factory=list[tuple[str, float, str]])
    note: str | None = None


def _k(p: Position, prices: Prices) -> float:
    """The share of the dollar's move in ``p``'s shekel return (module docstring)."""
    if p.tradable:  # held directly: its bars' currency
        return 1.0 if prices.currency == "USD" else 0.0
    return dict(p.groups["currency"]).get("USD", 0.0)


Key = tuple[str | None, float]  # (a symbol, or None for the dollar cash; its k)


def _exposures(
    lines: Sequence[Position], price_of: PriceOf, fx: Prices | None
) -> tuple[float, dict[Key, float], list[tuple[str, float, str]]]:
    """(shekel cash, each column's shekels, what is left out)."""
    riskless = 0.0
    columns: dict[Key, float] = defaultdict(float)
    excluded: list[tuple[str, float, str]] = []
    held = [q for p in lines if p.symbol is not None and (q := price_of(p.symbol)) is not None]
    newest = max((int(q.days[-1]) for q in held if len(q.days) and not q.typed), default=0)
    for p in lines:
        if abs(p.value) <= EMPTY:
            continue
        if p.symbol is None and p.cash:
            if p.currency == "ILS":
                riskless += p.value
            elif fx is None:
                excluded.append((USD_CASH, p.value, "No dollar rate"))
            else:
                columns[(None, 1.0)] += p.value
            continue
        prices = None if p.symbol is None else price_of(p.symbol)
        name = p.symbol or p.groups["holding"][0][0]
        if prices is None:
            excluded.append((name, p.value, "No bars"))
            continue
        if prices.typed:
            excluded.append((name, p.value, "Typed prices: no day's move is known"))
            continue
        if newest - int(prices.days[-1]) > MAX_GAP:
            last = date.fromordinal(int(prices.days[-1]))
            excluded.append((name, p.value, f"No prices since {last}"))
            continue
        k = _k(p, prices)
        if k > 0 and fx is None:
            excluded.append((name, p.value, "No dollar rate"))
            continue
        columns[(p.symbol, k)] += p.value
    return riskless, columns, excluded


def _returns(
    keys: list[Key],
    columns: Mapping[Key, float],
    price_of: PriceOf,
    fx: Prices | None,
    window: int,
    excluded: list[tuple[str, float, str]],
) -> tuple[FloatArray, NDArray[np.int64]]:
    """The columns' shekel returns on their common days (the last ``window``) and those days;
    while fewer than :data:`MIN_PERIODS` remain, the symbol whose removal leaves the most is
    dropped from ``keys`` (the youngest on a tie)."""

    def common(symbols: list[str]) -> tuple[FloatArray, NDArray[np.int64], bool] | None:
        series = [p for s in symbols if (p := price_of(s)) is not None]
        days, values = [p.days for p in series], [p.adj for p in series]
        dollar = fx is not None and any(k > 0 for _, k in keys)
        if fx is not None and dollar:
            days.append(fx.days)
            values.append(fx.close)
        if not days:
            return None
        periods, prices = covariance.grid(days, values, "daily")
        r = covariance.simple_returns(prices)
        ok = np.isfinite(r).all(axis=1)
        return r[ok][-window:], periods[1:][ok][-window:], dollar

    while True:
        symbols = sorted({s for s, _ in keys if s is not None})
        got = common(symbols)
        if got is None:
            return np.zeros((0, len(keys))), np.zeros(0, dtype=np.int64)
        r, ends, dollar = got
        if len(r) >= MIN_PERIODS or not symbols:
            at = {s: j for j, s in enumerate(symbols)}
            rx = r[:, -1] if dollar else None
            return np.column_stack([_column(r, at, rx, s, k) for s, k in keys]), ends
        first = {s: int(p.days[0]) for s in symbols if (p := price_of(s)) is not None}
        left = {
            s: len(g[1]) if (g := common([o for o in symbols if o != s])) else 0 for s in symbols
        }
        worst = max(symbols, key=lambda s: (left[s], first.get(s, 0), s))
        for key in [k for k in keys if k[0] == worst]:
            excluded.append((worst, columns[key], "History too short for the window"))
            keys.remove(key)
        if not keys:
            return np.zeros((0, 0)), np.zeros(0, dtype=np.int64)


def estimates(
    w: FloatArray, r: FloatArray, level: float, estimator: Estimator, lam: float
) -> tuple[portfolio_risk.Risk, portfolio_risk.Risk, FloatArray] | None:
    """The Normal's and the filtered historical's VaR and ES of the weights ``w`` on the daily
    returns ``r``, and the losses of the latter's scenarios; None: nothing moved."""
    cov = covariance.estimate(r, estimator, lam).cov
    if not float(w @ cov @ w) > 0:
        return None
    past = portfolio_risk.scenarios(r, lam)
    normal = portfolio_risk.normal(w, r.mean(axis=0), cov, level)
    return normal, portfolio_risk.historical(w, past, level), -(past @ w)


def risk(
    lines: Sequence[Position],
    price_of: PriceOf,
    fx: Prices | None,
    level: float,
    window: int,
    estimator: Estimator,
    lam: float,
) -> PortfolioRisk:
    """VaR and ES of today's positions (module docstring); ``fx`` the Bank of Israel's rate as
    prices (None: none, so dollar exposures are left out)."""
    riskless, columns, excluded = _exposures(lines, price_of, fx)
    out = PortfolioRisk(level, riskless, riskless, excluded=excluded)
    keys = list(columns)
    matrix, ends = _returns(keys, columns, price_of, fx, window, excluded) if keys else (None, None)
    out.covered = riskless + sum(columns[k] for k in keys)
    if matrix is None or ends is None or not keys:
        out.note = None if riskless > EMPTY else "Nothing with bars to measure"
        return out
    if len(matrix) < MIN_PERIODS:
        out.note = f"Too few common daily returns: {len(matrix)}"
        return out
    w = np.array([columns[k] / out.covered for k in keys])
    out.periods = len(matrix)
    out.start, out.end = date.fromordinal(int(ends[0])), date.fromordinal(int(ends[-1]))
    got = estimates(w, matrix, level, estimator, lam)
    if got is None:
        out.note = "No move in the window"
        return out
    normal, hist, _ = got
    out.var_normal, out.es_normal = normal.var, normal.es
    out.var_historical, out.es_historical = hist.var, hist.es
    by_name: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for j, key in enumerate(keys):
        row = by_name[key[0] or USD_CASH]
        row[0] += columns[key]
        row[1] += float(w[j])
        row[2] += float(normal.component[j])
        row[3] += float(hist.component[j])
    out.lines = sorted(
        (RiskLine(n, v, wt, cn, ch) for n, (v, wt, cn, ch) in by_name.items()),
        key=lambda r: (-r.normal, r.name),
    )
    return out


def _column(
    returns: FloatArray, at: Mapping[str, int], rx: FloatArray | None, symbol: str | None, k: float
) -> FloatArray:
    if symbol is None:
        assert rx is not None  # noqa: S101 - dollar cash is a column only with a rate
        return rx
    r = returns[:, at[symbol]]
    return r if k == 0 or rx is None else (1 + r) * (1 + k * rx) - 1


@dataclass(frozen=True, slots=True)
class Check:
    """A warning rule: its largest item and number against the threshold (fractions), and every
    item above it."""

    rule: GuardRule
    name: str | None
    value: float | None
    threshold: float
    over: list[str]

    @property
    def fired(self) -> bool:
        return self.value is not None and self.value > self.threshold


def shares(
    lines: Sequence[Position], dimension: Dimension, skip: Collection[str] = ()
) -> dict[str, float]:
    """Each group's share of all the ``lines``, but the groups in ``skip`` (empty: nothing held)."""
    total = sum(p.value for p in lines)
    if abs(total) <= EMPTY:
        return {}
    return {n: v / total for n, v in group_values(lines, dimension).items() if n not in skip}


def top(holdings: Mapping[str, float]) -> list[str]:
    """The :data:`TOP_N` largest, by name."""
    return sorted(holdings, key=lambda n: -holdings[n])[:TOP_N]


def weights(
    lines: Sequence[Position], r: PortfolioRisk
) -> dict[GuardRule, dict[str, float] | None]:
    """Each warning's number for every item (the five largest: one, by their names); None: it
    cannot be computed (no VaR)."""
    holdings = shares(lines, "holding", {CASH})
    five = top(holdings)
    var = r.var_normal
    return {
        "holding": holdings,
        "currency": shares(lines, "currency"),
        "sector": shares(lines, "sector", {CASH, UNCLASSIFIED}),
        "var_share": None if var is None or var <= 0 else {x.name: x.normal / var for x in r.lines},
        "top5": {", ".join(five): sum(holdings[n] for n in five)} if five else {},
    }


def check(rule: GuardRule, values: Mapping[str, float] | None, limit: float) -> Check:
    """A rule's largest item against its ``limit``, and every item above it."""
    if not values:
        return Check(rule, None, None, limit, [])
    name = max(values, key=lambda n: (values[n], n))
    return Check(rule, name, values[name], limit, sorted(n for n, v in values.items() if v > limit))
