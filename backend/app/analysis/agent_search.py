r"""The research agent's search and its test (NT7, ADR 0170). Pure functions over arrays; the
caller (``app.api.agent``) reads the bars, evaluates the atoms (``agent_space``) and runs this
in a worker process. Paper research: a proposal is a condition to watch, never an order.

**The split.** A date :math:`\tau` (``cut``) splits the history: the bars before it are the
**discovery** period, the bars from it on the **holdout** (the last share of the set's bars,
pooled over its symbols: :func:`holdout_cut`). :func:`discovery_slice` cuts every
frame before :math:`\tau` and :func:`discover` refuses a frame that reaches it, so the search
cannot read the holdout: an occurrence whose window :math:`[t + 1, t + h]` would end past the cut
has no complete window in the cut frame and is not counted (the embargo of the horizon).

**An occurrence** is NT5's: a bar where the candidate's verdict *becomes* true (a watcher's firing
with trigger ``every``, :func:`edges`), an entry possible at the next bar, counted only at least
:math:`h` bars after its symbol's last counted one (G1's episodes). Its net return is NT5's
(``event_research.forward``: in at the next open, out at the close :math:`h` bars on, the costs of
NT4), its **excess** :math:`x = r - \bar b` over its symbol's baseline mean :math:`\bar b` (every
eligible bar of the symbol in the same period).

**Discovery** (cheap: no bootstrap). The occurrences are clustered by date: each date's mean
excess :math:`m_d` over the dates with one. A candidate's score is the Newey-West :math:`t` of
:math:`m_d` (``ranking.newey_west``, :math:`h - 1` lags at least); its **edge** the mean excess
of its occurrences. **Purged folds**: the discovery dates in ``folds`` equal runs; the last
:math:`h` dates of each fold but the last are left out of it (their windows reach the next one);
a fold is positive when its dates' mean :math:`m_d` is. A **finalist** has at least ``minimum``
occurrences, :math:`t > 0`, at least ``min_folds`` positive folds, and is among the ``finalists``
best by :math:`t`. Each candidate's per-date Sharpe :math:`\bar z / s_z` (:math:`z_d = m_d`, 0 on
a date without an occurrence, over every discovery date) is its trial (the Deflated Sharpe's
spread).

**The holdout** (the finalists only, on the whole frames: a verdict's state carries over the cut
as a live watcher's would). The same occurrences from the cut on, against the holdout's baseline.
The family's series is :math:`D_{d,k} = m_{d,k}` (0 on a date without an occurrence) over the
holdout's dates: ``evaluation.run_family`` gives each finalist's one-sided bootstrap :math:`p`
against "no rule", Romano-Wolf's StepM and Hansen's SPA (Settings > Quant's block and level,
Settings > Calculations' draws and seed). Benjamini-Hochberg's :math:`q` runs over the
:math:`p` of **every candidate this holdout has judged** (``prior``: the earlier runs' ledger),
so rerunning cannot buy a finding. The Deflated Sharpe reads the holdout's :math:`z` with the
set's true :math:`N` (every candidate ever tried there). NT5's date-clustered block bootstrap
(``event_research.bootstrap_test``) gives the intervals of the mean net and of the edge.

**A survivor** passes every gate: at least ``minimum`` holdout occurrences, :math:`q \le q^*`,
kept by StepM, a positive mean net at **double costs** (commission, slippage and spread twice),
and a positive edge in more than half of the holdout's years. Among the survivors (best
:math:`p` first) a rule whose occurrences mostly (``overlap``) are a better one's is a
near-duplicate; at most ``proposals`` are proposed (the others stay survivors, with the
reason).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from app.analysis import event_research as er
from app.analysis import setup_history as sh
from app.analysis.agent_space import Candidate
from app.analysis.events import keep_episodes
from app.analysis.ranking import newey_west
from app.analysis.volatility import wilson
from app.backtest.evaluation import FdrMethod, deflated_sharpe, fdr, moments, run_family
from app.display import fmt
from app.models.agent import FollowUpView, ProposalEvidence, Sample
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray
from app.models.event_research import Side
from app.models.follow_ups import Bounds

Int8Array = npt.NDArray[np.int8]
#: The atoms' verdicts in the order that makes Kleene's AND a minimum.
F, U, T = 0, 1, 2
#: (symbol index, its frame, the atoms asked) -> one row of verdicts (F, U, T) an atom asked.
AtomVerdicts = Callable[[int, BarFrame, Sequence[int]], Int8Array]
Progress = Callable[[float], None]


class HoldoutReadError(RuntimeError):
    """The search was handed a bar of the holdout."""


@dataclass(frozen=True, slots=True)
class Symbol:
    symbol: str
    frame: BarFrame
    eligible: er.Bools  # an entry may follow (NT5's, and in the index that day for research)
    costs: sh.Costs
    regime: FloatArray | None = None  # G1's at each bar (the holdout's split)


@dataclass(frozen=True, slots=True)
class Config:
    horizon: int
    cut: int  # UTC s: the holdout's first instant
    side: Side = "long"
    folds: int = 4
    min_folds: int = 3
    finalists: int = 20
    minimum: int = 20
    proposals: int = 5
    overlap: float = 0.7
    draws: int = 1000
    seed: int = 0
    block: int = 21
    fdr_q: float = 0.10
    fdr_method: FdrMethod = "bh"
    alpha: float = 0.05


def edges(v: Int8Array) -> IntArray:
    """The bars where ``v`` becomes true: a true bar whose last decided verdict before it was not
    true (none counts as false), an undecided bar skipped; ``watch.step`` with trigger
    ``every``, no cooldown (a test)."""
    d = np.flatnonzero(v != U)
    yes = v[d] == T
    before = np.concatenate(([False], yes[:-1]))
    return d[yes & ~before]


def holdout_cut(frames: Sequence[BarFrame], pct: int) -> int:
    """The first UTC day (s) of the holdout: the day of the bar past the first ``100 - pct`` %
    of every symbol's bars pooled (unequal histories keep the split; that day's bars are all
    the holdout's)."""
    if not frames:
        return 0
    days = np.sort(np.concatenate([f.time // SECONDS_PER_DAY for f in frames]))
    if len(days) == 0:
        return 0
    k = min(len(days) - 1, math.floor(len(days) * (1 - pct / 100)))
    return int(days[k]) * SECONDS_PER_DAY


def discovery_slice(symbols: Sequence[Symbol], cut: int) -> list[Symbol]:
    """Every symbol's bars before ``cut`` (a symbol with fewer than two left is dropped)."""
    out: list[Symbol] = []
    for s in symbols:
        n = int(np.searchsorted(s.frame.time, cut, side="left"))
        if n < 2:  # noqa: PLR2004 - an entry needs a next bar
            continue
        out.append(
            Symbol(
                s.symbol,
                s.frame.take(slice(0, n)),
                s.eligible[:n],
                _costs_take(s.costs, n),
                None if s.regime is None else s.regime[:n],
            )
        )
    return out


def _costs_take(c: sh.Costs, n: int) -> sh.Costs:
    return sh.Costs(
        c.commission,
        c.slippage,
        None if c.half_open is None else c.half_open[:n],
        None if c.half_close is None else c.half_close[:n],
    )


def doubled(c: sh.Costs) -> sh.Costs:
    """Every cost twice: the commission, the slippage and the half spread."""
    return sh.Costs(
        2 * c.commission,
        2 * c.slippage,
        None if c.half_open is None else 2 * c.half_open,
        None if c.half_close is None else 2 * c.half_close,
    )


def _verdict(rows: Int8Array, atoms: Sequence[int]) -> Int8Array:
    return rows[atoms[0]] if len(atoms) == 1 else rows[list(atoms)].min(axis=0)


def _can_enter(eligible: er.Bools) -> er.Bools:
    out = np.zeros(len(eligible), dtype=np.bool_)
    out[:-1] = eligible[:-1]
    return out


def _num(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


# --- discovery ---------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Discovery:
    """Each candidate's discovery numbers (one entry a candidate)."""

    samples: list[Sample]
    folds_positive: IntArray
    sharpe: FloatArray  # its trial: the per-date Sharpe (NaN: no variation)
    finalists: list[int]  # indices into the candidates, best first
    dates: int


def _local(candidates: Sequence[Candidate]) -> tuple[list[int], list[tuple[int, ...]]]:
    """The atoms the candidates read (ascending) and each candidate's atoms among them."""
    used = sorted({a for c in candidates for a in c.atoms})
    at = {a: k for k, a in enumerate(used)}
    return used, [tuple(at[a] for a in c.atoms) for c in candidates]


@dataclass
class _Sums:
    """The discovery's running sums: per candidate and date, and per candidate."""

    sums: FloatArray
    counts: npt.NDArray[np.int32]
    net: FloatArray
    gross: FloatArray
    hits: FloatArray
    nets: list[list[FloatArray]]


def _accumulate(
    symbols: Sequence[Symbol],
    verdicts: AtomVerdicts,
    candidates: Sequence[Candidate],
    days: IntArray,
    cfg: Config,
    progress: Progress | None,
) -> _Sums:
    h, c_n = cfg.horizon, len(candidates)
    used, local = _local(candidates)
    acc = _Sums(np.zeros((c_n, len(days))), np.zeros((c_n, len(days)), dtype=np.int32),
                np.zeros(c_n), np.zeros(c_n), np.zeros(c_n), [[] for _ in range(c_n)])  # fmt: skip
    for k, s in enumerate(symbols):
        if progress is not None:
            progress(k / max(len(symbols), 1))
        rows = verdicts(k, s.frame, used)
        fw = er.forward(s.frame, s.eligible, h, cfg.side, s.costs)
        if not fw.valid.any():
            continue
        base = float(fw.net[fw.valid].mean())
        enter = _can_enter(s.eligible) & fw.valid
        di = np.searchsorted(days, s.frame.time // SECONDS_PER_DAY)
        for c, atoms in enumerate(local):
            bars = edges(_verdict(rows, atoms))
            kept = keep_episodes(bars[enter[bars]], h - 1)
            if len(kept) == 0:
                continue
            net = fw.net[kept]
            np.add.at(acc.sums[c], di[kept], net - base)
            np.add.at(acc.counts[c], di[kept], 1)
            acc.net[c] += net.sum()
            acc.gross[c] += fw.gross[kept].sum()
            acc.hits[c] += (net > 0).sum()
            acc.nets[c].append(net)
    if progress is not None:
        progress(1.0)
    return acc


def purged_folds(d_n: int, folds: int, h: int) -> tuple[IntArray, er.Bools]:
    """Each date's fold (``folds`` equal runs) and the dates purged from their fold: the last
    ``h`` of each fold but the last, whose windows reach the next fold."""
    fold_of = np.minimum(np.arange(d_n) * folds // max(d_n, 1), folds - 1)
    last = np.r_[fold_of[1:] != fold_of[:-1], False]
    purged = np.zeros(d_n, dtype=np.bool_)
    for end in np.flatnonzero(last):
        purged[max(0, end - h + 1) : end + 1] = True
    return fold_of, purged


def discover(
    symbols: Sequence[Symbol],
    verdicts: AtomVerdicts,
    candidates: Sequence[Candidate],
    cfg: Config,
    progress: Progress | None = None,
) -> Discovery:
    """The search (module docstring) on the discovery bars only: a frame reaching ``cfg.cut``
    raises ``HoldoutReadError``."""
    for s in symbols:
        if len(s.frame) and int(s.frame.time[-1]) >= cfg.cut:
            raise HoldoutReadError(f"{s.symbol}: the search was given a bar of the holdout")
    stamps = [s.frame.time // SECONDS_PER_DAY for s in symbols]
    days = np.unique(np.concatenate(stamps)) if stamps else np.empty(0, np.int64)
    acc = _accumulate(symbols, verdicts, candidates, days, cfg, progress)
    fold_of, purged = purged_folds(len(days), cfg.folds, cfg.horizon)
    samples: list[Sample] = []
    folds_pos = np.zeros(len(candidates), dtype=np.int64)
    sharpe = np.full(len(candidates), np.nan)
    for c in range(len(candidates)):
        n = int(acc.counts[c].sum())
        if n == 0:
            samples.append(Sample(n=0))
            continue
        has = acc.counts[c] > 0
        m = np.where(has, acc.sums[c] / np.maximum(acc.counts[c], 1), 0.0)
        for f in range(cfg.folds):
            sel = has & (fold_of == f) & ~purged
            folds_pos[c] += bool(sel.any() and m[sel].mean() > 0)
        sd = float(m.std())
        sharpe[c] = float(m.mean()) / sd if sd > 0 else math.nan
        lo, hi = wilson(float(acc.hits[c]), n)
        samples.append(
            Sample(
                n=n,
                mean_net=acc.net[c] / n,
                mean_gross=acc.gross[c] / n,
                median_net=float(np.median(np.concatenate(acc.nets[c]))),
                hit_rate=acc.hits[c] / n,
                hit_ci=Bounds(low=lo, high=hi),
                edge=float(acc.sums[c].sum()) / n,
                t=_num(newey_west(m[has], cfg.horizon).t),
                dates=int(has.sum()),
            )
        )
    ok = [
        c
        for c, s in enumerate(samples)
        if s.n >= cfg.minimum and (s.t or 0.0) > 0 and folds_pos[c] >= cfg.min_folds
    ]
    ok.sort(key=lambda c: -(samples[c].t or 0.0))
    return Discovery(samples, folds_pos, sharpe, ok[: cfg.finalists], len(days))


# --- the holdout --------------------------------------------------------------------------------


@dataclass
class _Held:
    """One finalist's holdout occurrences across the symbols."""

    net: list[FloatArray]
    gross: list[FloatArray]
    double: list[FloatArray]
    excess: list[FloatArray]
    days: list[IntArray]
    years: list[str]
    regimes: list[str]
    symbol_edge: list[float]
    keys: set[tuple[int, int]]


@dataclass(frozen=True, slots=True)
class Judged:
    """The finalists' evidence (their order), which were proposed (indices into them, best
    first), and the p-values the holdout's ledger keeps."""

    evidence: list[ProposalEvidence]
    proposed: list[int]
    p: list[float]


def _empty_held() -> _Held:
    return _Held([], [], [], [], [], [], [], [], set())


def _cat(parts: list[FloatArray]) -> FloatArray:
    return np.concatenate(parts).astype(np.float64) if parts else np.empty(0)


def _collect(
    symbols: Sequence[Symbol],
    verdicts: AtomVerdicts,
    finalists: Sequence[Candidate],
    cfg: Config,
    progress: Progress | None,
) -> tuple[list[_Held], IntArray]:
    """Each finalist's holdout occurrences, and the holdout's dates."""
    h = cfg.horizon
    used, local = _local(finalists)
    held = [_empty_held() for _ in finalists]
    all_days: list[IntArray] = []
    for k, s in enumerate(symbols):
        if progress is not None:
            progress(0.8 * k / max(len(symbols), 1))
        hold = s.frame.time >= cfg.cut
        if not hold.any():
            continue
        all_days.append(s.frame.time[hold] // SECONDS_PER_DAY)
        rows = verdicts(k, s.frame, used)
        fw = er.forward(s.frame, s.eligible, h, cfg.side, s.costs)
        fw2 = er.forward(s.frame, s.eligible, h, cfg.side, doubled(s.costs))
        if not (fw.valid & hold).any():
            continue
        base = float(fw.net[fw.valid & hold].mean())
        enter = _can_enter(s.eligible) & fw.valid & hold
        year_of = s.frame.time.astype("datetime64[s]").astype("datetime64[Y]").astype(np.int64)
        day = s.frame.time // SECONDS_PER_DAY
        for c, atoms in enumerate(local):
            bars = edges(_verdict(rows, atoms))
            kept = keep_episodes(bars[enter[bars]], h - 1)
            if len(kept) == 0:
                continue
            x = held[c]
            excess = fw.net[kept] - base
            x.net.append(fw.net[kept])
            x.gross.append(fw.gross[kept])
            x.double.append(fw2.net[kept])
            x.excess.append(excess)
            x.days.append(day[kept])
            x.years += [str(y + 1970) for y in year_of[kept].tolist()]
            if s.regime is not None:
                x.regimes += [er.REGIMES.get(float(r), "warm-up") for r in s.regime[kept].tolist()]
            x.symbol_edge.append(float(excess.mean()))
            x.keys |= {(k, int(b)) for b in kept.tolist()}
    hold_days = np.unique(np.concatenate(all_days)) if all_days else np.empty(0, np.int64)
    return held, hold_days


def _holdout_sample(x: _Held, cfg: Config) -> tuple[Sample, float | None, FollowUpView]:
    """A finalist's holdout numbers, its mean net at double costs and its follow-up's record."""
    net, excess = _cat(x.net), _cat(x.excess)
    n = len(net)
    if n == 0:
        return Sample(n=0), None, FollowUpView(trades=0, wins=0)
    hits = float((net > 0).sum())
    lo, hi = wilson(hits, n)
    boot = er.Config(horizons=(cfg.horizon,), side=cfg.side, minimum=cfg.minimum,
                     draws=cfg.draws, seed=cfg.seed, block=cfg.block)  # fmt: skip
    test = er.bootstrap_test(np.concatenate(x.days), net, excess, boot)
    sample = Sample(
        n=n,
        mean_net=float(net.mean()),
        mean_gross=float(_cat(x.gross).mean()),
        median_net=float(np.median(net)),
        hit_rate=hits / n,
        hit_ci=Bounds(low=lo, high=hi),
        edge=float(excess.mean()),
        mean_ci=test.mean_ci,
        edge_ci=test.edge_ci,
        dates=test.dates,
    )
    follow = FollowUpView(
        trades=n,
        wins=int(hits),
        mean_net=float(net.mean()),
        best=float(net.max()),
        worst=float(net.min()),
        total=float(net.sum()),
    )
    return sample, float(_cat(x.double).mean()), follow


def judge(
    symbols: Sequence[Symbol],
    verdicts: AtomVerdicts,
    finalists: Sequence[Candidate],
    discovery: Sequence[Sample],
    folds_positive: Sequence[int],
    cfg: Config,
    prior: Sequence[float],
    trials: int,
    trial_variance: float,
    progress: Progress | None = None,
) -> Judged:
    """The finalists on the holdout (module docstring): ``symbols`` whole, ``discovery`` and
    ``folds_positive`` their discovery numbers, ``prior`` the p-values of the holdout's earlier
    candidates, ``trials`` and ``trial_variance`` the set's N and its Sharpes' spread."""
    k_n = len(finalists)
    if k_n == 0:
        return Judged([], [], [])
    held, hold_days = _collect(symbols, verdicts, finalists, cfg, progress)
    d = np.zeros((len(hold_days), k_n))
    for c, x in enumerate(held):
        if x.days:
            u, m = er.clustered(np.concatenate(x.days), _cat(x.excess))
            d[np.searchsorted(hold_days, u), c] = m
    p, stepm, t_hold, spa = np.ones(k_n), np.zeros(k_n, np.bool_), np.full(k_n, np.nan), None
    if len(hold_days) >= 2:  # noqa: PLR2004 - a spread needs two dates
        fam = run_family(d, cfg.block, cfg.alpha, cfg.fdr_q, cfg.fdr_method, cfg.draws, cfg.seed)
        p = np.where(np.isfinite(fam.p), fam.p, 1.0)
        stepm, t_hold, spa = fam.stepm_kept, fam.t, _num(fam.spa_consistent)
    if progress is not None:
        progress(0.9)  # the family's bootstraps are done
    q = fdr(np.concatenate([np.asarray(prior, np.float64), p]), cfg.fdr_method)[len(prior) :]
    evidence: list[ProposalEvidence] = []
    for c, x in enumerate(held):
        sample, double_net, follow = _holdout_sample(x, cfg)
        z = d[:, c]
        dsr = None
        if len(z) > 2 and z.std() > 0:  # noqa: PLR2004 - moments need three
            dsr = _num(deflated_sharpe(moments(z), max(trials, 1), trial_variance))
        ev = ProposalEvidence(
            discovery=discovery[c],
            holdout=sample.model_copy(update={"p": float(p[c]), "t": _num(float(t_hold[c]))}),
            double_cost_net=double_net,
            folds=cfg.folds,
            folds_positive=int(folds_positive[c]),
            years=er.groups(x.years, _cat(x.excess), order=True) if x.years else [],
            regimes=er.groups(x.regimes, _cat(x.net)) if x.regimes else [],
            symbols=len(x.symbol_edge),
            symbols_positive=float(np.mean(np.asarray(x.symbol_edge) > 0))
            if x.symbol_edge
            else None,
            q=_num(float(q[c])),
            stepm=bool(stepm[c]),
            spa_p=spa,
            dsr=dsr,
            follow_up=follow,
            survived=False,
        )
        evidence.append(gated(ev, cfg))
    proposed = _propose(evidence, held, cfg)
    return Judged(evidence, proposed, [float(x) for x in p])


def gated(ev: ProposalEvidence, cfg: Config) -> ProposalEvidence:
    """The first gate ``ev`` fails (module docstring), or survived."""
    hold = ev.holdout
    years_up = [y for y in ev.years if (y.mean_net or 0.0) > 0]
    why = None
    if hold.n < cfg.minimum:
        n, least = fmt(hold.n, "count"), fmt(cfg.minimum, "count")
        why = f"too few holdout occurrences ({n}, the minimum is {least})"
    elif ev.q is None or ev.q > cfg.fdr_q:
        why = "its q is above the false discovery rate"
    elif not ev.stepm:
        why = "StepM does not keep it against no rule"
    elif ev.double_cost_net is None or ev.double_cost_net <= 0:
        why = "its mean net at double costs is not positive"
    elif 2 * len(years_up) <= len(ev.years):
        why = "its edge is not positive in most holdout years"
    return ev.model_copy(update={"survived": why is None, "why_not": why})


def _propose(evidence: list[ProposalEvidence], held: list[_Held], cfg: Config) -> list[int]:
    order = sorted(
        (c for c, ev in enumerate(evidence) if ev.survived),
        key=lambda c: evidence[c].holdout.p or 1.0,
    )
    out: list[int] = []
    for c in order:
        mine = held[c].keys
        dup = next(
            (b for b in out if mine and len(mine & held[b].keys) / len(mine) > cfg.overlap), None
        )
        if dup is not None:
            evidence[c] = evidence[c].model_copy(
                update={"why_not": "survived, but a near-duplicate of a better proposal"}
            )
        elif len(out) >= cfg.proposals:
            evidence[c] = evidence[c].model_copy(
                update={"why_not": "survived, but past this run's most proposals"}
            )
        else:
            out.append(c)
    return out
