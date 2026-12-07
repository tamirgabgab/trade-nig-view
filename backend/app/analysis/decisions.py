r"""The decision journal's numbers (DT13, ADR 0133): a decision's outcome and the calibration of
the user's own confidence against DT11's model and a constant.

**The fill.** A decision at time :math:`t` reads only bars that open after it. Its window is the
first bar :math:`e` whose open is after :math:`t` and the :math:`h - 1` bars after it (on intraday
bars at most its session's last, or the last inside the flat-by: DT1's rule). An entry *now*
fills at :math:`O_e` (DT1's next-bar open). A *resting* order is a limit when it waits for a
better price than the one at the decision (a long's entry below it, a short's above) and a stop
entry otherwise; it fills on the first bar of the window that reaches it, at its price or at the
bar's open when the open is already past it (a limit gets the better open, a stop the worse).
No fill by the window's end: *not filled*; a window already past its flat-by when its first bar
opens is *not filled* at that bar. A fill already at or past a level (a gap) is that level's outcome
at the fill, with no R. A fill inside a bar (not at its open) cannot tell what of the bar came
before it: on that bar the favourable extreme is taken as the fill or the close, whichever is
further (the close comes after the fill), and the adverse extreme as it is: the conservative side,
as DT1 counts a bar touching both levels as the stop.

**The exit** is DT1's own walk (``setup_history.walk``), not a copy: from the fill bar to the
window's end, the levels as oriented log ratios to the fill, :math:`x_T = s\ln(T/P)`,
:math:`x_S = s\ln(S/P)`; target, stop (a bar touching both is the stop), or *neither* at the
window's close. R is gross, over the risk :math:`|P - S|`; the exit price is
:math:`P + R\,(P - S)`.

**Scores.** On the decisions closed at the target (1) or the stop (0), not voided; *neither* and
*not filled* are counted apart. Brier :math:`\frac1n\sum (f_i - o_i)^2` of the user's
:math:`f_i`, of DT11's calibrated probability on the decisions that hold one, and of the
constant :math:`c_i = (w + 1) / (k + 2)` (Laplace), with :math:`w` of :math:`k` decisions whose
outcome was known before decision :math:`i` was made: no look-ahead. The reliability diagram is
``evaluation.reliability``'s (bin :math:`\min(\lfloor b f\rfloor, b - 1)`), each bin with the
Wilson interval of its observed share (``volatility.wilson``).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np

from app.analysis import setup_history as sh
from app.analysis.calibration import brier
from app.analysis.volatility import wilson
from app.backtest.evaluation import reliability
from app.models.bars import BarFrame, FloatArray, IntArray

Code = Literal["target", "stop", "neither", "not_filled"]


@dataclass(frozen=True, slots=True)
class Order:
    """What the outcome needs, frozen at the decision."""

    time: int  # the decision (UTC s, stamped by the server)
    side: sh.Side
    entry: float
    stop: float
    target: float
    h: int  # the window in bars
    immediate: bool  # an entry now; else a resting order at ``entry``
    reference: float  # the price at the decision: a resting order's kind


@dataclass(frozen=True, slots=True)
class Outcome:
    code: Code
    both: bool  # the exit bar touched both levels (counted as the stop)
    fill_time: int | None
    fill_price: float | None
    exit_time: int | None
    exit_price: float | None
    r: float | None  # gross, over the risk at the fill; None: no fill, or a fill past a level
    known_at: int  # the close of the last bar it read


def _fill(frame: BarFrame, o: Order, e: int, end: int) -> tuple[int, float] | None:
    """The fill bar and price in bars ``e``..``end`` (module docstring); None: no fill yet."""
    if o.immediate:
        return e, float(frame.open[e])
    long = o.side == "long"
    limit = (o.entry < o.reference) == long
    for j in range(e, end + 1):
        op = float(frame.open[j])
        if limit == long:  # a long limit or a short stop: down to the entry
            if frame.low[j] <= o.entry:
                return j, min(op, o.entry)
        elif frame.high[j] >= o.entry:  # a long stop or a short limit: up to it
            return j, max(op, o.entry)
    return None


def outcome(  # noqa: PLR0911 - one return a case of the module docstring
    frame: BarFrame,
    opens: IntArray,
    closes: IntArray,
    last: IntArray | None,
    o: Order,
) -> Outcome | None:
    """The decision's outcome on ``frame`` (closed bars only, ``opens`` and ``closes`` their open
    and close times, ``last`` each bar's last bar to hold to intraday); None while it is open."""
    n = len(frame)
    after = np.flatnonzero(opens > o.time)
    if len(after) == 0:
        return None
    e = int(after[0])
    end = e + o.h - 1
    complete = end <= n - 1
    if last is not None:
        complete = complete or int(last[e]) < n - 1
        end = min(end, int(last[e]))
    end = min(end, n - 1)
    if end < e:  # the first bar after the decision is past the flat-by: nothing to fill in
        return Outcome("not_filled", False, None, None, None, None, None, int(closes[e]))
    found = _fill(frame, o, e, end)
    if found is None:
        if not complete:
            return None
        return Outcome("not_filled", False, None, None, None, None, None, int(closes[end]))
    j, price = found
    sign = 1 if o.side == "long" else -1
    up, down = sign * math.log(o.target / price), sign * math.log(o.stop / price)
    t_fill = int(frame.time[j])
    if up <= 0 or down >= 0:  # filled at or past a level: that level, at the fill
        code: Code = "target" if up <= 0 else "stop"
        return Outcome(code, False, t_fill, price, t_fill, price, None, int(closes[j]))
    window = frame.take(slice(j, end + 1))
    if price != float(frame.open[j]):  # filled inside the bar (module docstring)
        if sign == 1:
            high = window.high.copy()
            high[0] = max(price, float(frame.close[j]))
            window = replace(window, high=high)
        else:
            low = window.low.copy()
            low[0] = min(price, float(frame.close[j]))
            window = replace(window, low=low)
    p = sh.walk(
        window,
        np.array([0]),
        np.array([price]),
        np.array([up]),
        np.array([down]),
        np.array([end - j]),
        np.array([complete]),
        end - j + 1,
        o.side,
        sh.Costs(),
    )
    c = int(p.code[0])
    if c == sh.OPEN:
        return None
    x = int(p.exit[0]) + j
    r = float(p.r_gross[0])
    named: Code = "target" if c == sh.TARGET else "neither" if c == sh.NEITHER else "stop"
    return Outcome(
        named,
        c == sh.BOTH,
        t_fill,
        price,
        int(frame.time[x]),
        price + r * (price - o.stop),
        r,
        int(closes[x]),
    )


# --- scores -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Scored:
    """One decision closed at a side: its time, when its outcome was known, the user's and the
    model's probabilities and the outcome (1 target, 0 stop)."""

    time: int
    known_at: int
    user: float
    model: float | None
    hit: int


def constants(rows: Sequence[Scored]) -> FloatArray:
    """Each row's constant: the Laplace rate of the rows known before it was made."""
    known = np.array([r.known_at for r in rows], dtype=np.int64)
    hits = np.array([r.hit for r in rows], dtype=np.float64)
    out = np.empty(len(rows))
    for i, r in enumerate(rows):
        before = known < r.time
        out[i] = (hits[before].sum() + 1) / (before.sum() + 2)
    return out


@dataclass(frozen=True, slots=True)
class Bin:
    count: int
    forecast: float | None  # None: under the minimum (not enough yet)
    observed: float | None
    low: float | None
    high: float | None


@dataclass(frozen=True, slots=True)
class Diagram:
    n: int
    brier: float | None  # None: under the minimum
    brier_constant: float | None
    bins: tuple[Bin, ...]


def diagram(
    f: FloatArray, o: FloatArray, c: FloatArray, bins: int, min_bin: int, min_brier: int, z: float
) -> Diagram:
    """The reliability of forecasts ``f`` against outcomes ``o``, with the constant ``c``'s Brier
    on the same rows; a bin under ``min_bin`` rows and a Brier under ``min_brier`` show none."""
    n = len(f)
    if n == 0:
        return Diagram(0, None, None, tuple(Bin(0, None, None, None, None) for _ in range(bins)))
    rel = reliability(f, o, bins)
    out: list[Bin] = []
    for count, mean_f, mean_o in zip(rel.count, rel.forecast, rel.observed, strict=True):
        if count < min_bin:
            out.append(Bin(count, None, None, None, None))
        else:
            low, high = wilson(mean_o * count, count, z)
            out.append(Bin(count, mean_f, mean_o, low, high))
    enough = n >= min_brier
    return Diagram(
        n,
        rel.brier if enough else None,
        brier(c, o) if enough else None,
        tuple(out),
    )


@dataclass(frozen=True, slots=True)
class Scores:
    user: Diagram  # every scored decision
    paired_user: Diagram  # the ones that hold DT11's probability too
    model: Diagram  # the same rows, DT11's probability


def scores(rows: Sequence[Scored], bins: int, min_bin: int, min_brier: int, z: float) -> Scores:
    """The user's calibration on every closed decision, and the user's against DT11's model and
    the constant on the decisions holding both probabilities (rows in decision order)."""
    o = np.array([r.hit for r in rows], dtype=np.float64)
    c = constants(rows)
    f = np.array([r.user for r in rows], dtype=np.float64)
    paired = np.array([r.model is not None for r in rows], dtype=np.bool_)
    m = np.array([r.model for r in rows if r.model is not None], dtype=np.float64)
    args = (bins, min_bin, min_brier, z)
    return Scores(
        diagram(f, o, c, *args),
        diagram(f[paired], o[paired], c[paired], *args),
        diagram(m, o[paired], c[paired], *args),
    )


# --- the rules ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Group:
    decisions: int
    target: int
    stop: int
    neither: int
    not_filled: int
    open: int
    hit: float | None  # target / (target + stop)
    low: float | None
    high: float | None
    mean_r: float | None


def group(codes: Sequence[Code | None], rs: Sequence[float | None], z: float) -> Group:
    """The outcomes of a set of decisions (None: still open)."""
    t = sum(c == "target" for c in codes)
    s = sum(c == "stop" for c in codes)
    sided = t + s
    low, high = wilson(t, sided, z) if sided else (None, None)
    known = [r for r in rs if r is not None]
    return Group(
        decisions=len(codes),
        target=t,
        stop=s,
        neither=sum(c == "neither" for c in codes),
        not_filled=sum(c == "not_filled" for c in codes),
        open=sum(c is None for c in codes),
        hit=t / sided if sided else None,
        low=low,
        high=high,
        mean_r=math.fsum(known) / len(known) if known else None,
    )
