r"""The meta-label filter (AG6, ADR 0097): a second model that reads a saved model's trades and
says which of them to take. Shown only (answer 92): no trade of any account or agent moves.

**The trades** are the model's record's (``app.agent.record``: its family walked forward again,
then the model on its holdout), one row a trade, labelled :math:`y = 1` when the engine closed it
at a net return above 0 (both fills' costs in).

**The features** are read at the close before the entry's bar (bars at or before the decision
only), each ``NaN`` where unknown: the regime as the variance ratio's :math:`z` (the statistic
``regime`` cuts its labels from), the volatility percentile (``hv_percentile``), the forecast's
P(up) at the profile's horizon (``forecast``, ``families.FORECAST``), the bar's headlines
(``news``), the order-flow imbalance (``order_flow``) and the spread: the median quoted spread
(bps) of the last day sampled before the decision's day (``SpreadProfiles.daily``, answer 96).

**The weights** are the trades' average uniqueness in calendar time (López de Prado): with
:math:`c(\tau)` the record's trades held at instant :math:`\tau`,

.. math:: u_i = \frac{1}{|T_i|} \int_{T_i} \frac{d\tau}{c(\tau)}.

**The walk** (answers 94, 95): a refit at the start of each of the leaderboard's out-of-sample
windows and of the holdout, on every trade whose label was known the profile's reversal window
:math:`H` before the window starts (its exit bar :math:`e` with :math:`t_{e+H} < T_k`: purged and
embargoed, expanding), says which of the window's trades to take (``meta_models.refit``: none,
linear or GAM; take when :math:`pW - (1 - p)L > 0`). One more refit, on every trade known at the
record's end, gives the tickets' line.

**With and without**: a trade passed on is flat over its span (each bar's return from its entry
bar to its exit bar made 0; an exit's bar that another trade enters on is that one's, as it
holds the close), and the record's daily returns as AG5's.

**The null** (answer 97): over the windows where a model was fitted, the mean net return of the
trades taken against ``DRAWS`` random filters that take as many of each window's trades (seed
0): :math:`p = (1 + \#\{\bar r^* \ge \bar r\}) / (1 + N)`; an edge under ``ALPHA``.

**Trials**: the filter's configuration (``RULE``) is one trial under ``meta:<profile>`` on each
symbol, its annual Sharpe the symbol's filtered daily returns'. Both curves' Deflated Sharpe
counts the profile's leaderboard trials and those, pooled on each symbol (the most of a symbol,
the symbols' mean variance).
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal, cast

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, Field

from app.agent.evaluate import (
    MIN_TRADES,
    SESSIONS,
    CalibrationOut,
    Enough,
    SharpeOut,
    TradesOut,
    calibration_out,
    enough,
    sharpe_out,
    trades_out,
)
from app.agent.recommend import TicketFilter
from app.agent.record import Adjust, Background, ModelWalk, record_of, walk_model
from app.analysis import meta_models as mm
from app.analysis.walk import NEVER, known_at, trainable
from app.api import trials as tr
from app.backtest import evaluation as stats
from app.backtest.cash import earned
from app.backtest.engine import Trade
from app.backtest.families import FORECAST
from app.backtest.profiles import PROFILES
from app.backtest.signals import IndicatorSource, bar_days
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.models.bars import FloatArray, IntArray
from app.models.calc import DRAWS, SEED
from app.models.symbols import SymbolInfo
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

BoolArray = npt.NDArray[np.bool_]
#: (days, the median quoted spread of each in bps) of a symbol's samples.
Spread = Callable[[SymbolInfo], tuple[IntArray, FloatArray]]

FEATURES: tuple[tuple[str, str], ...] = (
    ("regime", "Regime (variance ratio z)"),
    ("volatility", "Volatility percentile"),
    ("forecast", "Forecast P(up), %"),
    ("news", "Headlines a bar"),
    ("flow", "Order-flow imbalance, %"),
    ("spread", "Spread, bps"),
)
_READS = (
    ("variance_ratio", "z"),
    ("hv_percentile", "rank"),
    ("forecast", "p_up"),
    ("news", "count"),
    ("order_flow", "imbalance"),
)
ALPHA = 0.05
POINTS = 25  # a curve's points: quantiles of the training values
SHOWN = 200  # the newest trades the API returns


def rule(m: mm.Minimums) -> str:
    """The filter's rule in words: another value of a minimum is another rule (DEF7)."""
    return (
        f"meta-label 1: events {m.events}, known {mm.MIN_KNOWN}, EPV {float(m.epv_gam)}/"
        f"{float(m.epv_up)}/{float(m.epv_down)}, {mm.BASIS} cubic B-splines on ranks, REML "
        "(Fellner-Schall), uniqueness weights, embargo H, take when pW - (1 - p)L > 0"
    )


def rule_hash(m: mm.Minimums) -> str:
    return hashlib.sha1(rule(m).encode()).hexdigest()[:12]  # noqa: S324 - a name


RULE = rule(mm.DEFAULT_MINIMUMS)
RULE_HASH = rule_hash(mm.DEFAULT_MINIMUMS)


class FilterRefit(BaseModel):
    first: date | None = Field(description="Its window's first day; null: the record's end")
    trades: int = Field(description="The trades it was fitted on")
    wins: int
    losses: int
    choice: mm.Choice
    why: str | None = Field(description="No filter: why")
    epv: float | None
    edf: float | None = Field(description="The GAM's effective degrees of freedom")
    left_out: list[str] = Field(description="Features known on too few trades, or constant")
    tested: int = Field(description="Its window's trades")
    taken: int


class FilterTrade(BaseModel):
    symbol: str
    day: date = Field(description="Its decision's day")
    side: int
    ret: float = Field(description="Net, a fraction")
    holdout: bool
    refit: int = Field(description="Its window's refit")
    p: float | None = Field(description="P(earn); null: no filter")
    taken: bool
    weight: float = Field(description="Its average uniqueness")
    features: list[float | None]


class FilterSide(BaseModel):
    sharpe: SharpeOut
    deflated: float | None = Field(description="Among the profile's trials and the filter's")
    trades: TradesOut


class FilterNull(BaseModel):
    enough: Enough = Field(description="The trades taken where a model was fitted")
    mean: float | None = Field(description="Their mean net return, %")
    random: float | None = Field(description="The random filters' mean, %")
    p: float | None
    edge: bool | None


class FilterCurve(BaseModel):
    feature: str
    label: str
    x: list[float] = Field(description="The feature's own values")
    effect: list[float] = Field(description="Its term in the log-odds")
    sd: list[float] = Field(description="The term's posterior deviation")
    slope: float | None = Field(description="The linear model's coefficient (a rank's sd)")
    slope_sd: float | None


class MetaFilter(BaseModel):
    rule: str = Field(description="The fixed rule's hash (ADR 0097)")
    exact: bool = Field(description="The record was walked as its leaderboard run was")
    holdout_from: date
    days: list[int] = Field(description="Each return's day (days since 1970-01-01)")
    without: list[float] = Field(description="The record's daily returns, every trade")
    filtered: list[float] = Field(description="The same, the trades passed on made flat")
    unfiltered_stats: FilterSide
    filtered_stats: FilterSide
    null: FilterNull
    refits: list[FilterRefit]
    current: FilterRefit = Field(description="The tickets' refit, at the record's end")
    curves: list[FilterCurve] = Field(description="The current refit's features")
    calibration: CalibrationOut = Field(description="P(earn) against the trades' outcomes")
    trades: list[FilterTrade] = Field(description="The newest, each with its own log")
    total: int = Field(description="The record's trades")
    taken: int
    blocked: int
    trials: int = Field(description="The Deflated Sharpe's")


class FilterState(BaseModel):
    status: Literal["ready", "computing", "failed"]
    filter: MetaFilter | None = None
    note: str | None = Field(default=None, description="Why it failed")


# --- Features and weights ---------------------------------------------------------------------


def spread_before(days: IntArray, bps: FloatArray, at: IntArray) -> FloatArray:
    """The spread of the last sampled day before each day ``at`` (NaN: none)."""
    i = np.searchsorted(days, at, side="left") - 1
    if len(days) == 0:
        return np.full(len(at), np.nan)
    return np.where(i >= 0, bps[np.maximum(i, 0)], np.nan)


def features(
    source: IndicatorSource, profile: str, spread: tuple[IntArray, FloatArray], at: IntArray
) -> mm.Matrix:
    """The features (module docstring) at bars ``at`` of ``source``'s bars, a row each."""
    out = np.full((len(at), len(FEATURES)), np.nan)
    for j, (indicator, output) in enumerate(_READS):
        params = FORECAST[profile] if indicator == "forecast" else {}
        try:
            out[:, j] = np.asarray(source(indicator, None, params)[output], np.float64)[at]
        except ValueError:  # bars it cannot read: unknown
            continue
    out[:, -1] = spread_before(*spread, bar_days(source.frame, source.interval)[at])
    return out


def uniqueness(start: IntArray, end: IntArray) -> FloatArray:
    """Each span's average uniqueness (module docstring); a span under a second lasts one."""
    end = np.maximum(end, start + 1)
    edges = np.unique(np.concatenate([start, end]))
    a, b = np.searchsorted(edges, start), np.searchsorted(edges, end)
    held = np.cumsum(np.bincount(a, minlength=len(edges)) - np.bincount(b, minlength=len(edges)))
    share = np.divide(np.diff(edges), held[:-1], out=np.zeros(len(edges) - 1), where=held[:-1] > 0)
    cum = np.concatenate(([0.0], np.cumsum(share)))
    return (cum[b] - cum[a]) / (end - start)


@dataclass(frozen=True, slots=True, eq=False)
class Rows:
    """The record's trades in entry order (module docstring)."""

    symbol: list[str]
    trade: list[Trade]
    holdout: BoolArray
    day: IntArray  # the decision's day
    start: IntArray  # the entry bar's time, s
    known: IntArray  # the time its label is known H bars on (NEVER: not by the end)
    ret: FloatArray
    weight: FloatArray
    raw: mm.Matrix


def rows_of(walk: ModelWalk, spread: Spread) -> Rows:
    h = PROFILES[walk.profile].reversal_window
    parts: list[tuple[str, Trade, bool, int, int, int, FloatArray]] = []
    ends: list[int] = []
    for x in walk.listings:
        mine = [(t, False) for r in walk.walked.runs if r.info is x.info for t in r.trades]
        mine += [(t, True) for held in walk.held if held.info is x.info for t in held.trades]
        mine = [(t, ho) for t, ho in mine if t.entry_index >= 1]
        if not mine:
            continue
        frame = x.frame
        at = np.array([t.entry_index - 1 for t, _ in mine])
        raw = features(x.source, walk.profile.value, spread(x.info), at)
        days = bar_days(frame, walk.interval)
        known = known_at(np.array([t.exit_index for t, _ in mine]), h, frame.time)
        for k, (t, ho) in enumerate(mine):
            start = int(frame.time[t.entry_index])
            parts.append((x.info.symbol, t, ho, int(days[at[k]]), start, int(known[k]), raw[k]))
            ends.append(int(frame.time[t.exit_index]))
    order = sorted(range(len(parts)), key=lambda i: (parts[i][4], parts[i][0]))
    start = np.array([parts[i][4] for i in order], dtype=np.int64)
    return Rows(
        symbol=[parts[i][0] for i in order],
        trade=[parts[i][1] for i in order],
        holdout=np.array([parts[i][2] for i in order], dtype=np.bool_),
        day=np.array([parts[i][3] for i in order], dtype=np.int64),
        start=start,
        known=np.array([parts[i][5] for i in order], dtype=np.int64),
        ret=np.array([parts[i][1].ret for i in order]),
        weight=uniqueness(start, np.array([ends[i] for i in order], dtype=np.int64)),
        raw=np.array([parts[i][6] for i in order]).reshape(len(order), len(FEATURES)),
    )


# --- The walk and the null ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True, eq=False)
class FilterWalk:
    refits: list[mm.Refit]
    window: IntArray  # each row's refit
    p: FloatArray  # NaN: no model
    taken: BoolArray
    current: mm.Refit
    rows: IntArray  # the current refit's training rows


def walk_filter(
    raw: mm.Matrix,
    ret: FloatArray,
    w: FloatArray,
    start: IntArray,
    known: IntArray,
    firsts: IntArray,
    m: mm.Minimums = mm.DEFAULT_MINIMUMS,
) -> FilterWalk:
    """Each window's refit on the trades known before it, on its own trades (module docstring)."""
    y = (ret > 0).astype(np.float64)
    window = np.searchsorted(firsts, start, side="right") - 1
    p, taken = np.full(len(ret), np.nan), np.ones(len(ret), dtype=np.bool_)
    refits: list[mm.Refit] = []
    previous: mm.Choice | None = None
    for k, first in enumerate(firsts):
        train = trainable(known, first)
        r = mm.refit(raw[train], y[train], w[train], ret[train], previous, m)
        refits.append(r)
        previous = r.choice
        test = window == k
        if r.model is not None and test.any():
            p[test] = r.model.predict(raw[test])
            taken[test] = r.take(p[test])
    rows = np.flatnonzero(known < NEVER)
    current = mm.refit(raw[rows], y[rows], w[rows], ret[rows], previous, m)
    return FilterWalk(refits, window, p, taken, current, rows)


def null_test(
    ret: FloatArray,
    window: IntArray,
    taken: BoolArray,
    fitted: BoolArray,
) -> tuple[float, float, float] | None:
    """(the filter's mean net return, the random filters' mean, p) over the ``fitted`` rows
    (module docstring); None: nothing taken there."""
    rng = np.random.default_rng(SEED)
    mine, random, count = 0.0, np.zeros(DRAWS), 0
    for k in np.unique(window[fitted]):
        here = fitted & (window == k)
        r, m = ret[here], int(taken[here].sum())
        if m == 0:
            continue
        if m == len(r):  # all of them: the same sum, not a draw
            mine += float(r.sum())
            random += float(r.sum())
        else:
            mine += float(r[taken[here]].sum())
            random += r[rng.random((DRAWS, len(r))).argsort(axis=1)[:, :m]].sum(axis=1)
        count += m
    if count == 0:
        return None
    random /= count
    mine /= count
    return mine, float(random.mean()), (1 + int(np.sum(random >= mine))) / (1 + DRAWS)


# --- With and without --------------------------------------------------------------------------


def flat(
    equity: FloatArray,
    start: int,
    capital: float,
    trades: Sequence[Trade],
    passed: set[int],
    idle: FloatArray | None = None,
) -> FloatArray:
    """``equity`` (from bar ``start``) with the trades entering at a bar of ``passed`` made flat
    (module docstring): their money is idle cash (``idle``: its growth, BT1)."""
    if not passed:
        return equity
    before = np.concatenate(([capital], equity[:-1]))
    g = np.divide(equity, before, out=np.ones(len(equity)), where=before > 0)
    cash = np.ones(len(equity)) if idle is None else 1 + earned(idle)
    entering = {t.entry_index for t in trades}
    for t in trades:
        if t.entry_index in passed:
            shared = t.exit_index > t.entry_index and t.exit_index in entering
            last = t.exit_index - 1 if shared else t.exit_index
            out = slice(max(t.entry_index - start, 0), last - start + 1)
            g[out] = cash[out]
    return capital * np.cumprod(g)


def adjusts(walk: ModelWalk, rows: Rows, taken: BoolArray) -> tuple[Adjust, Adjust]:
    """(the out-of-sample curves', the holdout's) with the trades passed on made flat."""
    passed: dict[tuple[str, bool], set[int]] = {}
    for i in np.flatnonzero(~taken):
        passed.setdefault((rows.symbol[i], bool(rows.holdout[i])), set()).add(
            rows.trade[i].entry_index
        )
    trades = {(r.info.symbol, False): r.trades for r in walk.walked.runs}
    trades |= {(h.info.symbol, True): h.trades for h in walk.held}
    idle = {(r.info.symbol, False): r.idle for r in walk.walked.runs}
    idle |= {(h.info.symbol, True): h.idle for h in walk.held}
    capital = walk.settings.capital

    def adjust(holdout: bool) -> Adjust:
        def one(symbol: str, start: int, equity: FloatArray) -> FloatArray:
            key = (symbol, holdout)
            return flat(
                equity,
                start,
                capital,
                trades.get(key, ()),
                passed.get(key, set()),
                idle.get(key),
            )

        return one

    return adjust(False), adjust(True)


def _side(r: FloatArray, rets: Sequence[float], trials: tr.Trials) -> FilterSide:
    sharpe = sharpe_out(r)
    deflated = None
    if sharpe.enough.ok:
        value = stats.deflated_sharpe(stats.moments(r), trials.count, trials.variance / SESSIONS)
        deflated = value if math.isfinite(value) else None
    return FilterSide(sharpe=sharpe, deflated=deflated, trades=trades_out(rets))


def _refit_out(r: mm.Refit, first: date | None, tested: int, taken: int) -> FilterRefit:
    return FilterRefit(
        first=first,
        trades=r.n,
        wins=r.wins,
        losses=r.losses,
        choice=r.choice,
        why=r.why,
        epv=r.epv,
        edf=r.edf,
        left_out=[FEATURES[f][0] for f in r.left_out],
        tested=tested,
        taken=taken,
    )


def curves(r: mm.Refit) -> list[FilterCurve]:
    """Each kept feature's term over its training values (none without a model)."""
    if r.model is None:
        return []
    out: list[FilterCurve] = []
    d, f = r.model.design, r.model.fit
    for i, j in enumerate(d.kept):
        ref = d.reference[i]
        x = np.unique(np.quantile(ref, np.linspace(0.02, 0.98, POINTS)))
        if len(x) == 1:  # mostly one value (headlines: 0): over its distinct values instead
            x = np.unique(np.quantile(np.unique(ref), np.linspace(0, 1, POINTS)))
        effect, sd = mm.effect(r.model, i, x)
        linear = d.kind == "linear"
        out.append(
            FilterCurve(
                feature=FEATURES[j][0],
                label=FEATURES[j][1],
                x=x.tolist(),
                effect=effect.tolist(),
                sd=sd.tolist(),
                slope=float(f.beta[1 + i]) if linear else None,
                slope_sd=math.sqrt(f.cov[1 + i, 1 + i]) if linear else None,
            )
        )
    return out


def _trials(
    walk: ModelWalk, store: DocumentStore, name: str, rows: Rows, taken: BoolArray, rule: str
) -> tr.Trials:
    """Record the filter's trial on each symbol; the trials both curves are deflated by."""
    profile = walk.profile.value
    oos, held = adjusts(walk, rows, taken)
    counts: list[int] = []
    variances: list[float] = []
    for x in walk.listings:
        s = x.info.symbol
        one = replace(
            walk,
            walked=replace(walk.walked, runs=[r for r in walk.walked.runs if r.info is x.info]),
            held=[h for h in walk.held if h.info is x.info],
        )
        r = np.asarray(record_of(one, oos, held).excess())
        if len(r) <= 1:  # no record on it: no trial
            continue
        sharpe = stats.moments(r).sharpe * math.sqrt(SESSIONS)
        tr.record(store, f"meta:{profile}", s, {f"{name}:{rule}": sharpe})
        parts = (
            tr.counted(store, f"leaderboard:{profile}", s),
            tr.counted(store, f"meta:{profile}", s),
        )
        n = sum(p.count for p in parts)
        counts.append(n)
        variances.append(sum(p.count * p.variance for p in parts) / n if n else 0.0)
    if not counts:
        return tr.Trials(0, 0.0)
    return tr.Trials(max(counts), float(np.mean(variances)))


def filter_of(
    name: str,
    walk: ModelWalk,
    spread: Spread,
    trials: DocumentStore,
    m: mm.Minimums = mm.DEFAULT_MINIMUMS,
) -> tuple[MetaFilter, list[int]]:
    """``name``'s filter on its ``walk`` (module docstring), and the current refit's rows."""
    rows = rows_of(walk, spread)
    epoch = date(1970, 1, 1)
    firsts = sorted({(c.first - epoch).days * 86_400 for c in walk.walked.windows})
    firsts = np.array([*(f for f in firsts if f < walk.holdout), walk.holdout], dtype=np.int64)
    fw = walk_filter(rows.raw, rows.ret, rows.weight, rows.start, rows.known, firsts, m)
    counted = _trials(walk, trials, name, rows, fw.taken, rule_hash(m))
    without = record_of(walk)
    oos, held = adjusts(walk, rows, fw.taken)
    filtered = record_of(walk, oos, held)
    fitted = np.isfinite(fw.p)
    found = null_test(rows.ret, fw.window, fw.taken, fitted)
    have = int((fw.taken & fitted).sum())
    e = enough(have, MIN_TRADES)
    null = FilterNull(enough=e, mean=None, random=None, p=None, edge=None)
    if e.ok and found is not None:
        null = FilterNull(
            enough=e, mean=100 * found[0], random=100 * found[1], p=found[2], edge=found[2] < ALPHA
        )
    y = (rows.ret > 0).astype(np.float64)
    trades = [
        FilterTrade(
            symbol=rows.symbol[i],
            day=epoch + timedelta(days=int(rows.day[i])),
            side=rows.trade[i].side,
            ret=float(rows.ret[i]),
            holdout=bool(rows.holdout[i]),
            refit=int(fw.window[i]),
            p=None if not fitted[i] else float(fw.p[i]),
            taken=bool(fw.taken[i]),
            weight=float(rows.weight[i]),
            features=[None if not math.isfinite(v) else float(v) for v in rows.raw[i]],
        )
        for i in range(len(rows.ret))
    ]
    out = MetaFilter(
        rule=rule_hash(m),
        exact=walk.exact,
        holdout_from=without.holdout_from,
        days=without.days,
        without=without.returns,
        filtered=filtered.returns,
        unfiltered_stats=_side(np.asarray(without.excess()), rows.ret.tolist(), counted),
        filtered_stats=_side(np.asarray(filtered.excess()), rows.ret[fw.taken].tolist(), counted),
        null=null,
        refits=[
            _refit_out(
                r,
                epoch + timedelta(days=int(f // 86_400)),
                int((fw.window == k).sum()),
                int((fw.taken & (fw.window == k)).sum()),
            )
            for k, (r, f) in enumerate(zip(fw.refits, firsts, strict=True))
        ],
        current=_refit_out(fw.current, None, 0, 0),
        curves=curves(fw.current),
        calibration=calibration_out([(fw.p[fitted], y[fitted], 1)] if fitted.any() else []),
        trades=trades,
        total=len(trades),
        taken=int(fw.taken.sum()),
        blocked=int((~fw.taken).sum()),
        trials=counted.count,
    )
    return out, fw.rows.tolist()


# --- The background job and the tickets' line --------------------------------------------------


def current_of(f: MetaFilter, rows: list[int], m: mm.Minimums = mm.DEFAULT_MINIMUMS) -> mm.Refit:
    """The current refit again from the stored trades (the same rows: the same numbers)."""
    raw = np.array(
        [[math.nan if v is None else v for v in t.features] for t in f.trades], dtype=np.float64
    ).reshape(len(f.trades), len(FEATURES))
    ret = np.array([t.ret for t in f.trades])
    w = np.array([t.weight for t in f.trades])
    at = np.asarray(rows, dtype=np.int64)
    previous = f.refits[-1].choice if f.refits else None
    return mm.refit(raw[at], (ret[at] > 0).astype(np.float64), w[at], ret[at], previous, m)


def _key(name: str, rule: str) -> str:
    return name if rule == RULE_HASH else f"{name}@{rule}"


class Filters(Background):
    """Each saved model's filter (module docstring), computed once in the background."""

    thread_name = "meta-filters"

    def __init__(
        self,
        store: DocumentStore,
        strategies: DocumentStore,
        leaderboard: DocumentStore,
        service: BarService,
        profiles: SpreadProfiles,
        trials: DocumentStore,
        *,
        minimums: Callable[[], mm.Minimums] = lambda: mm.DEFAULT_MINIMUMS,
        thread: bool = True,
    ) -> None:
        self._trials, self._minimums = trials, minimums
        # by the model's stamp and the rule's key
        self._current: dict[str, tuple[str | None, str, mm.Refit]] = {}
        super().__init__(store, strategies, leaderboard, service, profiles, thread=thread)

    def key(self, name: str) -> str:
        """A filter is stored by its model and its rule: today's rule under the name alone, so
        the filters stored before DEF7 are found; another one beside it (the user's answer 13)."""
        return _key(name, rule_hash(self._minimums()))

    def key_of(self, name: str, document: Document) -> str:
        """Under the rule it was computed with, even if Settings changed meanwhile."""
        return _key(name, cast("dict[str, str]", document["filter"])["rule"])

    def stored(self, name: str) -> Document | None:
        """As the base's, and of the current rule: a filter computed while the minimums changed
        is computed again (``key`` and ``compute`` each read Settings)."""
        document = super().stored(name)
        rule = None if document is None else cast("dict[str, object]", document["filter"])["rule"]
        if rule != rule_hash(self._minimums()):
            return None
        return document

    def compute(self, name: str) -> Document:
        walk = walk_model(name, self._strategies, self._leaderboard, self._service, self._profiles)
        f, rows = filter_of(name, walk, self._profiles.daily, self._trials, self._minimums())
        return {"schema_version": SCHEMA_VERSION, "filter": f.model_dump(mode="json"), "rows": rows}

    def get(self, name: str) -> FilterState:
        """``name``'s filter (its newest trades), or its computing started."""
        status, document, note = self.state(name)
        if document is None:
            return FilterState(status=status, note=note)
        f = MetaFilter.model_validate(document["filter"])
        return FilterState(status=status, filter=f.model_copy(update={"trades": f.trades[-SHOWN:]}))

    def line(
        self, name: str, source: IndicatorSource, info: SymbolInfo, profile: str, at: int
    ) -> TicketFilter:
        """The tickets' line: the current refit on the features at bar ``at`` (the close before
        the entry's bar); computing is not started here (the card does)."""
        stamp, key, m = self.stamp(name), self.key(name), self._minimums()
        cached = self._current.get(name)
        if cached is None or cached[:2] != (stamp, key):
            document = self.stored(name)
            if document is None:
                status, note = self.peek(name)
                return TicketFilter(status=status, note=note)
            f = MetaFilter.model_validate(document["filter"])
            cached = stamp, key, current_of(f, cast("list[int]", document["rows"]), m)
            self._current[name] = cached
        r = cached[2]
        if r.model is None:
            return TicketFilter(status="ready", note=r.why, model="none")
        raw = features(source, profile, self._profiles.daily(info), np.array([at]))
        p = r.model.predict(raw)
        return TicketFilter(
            status="ready", take=bool(r.take(p)[0]), p=float(p[0]), model=r.choice, epv=r.epv
        )
