r"""The first research (NT5, ADR 0168): "what happened after X?" on a set of symbols. Pure
functions; ``app.api.event_research`` reads the bars, marks the occurrences and runs this in a
worker process. An illustration of the past, not a backtest and not financial advice.

**Occurrences.** A bar :math:`t` where X holds on its close: the filters' verdict true (LP9's
three-valued groups, NT3's expressions; an undecided bar is not an occurrence), the bar inside the
time window, inside the window around a calendar event, and (the research universe) the symbol a
member of the index that day. X at :math:`t` reads only bars :math:`\le t`.

**Forward return.** Entry at the next bar's open, :math:`E = O_{t+1}` (DT1's and NT4's, never the
occurrence's own close), out at the close :math:`h` bars on, :math:`X = C_{t+h}` (the window ends
where G1's does), for the side :math:`s` (:math:`+1` long, :math:`-1` short): gross
:math:`g = s(X - E)/E` and net as the engine prices fills (``setup_history.net_r``): the entry at
:math:`E(1 + s(\varepsilon + h_{in}))`, the exit at :math:`X(1 - s(\varepsilon + h_{out}))`, each
paying the commission :math:`c` of its value. A bar may enter only when its next bar does
(``setup_history.eligible``: intraday, in the same session). :math:`t + h` past the last bar: the
window is open and the occurrence is not counted. **MFE and MAE**: the best and worst gross return
held over the window (DT1's walk, ``setup_history.walk``, with no stop and no target).

**Baseline**: every eligible bar of the same symbols, net, the same way (DT1's random bar).

**Episodes** (G1's rule, ``events.keep_episodes``): at each horizon an occurrence counts only at
least :math:`h` bars after the symbol's last counted one, so its counted windows
:math:`[t + 1, t + h]` never overlap (NT4's follow-up takes its next trade on the bar the last one
exits, the same bars); the mean, median, quantiles, hit rate (net > 0, Wilson), MFE and MAE are on
them.

**The test.** Each counted occurrence's excess :math:`x_i = r_i - \bar b_{sym(i)}` over its
symbol's baseline mean (the **edge** is their mean), clustered by date (the UTC day, intraday
too): occurrences on one date across symbols are one observation. The stationary block bootstrap
of the dates in order (``evaluation.family_means``, Settings > Quant's block, Settings >
Calculations' draws and seed) draws each date's sums :math:`(\sum r_i, \sum x_i, n_d)` together;
a draw's mean is :math:`\sum^* r / \sum^* n` (a ratio: the occurrences' mean, as shown), which
gives the interval of the mean net and of the edge, and the two-sided p
:math:`(1 + \#\{|\bar x^*_b - \bar x| \ge |\bar x|\}) / (B + 1)` (``evaluation.tail``). Beside it, a
check on **every** occurrence (no episodes): Newey-West on its date series with
:math:`\max(h - 1, \dots)` lags (``ranking.newey_west``), which corrects for the overlap instead.

**Random times.** For each symbol and year, as many bars as it has counted occurrences, drawn with
replacement from its eligible bars, the mean net of all of them; the draws' mean, their 5 to 95 %
and the percentile of the real mean among them.

**The family.** Every p of the run (the whole set and each symbol with the minimum, at every
horizon and every swept value) through ``evaluation.fdr`` (Benjamini-Hochberg or -Yekutieli):
:math:`q \le q^*` is a finding.

**Splits.** By the occurrence's year, and by G1's ``regime`` at its bar (trend, random,
reversion). **The path**: at each bar :math:`k = 1 \dots H` after the occurrence the gross
:math:`s(C_{t+k} - E)/E` of the counted ones at the longest horizon, its mean and its 10 and 90 %,
and the baseline's mean.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from app.analysis import setup_history as sh
from app.analysis.events import keep_episodes
from app.analysis.ranking import newey_west
from app.analysis.volatility import wilson
from app.backtest.evaluation import FdrMethod, family_means, fdr, tail
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.models.event_research import (
    EventPathPoint,
    GroupStats,
    HorizonStats,
    Occurrence,
    Side,
    SymbolHorizon,
    SymbolStats,
    Variant,
)
from app.models.follow_ups import Bounds

Bools = npt.NDArray[np.bool_]
QUANTILES = (5.0, 25.0, 50.0, 75.0, 95.0)
REGIMES = {-1.0: "reversion", 0.0: "random", 1.0: "trend"}
#: The occurrences kept for the table and the CSV (the newest).
MAX_OCCURRENCES = 2_000


@dataclass(frozen=True, slots=True)
class SymbolInput:
    """One symbol's bars and its occurrences: ``signals`` one per variant, ``eligible`` the bars
    an entry may follow, ``regime`` G1's label at each bar (None: not split)."""

    symbol: str
    frame: BarFrame
    signals: tuple[Bools, ...]
    eligible: Bools
    costs: sh.Costs = field(default_factory=sh.Costs)
    regime: FloatArray | None = None


@dataclass(frozen=True, slots=True)
class Config:
    horizons: tuple[int, ...]
    side: Side = "long"
    minimum: int = 20
    draws: int = 1000
    seed: int = 0
    block: int = 21
    fdr_q: float = 0.10
    fdr_method: FdrMethod = "bh"


@dataclass(frozen=True, slots=True)
class Forward:
    """Every bar's forward return at one horizon (``valid``: a complete window)."""

    valid: Bools
    net: FloatArray
    gross: FloatArray


def _sign(side: Side) -> int:
    return 1 if side == "long" else -1


def forward(frame: BarFrame, eligible: Bools, h: int, side: Side, costs: sh.Costs) -> Forward:
    """The net and gross return of entering at :math:`O_{t+1}` and leaving at :math:`C_{t+h}`
    (module docstring), for every bar; ``valid`` where ``eligible`` and the window is complete."""
    n = len(frame)
    net, gross = np.full(n, np.nan), np.full(n, np.nan)
    valid = np.zeros(n, dtype=np.bool_)
    m = max(n - h, 0)
    if m == 0:
        return Forward(valid, net, gross)
    t = np.arange(m)
    entry, out = frame.open[t + 1], frame.close[t + h]
    half_in = np.zeros(m) if costs.half_open is None else costs.half_open[t + 1]
    half_out = np.zeros(m) if costs.half_close is None else costs.half_close[t + h]
    s = _sign(side)
    with np.errstate(all="ignore"):
        net[:m] = sh.net_r(entry, out, entry, s, costs, half_in, half_out)
        gross[:m] = s * (out - entry) / entry
    valid[:m] = eligible[:m] & np.isfinite(net[:m]) & (entry > 0)
    return Forward(valid, net, gross)


def excursions(
    frame: BarFrame, bars: IntArray, h: int, side: Side, costs: sh.Costs, last: int | None = None
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """(net, MFE, MAE) of the occurrences at ``bars`` held ``h`` bars (gross fractions of the
    entry) by DT1's walk with no levels; ``last`` cuts the window there (an open one)."""
    if len(bars) == 0:
        empty = np.empty(0)
        return empty, empty, empty
    e = bars + 1
    end = e + h - 1 if last is None else np.minimum(e + h - 1, last)
    s = _sign(side)
    with np.errstate(all="ignore"):  # no level: DT1's R columns, unread
        p = sh.walk(
            frame,
            e,
            frame.open[e],
            np.full(len(e), np.inf),
            np.full(len(e), -np.inf),
            end,
            np.ones(len(e), dtype=np.bool_),
            h,
            side,
            costs,
        )
        return p.ret_net, s * np.expm1(s * p.x_best), s * np.expm1(s * p.x_worst)


# --- statistics ---------------------------------------------------------------------------------


def _num(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def clustered(keys: IntArray, x: FloatArray) -> tuple[IntArray, FloatArray]:
    """The mean of ``x`` at each distinct key, the keys in order."""
    u, inverse = np.unique(keys, return_inverse=True)
    return u, np.bincount(inverse, weights=x) / np.bincount(inverse)


@dataclass(frozen=True, slots=True)
class Test:
    mean_ci: Bounds | None
    edge_ci: Bounds | None
    p: float | None
    dates: int


def bootstrap_test(keys: IntArray, net: FloatArray, excess: FloatArray, cfg: Config) -> Test:
    """The date-clustered block bootstrap (module docstring): each date's sums and count drawn
    together, each draw's mean their ratio, so the intervals are of the occurrences' means."""
    days, inverse = np.unique(keys, return_inverse=True)
    if len(days) < 2:  # noqa: PLR2004 - a spread needs two dates
        return Test(None, None, None, len(days))
    sums = np.column_stack([
        np.bincount(inverse, weights=net),
        np.bincount(inverse, weights=excess),
        np.bincount(inverse).astype(np.float64),
    ])  # fmt: skip
    drawn = family_means(sums, cfg.block, cfg.draws, cfg.seed)
    star = drawn[:, :2] / drawn[:, 2:]
    lo, hi = np.percentile(star, (2.5, 97.5), axis=0)
    xbar = float(excess.mean())
    p = float(tail(np.abs(star[:, 1:] - xbar), abs(xbar))[0])
    return Test(Bounds(low=lo[0], high=hi[0]), Bounds(low=lo[1], high=hi[1]), p, len(days))


def groups(labels: Sequence[str], net: FloatArray, order: bool = False) -> list[GroupStats]:
    """Count, mean net and hit rate of each label, in the labels' first order (``order``: sorted,
    the years across symbols)."""
    out: list[GroupStats] = []
    lab = np.asarray(labels)
    for name in sorted(set(labels)) if order else dict.fromkeys(labels):
        x = net[lab == name]
        out.append(GroupStats(label=name, n=len(x), mean_net=float(x.mean()),
                              hit_rate=float((x > 0).mean())))  # fmt: skip
    return out


@dataclass
class Pool:
    """One horizon's occurrences across the symbols (counted, and all for the check)."""

    net: list[FloatArray] = field(default_factory=list[FloatArray])
    gross: list[FloatArray] = field(default_factory=list[FloatArray])
    excess: list[FloatArray] = field(default_factory=list[FloatArray])
    keys: list[IntArray] = field(default_factory=list[IntArray])
    mfe: list[FloatArray] = field(default_factory=list[FloatArray])
    mae: list[FloatArray] = field(default_factory=list[FloatArray])
    years: list[str] = field(default_factory=list[str])
    regimes: list[str] = field(default_factory=list[str])
    all_excess: list[FloatArray] = field(default_factory=list[FloatArray])
    all_keys: list[IntArray] = field(default_factory=list[IntArray])
    base: list[FloatArray] = field(default_factory=list[FloatArray])
    random: FloatArray | None = None  # each draw's summed net
    random_n: int = 0


def _cat(parts: list[FloatArray]) -> FloatArray:
    return np.concatenate(parts).astype(np.float64) if parts else np.empty(0)


def _keys(parts: list[IntArray]) -> IntArray:
    return np.concatenate(parts).astype(np.int64) if parts else np.empty(0, dtype=np.int64)


def _years(times: IntArray) -> IntArray:
    """The calendar year of UTC times (``datetime64``, exact)."""
    return times.astype("datetime64[s]").astype("datetime64[Y]").astype(np.int64) + 1970


def horizon_stats(h: int, pool: Pool, cfg: Config) -> HorizonStats:
    """One horizon's answer from its pool (module docstring)."""
    net = _cat(pool.net)
    base = _cat(pool.base)
    n = len(net)
    stats = HorizonStats(
        horizon=h,
        n=n,
        too_few=n < cfg.minimum,
        baseline_n=len(base),
        baseline_mean=_num(float(base.mean())) if len(base) else None,
        baseline_hit=_num(float((base > 0).mean())) if len(base) else None,
    )
    all_keys = _keys(pool.all_keys)
    if len(all_keys):
        _, series = clustered(all_keys, _cat(pool.all_excess))
        nw = newey_west(series, h)
        stats.nw_t, stats.nw_p, stats.nw_n = _num(nw.t), _num(nw.p), nw.days
    if stats.too_few:
        return stats
    keys = _keys(pool.keys)
    excess = _cat(pool.excess)
    test = bootstrap_test(keys, net, excess, cfg)
    hits = float((net > 0).sum())
    stats.mean_net, stats.median_net = float(net.mean()), float(np.median(net))
    stats.mean_gross = float(_cat(pool.gross).mean())
    stats.quantiles = [float(q) for q in np.percentile(net, QUANTILES)]
    stats.hit_rate = hits / n
    stats.hit_ci = Bounds(low=wilson(hits, n)[0], high=wilson(hits, n)[1])
    stats.mfe = float(_cat(pool.mfe).mean())
    stats.mae = float(_cat(pool.mae).mean())
    stats.edge = float(excess.mean())
    stats.mean_ci, stats.edge_ci, stats.p, stats.dates = (
        test.mean_ci, test.edge_ci, test.p, test.dates
    )  # fmt: skip
    if pool.random is not None and pool.random_n:
        means = pool.random / pool.random_n
        lo, hi = np.percentile(means, (5, 95))
        stats.random_mean = float(means.mean())
        stats.random_band = Bounds(low=float(lo), high=float(hi))
        below = float((means < stats.mean_net).sum() + 0.5 * (means == stats.mean_net).sum())
        stats.random_percentile = 100 * below / len(means)
    stats.years = groups(pool.years, net, order=True)
    if pool.regimes:
        stats.regimes = groups(pool.regimes, net)
    return stats


def _draws(
    rng: np.random.Generator, base: FloatArray, pool_years: IntArray, occ_years: IntArray, d: int
) -> tuple[FloatArray, int]:
    """Matched random times of one symbol: per year as many of its eligible bars as it has
    counted occurrences, with replacement; each draw's summed net and the count drawn."""
    total, count = np.zeros(d), 0
    for year, k in zip(*np.unique(occ_years, return_counts=True), strict=True):
        choices = base[pool_years == year]
        if len(choices) == 0:
            continue
        total += choices[rng.integers(0, len(choices), size=(d, int(k)))].sum(axis=1)
        count += int(k)
    return total, count


@dataclass(frozen=True, slots=True)
class Result:
    variants: list[Variant]
    occurrences: list[Occurrence]
    occurrences_total: int
    family: int  # the p-values in the FDR family


#: One symbol's occurrences of one variant for the table: (symbol index, variant, bars, nets
#: per horizon, counted per horizon).
Rows = tuple[int, int, IntArray, FloatArray, Bools]


class _Study:
    """The pools filled one symbol at a time (``study``)."""

    def __init__(self, variants: int, cfg: Config) -> None:
        self.cfg = cfg
        self.hmax = max(cfg.horizons)
        self.sign = _sign(cfg.side)
        self.rng = np.random.default_rng(cfg.seed)
        self.pools = [[Pool() for _ in cfg.horizons] for _ in range(variants)]
        self.symbols: list[list[tuple[str, list[SymbolHorizon]]]] = [[] for _ in range(variants)]
        self.paths: list[list[FloatArray]] = [[] for _ in range(variants)]
        self.base_path = np.zeros(self.hmax)
        self.base_path_n = 0
        self.table: list[Rows] = []

    def _gross_path(self, frame: BarFrame, bars: IntArray) -> FloatArray:
        """:math:`s(C_{t+k} - E)/E` for :math:`k = 1 \\dots H`, one row a bar."""
        k = np.arange(1, self.hmax + 1)
        entry = frame.open[bars + 1]
        return self.sign * (frame.close[bars[:, None] + k] / entry[:, None] - 1)

    def add(self, at: int, s: SymbolInput) -> None:
        cfg, frame, n = self.cfg, s.frame, len(s.frame)
        if n < 2:  # noqa: PLR2004 - an entry needs a next bar
            return
        fw = [forward(frame, s.eligible, h, cfg.side, s.costs) for h in cfg.horizons]
        years = _years(frame.time)
        # shortcut: the UTC day is the trading day; a session across UTC midnight would split
        days = frame.time // SECONDS_PER_DAY
        means = [float(f.net[f.valid].mean()) if f.valid.any() else math.nan for f in fw]
        for i, f in enumerate(fw):
            for pools in self.pools:
                pools[i].base.append(f.net[f.valid])
        longest = np.flatnonzero(fw[cfg.horizons.index(self.hmax)].valid)
        if len(longest):  # one bar ahead at a time: every bar times H would not fit
            entry = frame.open[longest + 1]
            for k in range(1, self.hmax + 1):
                self.base_path[k - 1] += self.sign * (frame.close[longest + k] / entry - 1).sum()
            self.base_path_n += len(longest)
        can_enter = np.zeros(n, dtype=np.bool_)
        can_enter[:-1] = s.eligible[:-1]
        for v, signal in enumerate(s.signals):
            every = np.flatnonzero(signal & can_enter)
            rows: list[SymbolHorizon] = []
            counted = np.zeros((len(every), len(fw)), dtype=np.bool_)
            for i, f in enumerate(fw):
                kept = self._horizon(v, i, s, f, every, years, days, means[i])
                counted[:, i] = np.isin(every, kept.bars)
                rows.append(kept.row)
            if len(every):
                self.symbols[v].append((s.symbol, rows))
            nets = np.column_stack([np.where(f.valid[every], f.net[every], np.nan) for f in fw])
            self.table.append((at, v, every, nets, counted))

    def _horizon(
        self, v: int, i: int, s: SymbolInput, f: Forward, every: IntArray, years: IntArray,
        days: IntArray, mean: float,
    ) -> _Kept:  # fmt: skip
        cfg, frame, h = self.cfg, s.frame, self.cfg.horizons[i]
        cand = every[f.valid[every]]
        kept = keep_episodes(cand, h - 1)  # t' - t >= h: windows [t + 1, t + h] apart
        pool = self.pools[v][i]
        excess = f.net[kept] - mean
        net, mfe, mae = excursions(frame, kept, h, cfg.side, s.costs)
        pool.net.append(net)
        pool.gross.append(f.gross[kept])
        pool.excess.append(excess)
        pool.keys.append(days[kept])
        pool.mfe.append(mfe)
        pool.mae.append(mae)
        pool.years.extend(str(y) for y in years[kept].tolist())
        if s.regime is not None:
            pool.regimes.extend(REGIMES.get(float(r), "warm-up") for r in s.regime[kept].tolist())
        pool.all_excess.append(f.net[cand] - mean)
        pool.all_keys.append(days[cand])
        draws, count = _draws(self.rng, f.net[f.valid], years[f.valid], years[kept], cfg.draws)
        pool.random = draws if pool.random is None else pool.random + draws
        pool.random_n += count
        if h == self.hmax and len(kept):
            self.paths[v].append(self._gross_path(frame, kept))
        some = len(kept) > 0
        row = SymbolHorizon(
            n=len(kept),
            mean_net=float(net.mean()) if some else None,
            hit_rate=float((net > 0).mean()) if some else None,
            p=bootstrap_test(days[kept], net, excess, cfg).p if len(kept) >= cfg.minimum else None,
        )
        return _Kept(kept, row)

    def variants(self) -> tuple[list[Variant], int]:
        """Each variant's answer with the run's FDR (module docstring); the family's size."""
        cfg = self.cfg
        built = [
            [horizon_stats(h, pools[i], cfg) for i, h in enumerate(cfg.horizons)]
            for pools in self.pools
        ]
        family: list[HorizonStats | SymbolHorizon] = []
        for v, stats in enumerate(built):
            for i, st in enumerate(stats):
                family += [st] if st.p is not None else []
                family += [r[i] for _, r in self.symbols[v] if r[i].p is not None]
        qs = fdr(np.asarray([x.p for x in family], dtype=np.float64), cfg.fdr_method)
        for x, q in zip(family, qs.tolist(), strict=True):
            x.q = q
            if isinstance(x, HorizonStats):
                x.significant = q <= cfg.fdr_q
        return [
            Variant(
                value=None,
                horizons=built[v],
                symbols=[SymbolStats(symbol=sym, horizons=rows) for sym, rows in self.symbols[v]],
                path=_path(self.paths[v], self.base_path, self.base_path_n, self.hmax),
            )
            for v in range(len(built))
        ], len(family)


@dataclass(frozen=True, slots=True)
class _Kept:
    bars: IntArray
    row: SymbolHorizon


def study(symbols: Sequence[SymbolInput], cfg: Config) -> Result:
    """The whole answer (module docstring) over ``symbols``; a symbol without bars adds nothing."""
    run = _Study(max((len(s.signals) for s in symbols), default=1), cfg)
    for at, s in enumerate(symbols):
        run.add(at, s)
    variants, family = run.variants()
    occurrences, total = _table(symbols, run.table, run.hmax, cfg.side)
    return Result(variants, occurrences, total, family)


def _table(
    symbols: Sequence[SymbolInput],
    table: list[Rows],
    hmax: int,
    side: Side,
) -> tuple[list[Occurrence], int]:
    """The newest ``MAX_OCCURRENCES`` occurrences of every variant, with their MFE and MAE at the
    longest horizon (or to the last bar), and how many there are."""
    if not table:
        return [], 0
    who = np.concatenate([np.full(len(b), w) for w, _, b, _, _ in table]).astype(np.int64)
    variant = np.concatenate([np.full(len(b), v) for _, v, b, _, _ in table]).astype(np.int64)
    bar = np.concatenate([b for _, _, b, _, _ in table]).astype(np.int64)
    nets = np.concatenate([x for _, _, _, x, _ in table])
    counted = np.concatenate([c for _, _, _, _, c in table])
    times = np.concatenate([symbols[w].frame.time[b] for w, _, b, _, _ in table]).astype(np.int64)
    newest = np.argsort(-times, kind="stable")[:MAX_OCCURRENCES]
    mfe, mae = np.full(len(who), np.nan), np.full(len(who), np.nan)
    for w in [int(x) for x in np.unique(who[newest])]:
        rows = newest[who[newest] == w]
        s = symbols[w]
        _, mfe[rows], mae[rows] = excursions(
            s.frame, bar[rows], hmax, side, s.costs, last=len(s.frame) - 1
        )
    out: list[Occurrence] = []
    for r in newest.tolist():
        s = symbols[int(who[r])]
        out.append(Occurrence(
            symbol=s.symbol,
            time=int(times[r]),
            variant=int(variant[r]),
            entry=float(s.frame.open[int(bar[r]) + 1]),
            nets=[_num(float(x)) for x in nets[r]],
            counted=[bool(c) for c in counted[r]],
            mfe=_num(float(mfe[r])),
            mae=_num(float(mae[r])),
        ))  # fmt: skip
    return out, len(who)


def _path(rows: list[FloatArray], base: FloatArray, base_n: int, hmax: int) -> list[EventPathPoint]:
    g = np.concatenate(rows) if rows else np.empty((0, hmax))
    out: list[EventPathPoint] = []
    for k in range(hmax):
        col = g[:, k]
        col = col[np.isfinite(col)]
        lo, hi = np.percentile(col, (10, 90)) if len(col) else (math.nan, math.nan)
        out.append(
            EventPathPoint(
                bar=k + 1,
                mean=_num(float(col.mean())) if len(col) else None,
                low=_num(float(lo)),
                high=_num(float(hi)),
                baseline=_num(float(base[k] / base_n)) if base_n else None,
            )
        )
    return out


# --- the windows --------------------------------------------------------------------------------


def around_mask(closes: IntArray, known: IntArray, start: int, end: int) -> Bools:
    r"""Bars ``start`` to ``end`` from each event's bar 0: the first bar whose close comes after
    the instant :math:`\tau` the event was known (``known``, UTC s), :math:`i_0 =
    \min\{i : \text{close}_i > \tau\}`; a negative ``start`` only for events published in advance
    (the caller's rule). A bar marked at :math:`i \ge i_0` reads events known before its close."""
    n = len(closes)
    out = np.zeros(n, dtype=np.bool_)
    i0 = np.searchsorted(closes, known, side="right")
    for k in range(start, end + 1):
        i = i0 + k
        out[i[(i >= 0) & (i < n)]] = True
    return out
