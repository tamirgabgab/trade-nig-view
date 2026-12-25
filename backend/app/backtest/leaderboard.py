r"""A family walked forward on a profile's symbols together (B7, ADR 0050).

**The holdout** starts on one date for every symbol, the last :math:`h` of the span from the set's
earliest bar to its last (30 % by default, Settings > Calculations; C3's split, in calendar time):

.. math:: T_h = T_0 + (1 - h)\,(T_1 - T_0)

so no symbol's later bars inform a choice that is checked on another symbol's holdout.

**The windows** (calendar): out-of-sample spans of ``outside`` years follow each other from
``inside`` years after :math:`T_0` up to :math:`T_h`; each one's in-sample span is the ``inside``
years before it. A symbol takes part in a window once its history covers the in-sample span (its
first bar at most a month after the span's start) and the window has two bars of it on each side.

**The choice** in each window: every point of the grid is traded on each taking-part symbol's
in-sample bars (no later bar exists for it), and the point with the best median annual Sharpe over
them is traded on each one's out-of-sample bars, from the equity its windows before left (B4's
stitching): one set of numbers for every symbol, so the model is one strategy.

Each symbol's in-sample Sharpes of every point in every window are its trials (``sharpes``); the
caller records them and deflates the stitched out-of-sample Sharpe by them.

**Replay** (BT3): the same windows with the choices already made, so nothing is searched: with
nothing changed it is the walk's own account; the robustness passport changes one thing at a time.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date

import numpy as np

from app.errors import ChartLabError
from app.models.bars import BarFrame, FloatArray, IntArray, Interval
from app.models.calc import HOLDOUT_PCT, Calc
from app.models.symbols import SymbolInfo

from .cash import idle
from .engine import Settings, Trade
from .holdout import decided
from .market import YEAR_SECONDS
from .metrics import Metrics, compute
from .profiles import TraderProfile
from .runs import hold, trade
from .signals import SIGNAL_NAMES, IndicatorSource, Signals, rule_signals, session_opening
from .strategy import RulesStrategy

#: A symbol's first bar may come this long after a window's in-sample start.
JOIN_SLACK = 31 * 86_400
MAX_WINDOWS = 200
#: Histories longer than ``LONG`` bars (years of minute bars) are traded from ``WARM`` bars before
#: each span instead of their first bar: the market's ATR and session flags have long converged,
#: and building them over the whole history at every run would take hours. A daily history is cut
#: only past 20,000 days (an index since the 1920s).
LONG = 20_000
WARM = 5_000

Point = tuple[list[float], RulesStrategy]


class Stopped(Exception):  # noqa: N818 - a request, not an error
    """The run was asked to stop (between two windows)."""


@dataclass(frozen=True, slots=True, eq=False)
class Listing:
    """A symbol's decision bars up to the run's last day, and their indicator source."""

    info: SymbolInfo
    source: IndicatorSource

    @property
    def frame(self) -> BarFrame:
        return self.source.frame


def day_of(ts: float) -> date:
    return date.fromordinal(date(1970, 1, 1).toordinal() + int(ts // 86_400))


def midnight(ts: int) -> int:
    """``ts`` down to midnight UTC: between two sessions of intraday bars, so a window or the
    holdout never starts inside one (V1a-7)."""
    return ts // 86_400 * 86_400


def holdout_start(listings: Sequence[Listing], holdout_pct: int = HOLDOUT_PCT) -> int:
    """:math:`T_h`, epoch seconds (``holdout_pct``: the share held out, 30 % by default)."""
    first = min(int(x.frame.time[0]) for x in listings)
    last = max(int(x.frame.time[-1]) for x in listings)
    return midnight(first + round((1 - holdout_pct / 100) * (last - first)))


def windows(first: int, end: int, inside: float, outside: float) -> list[tuple[int, int, int]]:
    """(in-sample start, out-of-sample start, out-of-sample end) of each window, epoch seconds,
    each at midnight UTC (the last ends at ``end``); a window ends where the next begins."""

    def at(years: float) -> int:
        return midnight(first + round(years * YEAR_SECONDS))

    out: list[tuple[int, int, int]] = []
    while (begin := at(inside + len(out) * outside)) < end:
        if len(out) == MAX_WINDOWS:
            raise ValueError(f"More than {MAX_WINDOWS} windows: lengthen the out-of-sample")
        k = len(out)
        out.append((at(k * outside), begin, min(at(inside + (k + 1) * outside), end)))
    return out


@dataclass(frozen=True, slots=True)
class Chosen:
    """A window's choice: its out-of-sample span, the point's values, how many symbols chose."""

    first: date
    last: date
    values: list[float]
    symbols: int


@dataclass(frozen=True, slots=True, eq=False)
class SymbolRun:
    """One symbol's out-of-sample windows stitched (``metrics`` None: it took part in none)."""

    info: SymbolInfo
    sharpes: dict[str, float]  # "<configuration>:<window>": in-sample annual Sharpe
    equity: FloatArray | None
    metrics: Metrics | None
    held: Metrics | None
    bars_per_year: float
    first: date | None
    last: date | None
    decided: int = 0  # its trades a minimum counts (``holdout.decided``)
    start: int = 0  # the bar ``equity`` starts at (AG5's daily returns)
    trades: tuple[Trade, ...] = ()  # its out-of-sample trades, at the frame's bars (AG6)
    held_equity: FloatArray | None = None  # buy-and-hold's over ``equity``'s bars (QB3)
    idle: FloatArray | None = None  # the growth of idle cash over the same bars (BT1)


@dataclass(slots=True, eq=False)
class _Track:
    equity: float
    curve: list[float] = field(default_factory=list[float])
    in_market: list[bool] = field(default_factory=list[bool])
    trades: list[Trade] = field(default_factory=list[Trade])
    placed: list[Trade] = field(default_factory=list[Trade])  # the same, at the frame's bars
    first: int | None = None
    end: int = 0
    sharpes: dict[str, float] = field(default_factory=dict[str, float])

    def flat(self, times: IntArray, start: int, end: int, calc: Calc) -> None:
        """Out of the market in the bars ``start`` to ``end``: its cash earns its interest."""
        grown = idle(times[:end], start, calc)
        if grown is None or self.equity <= 0:
            self.curve += [self.equity] * (end - start)
        else:
            self.curve += (self.equity * grown).tolist()
            self.equity = self.curve[-1]
        self.in_market += [False] * (end - start)


@dataclass(frozen=True, slots=True, eq=False)
class Walked:
    windows: list[Chosen]
    runs: list[SymbolRun]
    model: RulesStrategy | None  # the last window's point
    values: list[float] | None


def walk(
    points: Sequence[Point],
    listings: Sequence[Listing],
    profile: TraderProfile,
    interval: Interval,
    settings: Settings,
    holdout: int,
    inside: float,
    outside: float,
    key: Callable[[RulesStrategy], str],
    tick: Callable[[], bool] = lambda: False,
    later: float = 0,
) -> Walked:
    """The family's points walked forward (module docstring); ``key`` names a configuration among
    the trials; ``tick`` is called after each window and stops the walk when it returns True;
    ``later``: the first window starts this many years later (another start, BT3)."""
    first = min(int(x.frame.time[0]) for x in listings) + round(later * YEAR_SECONDS)
    spans = windows(first, holdout, inside, outside)
    tracks = [_Track(settings.capital) for _ in listings]
    cache: dict[tuple[int, int], Signals | None] = {}

    def signals(p: int, s: int) -> Signals | None:
        if (p, s) not in cache:
            try:
                cache[p, s] = rule_signals(points[p][1], listings[s].source)
            except (ChartLabError, ValueError):
                cache[p, s] = None  # this point cannot run on this symbol
        return cache[p, s]

    chosen: list[Chosen] = []
    model: Point | None = None
    for span in spans:
        taking = _taking(listings, tracks, span, settings.calc)
        if not taking:
            if tick():
                raise Stopped
            continue
        # The symbols outer: the forecast a volatility sizing reads is built once per symbol and
        # window, not once per point (its cache holds a few frames, V1a-5).
        scores: list[list[float]] = [[] for _ in points]
        for s, a, b, _ in taking:
            x = listings[s]
            a0 = _cut(x.frame, a)
            inside_bars = x.frame.take(slice(a0, b))
            window = f"{day_of(x.frame.time[a])}-{day_of(x.frame.time[b])}"
            for p, (_, strategy) in enumerate(points):
                sig = signals(p, s)
                if sig is None:
                    continue
                try:
                    t = trade(
                        inside_bars,
                        interval,
                        profile,
                        x.info,
                        sig.between(a0, b),
                        strategy,
                        settings,
                        a - a0,
                    )
                except (ChartLabError, ValueError):
                    continue  # cannot run on these bars: not tried here
                sharpe = t.metrics.sharpe
                tracks[s].sharpes[f"{key(strategy)}:{window}"] = sharpe or 0.0
                scores[p].append(-math.inf if sharpe is None else sharpe)
        best: tuple[float, int] | None = None
        for p, got in enumerate(scores):
            if got and (best is None or statistics.median(got) > best[0]):
                best = (statistics.median(got), p)
        if best is not None:
            model = points[best[1]]
            chosen.append(Chosen(day_of(span[1]), day_of(span[2] - 1), model[0], len(taking)))
        for s, _, b, e in taking:
            sig = None if best is None else signals(best[1], s)
            strategy = None if model is None else model[1]
            _outside(listings[s], tracks[s], b, e, strategy, sig, profile, interval, settings)
        if tick():
            raise Stopped
    runs = [_finish(x, tr, settings) for x, tr in zip(listings, tracks, strict=True)]
    return Walked(
        chosen, runs, None if model is None else model[1], None if model is None else model[0]
    )


def _taking(
    listings: Sequence[Listing], tracks: Sequence[_Track], span: tuple[int, int, int], calc: Calc
) -> list[tuple[int, int, int, int]]:
    """(symbol, a, b, e) of the symbols that take part in the window ``span``: in sample from bar
    ``a``, out of sample from ``b`` to ``e``. One that joined and has a gap here stays flat."""
    out: list[tuple[int, int, int, int]] = []
    for s, x in enumerate(listings):
        times = x.frame.time
        a, b, e = (session_opening(x.frame.session, int(np.searchsorted(times, t))) for t in span)
        if int(times[0]) <= span[0] + JOIN_SLACK and b - a >= 2 and e - b >= 2:  # noqa: PLR2004
            out.append((s, a, b, e))
        elif tracks[s].first is not None:
            tracks[s].flat(times, tracks[s].end, e, calc)
            tracks[s].end = e
    return out


def _outside(
    x: Listing,
    track: _Track,
    b: int,
    e: int,
    strategy: RulesStrategy | None,
    sig: Signals | None,
    profile: TraderProfile,
    interval: Interval,
    settings: Settings,
) -> None:
    """``strategy`` traded on the bars ``b`` to ``e`` from the equity ``track`` holds (flat: it, or
    its signals ``sig``, is None, or it cannot run on them)."""
    track.first = b if track.first is None else track.first
    track.end = e
    o, b0 = None, _cut(x.frame, b)
    if sig is not None and strategy is not None and track.equity > 0:
        try:
            o = trade(
                x.frame.take(slice(b0, e)),
                interval,
                profile,
                x.info,
                sig.between(b0, e),
                strategy,
                replace(settings, capital=track.equity),
                b - b0,
            )
        except (ChartLabError, ValueError):
            o = None
    if o is None:
        track.flat(x.frame.time, b, e, settings.calc)
        return
    track.curve += o.result.equity.tolist()
    track.in_market += o.result.in_market.tolist()
    track.trades += o.result.trades
    track.placed += [
        replace(t, entry_index=t.entry_index + b0, exit_index=t.exit_index + b0)
        for t in o.result.trades
    ]
    track.equity = float(o.result.equity[-1])


def replay(
    choices: Sequence[tuple[tuple[int, int, int], RulesStrategy | None]],
    listings: Sequence[Listing],
    profile: TraderProfile,
    interval: Interval,
    settings: Settings,
    late: int = 0,
) -> list[SymbolRun]:
    """The out-of-sample runs of ``choices`` (each window's span and strategy; None: no choice
    there), nothing searched; ``late``: every signal acts this many bars later."""
    tracks = [_Track(settings.capital) for _ in listings]
    kept: dict[tuple[str, int], Signals | None] = {}

    def signals(strategy: RulesStrategy | None, s: int) -> Signals | None:
        if strategy is None:
            return None
        key = strategy.model_dump_json(), s
        if key not in kept:
            try:
                sig = rule_signals(strategy, listings[s].source)
                kept[key] = _later(sig, late, listings[s].frame, profile) if late else sig
            except (ChartLabError, ValueError):
                kept[key] = None
        return kept[key]

    for span, strategy in choices:
        for s, _, b, e in _taking(listings, tracks, span, settings.calc):
            sig = signals(strategy, s)
            _outside(listings[s], tracks[s], b, e, strategy, sig, profile, interval, settings)
    return [_finish(x, tr, settings) for x, tr in zip(listings, tracks, strict=True)]


def _later(sig: Signals, by: int, frame: BarFrame, profile: TraderProfile) -> Signals:
    """``sig`` ``by`` bars later; for a profile flat at the close, not into the next session."""
    n = len(frame)
    at = np.maximum(np.arange(n) - by, 0)
    kept = np.arange(n) >= by
    if not profile.overnight and frame.session is not None:
        kept &= frame.session[at] == frame.session

    def base(x: FloatArray | None) -> FloatArray | None:
        return None if x is None else np.where(kept, x[at], np.nan)

    return Signals(
        *(getattr(sig, name)[at] & kept for name in SIGNAL_NAMES),
        long_at=base(sig.long_at),
        short_at=base(sig.short_at),
    )


def _cut(frame: BarFrame, start: int) -> int:
    """The first bar a run from ``start`` is built on (``LONG``)."""
    return max(0, start - WARM) if len(frame) > LONG else 0


def _finish(x: Listing, track: _Track, settings: Settings) -> SymbolRun:
    if track.first is None:
        return SymbolRun(x.info, track.sharpes, None, None, None, math.nan, None, None)
    frame, b, e = x.frame, track.first, track.end
    years = float(frame.time[e - 1] - frame.time[b]) / YEAR_SECONDS
    per_year = (e - b - 1) / years if years > 0 else math.nan
    curve, grown = np.asarray(track.curve), idle(frame.time[:e], b, settings.calc)
    metrics = compute(
        curve,
        track.trades,
        np.asarray(track.in_market, dtype=np.bool_),
        years,
        per_year,
        settings.capital,
        idle=grown,
    )
    held_equity, held = hold(frame.take(slice(0, e)), b, settings, x.info)
    return SymbolRun(
        x.info,
        track.sharpes,
        curve,
        metrics,
        held,
        per_year,
        day_of(frame.time[b]),
        day_of(frame.time[e - 1]),
        decided(track.trades),
        b,
        tuple(track.placed),
        held_equity,
        grown,
    )


@dataclass(frozen=True, slots=True)
class Held:
    """The model on one symbol's holdout, and buy-and-hold over the same bars."""

    info: SymbolInfo
    metrics: Metrics
    held: Metrics
    equity: FloatArray | None = None  # from the holdout's first bar (AG5's daily returns)
    start: int = 0
    trades: tuple[Trade, ...] = ()  # AG6's (one still open at the end: reason "end")
    held_equity: FloatArray | None = None  # buy-and-hold's over the same bars (BT1)
    idle: FloatArray | None = None  # the growth of idle cash over them (BT1)


def on_holdout(
    model: RulesStrategy,
    listings: Sequence[Listing],
    profile: TraderProfile,
    interval: Interval,
    settings: Settings,
    holdout: int,
) -> list[Held]:
    """``model`` traded from the holdout's first bar of each symbol (its signals on every bar up to
    the run's last day: causal), where it has two bars at least."""
    out: list[Held] = []
    for x in listings:
        h = session_opening(x.frame.session, int(np.searchsorted(x.frame.time, holdout)))
        if len(x.frame) - h < 2:  # noqa: PLR2004
            continue
        try:
            t = trade(
                x.frame,
                interval,
                profile,
                x.info,
                rule_signals(model, x.source),
                model,
                settings,
                h,
            )
        except (ChartLabError, ValueError):
            continue
        r = t.result
        held_equity, held = hold(x.frame, h, settings, x.info)
        out.append(Held(x.info, t.metrics, held, r.equity, h, tuple(r.trades), held_equity, r.idle))
    return out
