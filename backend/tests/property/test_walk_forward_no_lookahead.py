"""QB9's review: QB2a's and QB2b's walks forward read nothing from an estimate's day on
(``app.analysis.optimal.walk_forward``, ``app.analysis.etf_lab.walk``).

A record's return on a day legitimately reads that day's returns, so comparing records alone
cannot see an estimate that also read them. ``walk_forward`` is checked against a reference
that fits each estimate on copies cut at its day (a read past the cut fails or differs);
``etf_lab.walk``'s weights are captured at each estimate and compared with a run whose returns,
ETF and volatilities differ from a day on: every estimate up to that day (included) must have
the same weights, and the net returns before it must be the same."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import etf_lab, optimal
from app.models.bars import FloatArray
from tests.golden.optimal_models import returns

SEEDS = st.integers(0, 2**32 - 1)
ESTIMATORS = st.sampled_from(["ledoit_wolf", "hybrid"])  # the hybrid reads the volatilities


def _inputs(seed: int, t: int, n: int, estimator: str) -> optimal.Inputs:
    """Inputs whose volatilities change every row (so a row read too late shows)."""
    sigma = np.random.default_rng(seed + 1).uniform(0.005, 0.03, (t, n))
    est = "hybrid" if estimator == "hybrid" else "ledoit_wolf"
    return optimal.Inputs([f"S{i}" for i in range(n)], est, 0.94, 3.0, "bayes_stein", sigma)


@settings(max_examples=15, deadline=None)
@given(
    SEEDS,
    st.integers(2, 4),
    st.integers(30, 60),
    st.integers(3, 8),
    st.integers(1, 6),
    st.integers(0, 7),
    ESTIMATORS,
)
def test_qb2a_walk_forward_fits_each_estimate_on_the_rows_before_it(
    seed: int, n: int, window: int, hold: int, holds: int, tail: int, estimator: str
) -> None:
    """QB9's review: each walk-forward estimate of ``optimal.walk_forward`` reads only the
    ``window`` returns before its day and the volatilities up to the day before (a reference
    fits on copies cut there, so a later row cannot be read), and every record is the
    reference's."""
    t = window + hold * holds + tail % hold  # the last hold cut short sometimes
    r = returns(seed, t, n)
    x = _inputs(seed, t, n, estimator)
    got = optimal.walk_forward(r, window, hold, 252, x)
    assert got is not None
    paths: dict[optimal.Name, list[FloatArray]] = {k: [] for k in optimal.NAMES}
    undefined = dict.fromkeys(optimal.NAMES, 0)
    for start in range(window, t, hold):
        past = r[:start].copy()[-window:]
        fitted = optimal.fit(past, start - 1, replace(x, sigma=x.sigma[:start].copy()))
        ahead = r[start : start + hold]
        for k in optimal.NAMES:
            w = fitted.weights[k]
            undefined[k] += w is None
            paths[k].append(np.zeros(len(ahead)) if w is None else ahead @ w)
    for k in optimal.NAMES:
        p = np.concatenate(paths[k])
        mean, vol = float(p.mean()) * 252, float(p.std()) * math.sqrt(252)
        record = got[k]
        assert (record.periods, record.undefined) == (len(p), undefined[k]), k
        np.testing.assert_allclose(record.mean, mean, rtol=1e-12, atol=1e-15, err_msg=k)
        np.testing.assert_allclose(record.vol, vol, rtol=1e-12, atol=1e-15, err_msg=k)
        if math.isfinite(record.sharpe):
            np.testing.assert_allclose(record.sharpe, mean / vol, rtol=1e-9, err_msg=k)


Captured = list[tuple[int, str, FloatArray]]


def _walk_capturing(
    r: FloatArray,
    bench: FloatArray,
    x: optimal.Inputs,
    methods: list[etf_lab.Method],
    window: int,
    hold: int,
) -> tuple[dict[etf_lab.Method, etf_lab.Walked], Captured]:
    """``etf_lab.walk`` and the weights each estimate chose, by the estimate's last row."""
    captured: Captured = []
    at: list[int] = []
    moments, weights, style = etf_lab.moments, etf_lab.weights, etf_lab.style_weights

    def moments_spy(past: FloatArray, last: int, xx: optimal.Inputs) -> etf_lab.Moments:
        at.append(last)
        return moments(past, last, xx)

    def weights_spy(
        method: etf_lab.Method,
        past: FloatArray,
        fitted: etf_lab.Moments,
        limits: etf_lab.Limits,
        risk_aversion: float,
        held: FloatArray | None,
        b: FloatArray | None = None,
    ) -> FloatArray | None:
        w = weights(method, past, fitted, limits, risk_aversion, held, b)
        if w is not None:
            captured.append((at[-1], method, w.copy()))
        return w

    def style_spy(
        past: FloatArray, b: FloatArray, w0: FloatArray | None = None
    ) -> tuple[FloatArray, float]:
        w, r2 = style(past, b, w0)
        captured.append((at[-1], "style", w.copy()))
        return w, r2

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(etf_lab, "moments", moments_spy)
        mp.setattr(etf_lab, "weights", weights_spy)
        mp.setattr(etf_lab, "style_weights", style_spy)
        walked = etf_lab.walk(
            r, methods, window, hold, window, 252, x, etf_lab.Limits(cap=0.6), 0.0005, bench
        )
    return walked, captured


@settings(max_examples=10, deadline=None)
@given(SEEDS, st.integers(2, 3), st.integers(30, 45), st.integers(2, 6), st.data(), ESTIMATORS)
def test_qb2b_walk_reads_nothing_from_an_estimate_s_day_on(
    seed: int, n: int, window: int, hold: int, data: st.DataObject, estimator: str
) -> None:
    """QB9's review: ``etf_lab.walk`` with the ETF and changing volatilities: the returns, the
    ETF's and the volatilities from a day ``cut`` (an estimate's day) on are changed; every
    estimate up to ``cut`` (that day's included: it may read only the rows before it) chooses
    the same weights, and every method's net returns before ``cut`` are the same."""
    holds = data.draw(st.integers(1, 4))
    t = window + hold * (holds + 2)
    cut = window + hold * holds
    r = returns(seed, t, n)
    bench = (
        r @ np.random.default_rng(seed).dirichlet(np.ones(n))
        + 0.001 * returns(seed + 7, t, 1)[:, 0]
    )
    x = _inputs(seed, t, n, estimator)
    rng = np.random.default_rng(seed + 3)
    r2, bench2 = r.copy(), bench.copy()
    r2[cut:] += rng.normal(0, 0.02, r2[cut:].shape)
    bench2[cut:] += rng.normal(0, 0.02, len(bench2) - cut)
    sigma2 = x.sigma.copy()
    sigma2[cut:] *= rng.uniform(0.3, 3.0, sigma2[cut:].shape)
    methods: list[etf_lab.Method] = ["equal", "min_variance", "capped", "turnover", "style"]
    walked, first = _walk_capturing(r, bench, x, methods, window, hold)
    other, second = _walk_capturing(r2, bench2, replace(x, sigma=sigma2), methods, window, hold)
    before = [c for c in first if c[0] < cut]
    assert {c[0] for c in before} == set(range(window - 1, cut, hold))
    assert len(before) == len([c for c in second if c[0] < cut])
    for (at, name, w), (at2, name2, w2) in zip(before, second, strict=False):
        assert (at, name) == (at2, name2)
        np.testing.assert_allclose(w2, w, rtol=1e-10, atol=1e-12, err_msg=f"{name} at {at + 1}")
    for m in methods:
        np.testing.assert_allclose(
            other[m].returns[: cut - window],
            walked[m].returns[: cut - window],
            rtol=1e-12,
            atol=1e-15,
            err_msg=m,
        )
