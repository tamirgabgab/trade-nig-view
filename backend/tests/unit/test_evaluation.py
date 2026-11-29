"""B4: the statistics of luck against skill (ADR 0047): the paper's example, hand vectors of
CSCV and the bootstrap, and the calibration of the tool itself on random walks."""

from __future__ import annotations

import math
import statistics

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
    moments,
    pbo,
    psr,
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
