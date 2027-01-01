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

**Time and sequence** (LK6, ADR 0215), of a truth :math:`c`, :math:`n` whole:

* ``within(c, n)``: true at least once in the last :math:`n` bars, :math:`t` included: Kleene's
  ``or`` of :math:`c_t, \dots, c_{t-n+1}`, so one true decides it and an undecided bar (a bar
  before the first one too) leaves it undecided otherwise;
* ``count(c, n)`` :math:`= \sum_{i<n} c_{t-i}`, NaN when any of them is undecided;
* ``bars_since(c, n)``, :math:`n = 100` when left out: the smallest :math:`i < n` with
  :math:`c_{t-i}` true (0: now); NaN when there is none, or when a bar after it is undecided.
  Compared with a written number :math:`k`, ``none`` is still known to be at least :math:`n`
  bars: ``bars_since(c, 100) > 50`` is true then and ``bars_since(c, 100) < 10`` false, and only a
  :math:`k` beyond :math:`n` is undecided;
* ``a then b within n`` :math:`= b_t \wedge \bigvee_{i=1}^{n} a_{t-i}` (Kleene's): :math:`b`
  now, and :math:`a` 1 to :math:`n` bars before it, never on the same bar; ``within m to n`` (LK11)
  starts at :math:`i = m`, and ``while g`` asks that :math:`g` held on every bar from
  :math:`a`'s to :math:`b`'s, both included:
  :math:`b_t \wedge \bigvee_{i=m}^{n} (a_{t-i} \wedge g_{t-i} \wedge \dots \wedge g_t)`;
* ``if(c, a, b)``: :math:`a_t` where :math:`c_t` is true, :math:`b_t` where it is false, NaN
  where it is undecided (two numbers or two truths; the side not taken may be undecided);
* ``percentile_rank(x, n)`` :math:`= \frac{100}{n} \#\{1 \le i \le n : x_{t-i} \le x_t\}`
  (Pine's ``ta.percentrank``: the :math:`n` values before, not the current one), NaN when any of
  the :math:`n + 1` values is;
* ``sign(x)``: 1, 0 or -1; ``clip(x, lo, hi)`` :math:`= \min(\max(x, lo), hi)`, NaN when
  :math:`lo > hi`.

**Gates and hysteresis** (LK7, ADR 0217), of truths :math:`c_1, \dots, c_m` (2 to 20 of them):

* ``at_least(k, c1, ..., cm)``, :math:`1 \le k \le m`: at least :math:`k` of them true. Kleene's:
  true once :math:`k` are true, false once the true and the undecided together are fewer, else
  undecided (``at_least(1, ...)`` is ``or``, ``at_least(m, ...)`` is ``and``);
* ``score(c1, w1, ..., cm, wm)`` :math:`= \sum_i w_i c_i` with written weights :math:`w_i`
  (negative ones allowed), to 9 decimals so that :math:`0.7 + 0.1` is :math:`0.8`; NaN when any
  :math:`c_i` is undecided. Compared by ``<``, ``<=``, ``>`` or ``>=`` with a written number it is
  still decided when the sum cannot cross that number whatever the undecided ones turn out to be:
  when its least and its largest value compare alike;
* ``schmitt(x, on, off, n)``, :math:`n = 100` when left out, ``on`` and ``off`` two different
  written numbers: a Schmitt trigger. With ``on < off`` it turns true below ``on`` and false above
  ``off`` (with ``on > off``, true above ``on`` and false below ``off``), and in between it keeps
  what it was: its value is that of the last bar outside the band, one of the :math:`n` bars up to
  :math:`t`. NaN when none of them was outside, or when a bar since is NaN;
* ``held(c, n)``: true on each of the last :math:`n` bars, :math:`t` included: Kleene's ``and`` of
  :math:`c_t, \dots, c_{t-n+1}` (one false decides it).

**Memory** (LK11, ADR 0230). An *event* of a truth :math:`c` is its last true bar
:math:`e \le t`, one of the :math:`n` bars up to :math:`t` (:math:`n = 100` when left out). When
none of them is true, or an undecided one is nearer, there is none and the first four are NaN:

* ``value_when(c, x, n)`` :math:`= x_e`, of a number or a truth (a D flip-flop with an enable);
* ``highest_since(c, x, n)`` :math:`= \max(x_e, \dots, x_t)`, ``lowest_since`` the minimum;
* ``count_since(c, r, n)``: with :math:`e` the event of :math:`r`, on how many bars after it
  :math:`c` is true, :math:`\sum_{e < i \le t} c_i` (0 on the event's own bar); NaN when one of them
  is undecided;
* ``toggle(c, r, n)``: that count is odd (a T flip-flop reset by :math:`r`);
* ``latch(s, r, n, both)``: true once :math:`s` is, until :math:`r` is. Its value is that of the
  last of the :math:`n` bars on which :math:`s` or :math:`r` is true. On a bar where both are,
  ``both`` decides: ``"reset"`` (false, when left out), ``"set"`` (true) or ``"toggle"`` (the state
  before it turns over, a JK flip-flop: the value is that of the last bar with one of them alone,
  turned once for each bar with both since). NaN with no such bar, or when the two do not decide a
  bar after it;
* ``rose(c)`` :math:`= c_t \wedge \neg c_{t-1}`, ``fell(c)`` :math:`= \neg c_t \wedge c_{t-1}`
  (Kleene's).

A window reading a NaN is NaN; the first values of a window are NaN (its warm-up).

**Look-back.** :math:`L` = the bars a value at :math:`t` reads, :math:`t` included: an indicator's
warm-up plus one; ``lag``-like functions add :math:`k`, windows and memories :math:`n - 1`, crosses
and edges one, ``percentile_rank`` and the first side and the guard of ``then`` :math:`n`; an
operator takes its operands' maximum. The window functions' arguments, summed along any path of
the tree, are at most ``MAX_WINDOW`` (the user's limit: 250 bars), so NT2's tail of twenty
look-backs stays exact for the windows; an indicator's own look-back is NT2's (its tail rule).
Bar :math:`t` reads bars :math:`\le t` only.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from functools import cache
from typing import Literal

import numpy as np

from app.analysis.conditions import EQUAL
from app.analysis.expr import (
    COMPARISONS,
    MAX_LENGTH,
    MAX_WEIGHT,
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
    Then,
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
from app.indicators.hv_percentile import percent_rank
from app.indicators.registry import IndicatorSpec, resolve_params
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, Interval

MAX_WINDOW = 250
MAX_ARGS = 8
#: How far back ``bars_since(c)``, ``schmitt(x, on, off)`` and the memories look when no length is
#: written.
BARS_SINCE = 100
#: The conditions of one gate, at most.
MAX_GATE = 20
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
ELEMENTWISE = ("abs", "log", "sqrt", "sign")
#: The outputs that are a flag or a label: no price, whatever their indicator is drawn on.
FLAGS = frozenset({
    "chandelier.direction", "keltner.squeeze", "regime.regime", "rotation.quadrant",
    "squeeze.state",
})  # fmt: skip
#: A comparison read from its other side.
MIRROR = {"<": ">", "<=": ">=", ">": "<", ">=": "<="}
#: Time and sequence (LK6).
SEQUENCE = ("within", "count", "bars_since", "if", "percentile_rank", "clip", "held")
#: Gates and hysteresis (LK7).
GATES = ("at_least", "score", "schmitt")
#: What a latch does on a bar with both its set and its reset; the first when left out.
BOTH = ("reset", "set", "toggle")
#: Memory (LK11).
MEMORY = (
    "latch",
    "toggle",
    "value_when",
    "highest_since",
    "lowest_since",
    "count_since",
    "rose",
    "fell",
)
FUNCTIONS = (
    *LAGS,
    *WINDOWS,
    *ELEMENTWISE,
    "min",
    "max",
    "cross_above",
    "cross_below",
    "days_to",
    *SEQUENCE,
    *GATES,
    *MEMORY,
)
NAMES = (*PRICES, "volume", *SOURCES, *TIMES)
#: An empty pin of a drawing being edited (LK13): the kind it takes, and a number to tell it from
#: the others (``_truth2``). Only a draft's ``Probes`` read one. To every other reader it is an
#: unknown name, so nothing that is saved or checked can be unfinished.
HOLES: dict[str, Kind] = {"_number": "number", "_truth": "bool"}


@dataclass(frozen=True, slots=True)
class Context:
    """What a compiled expression reads: the bars, the indicators on them, the symbol."""

    frame: BarFrame
    ind: Resolver
    #: The symbol's exchange calendar (``calendar_for``): ``days_to`` reads the NYSE's.
    calendar: str = "weekdays"
    #: What a state machine remembers (LK14), by name; its conditions alone read it.
    remembered: Mapping[str, FloatArray] = field(default_factory=dict[str, FloatArray])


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
    #: The state machine's values it reads (``@level``), without the ``@``.
    remembered: tuple[str, ...] = ()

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


def _recent(mask: np.ndarray, n: int) -> np.ndarray:
    """How many of the last ``n`` bars, the current one included, are in ``mask``."""
    total = np.cumsum(mask, dtype=np.int64)
    out = total.copy()
    out[n:] -= total[:-n]
    return out


def count(c: FloatArray, n: int) -> FloatArray:
    out = _recent(c == 1, n).astype(np.float64)
    out[_recent(np.isnan(c), n) > 0] = np.nan
    out[: n - 1] = np.nan
    return out


def within(c: FloatArray, n: int) -> FloatArray:
    undecided = _recent(np.isnan(c), n) > 0
    undecided[: n - 1] = True  # the bars before the first are not known
    met = _recent(c == 1, n) > 0
    return _truth(met, undecided & ~met)


def _last(mask: np.ndarray) -> np.ndarray:
    """The last bar up to each one that is in ``mask`` (-1: none)."""
    return np.maximum.accumulate(np.where(mask, np.arange(len(mask)), -1))


def _event(c: FloatArray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """The last bar where ``c`` is true, and whether it is known: one of the ``n`` up to t, and no
    undecided bar nearer."""
    last = _last(c != 0)
    return last, (last >= 0) & (np.arange(len(c)) - last < n) & (c[last] == 1)


def bars_since(c: FloatArray, n: int) -> FloatArray:
    last, known = _event(c, n)
    return np.where(known, np.arange(len(c)) - last, np.nan)


def since(op: str, c: FloatArray, n: int, k: float) -> FloatArray:
    """``bars_since(c, n) op k``: no true bar in the last ``n``, all of them decided, is at least
    ``n`` bars, which decides it unless ``k`` is further."""
    out = compare(op, bars_since(c, n), np.full(len(c), k))
    if n > k or (n == k and op in ("<", ">=")):
        out[count(c, n) == 0] = float(op in (">", ">=", "!="))
    return out


def held(c: FloatArray, n: int) -> FloatArray:
    return 1.0 - within(1.0 - c, n)


def score(cs: Sequence[FloatArray], weights: Sequence[float]) -> FloatArray:
    return np.round(np.asarray(weights) @ np.stack(cs), 9)


def reaches(op: str, cs: Sequence[FloatArray], weights: Sequence[float], k: float) -> FloatArray:
    """``score(...) op k``, decided when the score's least and largest value compare alike (an
    equality: when they are one value)."""
    s, w = np.stack(cs), np.asarray(weights)
    unknown = np.isnan(s).astype(np.float64)
    known = w @ np.nan_to_num(s)
    low = np.round(known + np.minimum(w, 0) @ unknown, 9)
    high = np.round(known + np.maximum(w, 0) @ unknown, 9)
    at = np.full(len(known), k)
    out = compare(op, low, at)
    alike = low == high if op in ("==", "!=") else out == compare(op, high, at)
    return np.where(alike, out, np.nan)


def at_least(k: int, cs: Sequence[FloatArray]) -> FloatArray:
    return reaches(">=", cs, [1.0] * len(cs), k)


def schmitt(x: FloatArray, on: float, off: float, n: int) -> FloatArray:
    lit, dark = (x < on, x > off) if on < off else (x > on, x < off)
    # The last bar outside the band; an undecided bar hides the ones before it.
    last = _last(lit | dark | np.isnan(x))
    return _truth(lit[last], (last < 0) | (np.arange(len(x)) - last >= n) | np.isnan(x[last]))


def value_when(c: FloatArray, x: FloatArray, n: int) -> FloatArray:
    last, known = _event(c, n)
    return np.where(known, x[last], np.nan)


def extreme_since(
    c: FloatArray, x: FloatArray, n: int, f: Callable[[FloatArray, FloatArray], FloatArray]
) -> FloatArray:
    """``f`` (``np.maximum`` or ``np.minimum``) of ``x`` from ``c``'s last event to t: two spans of
    :math:`2^j` bars cover each stretch, so it takes :math:`\\log_2 n` passes over the bars."""
    last, known = _event(c, n)
    bars = np.arange(len(c)) - last + 1
    out = core.nan_like(x)
    best, span = x, 1  # the extreme of the ``span`` bars up to each one
    while span <= n:
        t = np.flatnonzero(known & (bars >= span) & (bars < 2 * span))
        out[t] = f(best[t], best[last[t] + span - 1])
        wider = best.copy()
        wider[span:] = f(best[span:], best[:-span])
        best, span = wider, 2 * span
    return out


def count_since(c: FloatArray, r: FloatArray, n: int) -> FloatArray:
    last, known = _event(r, n)
    met, unknown = np.cumsum(c == 1), np.cumsum(np.isnan(c))
    return np.where(known & (unknown == unknown[last]), met - met[last], np.nan)


def toggle(c: FloatArray, r: FloatArray, n: int) -> FloatArray:
    return count_since(c, r, n) % 2


def latch(on: FloatArray, off: FloatArray, n: int, both: str = BOTH[0]) -> FloatArray:
    if both == "set":
        return 1.0 - latch(off, on, n)
    turns = (on == 1) & (off == 1) & (both == "toggle")
    says = np.where(off == 0, on, np.where((off == 1) & ((both == "reset") | (on == 0)), 0, np.nan))
    # The last bar that says something; one that may have (an undecided input) hides those before.
    last = _last(~turns & ((on != 0) | (off != 0)))
    turned = np.cumsum(turns)
    state = np.where((turned - turned[last]) % 2 == 1, 1 - says[last], says[last])
    return np.where((last >= 0) & (np.arange(len(on)) - last < n), state, np.nan)


def edge(c: FloatArray, up: bool) -> FloatArray:
    return kleene("and", [c, 1.0 - lag(c, 1)] if up else [1.0 - c, lag(c, 1)])


def then(
    a: FloatArray, b: FloatArray, n: int, least: int = 1, guard: FloatArray | None = None
) -> FloatArray:
    if guard is None:
        return kleene("and", [b, within(lag(a, least), n - least + 1)])
    # The ``n`` bars before the first one are not known.
    a, g = (np.concatenate([np.full(n, np.nan), x]) for x in (a, guard))
    t = np.arange(n, len(a))
    # The nearest ``a`` asks the least of the guard, so it decides: how many bars ago it is true
    # (may be true), and how many the guard has held (may have held).
    met = t - _last(a == 1)[t - least] < np.minimum(n + 1, t - _last(g != 1)[t])
    never = t - _last(a != 0)[t - least] >= np.minimum(n + 1, t - _last(g == 0)[t])
    return kleene("and", [b, _truth(met, ~met & ~never)])


def choose(c: FloatArray, a: FloatArray, b: FloatArray) -> FloatArray:
    return np.where(c == 1, a, np.where(c == 0, b, np.nan))


def clip(x: FloatArray, lo: FloatArray, hi: FloatArray) -> FloatArray:
    return np.where(lo > hi, np.nan, np.minimum(np.maximum(x, lo), hi))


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
    def __init__(self, interval: Interval, remembered: Mapping[str, bool] | None = None) -> None:
        self.interval = interval
        self.remembered = remembered or {}  # a state machine's names; whether each is a price
        self.read: list[str] = []  # those of them that are read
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
                raise _fail(
                    node, "a text value goes only into an indicator's parameter, days_to or latch"
                )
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
            case Then():
                return self.sequenced(node)
            case Binary(op=op, a=a, b=b):
                return self.binary(op, a, b)

    def sequenced(self, node: Then) -> Part:
        pa, pb = self.truth(node.a, "'then'"), self.truth(node.b, "'then'")
        pg = None if node.guard is None else self.truth(node.guard, "'while'")
        n = _whole(node.n, "within's bars", 1, MAX_WINDOW)
        least = 1 if node.least is None else _whole(node.least, "within's first number", 1, n)
        back = [pa] if pg is None else [pa, pg]  # read up to ``n`` bars before ``b``
        first = self.windowed(
            node, max(p.lookback for p in back), max(p.window for p in back), n,
            "bool", False, pa.run,
        )  # fmt: skip
        return Part(
            "bool",
            max(first.lookback, pb.lookback),
            max(first.window, pb.window),
            False,
            lambda c: then(pa.run(c), pb.run(c), n, least, None if pg is None else pg.run(c)),
        )

    def binary(self, op: str, a: Node, b: Node) -> Part:
        pa, pb = self.number(a, f"'{op}'"), self.number(b, f"'{op}'")
        lookback, window = max(pa.lookback, pb.lookback), max(pa.window, pb.window)
        if op in COMPARISONS:
            run: Run = lambda c: compare(op, pa.run(c), pb.run(c))  # noqa: E731 - one of three
            if isinstance(a, Call) and isinstance(b, Num):
                run = self.against(a, op, b.value) or run
            elif isinstance(b, Call) and isinstance(a, Num):
                run = self.against(b, MIRROR.get(op, op), a.value) or run
            return Part("bool", lookback, window, False, run)
        arith: dict[str, Callable[[FloatArray, FloatArray], FloatArray]] = {
            "+": np.add, "-": np.subtract, "*": np.multiply, "/": np.divide, "**": np.power,
        }  # fmt: skip
        f = arith[op]
        price = op in ("+", "-") and pa.price and pb.price
        return Part("number", lookback, window, price, lambda c: _clean(f(pa.run(c), pb.run(c))))

    def against(self, node: Call, op: str, k: float) -> Run | None:
        """``node op k`` for the two functions whose comparison with a number may be decided where
        their own value is not (module docstring)."""
        if node.name == "bars_since":
            c, n = self.truth(node.args[0], node.name), self.bars(node)
            return lambda x: since(op, c.run(x), n, k)
        if node.name == "score":
            parts, weights = self.weighted(node)
            return lambda x: reaches(op, [p.run(x) for p in parts], weights, k)
        return None

    def weighted(self, node: Call) -> tuple[list[Part], list[float]]:
        """``score``'s conditions and their weights."""
        weights: list[float] = []
        for w in node.args[1::2]:
            if not isinstance(w, Num) or abs(w.value) > MAX_WEIGHT:
                raise _fail(
                    w, "score's weight must be a number written in the text, at most "
                    f"{MAX_WEIGHT:g} in size: score(condition, weight, ...)",
                )  # fmt: skip
            weights.append(w.value)
        return [self.truth(c, "score") for c in node.args[::2]], weights

    def name(self, node: Node, n: str) -> Part:
        if n in PRICES or n in SOURCES:
            return Part("number", 1, 0, True, lambda c: core.source(c.frame, n))
        if n == "volume":
            return Part("number", 1, 0, False, lambda c: core.as_float(c.frame.volume))
        if n in TIMES:
            if n in INTRADAY_TIMES and not self.interval.is_intraday:
                raise _fail(node, f"{n} has no value on {self.interval} bars (intraday bars only)")
            self.indicators.append("calendar")
            return Part("number", 1, 0, False, lambda c: c.ind("calendar", {})[n])
        if n.startswith("@"):
            if n[1:] not in self.remembered:
                known = ", ".join(f"@{k}" for k in self.remembered)
                raise _fail(
                    node,
                    f"{n} is not remembered here; remembered: {known}"
                    if known
                    else f"{n}: only a state machine's own conditions read a remembered value",
                )
            self.read.append(n[1:])
            return Part(
                "number", 1, 0, self.remembered[n[1:]], lambda c: core.as_float(c.remembered[n[1:]])
            )
        if n in FUNCTIONS or n in catalog.CATALOG:
            raise _fail(node, f"{n} needs parentheses, e.g. {n}(...)")
        raise _fail(node, f"unknown name {n!r}; names: {', '.join(NAMES)}")

    def function(self, node: Call) -> Part:  # noqa: PLR0911 - one return a kind of function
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
            g = {"abs": np.abs, "log": np.log, "sqrt": np.sqrt, "sign": np.sign}[f]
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
        if f in SEQUENCE:
            return self.sequence(node, arity)
        if f in GATES:
            return self.gate(node, arity)
        if f in MEMORY:
            return self.memory(node, arity)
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

    def sequence(self, node: Call, arity: Callable[[int, int], None]) -> Part:
        """LK6's functions of time and sequence."""
        f, args = node.name, node.args
        if f == "if":
            arity(3, 3)
            pc, pa, pb = self.truth(args[0], f), self.part(args[1]), self.part(args[2])
            if pa.kind != pb.kind:
                raise _fail(args[2], "if's two values must both be numbers or both true/false")
            return Part(
                pa.kind,
                max(pc.lookback, pa.lookback, pb.lookback),
                max(pc.window, pa.window, pb.window),
                pa.price and pb.price,
                lambda c: choose(pc.run(c), pa.run(c), pb.run(c)),
            )
        if f == "clip":
            arity(3, 3)
            px, plo, phi = (self.number(a, f) for a in args)
            _, lo, hi = args
            if isinstance(lo, Num) and isinstance(hi, Num) and lo.value > hi.value:
                raise _fail(lo, "clip's lowest value is above its highest")
            return Part(
                "number",
                max(px.lookback, plo.lookback, phi.lookback),
                max(px.window, plo.window, phi.window),
                px.price and plo.price and phi.price,
                lambda c: clip(px.run(c), plo.run(c), phi.run(c)),
            )
        arity(1 if f == "bars_since" else 2, 2)
        n = self.bars(node)
        if f == "percentile_rank":
            p = self.number(args[0], f)
            return self.windowed(
                node, p.lookback, p.window, n, "number", False, lambda c: percent_rank(p.run(c), n)
            )
        pc = self.truth(args[0], f)
        event = {"within": within, "count": count, "bars_since": bars_since, "held": held}[f]
        kind: Kind = "bool" if f in ("within", "held") else "number"
        return self.windowed(
            node, pc.lookback, pc.window, n - 1, kind, False, lambda c: event(pc.run(c), n)
        )

    def gate(self, node: Call, arity: Callable[[int, int], None]) -> Part:
        """LK7's gates and its Schmitt trigger."""
        f, args = node.name, node.args
        if f == "schmitt":
            arity(3, 4)
            p, n = self.number(args[0], f), self.bars(node, 3)
            on, off = args[1], args[2]
            if not isinstance(on, Num) or not isinstance(off, Num):
                at = off if isinstance(on, Num) else on
                raise _fail(at, "schmitt's on and off must be numbers written in the text")
            if on.value == off.value:
                raise _fail(off, "schmitt's on and off must differ: the band is between them")
            return self.windowed(
                node, p.lookback, p.window, n - 1, "bool", False,
                lambda c: schmitt(p.run(c), on.value, off.value, n),
            )  # fmt: skip
        if f == "score":
            arity(4, 2 * MAX_GATE)
            if len(args) % 2:
                raise _fail(node, "score takes pairs: score(condition, weight, ...)")
            parts, weights = self.weighted(node)
            run: Run = lambda c: score([p.run(c) for p in parts], weights)  # noqa: E731
        else:
            arity(3, MAX_GATE + 1)
            k = _whole(args[0], "at_least's first value", 1, len(args) - 1)
            parts = [self.truth(a, f) for a in args[1:]]
            run = lambda c: at_least(k, [p.run(c) for p in parts])  # noqa: E731
        return Part(
            "number" if f == "score" else "bool",
            max(p.lookback for p in parts),
            max(p.window for p in parts),
            False,
            run,
        )

    def memory(self, node: Call, arity: Callable[[int, int], None]) -> Part:
        """LK11's memories."""
        f = node.name
        if f in ("rose", "fell"):
            arity(1, 1)
            p = self.truth(node.args[0], f)
            return self.windowed(
                node, p.lookback, p.window, 1, "bool", False, lambda c: edge(p.run(c), f == "rose")
            )
        arity(2, 4 if f == "latch" else 3)
        first, second, *rest = node.args
        both = BOTH[0]
        if f == "latch" and rest and (isinstance(rest[-1], Str) or rest[1:]):
            word = rest.pop()
            if not isinstance(word, Str) or word.value not in BOTH:
                options = ", ".join(f'"{b}"' for b in BOTH)
                raise _fail(word, f"latch's last value says who wins on one bar: {options}")
            both = word.value
        n = _whole(rest[0], f"{f}'s bars", 1, MAX_WINDOW) if rest else BARS_SINCE
        events: dict[str, Callable[[FloatArray, FloatArray, int], FloatArray]] = {
            "latch": lambda a, b, n: latch(a, b, n, both),
            "toggle": toggle,
            "value_when": value_when,
            "highest_since": lambda a, b, n: extreme_since(a, b, n, np.maximum),
            "lowest_since": lambda a, b, n: extreme_since(a, b, n, np.minimum),
            "count_since": count_since,
        }
        pc = self.truth(first, f)
        if f == "value_when":
            px = self.part(second)
        else:
            px = (self.number if f in ("highest_since", "lowest_since") else self.truth)(second, f)
        return self.windowed(
            node, max(pc.lookback, px.lookback), max(pc.window, px.window), n - 1,
            "number" if f == "count_since" else px.kind, px.price,
            lambda c: events[f](pc.run(c), px.run(c), n),
        )  # fmt: skip

    def bars(self, node: Call, at: int = 1) -> int:
        """The bars a function of time reads: its value number ``at``, 100 when left out."""
        length = node.args[at:]
        return _whole(length[0], f"{node.name}'s bars", 1, MAX_WINDOW) if length else BARS_SINCE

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
        refusal = refused(spec, self.interval)
        if refusal is not None:
            raise _fail(node, refusal)
        raw = bind(spec, node)
        try:
            params = resolve_params(spec, raw)
        except ChartLabError as e:
            raise _fail(node, f"{spec.id}: {e.detail}") from None
        names = readable(spec, params)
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
            spec.overlay and f"{spec.id}.{out}" not in FLAGS,
            lambda c: core.as_float(c.ind(spec.id, raw)[out]),
        )


def hole(node: Node) -> Kind | None:
    """What an empty pin takes (None: ``node`` is not one)."""
    return HOLES.get(node.name.rstrip("0123456789")) if isinstance(node, Name) else None


def readable(spec: IndicatorSpec, params: Mapping[str, object]) -> list[str]:
    """The outputs an expression can read with these parameters."""
    return [
        o.name
        for o in spec.outputs
        if o.readable and (o.requires is None or switched_on(params.get(o.requires)))
    ]


def switched_on(switch: object) -> bool:
    """An output's ``requires`` parameter switches it on."""
    return switch is not False and switch != "none"


def _reduce(f: Callable[[FloatArray, FloatArray], FloatArray], xs: list[FloatArray]) -> FloatArray:
    out = xs[0]
    for x in xs[1:]:
        out = f(out, x)
    return out


def refused(spec: IndicatorSpec, interval: Interval) -> str | None:  # noqa: PLR0911 - a reason each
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


def bind(spec: IndicatorSpec, node: Call) -> dict[str, object]:  # noqa: PLR0912 - one per kind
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


def compile_expression(
    text: str,
    interval: Interval,
    saved: Saved | None = None,
    remembered: Mapping[str, bool] | None = None,
) -> Compiled:
    """``text`` checked and compiled for ``interval``'s bars (module docstring); an
    ``ExpressionError`` names the column and what is allowed. ``remembered``: a state machine's
    names it may read as ``@name``, each with whether it is a price."""
    tree = parse(text, saved)
    if "$" in text and len(text_of(tree)) > MAX_LENGTH:  # a rule stores the written-out text
        raise ExpressionError(
            1, f"too long with its saved expressions written out: at most {MAX_LENGTH} characters"
        )
    return compile_node(tree, interval, remembered)


def compile_node(
    tree: Node, interval: Interval, remembered: Mapping[str, bool] | None = None
) -> Compiled:
    """A parsed expression, or a part of one, compiled for ``interval``'s bars."""
    c = _Compiler(interval, remembered)
    p = c.part(tree)
    return Compiled(
        text_of(tree),
        p.kind,
        p.lookback,
        p.price,
        tuple(dict.fromkeys(c.indicators)),
        max(p.lookback, c.history + p.window),
        p.run,
        tuple(dict.fromkeys(c.read)),
    )


class Probes(_Compiler):
    """A parsed expression with every part of it that has a value of its own (LK12's blocks): what
    a function reads as a series, not the numbers and words it takes as they are written (a
    length, a weight, an indicator's parameters). The whole runs once and each part's values on a
    window are kept from that run, so 200 parts cost what the expression does. A ``draft`` may have
    empty pins (``HOLES``) and what a state machine remembers (``@level``, LK14), which no chart
    knows: one is undecided, or has no value, on every bar."""

    def __init__(self, tree: Node, interval: Interval, draft: bool = False) -> None:
        super().__init__(interval)
        self.draft = draft
        self.parts: dict[int, Part] = {}  # by the node's id()
        self.window = slice(0)
        self.seen: dict[int, FloatArray] = {}
        self.part(tree)

    def part(self, node: Node) -> Part:
        whole, at = super().part(node), id(node)

        def run(c: Context) -> FloatArray:
            y = whole.run(c)
            self.seen[at] = _clean(y[self.window].copy())
            return y

        self.parts[at] = replace(whole, run=run)
        return self.parts[at]

    def name(self, node: Node, n: str) -> Part:
        kind = ("number" if n.startswith("@") else hole(node)) if self.draft else None
        if kind is None:
            return super().name(node, n)
        return Part(kind, 1, 0, False, lambda c: np.full(len(c.frame), np.nan))

    def values(self, ctx: Context, window: slice) -> dict[int, FloatArray]:
        """Each part's values on the bars of ``window``, as it has them compiled alone."""
        self.window = window
        with np.errstate(all="ignore"):
            for at, p in reversed(self.parts.items()):  # the whole was compiled last
                if at not in self.seen:  # or read by a comparison another way (``against``)
                    p.run(ctx)
        return self.seen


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
