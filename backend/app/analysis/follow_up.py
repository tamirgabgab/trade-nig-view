r"""The follow-up (NT4, ADR 0167): "was the alert right?" A paper shadow trade per firing, its
check-ins and each watcher's record. Pure functions; ``app.data.follow_ups`` reads the bars and
stores the trades. Nothing is sent to any account.

**Entry.** The first price after the firing, never the firing bar's close seen in hindsight: a
firing on a closed bar :math:`f` enters at the next bar's open, :math:`E = O_{f+1}` (the engine's
``next_open``, ADR 0038); a price alert at the next trade the live feed brings (or, without one,
the open of the next 1m bar). A fill inside a bar :math:`e` (a trade, not its open) cannot tell
what of the bar came before it: on that bar the favourable extreme is the fill or the close,
whichever is further, the adverse one as it is (DT13's rule, the conservative side).

**Levels.** As the engine's (``engine._distance``): a stop :math:`d_S` and a target :math:`d_T` of
``percent`` (:math:`E\,v/100`) or ``atr`` (:math:`v` ATR 14 at the firing bar), in oriented log
ratios to the entry (:math:`x = s\ln(P/E)`, :math:`s = +1` long, :math:`-1` short):

.. math::
    x_T = s\ln\frac{E + s\,d_T}{E}, \qquad x_S = s\ln\frac{E - s\,d_S}{E}

with :math:`x_T = +\infty` without a target and :math:`x_S = -\infty` without a stop (or one at or
below a zero price).

**Exits.** DT1's walk (``setup_history.walk``), not a copy, over bars :math:`e \dots` end: the
first bar reaching a level; a bar opening beyond one exits at its open (a gap); a bar touching both
is the stop (the backtester's and DT1's conservative rule). The horizon: :math:`h` bars counting
the entry's (end :math:`= e + h - 1`), or :math:`h` sessions counting the entry's (end = the last
bar of the :math:`h`-th); out at its close (*neither*). An exit condition true at the close of bar
:math:`j \ge e` (the watcher's rule turning false, an exit expression, a strategy's exit signal)
fills at the next open, :math:`O_{j+1}`, unless a level came first (a gap through one at that open
is that level's, at the same price). No exit yet: *open*, marked at the last close.

**Returns.** Of one unit, gross :math:`g = s(X - E)/E` and net as the engine prices fills
(``setup_history.net_r`` with the risk :math:`E`): the entry at :math:`E(1 + s(\varepsilon +
h_{in}))`, the exit at :math:`X(1 - s(\varepsilon + h_{out}))`, each paying the commission
:math:`c` of its value, :math:`h` half the measured spread (else the stated assumption). With a
stop, :math:`R = g / u` and :math:`R_{net} = n / u`, :math:`u = (m(0) - m(x_S))` for
:math:`m(x) = s\,e^{s x}` (DT1's R). A dividend with an ex-date :math:`x` in
:math:`d_{entry} < x \le d_{exit}` adds :math:`s\,D/E` to both (a short pays it); the amount is
read from the daily bars' dividend factor :math:`f_t = \mathrm{adj\_close}_t / C_t`:

.. math:: D_x = C_{x-1}\left(1 - \frac{f_{x-1}}{f_x}\right)

**Check-ins** at delays after the firing, in trading time: :math:`k` minutes or hours of the
symbol's sessions (an hour left at the close goes on at the next open), :math:`k` days the close of
the :math:`k`-th session opening after the firing, a week five sessions; a coin's clock never
stops (a day is 24 hours).

**The record.** On the closed trades of a watcher (they never overlap: one open trade at a time
per watcher and symbol): the count; the mean net return with the bootstrap percentile interval of
the mean (``evaluation.bootstrap_mean``); the share of winners (net > 0) with its Wilson interval
(``volatility.wilson``); with a stop, the mean R; with a stop and a target, the share that reached
the target first (both bars as the stop) with its Wilson interval. Beside them the same symbols'
buy-and-hold over the same windows (a long from the entry to the exit's instant, net of the same
costs) and DT1's random bar: every bar of the trades' span entered alone at its open through the
same plan and costs. Under the minimum count only the count is shown ("too few").
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np

from app.analysis import setup_history as sh
from app.analysis.volatility import wilson
from app.backtest.evaluation import bootstrap_mean
from app.backtest.strategy import Level
from app.models.bars import BarFrame, FloatArray, IntArray

Side = sh.Side
Code = Literal["target", "stop", "neither", "exit", "open"]
#: A check-in delay: a count and a unit (minutes, hours, days, weeks).
DELAY = r"^([1-9]\d{0,2})([mhdw])$"
SESSIONS_A_WEEK = 5
DAY_S = 86_400


@dataclass(frozen=True, slots=True)
class Result:
    """A shadow trade played on its bars so far (fractions of the entry, oriented as profits)."""

    code: Code
    both: bool  # its exit bar touched both levels (counted as the stop)
    exit_bar: int  # the bar of the exit (open: the last bar read)
    exit_price: float  # open: the last close
    gross: float
    net: float
    r_gross: float | None  # None: no stop
    r_net: float | None
    best: float  # the best and the worst gross return held
    worst: float


def entry_of(times: IntArray, after: float) -> int | None:
    """The entry bar: the first bar starting after ``after`` (a closed bar's firing: that bar's
    own time, so the next bar; a price firing: its instant); None while none has come."""
    i = int(np.searchsorted(times, after, side="right"))
    return i if i < len(times) else None


def levels(
    entry: float, side: Side, stop: Level | None, target: Level | None, atr: float
) -> tuple[float, float]:
    """(x_T, x_S) as oriented log ratios (module docstring); an ATR level without an ATR yet
    (NaN) is no level."""
    s = 1 if side == "long" else -1

    def distance(level: Level | None) -> float | None:
        if level is None:
            return None
        d = entry * level.value / 100 if level.kind == "percent" else atr * level.value
        return d if math.isfinite(d) and d > 0 else None

    def at(price: float) -> float:
        return s * math.log(price / entry) if price > 0 else -s * math.inf

    d_t, d_s = distance(target), distance(stop)
    up = math.inf if d_t is None else at(entry + s * d_t)
    down = -math.inf if d_s is None else at(entry - s * d_s)
    return (math.inf if up <= 0 else up), (-math.inf if down >= 0 else down)


def unit(down: float, side: Side) -> float | None:
    """The planned risk of one unit bought at 1, :math:`m(0) - m(x_S)`; None without a stop."""
    if not math.isfinite(down):
        return None
    s = 1 if side == "long" else -1
    return s - s * math.exp(s * down)


def play(
    frame: BarFrame,
    e: int,
    entry: float,
    up: float,
    down: float,
    end: int,
    complete: bool,
    side: Side,
    costs: sh.Costs,
    signal: int | None = None,
) -> Result:
    """Play one shadow trade entered at ``entry`` on bar ``e`` to bar ``end`` (module docstring);
    ``complete``: the horizon's last bar is closed (else no exit by ``end`` is *open*);
    ``signal``: the first bar whose close met the exit condition."""
    n = len(frame)
    end = min(end, n - 1)
    s = 1 if side == "long" else -1
    walk_to = end if signal is None else min(end, signal)
    window = frame.take(slice(e, walk_to + 1))
    if entry != float(frame.open[e]):  # filled inside the bar (DT13's rule)
        if s == 1:
            high = window.high.copy()
            high[0] = max(entry, float(frame.close[e]))
            window = replace(window, high=high)
        else:
            low = window.low.copy()
            low[0] = min(entry, float(frame.close[e]))
            window = replace(window, low=low)
    cut = slice(e, walk_to + 1)
    halves = (
        sh.Costs(costs.commission, costs.slippage, costs.half_open[cut], costs.half_close[cut])
        if costs.half_open is not None and costs.half_close is not None
        else sh.Costs(costs.commission, costs.slippage)
    )
    by_signal = walk_to < end  # the condition came before the horizon's last close
    with np.errstate(all="ignore"):  # no level: DT1's R columns at an infinite level, unread
        p = sh.walk(
            window,
            np.array([0]),
            np.array([entry]),
            np.array([up]),
            np.array([down]),
            np.array([walk_to - e]),
            np.array([complete or by_signal]),
            walk_to - e + 1,
            side,
            halves,
        )
    code, x, best, worst = (
        int(p.code[0]),
        float(p.x_exit[0]),
        float(p.x_best[0]),
        float(p.x_worst[0]),
    )
    exit_bar, net = e + int(p.exit[0]), float(p.ret_net[0])
    named: Code = (
        "target" if code == sh.TARGET
        else "stop" if code in (sh.STOP, sh.BOTH)
        else "open" if code == sh.OPEN
        else "neither"
    )  # fmt: skip
    if named == "neither" and by_signal:  # out at the next open (module docstring)
        exit_bar = walk_to + 1
        price = float(frame.open[exit_bar])
        x = s * math.log(price / entry)
        best, worst = max(best, x), min(worst, x)
        named = "target" if x >= up else "stop" if x <= down else "exit"
        half_in = 0.0 if halves.half_open is None else float(halves.half_open[0])
        half_out = 0.0 if costs.half_open is None else float(costs.half_open[exit_bar])
        net = float(
            sh.net_r(
                np.array([entry]),
                np.array([price]),
                np.array([entry]),
                s,
                costs,
                np.array([half_in]),
                np.array([half_out]),
            )[0]
        )
    gross = math.expm1(x) if s == 1 else -math.expm1(-x)
    u = unit(down, side)
    return Result(
        code=named,
        both=code == sh.BOTH,
        exit_bar=exit_bar,
        exit_price=entry * math.exp(s * x),
        gross=gross,
        net=net,
        r_gross=None if u is None else gross / u,
        r_net=None if u is None else net / u,
        best=math.expm1(best) if s == 1 else -math.expm1(-best),
        worst=math.expm1(worst) if s == 1 else -math.expm1(-worst),
    )


def with_payout(r: Result, payout: float, side: Side, down: float) -> Result:
    """``r`` with a dividend of ``payout`` (a fraction of the entry) added; a short pays it."""
    if payout == 0:
        return r
    add = payout if side == "long" else -payout
    u = unit(down, side)
    return replace(
        r,
        gross=r.gross + add,
        net=r.net + add,
        r_gross=None if u is None or r.r_gross is None else r.r_gross + add / u,
        r_net=None if u is None or r.r_net is None else r.r_net + add / u,
    )


def payouts(daily: BarFrame) -> tuple[IntArray, FloatArray]:
    """(day numbers, amounts) of the dividends in daily bars (module docstring)."""
    f = daily.adj_close / daily.close
    with np.errstate(divide="ignore", invalid="ignore"):
        drop = 1 - f[:-1] / f[1:]
    at = np.flatnonzero(np.isfinite(drop) & (drop > 1e-9)) + 1  # noqa: PLR2004 - rounding
    days = (daily.time[at] // DAY_S).astype(np.int64)
    return days, daily.close[at - 1] * (1 - f[at - 1] / f[at])


def payout(days: IntArray, amounts: FloatArray, entry_day: int, exit_day: int) -> float:
    """The dividends held: an ex-date after the entry's day, up to the exit's."""
    return float(amounts[(days > entry_day) & (days <= exit_day)].sum())


def horizon_end(
    days: IntArray, e: int, h: int, by_days: bool, sessions: IntArray | None = None
) -> tuple[int, int | None]:
    """(the horizon's last bar, past the bars read while it is ahead; the session day it ends
    on, for ``by_days``): ``h`` bars counting the entry's, or the last bar of the ``h``-th session
    counting the entry's (``sessions``: the calendar's session day numbers). With ``by_days`` the
    caller knows it complete once a later day's bar is read or that session has closed."""
    if not by_days:
        return e + h - 1, None
    assert sessions is not None  # noqa: S101 - by_days needs them
    i = int(np.searchsorted(sessions, int(days[e])))
    last = int(sessions[min(i + h - 1, len(sessions) - 1)])
    return int(np.searchsorted(days, last, side="right")) - 1, last


def parse_delay(text: str) -> tuple[int, str]:
    found = re.match(DELAY, text)
    if found is None:
        raise ValueError(f"{text!r}: a check-in delay is a count and m, h, d or w (e.g. 1h, 1d)")
    return int(found.group(1)), found.group(2)


def due(fired: float, delay: str, opens: IntArray | None, closes: IntArray | None) -> float | None:
    """When a check-in ``delay`` after ``fired`` falls (module docstring); ``opens`` and
    ``closes``: the symbol's sessions (None: a clock that never stops). None past the calendar."""
    k, u = parse_delay(delay)
    if opens is None or closes is None:
        return fired + k * {"m": 60, "h": 3600, "d": DAY_S, "w": 7 * DAY_S}[u]
    if u in "dw":
        i = int(np.searchsorted(opens, fired, side="right")) + k * (
            SESSIONS_A_WEEK if u == "w" else 1
        )
        return float(closes[i - 1]) if i - 1 < len(closes) else None
    left = k * (60 if u == "m" else 3600)
    i = int(np.searchsorted(closes, fired, side="right"))
    t = fired
    while i < len(opens):
        t = max(t, float(opens[i]))
        room = float(closes[i]) - t
        if left <= room:
            return t + left
        left -= room
        i += 1
    return None


@dataclass(frozen=True, slots=True)
class Interval:
    low: float
    high: float


@dataclass(frozen=True, slots=True)
class Record:
    """A watcher's record (module docstring); every rate None under the minimum."""

    n: int
    too_few: bool
    mean_net: float | None = None
    mean_ci: Interval | None = None
    win_rate: float | None = None
    win_ci: Interval | None = None
    mean_r: float | None = None
    r_ci: Interval | None = None
    hit_rate: float | None = None
    hit_ci: Interval | None = None
    hold: float | None = None  # buy-and-hold over the same windows, the mean net
    random: float | None = None  # DT1's random bar, the mean net
    random_n: int = 0


def record(
    nets: FloatArray,
    rs: FloatArray,
    targets: FloatArray,
    holds: FloatArray,
    random: FloatArray,
    minimum: int,
    draws: int,
    seed: int,
) -> Record:
    """The record of closed trades: their net returns, net R (NaN without a stop), target hits
    (1, 0, NaN when the plan has no stop and target, or the trade hit neither), the buy-and-hold
    returns over their windows and the random bar's returns."""
    n = len(nets)
    if n < minimum:
        return Record(n=n, too_few=True)

    def ci(x: FloatArray) -> Interval | None:
        got = bootstrap_mean(x, draws, seed)
        return None if got is None else Interval(*got)

    def share(hits: FloatArray) -> tuple[float | None, Interval | None]:
        if len(hits) == 0:
            return None, None
        return float(hits.mean()), Interval(*wilson(float(hits.sum()), len(hits)))

    win, win_ci = share((nets > 0).astype(np.float64))
    r = rs[np.isfinite(rs)]
    hit, hit_ci = share(targets[np.isfinite(targets)])
    return Record(
        n=n,
        too_few=False,
        mean_net=float(nets.mean()),
        mean_ci=ci(nets),
        win_rate=win,
        win_ci=win_ci,
        mean_r=float(r.mean()) if len(r) else None,
        r_ci=ci(r) if len(r) else None,
        hit_rate=hit,
        hit_ci=hit_ci,
        hold=float(holds.mean()) if len(holds) else None,
        random=float(random.mean()) if len(random) else None,
        random_n=len(random),
    )


def random_bar(
    frame: BarFrame,
    entries: IntArray,
    ends: IntArray,
    up: FloatArray,
    down: FloatArray,
    side: Side,
    costs: sh.Costs,
) -> FloatArray:
    """DT1's random bar: each bar of ``entries`` entered alone at its open and held to its bar of
    ``ends`` through its levels ``up`` / ``down``, the net returns of those whose window closed
    (``setup_history.walk``, in chunks)."""
    keep = ends <= len(frame) - 1
    entries, ends, up, down = entries[keep], ends[keep], up[keep], down[keep]
    if len(entries) == 0:
        return np.empty(0)
    h = int((ends - entries).max()) + 1
    out: list[FloatArray] = []
    chunks = max(1, len(entries) * h // sh.CHUNK_CELLS + 1)
    for part in np.array_split(np.arange(len(entries)), chunks):
        e = entries[part]
        with np.errstate(all="ignore"):  # no level: DT1's R columns, unread
            p = sh.walk(
                frame,
                e,
                frame.open[e],
                up[part],
                down[part],
                ends[part],
                np.ones(len(e), dtype=np.bool_),
                h,
                side,
                costs,
            )
        out.append(p.ret_net)
    return np.concatenate(out)
