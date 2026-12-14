r"""The setup's own history (DT1, ADR 0122): every past bar where a setup fired, played to the Trade
plan drawing's target, stop or horizon, in R gross and net of costs, against every eligible bar.

**Firings.** A setup marks bars :math:`f` (an ORB: the first close of a session beyond its opening
range; a level: a close crossing it; a strategy: its entry signal). A firing is *eligible* when
bar :math:`f` has a volatility :math:`\sigma_f > 0` and a next bar, and on intraday bars that next
bar opens in the same session at least 15 minutes before its close (the Day profile's
``no_entry_last_minutes``; the close from the exchange calendar, early closes included).
The entry is the next bar's open, :math:`E = O_{f+1}` (the engine's
``next_open``, ADR 0038).

**Levels.** The drawing's distances in units of the plan's per-bar volatility :math:`\sigma_0`,
:math:`k_T = |\ln(T/E_0)| / \sigma_0` and :math:`k_S = |\ln(S/E_0)| / \sigma_0`, are applied at
each firing in units of its own: in oriented log ratios to the entry (:math:`x = s \ln(P/E)`,
:math:`s = +1` long, :math:`-1` short, so a short's high is its low),

.. math:: x_T = k_T \sigma_f, \qquad x_S = -k_S \sigma_f

as the Trade plan scales its paths (``app.analysis.trade_plan``).

**Exits.** Over the bars :math:`j = f+1 \dots` end, where end :math:`= f + h` and, intraday, at
most the session's last bar (DT2: with a flat-by time of the user's own, the last bar ending by
it, and no entry in the 15 minutes before it; ``app.analysis.session_clock``): the first bar
whose high reaches :math:`x_T` or whose low reaches :math:`x_S`. A later bar that opens beyond a
level exits at its open (a gap). A bar that touches
both is a *both* bar: the stop in the verdict (conservative, as the Day Trader pack); beside it the
Trade plan's Brownian bridge gives :math:`p_\uparrow`, the chance the target came first
(``trade_plan.bridge_lookup``, the bar's own volatility by Parkinson). No exit by the end: out at
its close (*neither*). A window that reaches past the last bar (or into an unfinished last session)
is *open* and is not counted.

**R.** With :math:`m(x) = s\, e^{s x}` (the profit of one unit bought at 1, oriented),

.. math:: R = \frac{m(x_{exit}) - m(0)}{m(0) - m(x_S)}

the result over the planned risk :math:`|E - S|`. **Net R** prices both fills as the backtest's
engine does (``app.backtest.engine.Settings``, B3): the entry at
:math:`E' = E(1 + s(\varepsilon + h_{in}))`, the exit at :math:`X' = X(1 - s(\varepsilon +
h_{out}))` (:math:`\varepsilon` the slippage, :math:`h` half the measured spread at the fill's
instant, A2b), each paying the commission :math:`c` of its value:

.. math:: R_{net} = \frac{s(X' - E') - c(E' + X')}{|E - S|}

:math:`h_{in}` is the half spread at the entry bar's open; :math:`h_{out}` at the exit bar's open
for a gap, at its close for *neither*, and the larger of the two for an exit inside the bar.

**Excursions.** MAE and MFE in R over the bars held: the lowest low and the highest high, the exit
bar's own exit side taken at the exit price (a target exit's MFE is the target, a stop exit's MAE
the stop or its gap), its other side whole (conservative). The MFE *held*, which the quantiles and
"From history" read, stops a both bar's at the target: the bar is the stop, so a high past the
target was never held (DT16, ADR 0140); and a gap through the stop's at its open: the trade closed
there, so that bar's high was never held: the bars before it only (DT17, DT-22, ADR 0144).

**Overlaps.** A firing counts only once the previous counted one has exited (:math:`f \ge` its exit
bar), so the counted trades never overlap and the hit rate's interval holds. The **random bar**
(the baseline) is every eligible bar, each played alone through the same exits and costs.

**Verdict.** On the firings that hit a side (*both* as the stop), the hit rate
:math:`\hat p = n_T / (n_T + n_S)` against the **net** break-even

.. math:: p^* = \frac{|\bar L|}{\bar W + |\bar L|}

with :math:`\bar W` and :math:`\bar L` the mean net R of the target and of the stop exits (no
target exit yet: :math:`\bar W` is the mean net R the target would have paid the stop exits). The
Wilson interval of :math:`\hat p` at the confidence :math:`1 - \alpha`, widened by Šidák for the
:math:`m` configurations tried on the symbol, :math:`1 - \alpha_m = (1 - \alpha)^{1/m}`, decides
(above, below, or cannot tell); the distance :math:`100(\hat p - p^*)` in points grades it (near,
above, well above, by the pack's 5 and 15). The lift is :math:`\bar R_{net} - \bar R_{net}^{base}`
with :math:`t = \text{lift} / (s_{net} / \sqrt n)` (the baseline's own error ignored: it has far
more bars).

**Split.** By the ``regime`` indicator at the firing bar (trend, random, reversion; G1) and the
``hv_percentile`` at it, below or from 50 (G1's 3 x 2 map).

Deterministic: no random draws. Only bars up to the plan's origin are read (the caller cuts there).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

import numpy as np
import numpy.typing as npt

from app.analysis.trade_plan import RANGE_SIGMAS, TINY, bridge_lookup
from app.analysis.volatility import wilson
from app.indicators import opening_range
from app.models.bars import BarFrame, FloatArray

Bools = npt.NDArray[np.bool_]
Ints = npt.NDArray[np.int64]
Side = Literal["long", "short"]
Verdict = Literal["none", "costs", "above", "below", "unclear"]

#: The Day profile's: no new entry this close to the session's close.
NO_ENTRY_LAST_S = 15 * 60
#: Outcome codes of a played firing.
TARGET, STOP, BOTH, NEITHER, OPEN = 0, 1, 2, 3, -1
#: Cells of the matrix of one chunk (rows x horizon), to bound the memory.
CHUNK_CELLS = 2_000_000
QUANTILES: tuple[float, ...] = (0.25, 0.5, 0.75, 0.9)
#: The volatility's percentile from which a firing is in the high-volatility half (G1).
HIGH_VOL = 50.0


# --- firings ------------------------------------------------------------------------------------


def orb_firings(frame: BarFrame, minutes: int, side: Side) -> Bools:
    """The first bar of each session that closes beyond its opening range (above its high long,
    below its low short); none on bars without sessions."""
    out = np.zeros(len(frame), dtype=np.bool_)
    if frame.session is None:
        return out
    rng = opening_range.compute(frame, {"minutes": minutes})
    beyond = (
        frame.close > rng["high"] if side == "long" else frame.close < rng["low"]
    )  # NaN compares False
    hits = np.flatnonzero(beyond)
    out[hits[np.unique(frame.session[hits], return_index=True)[1]]] = True  # each session's first
    return out


def level_firings(frame: BarFrame, level: float, side: Side) -> Bools:
    """A close crossing ``level``: above it from at or below (long), below from at or above."""
    c = frame.close
    out = np.zeros(len(frame), dtype=np.bool_)
    if side == "long":
        out[1:] = (c[1:] > level) & (c[:-1] <= level)
    else:
        out[1:] = (c[1:] < level) & (c[:-1] >= level)
    return out


def session_last(frame: BarFrame) -> Ints:
    """The index of the last bar of each bar's session (intraday); ``n - 1`` without sessions."""
    n = len(frame)
    if frame.session is None:
        return np.full(n, n - 1, dtype=np.int64)
    s = frame.session
    ends = np.flatnonzero(np.concatenate((s[1:] != s[:-1], [True])))
    return ends[np.searchsorted(ends, np.arange(n))].astype(np.int64)


def session_closes(frame: BarFrame, opens: Ints, closes: Ints) -> Ints | None:
    """Each bar's session close (UTC s) from the exchange calendar (``trading_calendar``, early
    closes included); None on bars without sessions."""
    if frame.session is None:
        return None
    i = np.clip(np.searchsorted(opens, frame.time, side="right") - 1, 0, None)
    return closes[i].astype(np.int64)


def eligible(
    frame: BarFrame, sigma: FloatArray, closes: Ints | None, last: Ints | None = None
) -> Bools:
    """Bars a firing may enter after: a volatility, a next bar, and intraday (``closes``: each
    bar's session close, ``session_closes``, or its flat-by) the next bar in the same session
    opening at least ``NO_ENTRY_LAST_S`` before that close; with ``last`` (each bar's session's
    last bar inside flat-by, DT2) the next bar inside it too."""
    n = len(frame)
    ok = np.zeros(n, dtype=np.bool_)
    ok[:-1] = np.isfinite(sigma[:-1]) & (sigma[:-1] > 0)
    if frame.session is None or closes is None:
        return ok
    s, t = frame.session, frame.time
    ok[:-1] &= (s[1:] == s[:-1]) & (t[1:] < closes[1:] - NO_ENTRY_LAST_S)
    if last is not None:
        ok[:-1] &= last[1:] >= np.arange(1, n)
    return ok


# --- playing the firings ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Costs:
    """The engine's proportional costs (B3) and half the measured spread at each bar's open and
    close (A2b; None: no spread charged)."""

    commission: float = 0.0  # a fraction of each fill's value
    slippage: float = 0.0  # a fraction of the price, against each fill
    half_open: FloatArray | None = None
    half_close: FloatArray | None = None


@dataclass(frozen=True, slots=True)
class Played:
    """One row per firing bar ``bar``: its outcome code, exit bar, R gross and net (both bars as
    the stop), the bridge's ``p_up`` and the net R at the target for those bars, MAE and MFE
    (and the MFE held)."""

    bar: Ints
    code: Ints
    exit: Ints
    r_gross: FloatArray
    r_net: FloatArray
    p_up: FloatArray
    r_net_target: FloatArray  # the net R had the firing exited at its target in its exit bar
    mae: FloatArray
    mfe: FloatArray
    #: The MFE held: a both bar's stops at the target, since the bar is the stop and a high past
    #: the target was never held (DT16, DT-D9); what the quantiles and "From history" read.
    mfe_held: FloatArray
    #: The exit and the best and worst held as oriented log ratios to the entry, and the return
    #: net of the costs over the entry's value (NT4's follow-up reads them, with or without a stop).
    x_exit: FloatArray
    x_best: FloatArray
    x_worst: FloatArray
    ret_net: FloatArray

    def take(self, keep: Ints | Bools) -> Played:
        return Played(*(getattr(self, f)[keep] for f in Played.__slots__))


def net_r(
    entry: FloatArray,
    exit_: FloatArray,
    risk: FloatArray,
    sign: int,
    costs: Costs,
    half_in: FloatArray,
    half_out: FloatArray,
) -> FloatArray:
    """R net of the engine's costs (``engine.Settings.slipped`` and ``fee`` with no unit or fill
    commission and no range slippage), over the planned risk ``risk`` in price."""
    e = np.maximum(entry * (1 + sign * (costs.slippage + half_in)), 0.0)
    x = np.maximum(exit_ * (1 - sign * (costs.slippage + half_out)), 0.0)
    return (sign * (x - e) - costs.commission * (e + x)) / risk


def play(
    frame: BarFrame,
    sigma: FloatArray,
    bars: Ints,
    target_sigmas: float,
    stop_sigmas: float,
    h: int,
    side: Side,
    costs: Costs,
    last: Ints | None = None,
) -> Played:
    """Play the firings at ``bars`` (eligible ones) to their exits; vectorised, in chunks.
    ``last``: each bar's last bar to hold to (default its session's last; DT2: the last inside
    the user's flat-by)."""
    last = session_last(frame) if last is None else last
    parts = [
        _play(frame, sigma, chunk, target_sigmas, stop_sigmas, h, side, costs, last)
        for chunk in np.array_split(bars, max(1, len(bars) * h // CHUNK_CELLS + 1))
    ]
    return Played(*(np.concatenate([getattr(p, f) for p in parts]) for f in Played.__slots__))


def _play(
    frame: BarFrame,
    sigma: FloatArray,
    f: Ints,
    target_sigmas: float,
    stop_sigmas: float,
    h: int,
    side: Side,
    costs: Costs,
    last: Ints,
) -> Played:
    n = len(frame)
    e = f + 1
    intraday = frame.session is not None
    end = np.minimum(f + h, last[e]) if intraday else f + h
    complete = (f + h <= n - 1) | (intraday & (last[e] < n - 1))
    up = target_sigmas * sigma[f]
    down = -stop_sigmas * sigma[f]
    return walk(frame, e, frame.open[e], up, down, np.minimum(end, n - 1), complete, h, side, costs)


def walk(
    frame: BarFrame,
    e: Ints,
    entry: FloatArray,
    up: FloatArray,
    down: FloatArray,
    end: Ints,
    complete: Bools,
    h: int,
    side: Side,
    costs: Costs,
) -> Played:
    """The exit rule itself: each row enters at ``entry`` on bar ``e`` (``up`` > 0 > ``down``, the
    levels as oriented log ratios to the entry) and holds to bar ``end`` (at most ``h`` bars); a
    row with no exit by then is *neither* when ``complete``, else *open*. DT1 enters at the next
    bar's open; DT13's journal at its own fill (``app.analysis.decisions``)."""
    n, rows = len(frame), len(e)
    sign = 1 if side == "long" else -1
    idx = e[:, None] + np.arange(h)[None, :]
    valid = idx <= end[:, None]
    safe = np.minimum(idx, n - 1)

    def rel(x: FloatArray) -> FloatArray:
        return sign * np.log(x[safe] / entry[:, None])

    o = rel(frame.open)
    hi, lo = (rel(frame.high), rel(frame.low)) if sign == 1 else (rel(frame.low), rel(frame.high))
    c = rel(frame.close)
    hit_t = valid & (hi >= up[:, None])
    hit_s = valid & (lo <= down[:, None])
    anyhit = hit_t | hit_s
    exits = anyhit.any(axis=1)
    col_end = end - e
    k = np.where(exits, anyhit.argmax(axis=1), col_end)
    r = np.arange(rows)
    ok, ohi, olo, oc = o[r, k], hi[r, k], lo[r, k], c[r, k]
    gap_t = exits & (k > 0) & (ok >= up)
    gap_s = exits & (k > 0) & (ok <= down) & ~gap_t
    both = exits & hit_t[r, k] & hit_s[r, k] & ~gap_t & ~gap_s
    target = exits & ~gap_s & ~both & (gap_t | hit_t[r, k])
    hit_code = np.where(target, TARGET, np.where(both, BOTH, STOP))
    code = np.where(~exits, np.where(complete, NEITHER, OPEN), hit_code).astype(np.int64)
    x_exit = np.where(~exits, oc, np.where(gap_t | gap_s, ok, np.where(target, up, down)))
    best, worst, prior = _extremes(valid, hi, lo, k, x_exit, target, exits)

    def money(x: FloatArray) -> FloatArray:
        return sign * np.exp(sign * x)

    unit = money(np.zeros(rows)) - money(down)  # the planned risk per unit of entry
    risk = entry * unit

    def r_of(x: FloatArray) -> FloatArray:
        return (money(x) - money(np.zeros(rows))) / unit

    sigma_bar = np.maximum((ohi - olo) / RANGE_SIGMAS, TINY)
    p_up = np.zeros(rows)
    if both.any():
        p_up[both] = bridge_lookup(
            (up[both] - ok[both]) / sigma_bar[both],
            (ok[both] - down[both]) / sigma_bar[both],
            (oc[both] - ok[both]) / sigma_bar[both],
        )
    x_bar = e + k
    half_in, half_out = _halves(costs, e, x_bar, exits, gap_t | gap_s)

    def net(x: FloatArray) -> FloatArray:
        return net_r(entry, entry * np.exp(sign * x), risk, sign, costs, half_in, half_out)

    r_net = net(x_exit)
    exit_price = entry * np.exp(sign * x_exit)
    return Played(
        bar=(e - 1).astype(np.int64),
        code=code,
        exit=x_bar.astype(np.int64),
        r_gross=r_of(x_exit),
        r_net=r_net,
        p_up=p_up,
        r_net_target=net(up),
        mae=r_of(np.zeros(rows)) - r_of(worst),
        mfe=r_of(best),
        mfe_held=np.where(
            both,
            np.minimum(r_of(best), r_of(up)),
            np.where(gap_s, r_of(prior), r_of(best)),  # the entry bar is before it: finite
        ),
        x_exit=x_exit,
        x_best=best,
        x_worst=worst,
        ret_net=net_r(entry, exit_price, entry, sign, costs, half_in, half_out),
    )


def _extremes(
    valid: Bools,
    hi: FloatArray,
    lo: FloatArray,
    k: Ints,
    x_exit: FloatArray,
    target: Bools,
    exits: Bools,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """The highest high and lowest low held (oriented): the bars before the exit bar whole; on
    it the exit side at the exit price, the other side whole. Also the bars before's highest high
    alone (-inf with none)."""
    rows = np.arange(len(k))
    width: int = hi.shape[1]
    before: Bools = valid & (np.arange(width)[None, :] < k[:, None])
    up_side = np.where(target, x_exit, hi[rows, k])
    down_side = np.where(exits & ~target, x_exit, lo[rows, k])
    prior = np.where(before, hi, -np.inf).max(axis=1)
    best = np.maximum(prior, up_side)
    worst = np.minimum(np.where(before, lo, np.inf).min(axis=1), down_side)
    return best, worst, prior


def _halves(
    costs: Costs, e: Ints, x_bar: Ints, exits: Bools, gap: Bools
) -> tuple[FloatArray, FloatArray]:
    """Half the spread at the entry (the entry bar's open) and at the exit: the exit bar's open
    for a gap, its close for no exit, the larger of the two for an exit inside the bar."""
    if costs.half_open is None or costs.half_close is None:
        return np.zeros(len(e)), np.zeros(len(e))
    at_open, at_close = costs.half_open[x_bar], costs.half_close[x_bar]
    out = np.where(~exits, at_close, np.where(gap, at_open, np.maximum(at_open, at_close)))
    return costs.half_open[e], out


def counted(p: Played) -> tuple[Played, int]:
    """The firings that count: each only once the previous counted one has exited; stops at the
    first open one. Returns them and the number left open (0 or 1)."""
    keep: list[int] = []
    free = -1
    for i in range(len(p.bar)):
        if p.bar[i] < free:
            continue
        if p.code[i] == OPEN:
            return p.take(np.asarray(keep, dtype=np.int64)), 1
        keep.append(i)
        free = int(p.exit[i])
    return p.take(np.asarray(keep, dtype=np.int64)), 0


# --- statistics ---------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Summary:
    n: int
    target: int
    stop: int  # stop exits, both bars included
    both: int
    neither: int
    mean_gross: float
    mean_net: float
    sd_net: float
    win_net: float  # mean net R of the target exits
    loss_net: float  # mean net R of the stop exits (both bars included)
    break_even: float  # p*, net
    hit: float  # targets over the firings that hit a side
    ci: tuple[float, float]
    verdict: Verdict
    points: float  # 100 (hit - p*)
    bridge_hit: float  # the hit rate with each both bar split by the bridge
    bridge_mean_net: float
    lift: float  # mean_net - the baseline's
    t: float


def _mean(x: FloatArray) -> float:
    return float(x.mean()) if len(x) else math.nan


def sidak_z(confidence: float, m: int) -> float:
    """z of a two-sided interval at ``confidence`` widened for ``m`` tests (Šidák)."""
    alpha = -math.expm1(math.log(confidence) / max(m, 1))
    return NormalDist().inv_cdf(1 - alpha / 2)


def summarise(p: Played, z: float, baseline: float) -> Summary:
    """``baseline``: the random bar's mean net R (NaN: no lift)."""
    code = p.code
    t_mask, s_mask = code == TARGET, (code == STOP) | (code == BOTH)
    nt, ns = int(t_mask.sum()), int(s_mask.sum())
    decided = nt + ns
    # No target exit yet: what the target would have paid them, net (its costs are known).
    win = _mean(p.r_net[t_mask] if nt else p.r_net_target[t_mask | s_mask])
    loss = _mean(p.r_net[s_mask])
    if not win > 0:
        be = math.nan
    elif ns == 0:
        be = 0.0
    else:
        be = abs(loss) / (win + abs(loss))
    hit = nt / decided if decided else math.nan
    ci = wilson(nt, decided, z) if decided else (math.nan, math.nan)
    verdict: Verdict
    if decided == 0:
        verdict = "none"
    elif math.isnan(be):
        verdict = "costs"
    elif ci[0] > be:
        verdict = "above"
    elif ci[1] < be:
        verdict = "below"
    else:
        verdict = "unclear"
    both = code == BOTH
    bridge_wins = nt + float(p.p_up[both].sum())
    bridge_r = np.where(both, p.p_up * p.r_net_target + (1 - p.p_up) * p.r_net, p.r_net)
    n = len(code)
    sd = float(p.r_net.std(ddof=1)) if n > 1 else math.nan
    mean_net = _mean(p.r_net)
    lift = mean_net - baseline
    se = sd / math.sqrt(n) if n > 1 else math.nan
    return Summary(
        n=n,
        target=nt,
        stop=ns,
        both=int(both.sum()),
        neither=int((code == NEITHER).sum()),
        mean_gross=_mean(p.r_gross),
        mean_net=mean_net,
        sd_net=sd,
        win_net=win,
        loss_net=loss,
        break_even=be,
        hit=hit,
        ci=ci,
        verdict=verdict,
        points=100 * (hit - be) if decided and not math.isnan(be) else math.nan,
        bridge_hit=bridge_wins / decided if decided else math.nan,
        bridge_mean_net=_mean(bridge_r),
        lift=lift,
        t=lift / se if se > 0 else math.nan,
    )


def excursions(p: Played) -> dict[str, tuple[tuple[float, ...], tuple[float, ...]]]:
    """MAE and MFE quantiles (``QUANTILES``) of all firings, the winners and the losers."""
    groups = {
        "all": np.ones(len(p.code), dtype=np.bool_),
        "winners": p.code == TARGET,
        "losers": (p.code == STOP) | (p.code == BOTH),
    }

    def q(x: FloatArray) -> tuple[float, ...]:
        return tuple(float(v) for v in np.quantile(x, QUANTILES)) if len(x) else ()

    return {k: (q(p.mae[m]), q(p.mfe_held[m])) for k, m in groups.items()}


# --- the whole history --------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Cell:
    regime: int  # 1 trend, 0 random, -1 reversion
    high_vol: bool  # the volatility's percentile at the firing from 50
    n: int
    summary: Summary | None  # None below the cell's minimum


@dataclass(frozen=True, slots=True)
class History:
    all: Summary
    recent: Summary
    baseline: Summary
    baseline_recent: Summary
    cells: tuple[Cell, ...]
    excursions: dict[str, tuple[tuple[float, ...], tuple[float, ...]]]
    firings: Played  # the counted ones, in time order
    skipped: int  # firings before the origin that could not enter (no volatility, too late)
    open: int  # a firing still running at the last bar


def history(
    frame: BarFrame,
    sigma: FloatArray,
    fired: Bools,
    target_sigmas: float,
    stop_sigmas: float,
    h: int,
    side: Side,
    costs: Costs,
    z: float,
    recent_from: int,
    regime: FloatArray,
    vol_rank: FloatArray,
    min_cell: int,
    closes: Ints | None,
    last: Ints | None = None,
) -> History:
    """The setup's history on ``frame`` (the bars up to the plan's origin): ``fired`` marks its
    firings; ``recent_from`` the first time (UTC s) of the recent window; ``regime`` and
    ``vol_rank`` the ``regime`` and ``hv_percentile`` outputs on ``frame``; ``closes`` each bar's
    session close (``session_closes``), or with the user's flat-by (DT2) each bar's flat-by and
    ``last`` its session's last bar inside it (``session_clock.last_inside``)."""
    ok = eligible(frame, sigma, closes, last)
    candidates = np.flatnonzero(ok).astype(np.int64)
    every = play(frame, sigma, candidates, target_sigmas, stop_sigmas, h, side, costs, last)
    base = every.take(every.code != OPEN)
    mine = np.isin(every.bar, np.flatnonzero(fired))
    firings, still_open = counted(every.take(mine))
    in_recent = frame.time[firings.bar] >= recent_from
    base_recent = frame.time[base.bar] >= recent_from
    base_all = summarise(base, z, math.nan)
    base_new = summarise(base.take(base_recent), z, math.nan)

    def cell(p: Played, label: int, high: bool) -> Bools:
        """The firings in a cell; a regime or a percentile still warming up is in none."""
        rank = vol_rank[p.bar]
        return (regime[p.bar] == label) & ((rank >= HIGH_VOL) if high else (rank < HIGH_VOL))

    cells: list[Cell] = []
    for label in (1, 0, -1):
        for high in (False, True):
            m = cell(firings, label, high)
            n = int(m.sum())
            ref = summarise(base.take(cell(base, label, high)), z, math.nan).mean_net
            cells.append(
                Cell(label, high, n, summarise(firings.take(m), z, ref) if n >= min_cell else None)
            )
    return History(
        all=summarise(firings, z, base_all.mean_net),
        recent=summarise(firings.take(in_recent), z, base_new.mean_net),
        baseline=base_all,
        baseline_recent=base_new,
        cells=tuple(cells),
        excursions=excursions(firings),
        firings=firings,
        skipped=int((fired & ~ok)[:-1].sum()),  # the origin bar is the drawing (DT16, DT-D10)
        open=still_open,
    )
