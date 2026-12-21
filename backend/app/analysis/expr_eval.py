r"""The expression language's meaning (NT3, ADR 0166): a parsed tree (``app.analysis.expr``) is
checked against fixed tables and compiled into numpy closures; no name is ever looked up anywhere
else (no Python names, attributes, imports or files).

**Values.** Every node is a series over the bars, :math:`x_t`. A *number* is a float; a *truth*
is :math:`1` (true), :math:`0` (false) or NaN (undecided), as LP9's three-valued rows. A NaN or an
infinity anywhere is NaN (undecided, never a made-up value); NaN propagates through arithmetic,
the functions and the comparisons, and Kleene's logic decides ``and``, ``or``, ``not``:
``a and b`` is :math:`0` when either is :math:`0`, :math:`1` when both are :math:`1`, else NaN;
``a or b`` is :math:`1` when either is :math:`1`, :math:`0` when both are :math:`0`, else NaN;
``not a`` is :math:`1 - a`. ``a == b`` is :math:`|a - b| \le 10^{-9}` (the rule engine's
``EQUAL``).

**Names.** ``open``, ``high``, ``low``, ``close``, ``volume`` and the sources ``hl2``, ``hlc3``,
``ohlc4``, ``hlcc4`` (``app.indicators.core.source``); ``hour``, ``minute`` (intraday bars only:
refused on daily and longer), ``weekday`` (Monday = 1) and ``month``, the ``calendar``
indicator's outputs on the symbol's exchange.

**Indicators.** Any registry indicator by its id, computed by the caller's resolver (the same
``IndicatorSource`` the chart's, the watchers' and the screener's values come from: one
implementation). Parameters by position (a number takes the next numeric parameter in the
registry's order, a text value the next choice, ``true``/``false`` the next switch, a source's
name the source) or by name; ``sma(20)`` is ``sma(close, 20)``. ``.name`` picks an output (one is
needed when there are several). Refused: an indicator reading the whole history (``UNBOUNDED``),
one confirmed bars later (``display_shift``), one anchored to a time, an intraday-only one on
daily bars, one reading other symbols' or daily bars (``with_peers``, ``with_daily``: the chart's
Expression indicator could not read them as a watcher does), one anchored to the regular open
(``regular_session``), and the Expression indicators.

**Functions**, with :math:`k \ge 0` and :math:`n \ge 1` whole numbers written in the text:

* ``lag(x, k)`` :math:`= x_{t-k}`; ``change(x, k)`` :math:`= x_t - x_{t-k}`;
  ``pct(x, k)`` :math:`= 100\,(x_t / x_{t-k} - 1)` (NaN when :math:`x_{t-k} = 0`), :math:`k \ge 1`;
* ``mean(x, n)`` :math:`= \frac1n \sum_{i<n} x_{t-i}`; ``std(x, n)`` the population standard
  deviation :math:`\sqrt{\frac1n \sum_{i<n} (x_{t-i} - \mu_t)^2}` (``TRADINGVIEW_RESEARCH.md §5``,
  two passes); ``zscore(x, n)`` :math:`= (x_t - \mu_t) / \sigma_t`, NaN when
  :math:`\sigma_t \le 10^{-12} |\mu_t|`;
* ``highest(x, n)`` / ``lowest(x, n)``: the window's maximum / minimum;
* ``slope(x, n)``, :math:`n \ge 2`: the least-squares slope per bar over the window,
  :math:`\sum_{j<n} (j - \bar j)\, x_{t-n+1+j} / S` with :math:`\bar j = \frac{n-1}2`,
  :math:`S = \sum_{j<n} (j - \bar j)^2`;
* ``abs``, ``log`` (NaN for :math:`x \le 0`), ``sqrt`` (NaN for :math:`x < 0`), ``min`` and
  ``max`` of 2 to 8 series, bar by bar;
* ``rising(x, n)`` :math:`= x_t > x_{t-n}` and ``falling(x, n)`` :math:`= x_t < x_{t-n}` (NT2's
  template "Moving averages lined up": the same bars);
* ``cross_above(a, b)`` :math:`= a_t > b_t \wedge a_{t-1} \le b_{t-1}`, ``cross_below`` the
  mirror (NaN when any of the four values is);
* ``days_to("holiday")`` / ``days_to("early_close")``: calendar days from the bar's day to the
  NYSE's next such day after it (its calendar is published in advance, so no lookahead; NaN for a
  symbol on another calendar or beyond the known days).

A window reading a NaN is NaN; the first values of a window are NaN (its warm-up).

**Look-back.** :math:`L` = the bars a value at :math:`t` reads, :math:`t` included: an indicator's
warm-up plus one; ``lag``-like functions add :math:`k`, windows :math:`n - 1`, crosses one; an
operator takes its operands' maximum. The window functions' arguments, summed along any path of
the tree, are at most ``MAX_WINDOW`` (the user's limit: 250 bars), so NT2's tail of twenty
look-backs stays exact for the windows; an indicator's own look-back is NT2's (its tail rule).
Bar :math:`t` reads bars :math:`\le t` only.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cache
from typing import Literal

import numpy as np

from app.analysis.conditions import EQUAL
from app.analysis.expr import (
    MAX_LENGTH,
    Binary,
    Bool,
    Call,
    ExpressionError,
    Logic,
    Name,
    Node,
    Num,
    Output,
    Saved,
    Str,
    Unary,
    parse,
    text_of,
)
from app.data.trading_calendar import NYSE_FROM, nyse_days_off, sessions
from app.errors import ChartLabError
from app.indicators import (
    catalog,  # read at call time: the Expression indicators are in it
    core,
)
from app.indicators.registry import IndicatorSpec, resolve_params
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, Interval

MAX_WINDOW = 250
MAX_ARGS = 8
#: Indicators whose last value reads the whole history (OBV's and A/D's running sums,
#: an anchored VWAP's start before the tail): no tail gives the chart's value (NT2,
#: ``app.analysis.watch``).
UNBOUNDED: frozenset[str] = frozenset({"obv", "accdist", "avwap"})
#: The Expression indicators: never inside an expression (no recursion).
OWN: frozenset[str] = frozenset({"expr", "expr_price"})

Kind = Literal["number", "bool"]
#: An indicator's outputs on the context's bars: ``(id, raw params) -> outputs``.
Resolver = Callable[[str, Mapping[str, object]], Mapping[str, FloatArray]]
PRICES = ("open", "high", "low", "close")
SOURCES = ("hl2", "hlc3", "ohlc4", "hlcc4")
TIMES = ("hour", "minute", "weekday", "month")
INTRADAY_TIMES = ("hour", "minute")
DAYS_TO = ("holiday", "early_close")
WINDOWS = ("mean", "std", "zscore", "highest", "lowest", "slope")
LAGS = ("lag", "change", "pct", "rising", "falling")
ELEMENTWISE = ("abs", "log", "sqrt")
FUNCTIONS = (*LAGS, *WINDOWS, *ELEMENTWISE, "min", "max", "cross_above", "cross_below", "days_to")
NAMES = (*PRICES, "volume", *SOURCES, *TIMES)


@dataclass(frozen=True, slots=True)
class Context:
    """What a compiled expression reads: the bars, the indicators on them, the symbol."""

    frame: BarFrame
    ind: Resolver
    #: The symbol's exchange calendar (``calendar_for``): ``days_to`` reads the NYSE's.
    calendar: str = "weekdays"


Run = Callable[[Context], FloatArray]


@dataclass(frozen=True, slots=True)
class Part:
    kind: Kind
    lookback: int  # bars read, the current one included
    window: int  # the window functions' arguments summed along the longest path
    price: bool  # its values are prices (shown in the symbol's tick)
    run: Run


@dataclass(frozen=True, slots=True)
class Compiled:
    """A checked expression: its canonical text, kind, look-back and its compiled series."""

    text: str
    kind: Kind
    lookback: int
    price: bool
    indicators: tuple[str, ...]
    #: Bars of history the chart loads before its first shown value: the inner indicators' own
    #: (``IndicatorSpec.total_lookback``, an EMA's long seed) plus the windows over them.
    history: int
    _run: Run

    def __call__(self, ctx: Context) -> FloatArray:
        with np.errstate(all="ignore"):
            return _clean(self._run(ctx))


def _clean(y: FloatArray) -> FloatArray:
    y = np.asarray(y, dtype=np.float64)
    if np.isfinite(y).all():
        return y
    y = y.copy()
    y[~np.isfinite(y)] = np.nan
    return y


def _truth(mask: np.ndarray, undecided: np.ndarray) -> FloatArray:
    out = mask.astype(np.float64)
    out[undecided] = np.nan
    return out


# ---------------------------------------------------------------------------------- the numerics


def lag(x: FloatArray, k: int) -> FloatArray:
    return core.lagged(core.as_float(x), k) if k else core.as_float(x)


def zscore(x: FloatArray, n: int) -> FloatArray:
    mu, sigma = core.sma(x, n), core.stdev(x, n)
    out = core.nan_like(x)
    ok = sigma > 1e-12 * np.abs(mu)
    np.divide(x - mu, sigma, out=out, where=ok)
    return out


def slope(x: FloatArray, n: int) -> FloatArray:
    j = np.arange(n, dtype=np.float64) - (n - 1) / 2.0
    return core.fir(x, j / float(np.sum(j * j)))


def compare(op: str, a: FloatArray, b: FloatArray) -> FloatArray:
    undecided = np.isnan(a) | np.isnan(b)
    match op:
        case "<":
            mask = a < b
        case "<=":
            mask = a <= b
        case ">":
            mask = a > b
        case ">=":
            mask = a >= b
        case "==":
            mask = np.abs(a - b) <= EQUAL
        case _:
            mask = ~(np.abs(a - b) <= EQUAL)
    return _truth(mask, undecided)


def kleene(op: str, xs: Sequence[FloatArray]) -> FloatArray:
    s = np.stack(xs)
    out = np.full(s.shape[1], np.nan)
    if op == "and":
        out[(s == 1).all(axis=0)] = 1.0
        out[(s == 0).any(axis=0)] = 0.0
    else:
        out[(s == 0).all(axis=0)] = 0.0
        out[(s == 1).any(axis=0)] = 1.0
    return out


def cross(a: FloatArray, b: FloatArray, above: bool) -> FloatArray:
    pa, pb = lag(a, 1), lag(b, 1)
    undecided = np.isnan(a) | np.isnan(b) | np.isnan(pa) | np.isnan(pb)
    mask = (a > b) & (pa <= pb) if above else (a < b) & (pa >= pb)
    return _truth(mask, undecided)


@cache
def _days_off(kind: str) -> np.ndarray:
    """The NYSE's ``kind`` days (day numbers since 1970), over its known calendar."""
    _, _, last = sessions("nyse")
    end = date.fromordinal(last + date(1970, 1, 1).toordinal())
    return np.array(
        [(d.day - date(1970, 1, 1)).days for d in nyse_days_off(NYSE_FROM, end) if d.kind == kind],
        dtype=np.int64,
    )


def days_to(frame: BarFrame, calendar: str, kind: str) -> FloatArray:
    out = np.full(len(frame), np.nan)
    if calendar != "nyse":
        return out
    days = frame.time // SECONDS_PER_DAY if frame.session is None else frame.session
    off = _days_off(kind)
    _, first, last = sessions("nyse")
    at = np.searchsorted(off, days, side="right")
    found = at < len(off)
    nxt = off[np.minimum(at, len(off) - 1)]
    known = found & (days >= first) & (days <= last)
    out[known] = (nxt[known] - days[known]).astype(np.float64)
    return out


# ---------------------------------------------------------------------------------- the compiler


def _fail(node: Node, message: str) -> ExpressionError:
    return ExpressionError(node.col, message)


def _whole(node: Node, what: str, lo: int, hi: int) -> int:
    if not isinstance(node, Num) or not node.value.is_integer():
        raise _fail(node, f"{what} must be a whole number written in the text ({lo} to {hi})")
    v = int(node.value)
    if not lo <= v <= hi:
        raise _fail(node, f"{what} must be {lo} to {hi}, got {v}")
    return v


class _Compiler:
    def __init__(self, interval: Interval) -> None:
        self.interval = interval
        self.indicators: list[str] = []
        self.history = 0

    def number(self, node: Node, what: str) -> Part:
        p = self.part(node)
        if p.kind != "number":
            raise _fail(node, f"{what} needs a number, not a true/false")
        return p

    def truth(self, node: Node, what: str) -> Part:
        p = self.part(node)
        if p.kind != "bool":
            raise _fail(node, f"{what} needs a true/false (a comparison), not a number")
        return p

    def part(self, node: Node) -> Part:  # noqa: PLR0911, PLR0912 - one branch a node kind
        match node:
            case Num(value=v):
                return Part("number", 1, 0, False, lambda c: np.full(len(c.frame), v))
            case Bool(value=v):
                return Part("bool", 1, 0, False, lambda c: np.full(len(c.frame), float(v)))
            case Str():
                raise _fail(node, "a text value goes only into an indicator's parameter or days_to")
            case Name(name=n):
                return self.name(node, n)
            case Output(base=base, name=output):
                return self.indicator(base, output)
            case Call(name=n) if n in OWN:
                raise _fail(node, "an Expression indicator cannot be used inside an expression")
            case Call(name=n) if n in FUNCTIONS:
                return self.function(node)
            case Call(name=n) if n in catalog.CATALOG:
                return self.indicator(node, None)
            case Call(name=n):
                raise _fail(
                    node,
                    f"unknown function {n!r}; functions: {', '.join(FUNCTIONS)}; or an "
                    "indicator id (the indicators' list)",
                )
            case Unary(op="not", x=x):
                p = self.truth(x, "not")
                return Part("bool", p.lookback, p.window, False, lambda c: 1.0 - p.run(c))
            case Unary(x=x):
                p = self.number(x, "'-'")
                return Part("number", p.lookback, p.window, False, lambda c: -p.run(c))
            case Logic(op=op, args=args):
                parts = [self.truth(a, f"'{op}'") for a in args]
                return Part(
                    "bool",
                    max(p.lookback for p in parts),
                    max(p.window for p in parts),
                    False,
                    lambda c: kleene(op, [p.run(c) for p in parts]),
                )
            case Binary(op=op, a=a, b=b):
                return self.binary(op, a, b)

    def binary(self, op: str, a: Node, b: Node) -> Part:
        pa, pb = self.number(a, f"'{op}'"), self.number(b, f"'{op}'")
        lookback, window = max(pa.lookback, pb.lookback), max(pa.window, pb.window)
        if op in ("<", "<=", ">", ">=", "==", "!="):
            return Part(
                "bool", lookback, window, False, lambda c: compare(op, pa.run(c), pb.run(c))
            )
        arith: dict[str, Callable[[FloatArray, FloatArray], FloatArray]] = {
            "+": np.add, "-": np.subtract, "*": np.multiply, "/": np.divide, "**": np.power,
        }  # fmt: skip
        f = arith[op]
        price = op in ("+", "-") and pa.price and pb.price
        return Part("number", lookback, window, price, lambda c: _clean(f(pa.run(c), pb.run(c))))

    def name(self, node: Node, n: str) -> Part:
        if n in PRICES or n in SOURCES:
            return Part("number", 1, 0, True, lambda c: core.source(c.frame, n))
        if n == "volume":
            return Part("number", 1, 0, False, lambda c: core.as_float(c.frame.volume))
        if n in TIMES:
            if n in INTRADAY_TIMES and not self.interval.is_intraday:
                raise _fail(node, f"{n} has no value on {self.interval} bars (intraday bars only)")
            return Part("number", 1, 0, False, lambda c: c.ind("calendar", {})[n])
        if n in FUNCTIONS or n in catalog.CATALOG:
            raise _fail(node, f"{n} needs parentheses, e.g. {n}(...)")
        raise _fail(node, f"unknown name {n!r}; names: {', '.join(NAMES)}")

    def function(self, node: Call) -> Part:
        f, args = node.name, node.args
        if node.kwargs:
            raise _fail(node, f"{f} takes its values by position")

        def arity(lo: int, hi: int) -> None:
            if not lo <= len(args) <= hi:
                want = str(lo) if lo == hi else f"{lo} to {hi}"
                raise _fail(node, f"{f} takes {want} values, got {len(args)}")

        if f == "days_to":
            arity(1, 1)
            which = args[0]
            if not isinstance(which, Str) or which.value not in DAYS_TO:
                raise _fail(which, 'days_to takes "holiday" or "early_close"')
            day = which.value
            return Part("number", 1, 0, False, lambda c: days_to(c.frame, c.calendar, day))
        if f in ELEMENTWISE:
            arity(1, 1)
            p = self.number(args[0], f)
            g = {"abs": np.abs, "log": np.log, "sqrt": np.sqrt}[f]
            return Part("number", p.lookback, p.window, p.price and f == "abs",
                        lambda c: _clean(g(p.run(c))))  # fmt: skip
        if f in ("min", "max"):
            arity(2, MAX_ARGS)
            parts = [self.number(a, f) for a in args]
            g2 = np.minimum if f == "min" else np.maximum
            return Part(
                "number",
                max(p.lookback for p in parts),
                max(p.window for p in parts),
                all(p.price for p in parts),
                lambda c: _reduce(g2, [p.run(c) for p in parts]),
            )
        if f in ("cross_above", "cross_below"):
            arity(2, 2)
            pa, pb = self.number(args[0], f), self.number(args[1], f)
            above = f == "cross_above"
            return self.windowed(
                node, max(pa.lookback, pb.lookback), max(pa.window, pb.window), 1, "bool",
                False, lambda c: cross(pa.run(c), pb.run(c), above),
            )  # fmt: skip
        arity(2, 2)
        if f in LAGS:
            lo = 0 if f == "lag" else 1
            k = _whole(args[1], f"{f}'s bars", lo, MAX_WINDOW)
            p = self.part(args[0]) if f == "lag" else self.number(args[0], f)
            lag_run: dict[str, Callable[[FloatArray], FloatArray]] = {
                "lag": lambda x: lag(x, k),
                "change": lambda x: x - lag(x, k),
                "pct": lambda x: core.pct_change(x, k),
                "rising": lambda x: compare(">", x, lag(x, k)),
                "falling": lambda x: compare("<", x, lag(x, k)),
            }
            then, inner = lag_run[f], p.run

            def run(c: Context) -> FloatArray:
                return then(inner(c))

            kind: Kind = "bool" if f in ("rising", "falling") else p.kind
            return self.windowed(node, p.lookback, p.window, k, kind, p.price and f == "lag", run)
        lo = 2 if f == "slope" else 1
        n = _whole(args[1], f"{f}'s length", lo, MAX_WINDOW)
        p = self.number(args[0], f)
        window_run: dict[str, Run] = {
            "mean": lambda c: core.sma(p.run(c), n),
            "std": lambda c: core.stdev(p.run(c), n),
            "zscore": lambda c: zscore(p.run(c), n),
            "highest": lambda c: core.highest(p.run(c), n),
            "lowest": lambda c: core.lowest(p.run(c), n),
            "slope": lambda c: slope(p.run(c), n),
        }
        price = p.price and f in ("mean", "highest", "lowest")
        return self.windowed(node, p.lookback, p.window, n - 1, "number", price, window_run[f])

    def windowed(
        self, node: Node, lookback: int, window: int, more: int, kind: Kind, price: bool, run: Run
    ) -> Part:
        if window + more > MAX_WINDOW:
            raise _fail(
                node,
                f"the windows add up to {window + more} bars here; at most {MAX_WINDOW} along "
                "any path",
            )
        return Part(kind, lookback + more, window + more, price, run)

    def indicator(self, node: Call, output: str | None) -> Part:
        spec = catalog.CATALOG.get(node.name)
        if spec is None:
            raise _fail(node, f"{node.name!r} is not an indicator id")
        refusal = _refused(spec, self.interval)
        if refusal is not None:
            raise _fail(node, refusal)
        raw = _bind(spec, node)
        try:
            params = resolve_params(spec, raw)
        except ChartLabError as e:
            raise _fail(node, f"{spec.id}: {e.detail}") from None
        names = [
            o.name
            for o in spec.outputs
            if o.readable and (o.requires is None or _on(params.get(o.requires)))
        ]
        if output is None:
            if len(names) == 1:
                output = names[0]
            elif spec.id in names:  # macd(...) is its MACD line
                output = spec.id
            else:
                raise _fail(
                    node, f"{spec.id} has several outputs: pick one, e.g. "
                    f"{spec.id}(...).{names[0]} ({', '.join(names)})",
                )  # fmt: skip
        elif output not in names:
            every = {o.name: o.readable for o in spec.outputs}
            why = (
                "does not exist"
                if output not in every
                else "is drawn left of its bar: a rule cannot read it"
                if not every[output]
                else "is off with these parameters"
            )
            raise _fail(node, f"{spec.id}'s output {output!r} {why} ({', '.join(names)})")
        out = output
        self.indicators.append(spec.id)
        self.history = max(self.history, spec.total_lookback(params))
        return Part(
            "number",
            spec.warmup(params) + 1,
            0,
            spec.overlay,
            lambda c: core.as_float(c.ind(spec.id, raw)[out]),
        )


def _on(switch: object) -> bool:
    """An output's ``requires`` parameter switches it on."""
    return switch is not False and switch != "none"


def _reduce(f: Callable[[FloatArray, FloatArray], FloatArray], xs: list[FloatArray]) -> FloatArray:
    out = xs[0]
    for x in xs[1:]:
        out = f(out, x)
    return out


def _refused(spec: IndicatorSpec, interval: Interval) -> str | None:  # noqa: PLR0911 - a reason each
    if spec.id in OWN:
        return f"{spec.name} cannot be used inside an expression"
    if spec.id in UNBOUNDED or any(p.type == "time" for p in spec.params):
        return f"{spec.name} reads the whole history: an expression cannot read it"
    if spec.display_shift(spec.defaults()) > 0:
        return f"{spec.name} is confirmed bars later: it has no value on the last bar"
    if spec.intraday_only and not interval.is_intraday:
        return f"{spec.name} has values on intraday bars only"
    if spec.with_peers is not None or spec.with_daily is not None:
        return f"{spec.name} reads other bars than the symbol's own: not inside an expression"
    if spec.regular_session:
        return f"{spec.name} is anchored to the regular open: not inside an expression"
    return None


def _bind(spec: IndicatorSpec, node: Call) -> dict[str, object]:  # noqa: PLR0912 - one per kind
    """The call's values by parameter name (module docstring)."""
    out: dict[str, object] = {}
    by_type: dict[str, list[str]] = {}
    for p in spec.params:
        kind = "number" if p.type in ("int", "float") else p.type
        by_type.setdefault(kind, []).append(p.name)

    def put(name: str, value: object, at: Node) -> None:
        if name in out:
            raise _fail(at, f"{spec.id}'s {name} is given twice")
        out[name] = value

    for a in node.args:
        match a:
            case Num(value=v):
                kind, value = "number", v
            case Str(value=v):
                kind, value = "enum", v
            case Bool(value=v):
                kind, value = "bool", v
            case Name(name=n) if n in PRICES or n in SOURCES:
                kind, value = "source", n
            case _:
                raise _fail(
                    a,
                    f"{spec.id}'s values are numbers, text values, true/false or a source "
                    f"({', '.join((*PRICES, *SOURCES))}); smooth an expression with mean or std",
                )
        free = [n for n in by_type.get(kind, []) if n not in out]
        if not free:
            raise _fail(a, f"{spec.id} takes no more {_KIND_WORDS[kind]} by position")
        put(free[0], value, a)
    params = {p.name: p for p in spec.params}
    for key, v in node.kwargs:
        if key not in params:
            raise _fail(node, f"{spec.id} has no parameter {key!r} ({', '.join(params)})")
        match v:
            case Num(value=x) | Str(value=x) | Bool(value=x):
                put(key, x, v)
            case Name(name=n) if params[key].type == "source":
                put(key, n, v)
            case _:
                raise _fail(v, f"{key} takes a number, a text value, true/false or a source")
    return out


_KIND_WORDS = {
    "number": "numbers",
    "enum": "text values",
    "bool": "true/false",
    "source": "sources",
}


def compile_expression(text: str, interval: Interval, saved: Saved | None = None) -> Compiled:
    """``text`` checked and compiled for ``interval``'s bars (module docstring); an
    ``ExpressionError`` names the column and what is allowed."""
    tree = parse(text, saved)
    written = text_of(tree)
    if "$" in text and len(written) > MAX_LENGTH:  # a rule stores the written-out text
        raise ExpressionError(
            1, f"too long with its saved expressions written out: at most {MAX_LENGTH} characters"
        )
    c = _Compiler(interval)
    p = c.part(tree)
    return Compiled(
        written,
        p.kind,
        p.lookback,
        p.price,
        tuple(dict.fromkeys(c.indicators)),
        max(p.lookback, c.history + p.window),
        p.run,
    )


#: The key of an expression's series among a row's operands (fields have no "=").
PREFIX = "="


class Values(Mapping[str, FloatArray]):
    """The screener's fields (or a watcher's price) and the expressions, each computed when first
    read (``=<text>``)."""

    def __init__(
        self, base: Mapping[str, FloatArray], expressions: Mapping[str, Compiled], ctx: Context
    ) -> None:
        self._base = base
        self._expressions = expressions
        self._ctx = ctx
        self._cache: dict[str, FloatArray] = {}

    def __getitem__(self, key: str) -> FloatArray:
        if not key.startswith(PREFIX):
            return self._base[key]
        if key not in self._cache:
            self._cache[key] = self._expressions[key[len(PREFIX) :]](self._ctx)
        return self._cache[key]

    def __iter__(self) -> Iterator[str]:
        yield from self._base
        yield from (PREFIX + k for k in self._expressions)

    def __len__(self) -> int:
        return len(self._base) + len(self._expressions)
