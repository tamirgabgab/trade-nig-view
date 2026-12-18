"""NT7's search and its test (``app.analysis.agent_search``, ADR 0170) on synthetic panels whose
atoms' verdicts are given: a planted rule is found and proposed, a space of pure noise proposes
nothing past the FDR (a simulation at a stated rate), the search never reads the holdout, the
double costs are charged, the edges are a watcher's firings, and a timing budget."""

from __future__ import annotations

import time
from collections.abc import Sequence

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import agent_search as ag
from app.analysis import event_research as er
from app.analysis import setup_history as sh
from app.analysis.agent_space import ATOMS, Candidate, atoms, candidates
from app.analysis.events import keep_episodes
from app.analysis.watch import WatchState, step
from app.models.bars import BarFrame
from tests.conftest import Budget
from tests.unit.analysis.test_event_research import frame

H = 5


def _panel(
    symbols: int, n: int, atoms_n: int, seed: int, planted: float = 0.0, rate: float = 0.04
) -> tuple[list[ag.Symbol], list[np.ndarray]]:
    """Random walks, and ``atoms_n`` atoms true on ``rate`` of the bars at random; atom 0's
    occurrences are followed by ``planted`` a bar for H bars (0: pure noise)."""
    rng = np.random.default_rng(seed)
    syms: list[ag.Symbol] = []
    verdicts: list[np.ndarray] = []
    for k in range(symbols):
        v = np.where(rng.random((atoms_n, n)) < rate, ag.T, ag.F).astype(np.int8)
        v[:, :3] = ag.U  # a warm-up
        r = rng.normal(0, 0.01, n)
        if planted:
            for t in ag.edges(v[0]):
                r[t + 1 : t + 1 + H] += planted
        close = 50 * np.exp(np.cumsum(r))
        open_ = np.r_[close[0], close[:-1]]  # each bar opens at the last close
        syms.append(ag.Symbol(f"S{k}", frame(list(open_), list(close)), np.ones(n, bool),
                              sh.Costs(0.0005, 0.0002)))  # fmt: skip
        verdicts.append(v)
    return syms, verdicts


def _verdicts(rows: list[np.ndarray], seen: list[int] | None = None) -> ag.AtomVerdicts:
    def get(k: int, f: BarFrame, used: Sequence[int]) -> np.ndarray:
        if seen is not None:
            seen.append(int(f.time[-1]))
        return rows[k][list(used)][:, : len(f)]

    return get


def _singles(n: int) -> list[Candidate]:
    return [Candidate((i,)) for i in range(n)]


def _run(
    syms: list[ag.Symbol], rows: list[np.ndarray], cands: list[Candidate], **kw: object
) -> tuple[ag.Discovery, ag.Judged]:
    cut = ag.holdout_cut([s.frame for s in syms], 30)
    cfg = ag.Config(horizon=H, cut=cut, draws=300, **kw)  # type: ignore[arg-type]
    disc = ag.discover(ag.discovery_slice(syms, cut), _verdicts(rows), cands, cfg)
    fin = [cands[i] for i in disc.finalists]
    judged = ag.judge(
        syms, _verdicts(rows), fin, [disc.samples[i] for i in disc.finalists],
        [int(disc.folds_positive[i]) for i in disc.finalists], cfg, [], len(cands),
        float(np.nanvar(disc.sharpe)),
    )  # fmt: skip
    return disc, judged


def test_a_planted_rule_is_found_and_proposed() -> None:
    syms, rows = _panel(30, 1500, 25, seed=1, planted=0.004)
    cands = _singles(25)
    disc, judged = _run(syms, rows, cands)
    assert disc.finalists[0] == 0, "the planted atom ranks first"
    assert judged.proposed, "it survives the holdout"
    best = judged.evidence[judged.proposed[0]]
    assert disc.finalists[judged.proposed[0]] == 0
    assert best.survived
    assert best.stepm
    assert (best.q or 1) <= 0.10
    assert best.holdout.n >= 20
    assert (best.holdout.edge or 0) > 0
    assert (best.double_cost_net or 0) > 0
    assert best.follow_up.trades == best.holdout.n


def test_pure_noise_proposes_nothing_past_the_fdr() -> None:
    """20 panels of pure noise (40 candidates each, no edge anywhere): BH at q = 0.10 keeps the
    chance of any finding under the complete null at most 10 %, and the other gates only lower
    it; the stated rate: at most 4 of 20 runs propose anything (Binomial(20, 0.1) passes 4 with
    probability 4 %), and fixed seeds make the run the same every time."""
    proposing = 0
    for seed in range(20):
        syms, rows = _panel(12, 900, 40, seed=100 + seed)
        _, judged = _run(syms, rows, _singles(40), finalists=10)
        proposing += bool(judged.proposed)
    assert proposing <= 4, f"{proposing} of 20 noise runs proposed a rule"


def test_the_search_never_reads_the_holdout() -> None:
    syms, rows = _panel(6, 600, 10, seed=3, planted=0.003)
    cut = ag.holdout_cut([s.frame for s in syms], 30)
    cfg = ag.Config(horizon=H, cut=cut, draws=200, minimum=5)
    seen: list[int] = []
    cands = candidates([ATOMS[i] for i in range(10)], 40, 0)
    disc = ag.discover(ag.discovery_slice(syms, cut), _verdicts(rows, seen), cands, cfg)
    assert seen
    assert max(seen) < cut, "every frame the search saw ends before the cut"
    # Whatever happens in the holdout, the search finds the same.
    rng = np.random.default_rng(9)
    changed: list[ag.Symbol] = []
    for s in syms:
        f = s.frame
        late = f.time >= cut
        close = np.where(late, f.close * np.exp(rng.normal(0, 0.05, len(f))), f.close)
        g = BarFrame(f.time, np.where(late, close * 1.01, f.open), np.maximum(close * 1.02, f.high),
                     np.minimum(close * 0.98, f.low), close, close, f.volume)  # fmt: skip
        changed.append(ag.Symbol(s.symbol, g, s.eligible, s.costs))
    rows2 = [r.copy() for r in rows]
    for r, s in zip(rows2, syms, strict=True):
        r[:, s.frame.time >= cut] = ag.T  # every atom true all over the holdout
    again = ag.discover(ag.discovery_slice(changed, cut), _verdicts(rows2), cands, cfg)
    assert again.samples == disc.samples
    assert again.finalists == disc.finalists
    with pytest.raises(ag.HoldoutReadError):
        ag.discover(syms, _verdicts(rows), cands, cfg)


def test_the_double_costs_are_charged() -> None:
    c = sh.Costs(0.001, 0.0005, np.full(3, 0.0002), np.full(3, 0.0003))
    d = ag.doubled(c)
    assert (d.commission, d.slippage) == (0.002, 0.001)
    assert np.allclose(d.half_open, 0.0004)  # pyright: ignore[reportArgumentType]
    assert np.allclose(d.half_close, 0.0006)  # pyright: ignore[reportArgumentType]
    syms, rows = _panel(30, 1500, 25, seed=1, planted=0.004)
    disc, judged = _run(syms, rows, _singles(25))
    best = judged.evidence[0]
    # The holdout's occurrences again by hand, at double costs.
    cut = ag.holdout_cut([s.frame for s in syms], 30)
    total, n = 0.0, 0
    for s, r in zip(syms, rows, strict=True):
        fw = er.forward(s.frame, s.eligible, H, "long", ag.doubled(s.costs))
        bars = ag.edges(r[disc.finalists[0]])
        ok = (s.frame.time[bars] >= cut) & fw.valid[bars]
        kept = keep_episodes(bars[ok], H - 1)
        total += fw.net[kept].sum()
        n += len(kept)
    assert n == best.holdout.n
    assert best.double_cost_net is not None
    assert abs(best.double_cost_net - total / n) < 1e-12
    assert best.double_cost_net < (best.holdout.mean_net or 0)


@settings(max_examples=200, deadline=None)
@given(st.lists(st.sampled_from([-1, 0, 1]), max_size=60))
def test_the_edges_are_a_watchers_firings_with_trigger_every(xs: list[int]) -> None:
    v = np.asarray(xs, dtype=np.int8)
    _, fired = step(v, WatchState(checked=0), trigger="every", rearm_bars=1, cooldown=0)
    mapped = np.select([v == 1, v == 0], [ag.T, ag.F], ag.U).astype(np.int8)
    assert ag.edges(mapped).tolist() == fired


def test_the_purged_folds() -> None:
    fold, purged = ag.purged_folds(12, 4, 2)
    assert fold.tolist() == [0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3]
    assert np.flatnonzero(purged).tolist() == [1, 2, 4, 5, 7, 8]


def test_the_space_is_countable_and_the_same_for_the_same_seed() -> None:
    space = atoms()
    a, b = candidates(space, 1000, 7), candidates(space, 1000, 7)
    assert a == b
    assert len(set(a)) == len(a) == 1000
    assert [c.atoms for c in a[: len(space)]] == [(i,) for i in range(len(space))]
    for c in a:
        assert len({space[i].group for i in c.atoms}) == len(c.atoms) <= 3
    assert candidates(space, 1000, 8) != a
    assert len(candidates(space, 50, 0)) == 50
    # DEF13: Settings' defaults draw the same list as before them.
    assert candidates(space, 1000, 7, 3, 0.6) == a


def test_fours_from_a_space_too_small_for_them() -> None:
    """DEF13: three atoms and a budget past them give the pairs and the triple, no error."""
    groups = ("rsi14", "adx", "macd")
    space = [next(a for a in atoms() if a.group == g) for g in groups]
    got = candidates(space, 100, 0, 4, 0.6)
    assert sorted(len(c.atoms) for c in got) == [1, 1, 1, 2, 2, 2, 3]


@pytest.mark.parametrize(("most", "share"), [(1, 0.6), (2, 0.6), (4, 0.5), (3, 0.0), (3, 1.0)])
def test_the_most_atoms_and_the_pairs_share(most: int, share: float) -> None:
    """DEF13: up to ``most`` atoms of distinct groups; pairs take their share of the rest."""
    space = atoms()
    got = candidates(space, 1000, 3, most, share)
    sizes = [len(c.atoms) for c in got]
    assert len(set(got)) == len(got)
    assert max(sizes) == (2 if share == 1 and most > 1 else most)  # all pairs: no triples
    assert all(len({space[i].group for i in c.atoms}) == len(c.atoms) for c in got)
    if most == 1:
        assert len(got) == len(space)
        return
    assert len(got) == 1000
    left = 1000 - len(space)
    pairs = sizes.count(2)
    assert pairs == (left if most == 2 else round(left * share))


def test_timing_of_the_search_on_a_research_universe_sized_panel(budget: Budget) -> None:
    """600 symbols of 2,600 daily bars, 1,000 candidates over the 80 atoms (their verdicts
    given): the discovery within 240 s (about 40 s here; CI's Windows runners are slower), so a
    run's search is minutes, not hours."""
    rng = np.random.default_rng(0)
    n, space = 2600, atoms()
    cands = candidates(space, 1000, 0)
    syms: list[ag.Symbol] = []
    rows: list[np.ndarray] = []
    for k in range(600):
        p = 50 * np.exp(np.cumsum(rng.normal(0, 0.015, n)))
        syms.append(ag.Symbol(f"S{k}", frame(list(p), list(p * 1.001)), np.ones(n, bool),
                              sh.Costs()))  # fmt: skip
        rows.append(rng.choice([0, 1, 2], (len(space), n), p=[0.9, 0.02, 0.08]).astype(np.int8))
    cut = ag.holdout_cut([s.frame for s in syms], 30)
    cfg = ag.Config(horizon=10, cut=cut)
    started = time.perf_counter()
    disc = ag.discover(ag.discovery_slice(syms, cut), _verdicts(rows), cands, cfg)
    took = time.perf_counter() - started
    assert len(disc.samples) == 1000
    budget(took, 240)


def test_the_holdout_is_the_last_share_of_the_pooled_bars() -> None:
    # Unequal histories (one symbol of 1000 bars, three of the last 100): a cut by calendar days
    # would leave most of the bars to the holdout; the cut is a quantile of every symbol's bars.
    long_ = frame([10.0] * 1000, [10.0] * 1000)
    short = long_.take(slice(900, 1000))
    cut = ag.holdout_cut([long_, short, short, short], 30)
    before = sum(int(np.searchsorted(f.time, cut)) for f in (long_, short, short, short))
    assert before / 1300 == pytest.approx(0.7, abs=0.01)
    assert ag.holdout_cut([], 30) == 0


def test_a_budget_under_the_space_draws_singles_from_every_template() -> None:
    """Review: ``singles[:budget]`` in the atoms' fixed order left whole templates untried."""
    cands = candidates(ATOMS, 50, 0)
    assert len(cands) == 50
    assert {ATOMS[c.atoms[0]].template for c in cands} == {a.template for a in ATOMS}
    assert candidates(ATOMS, 50, 0) == cands  # the same seed, the same draw


def test_stop_reaches_the_holdouts_stage() -> None:
    """Review: ``judge`` never ticked, so a Stop waited for the whole holdout stage."""
    syms, rows = _panel(6, 600, 10, seed=3)
    cut = ag.holdout_cut([s.frame for s in syms], 30)
    cfg = ag.Config(horizon=H, cut=cut, draws=50, minimum=5)
    fin = _singles(3)
    seen: list[float] = []

    class _StopError(Exception):
        pass

    def stop(done: float) -> None:
        seen.append(done)
        raise _StopError

    with pytest.raises(_StopError):
        ag.judge(syms, _verdicts(rows), fin, [er_sample()] * 3, [0] * 3, cfg, [], 3, 1.0, stop)
    assert seen


def er_sample() -> ag.Sample:
    return ag.Sample(n=0)


def test_a_gates_reason_writes_its_counts_through_fmt() -> None:
    """Review (advisor): the reason is screen text, so its counts are grouped (ADR 0105)."""
    ev = ag.ProposalEvidence(
        discovery=ag.Sample(n=0), holdout=ag.Sample(n=999), double_cost_net=None, folds=4,
        folds_positive=4, years=[], regimes=[], symbols=0, symbols_positive=None, q=None,
        stepm=False, spa_p=None, dsr=None, follow_up=ag.FollowUpView(trades=0, wins=0),
        survived=False,
    )  # fmt: skip
    why = ag.gated(ev, ag.Config(horizon=H, cut=0, minimum=1000)).why_not
    assert why == "too few holdout occurrences (999, the minimum is 1,000)"
