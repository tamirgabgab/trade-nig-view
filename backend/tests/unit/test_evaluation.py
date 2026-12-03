"""B4: the statistics of luck against skill (ADR 0047): the paper's example, hand vectors of
CSCV and the bootstrap, and the calibration of the tool itself on random walks."""

from __future__ import annotations

import itertools
import math
import statistics
from dataclasses import astuple

import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.backtest.engine import Market, Settings, run
from app.backtest.evaluation import (
    Moments,
    bootstrap_bars,
    bootstrap_trades,
    deflated_sharpe,
    expected_max_sharpe,
    min_track_record,
    moments,
    pbo,
    psr,
    stationary_index,
)
from app.backtest.metrics import bar_returns
from app.backtest.research import structure_key
from app.backtest.signals import Signals
from app.backtest.strategy import Exits, RulesStrategy


def test_the_deflated_sharpe_of_the_papers_example() -> None:
    # Bailey and López de Prado (2014): 100 trials whose annual Sharpes vary by 1/2, five years of
    # daily returns (1,250), an annual Sharpe of 2.5, a skewness of -3 and a kurtosis of 10.
    m = Moments(2.5 / math.sqrt(250), -3.0, 10.0, 1250)
    assert deflated_sharpe(m, 100, 0.5 / 250) == pytest.approx(0.9004, abs=5e-5)
    assert deflated_sharpe(m, 1, 0.5 / 250) == psr(m, 0.0)  # one trial: nothing to deflate
    assert expected_max_sharpe(1, 1.0) == 0
    assert expected_max_sharpe(10, 1.0) < expected_max_sharpe(1000, 1.0)


def test_the_minimum_track_record_is_where_the_psr_reaches_its_confidence() -> None:
    # By hand: daily normal returns with an annual Sharpe of 2 (0.12649 a day) against 0 at 95 %:
    # 1 + (1 + 0.5 * 0.016) * (1.644854 / 0.126491) ** 2 = 171.45 days.
    normal = Moments(2 / math.sqrt(250), 0.0, 3.0, 0)
    assert min_track_record(normal, 0.0) == pytest.approx(171.45, abs=0.01)
    # The inverse of the PSR: a record of that length is at the confidence, whatever the shape.
    for m, bar, confidence in (
        (normal, 0.0, 0.95),
        (Moments(0.11, -3.0, 10.0, 0), 0.04, 0.95),
        (Moments(0.05, 0.4, 5.0, 0), 0.01, 0.99),
    ):
        length = min_track_record(m, bar, confidence)
        # psr reads only the count's root: a fraction of a return is fine here.
        at = Moments(m.sharpe, m.skew, m.kurtosis, length)  # pyright: ignore[reportArgumentType]
        assert psr(at, bar) == pytest.approx(confidence, abs=1e-12)
    # A fatter left tail needs a longer record; a Sharpe under the bar never gets there.
    assert min_track_record(Moments(0.1, -3.0, 10.0, 0), 0.0) > min_track_record(
        Moments(0.1, 0.0, 3.0, 0), 0.0
    )
    assert min_track_record(normal, normal.sharpe) == math.inf


def test_the_moments_of_returns() -> None:
    r = np.random.default_rng(1).normal(0.001, 0.01, 200_000)
    m = moments(r)
    assert m.sharpe == pytest.approx(0.1, abs=0.005)
    assert (m.skew, m.kurtosis) == (pytest.approx(0, abs=0.03), pytest.approx(3, abs=0.05))
    assert moments(np.zeros(5)) == Moments(0.0, 0.0, 3.0, 5)  # no deviation, no Sharpe
    np.testing.assert_allclose(bar_returns(np.array([110.0, 99.0]), 100.0), [0.1, -0.1])


def test_cscv_finds_no_overfitting_in_a_dominant_configuration() -> None:
    rng = np.random.default_rng(2)
    noise = rng.normal(0, 0.01, (1000, 3))
    returns = noise + np.array([0.003, 0.0, -0.002])  # the first is best on every block
    prob, lambdas = pbo(returns)
    assert prob == 0
    assert len(lambdas) == 252  # C(10, 5)


def test_cscv_finds_overfitting_when_the_best_in_sample_is_the_worst_out_of_sample() -> None:
    # A wins on the first five blocks, B on the last five: whichever half picks one, the other
    # half has the other one ahead.
    rng = np.random.default_rng(3)
    first = np.repeat([0.004, -0.004], 500)
    returns = np.column_stack([first, -first]) + rng.normal(0, 0.001, (1000, 2))
    prob, _ = pbo(returns)
    assert prob == 1


def test_cscv_finds_no_overfitting_when_every_configuration_ties() -> None:
    r = np.random.default_rng(5).normal(0, 0.01, 1000)
    prob, lambdas = pbo(np.column_stack([r, r, r]))  # a number that never changed the trades
    assert prob == 0
    assert set(lambdas) == {0.0}  # every best point at the median: no evidence either way


def golden_pbo(returns: np.ndarray, blocks: int = 10) -> tuple[float, list[float]]:
    """CSCV as a scalar loop: every split of the blocks in two halves, each configuration's
    Sharpe from its own rows (``pbo`` sums the blocks), ties sharing their ranks."""
    parts = np.array_split(np.arange(len(returns)), blocks)
    configs = returns.shape[1]

    def sharpe(rows: list[int], c: int) -> float:
        x = [float(returns[i, c]) for i in rows]
        sd = statistics.stdev(x)
        return statistics.fmean(x) / sd if sd > 0 else 0.0

    lambdas: list[float] = []
    for inside in itertools.combinations(range(blocks), blocks // 2):
        rows_in = [int(i) for b in inside for i in parts[b]]
        rows_out = [int(i) for b in range(blocks) if b not in inside for i in parts[b]]
        ins = [sharpe(rows_in, c) for c in range(configs)]
        outs = [sharpe(rows_out, c) for c in range(configs)]
        mine = outs[ins.index(max(ins))]
        below, ties = sum(o < mine for o in outs), sum(o == mine for o in outs)
        omega = (1 + below + 0.5 * (ties - 1)) / (configs + 1)
        lambdas.append(math.log(omega / (1 - omega)))
    return sum(x < 0 for x in lambdas) / len(lambdas), lambdas


@pytest.mark.parametrize("bars", [1000, 997])  # 997: blocks of unequal length
def test_cscv_matches_its_golden_model(bars: int) -> None:
    """V1a-14: every one of the C(10, 5) splits, against a scalar loop; with a configuration that
    never traded (no deviation) and one that traded as another (ties)."""
    rng = np.random.default_rng(bars)
    noise = rng.normal(0, 0.01, (bars, 5)) + rng.normal(0, 0.0005, 5)
    returns = np.column_stack([noise, noise[:, 2], np.zeros(bars)])
    prob, lambdas = pbo(returns)
    want_prob, want = golden_pbo(returns)
    assert prob == want_prob
    np.testing.assert_allclose(lambdas, want, rtol=1e-12, atol=0)
    assert 0 < prob < 1  # neither directed case: the golden model is what checks it


def test_the_stationary_bootstrap_draws_blocks_of_the_mean_length_from_anywhere() -> None:
    """V1a-14: a block goes on one bar at a time (wrapping) and ends with a chance of 1/21, so
    blocks are 21 bars on average; every bar is as likely at every place (stationary)."""
    t, block = 500, 21
    index = stationary_index(np.random.default_rng(0), 400, t, block)
    begins = index[:, 1:] != (index[:, :-1] + 1) % t  # a new block (1 in 500 hides one: +0.2 %)
    assert 1 / begins.mean() == pytest.approx(block, rel=0.03)  # 3 standard errors
    counts = np.bincount(index.ravel(), minlength=t) / (index.size / t)
    assert counts.min() > 0.75
    assert counts.max() < 1.25  # about 400 blocks over each bar: a 5 % deviation each


def test_the_bootstraps_spread_as_the_sum_of_their_draws() -> None:
    """V1a-14: a draw's log growth is a sum of draws from the returns, so its median is about the
    sum of their mean and its 5-95 % spread 2 x 1.645 deviations of that sum."""
    rng = np.random.default_rng(6)
    trades, bars = rng.normal(0.002, 0.02, 60), rng.normal(0.0005, 0.01, 2000)
    for returns, got in (
        (trades, bootstrap_trades(trades, 2.0)),
        (bars, bootstrap_bars(bars, 8.0, 21)),
    ):
        assert got is not None
        g = np.log1p(returns)
        mean, sd = len(g) * g.mean(), math.sqrt(len(g)) * g.std()  # the sample's own deviation
        p5, p50, p95 = (math.log1p(x) for x in astuple(got.total_return))
        assert p50 == pytest.approx(mean, abs=0.15 * sd)  # 4 standard errors of a median
        assert (p95 - p5) / (2 * 1.645) == pytest.approx(sd, rel=0.12)


def test_the_bootstraps_are_reproducible_and_bounded() -> None:
    trades = np.array([0.05, -0.02, 0.03, -0.01, 0.04])
    a, b = bootstrap_trades(trades, 2.0), bootstrap_trades(trades, 2.0)
    assert a == b  # a fixed seed
    assert a is not None
    assert a.draws == 1000
    assert a.total_return.p5 <= a.total_return.p50 <= a.total_return.p95
    assert a.max_drawdown.p95 <= 0
    always = bootstrap_trades(np.full(4, 0.01), 1.0)
    assert always is not None
    assert always.total_return.p5 == pytest.approx(1.01**4 - 1)  # every draw the same
    assert always.loss_share == 0
    assert bootstrap_trades(np.array([]), 1.0) is None
    r = np.random.default_rng(4).normal(0.0005, 0.01, 2000)
    bars = bootstrap_bars(r, 8.0, 21)
    assert bars is not None
    real = float(np.prod(1 + r) - 1)
    assert bars.total_return.p5 < real < bars.total_return.p95


def test_the_structure_key_ignores_the_numbers() -> None:
    rsi = {"indicator": 0, "output": "rsi"}

    def rules(length: int, level: float, stop: float) -> RulesStrategy:
        return RulesStrategy.model_validate(
            {
                "profile": "position",
                "description": f"RSI {length}",
                "indicators": [{"id": "rsi", "params": {"length": length}}],
                "long": {"entry": [[{"left": rsi, "op": "lt", "right": {"value": level}}]]},
                "exits": {"stop": {"kind": "percent", "value": stop}},
            }
        )

    a, b = structure_key(rules(14, 30, 5)), structure_key(rules(20, 25, 8))
    assert a[0] == b[0]  # the same rules, other numbers
    assert a[1] != b[1]
    c = structure_key(rules(14, 30, 5).model_copy(update={"description": "another text"}))
    assert c == a
    swapped = rules(14, 30, 5).model_copy(update={"exits": Exits()})
    assert structure_key(swapped)[0] != a[0]  # without the stop: other rules
    assert structure_key(rules(14, 0, 5))[0] == a[0]  # a zero threshold is a number too
    # One configuration however it is written: the defaults filled in.
    default = rules(14, 30, 5).model_copy(update={"max_trades": 10})  # position's default cap
    assert structure_key(default) == a
    omitted = rules(14, 30, 5)
    omitted.indicators[0].params.clear()  # RSI's default length is 14
    assert structure_key(omitted) == a


def _random_signal_runs(walks: int, per_walk: int, cost: float) -> list[list[Moments]]:
    """Random walks traded by random signals (no skill), ``per_walk`` strategies on each."""
    out: list[list[Moments]] = []
    for w in range(walks):
        frame = synthetic_bars(Scenario.RANDOM_WALK, w, 500)
        n = len(frame)
        market = Market(
            frame=frame,
            atr=np.ones(n),
            period=np.arange(n),
            session_end=np.zeros(n, dtype=np.bool_),
            no_entry=np.zeros(n, dtype=np.bool_),
            session_open=np.zeros(n, dtype=np.bool_),
            bars_per_year=252.0,
        )
        rng = np.random.default_rng(10_000 + w)
        runs: list[Moments] = []
        for _ in range(per_walk):
            sig = Signals(*(rng.random(n) < p for p in (0.05, 0.05, 0.05, 0.05)))
            r = run(market, sig, Exits(), 1_000, Settings(cost=cost, decide_after=10_000))
            runs.append(moments(bar_returns(r.equity, 100_000.0)))
        out.append(runs)
    return out


def test_the_psr_rejects_about_five_percent_of_skill_free_runs() -> None:
    """The tool's calibration (B4): no skill, no costs: the Sharpe centres on zero and a PSR above
    95 % happens about 5 % of the time (400 runs: 3 standard errors either side)."""
    runs = [m for walk in _random_signal_runs(400, 1, 0.0) for m in walk]
    sharpes = [m.sharpe * math.sqrt(252) for m in runs]
    assert abs(statistics.fmean(sharpes)) < 0.15
    rejected = sum(psr(m, 0.0) > 0.95 for m in runs) / len(runs)
    assert 0.017 < rejected < 0.083
    with_costs = [m for walk in _random_signal_runs(100, 1, 0.001) for m in walk]
    assert statistics.fmean(m.sharpe for m in with_costs) < statistics.fmean(m.sharpe for m in runs)


def test_the_deflated_sharpe_corrects_for_picking_the_best_of_many() -> None:
    """The best of 10 skill-free strategies looks skilful to a plain PSR far more often than 5 %;
    deflated by its 10 trials it does not (B4's reason for counting the trials)."""
    walks = _random_signal_runs(120, 10, 0.0)
    naive = deflated = 0
    for runs in walks:
        best = max(runs, key=lambda m: m.sharpe)
        variance = statistics.pvariance([m.sharpe for m in runs])
        naive += psr(best, 0.0) > 0.95
        deflated += deflated_sharpe(best, len(runs), variance) > 0.95
    assert naive / len(walks) > 0.2
    assert deflated / len(walks) < 0.1
