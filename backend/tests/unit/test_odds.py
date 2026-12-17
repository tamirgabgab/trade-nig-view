"""DT11's properties and directed tests (ADR 0130): no lookahead (purging and the embargo
enforced), conformal coverage on exchangeable data, calibrating a calibrated model, isotonic's
monotony, a noise source's weight, a model that does not beat the constant, Platt on few points
and "not enough" with no number."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.analysis import calibration as cb
from app.analysis import conformal as cf
from app.analysis import odds
from app.analysis.walk import NEVER, known_at, trainable
from app.data.trading_calendar import nyse_hours

COLUMNS = (np.array([0]), np.array([1]))


def rows(n: int, seed: int, strength: float = 1.0) -> odds.Rows:
    """A signal (column 0) and pure noise (column 1); a label every bar, known 5 bars on, and an
    embargo of 5."""
    rng = np.random.default_rng(seed)
    signal = rng.normal(size=n)
    y = (rng.random(n) < 1 / (1 + np.exp(-strength * signal))).astype(np.float64)
    start = np.arange(n)
    return odds.Rows(start, start + 10, y, np.column_stack((signal, rng.normal(size=n))))


# --- properties ---------------------------------------------------------------------------------


@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(st.integers(0, 10_000), st.integers(150, 650))
def test_a_prediction_never_reads_a_later_label(seed: int, cut: int) -> None:
    """Every label not yet trainable at a window, changed, moves none of that window's or an
    earlier window's numbers: purging and the embargo hold, and no row reads a later one."""
    base = rows(800, seed)
    firsts = np.arange(100, 800, 100)
    w = odds.walk(base, COLUMNS, firsts, "auto", 80, 10, cap=400)
    flipped = base.y.copy()
    later = base.known >= cut
    flipped[later] = 1 - flipped[later]
    other = odds.Rows(base.start, base.known, flipped, base.raw)
    w2 = odds.walk(other, COLUMNS, firsts, "auto", 80, 10, cap=400)
    for k, first in enumerate(firsts.tolist()):
        if first > cut:
            continue
        end = firsts[k + 1] if k + 1 < len(firsts) else 800
        at = (base.start >= first) & (base.start < end)
        np.testing.assert_array_equal(w.raw[at], w2.raw[at])
        np.testing.assert_array_equal(w.combined[at], w2.combined[at])


def test_known_at_and_trainable() -> None:
    clock = np.arange(10) * 60
    known = known_at(np.array([0, 3, 6, 9]), 2, clock)
    assert known.tolist() == [120, 300, 480, NEVER]
    assert trainable(known, 300).tolist() == [True, False, False, False]


@settings(max_examples=20, deadline=None)
@given(st.integers(0, 10_000), st.sampled_from([0.8, 0.9]), st.booleans())
def test_coverage_at_least_nominal_on_exchangeable_data(
    seed: int, coverage: float, normalised: bool
) -> None:
    """i.i.d. moves (with a scale that varies, the normalised scores are exchangeable): the
    coverage measured out of sample is at least the stated one, within 4.5 binomial standard
    errors of the rows tested (the guarantee is in expectation; the rows overlap in calibration,
    so the spread is wider than binomial: 91 of the domain's 40 004 cases pass 3 and the worst of
    all of them is 4.22, seed 788, so no case fails; AB2, docs/FLAKES.md)."""
    rng = np.random.default_rng(seed)
    n, h = 4000, 1
    scale = np.exp(rng.normal(size=n) * 0.5) if normalised else np.ones(n)
    y = rng.standard_t(5, size=n) * scale
    known = np.arange(n) + 2 * h
    s = scale if normalised else None
    w = cf.walk(y, np.zeros(n), s, known, np.arange(0, n, 200), coverage, 100, 5000)
    inside, tested = cf.covered(y, w.lo, w.hi)
    assert tested > 3000
    assert inside / tested >= coverage - 4.5 * math.sqrt(coverage * (1 - coverage) / tested)


@settings(max_examples=25, deadline=None)
@given(st.lists(st.floats(0, 1), min_size=2, max_size=200), st.integers(0, 10_000))
def test_isotonic_is_monotone(scores: list[float], seed: int) -> None:
    s = np.array(scores)
    y = (np.random.default_rng(seed).random(len(s)) < 0.5).astype(np.float64)
    m = cb.isotonic_fit(s, y)
    assert np.all(np.diff(m.y) >= -1e-15)
    grid = np.linspace(-0.1, 1.1, 50)
    assert np.all(np.diff(cb.isotonic_predict(m, grid)) >= -1e-15)
    assert abs(float(m.y @ np.bincount(np.unique(s, return_inverse=True)[1])) - y.sum()) < 1e-9


@settings(max_examples=10, deadline=None)
@given(st.integers(0, 10_000))
def test_calibrating_a_calibrated_model_barely_changes_it(seed: int) -> None:
    rng = np.random.default_rng(seed)
    p = rng.uniform(0.05, 0.95, 20_000)
    y = (rng.random(len(p)) < p).astype(np.float64)
    platt = cb.platt_fit(p, y)
    assert abs(platt.a - 1) < 0.1
    assert abs(platt.b) < 0.1
    grid = np.linspace(0.1, 0.9, 9)
    # 0.075, not 0.06 (AB2, docs/FLAKES.md): isotonic's step error has a heavy tail; 19 of the
    # 10 001 seeds pass 0.06 and the worst of all of them is 0.0708 (seed 9200), so no seed fails.
    assert np.max(np.abs(cb.isotonic_predict(cb.isotonic_fit(p, y), grid) - grid)) < 0.075
    assert np.max(np.abs(cb.platt_predict(platt, grid) - grid)) < 0.02


# --- directed -----------------------------------------------------------------------------------


def test_a_pure_noise_source_gets_weight_zero() -> None:
    r = rows(4000, 7, strength=1.2)
    w = odds.walk(r, COLUMNS, np.arange(500, 4000, 250), "auto", 500, 50)
    now = odds.now(r, w, COLUMNS, 3999, r.raw[-1:], "auto", 500, 50)
    assert now.refit.kept == (0,)  # the noise, column 1, removed: its weight is 0 exactly
    assert now.refit.usable == (0, 1)
    fitted = [x for x in w.refits if x.stack is not None]
    assert sum(1 in x.kept for x in fitted) / len(fitted) < 0.35
    assert sum(0 in x.kept for x in fitted) == len(fitted)
    ok = np.isfinite(w.combined)
    assert cb.brier(w.combined[ok], r.y[ok]) < cb.brier(w.constant[ok], r.y[ok])  # it beats it


def test_a_model_on_noise_does_not_beat_the_constant() -> None:
    r = rows(3000, 3, strength=0.0)
    w = odds.walk(r, COLUMNS, np.arange(500, 3000, 250), "auto", 500, 50)
    ok = np.isfinite(w.combined)
    assert ok.sum() > 1000
    assert cb.brier(w.combined[ok], r.y[ok]) >= cb.brier(w.constant[ok], r.y[ok])


def test_few_points_are_calibrated_by_platt() -> None:
    rng = np.random.default_rng(0)
    s, y = rng.random(120), (rng.random(120) < 0.5).astype(np.float64)
    assert cb.calibrator(s, y, "auto", 500).kind == "platt"
    assert cb.calibrator(s, y, "auto", 100).kind == "isotonic"
    assert cb.calibrator(s, y, "isotonic", 500).kind == "isotonic"
    assert cb.calibrator(s, y, "platt", 10).kind == "platt"


def test_too_few_events_give_no_number() -> None:
    r = rows(300, 1)
    w = odds.walk(r, COLUMNS, np.arange(50, 300, 50), "auto", 500, 200)
    assert np.isnan(w.combined).all()
    now = odds.now(r, w, COLUMNS, 299, r.raw[-1:], "auto", 500, 200)
    assert math.isnan(now.p)
    assert now.refit.stack is None
    assert now.refit.why is not None
    assert now.refit.why.startswith("Not enough yet (")
    lo, hi, used = cf.now(r.y, np.zeros(300), None, r.known, 299, 0.9, 1000, 5000)
    assert math.isnan(lo)
    assert math.isnan(hi)
    assert used < 1000
    assert cf.rank(5, 0.9) is None  # 6 x 0.9 rounds up past 5 scores: no range


def test_setup_rate_reads_only_closed_firings() -> None:
    rate = odds.setup_rate(8, np.array([2, 5]), np.array([1.0, 0.0]))
    assert rate.tolist() == [0.5, 0.5, 2 / 3, 2 / 3, 2 / 3, 0.5, 0.5, 0.5]


def test_the_session_clock_input() -> None:
    _, opens, closes = nyse_hours()
    day = int(np.searchsorted(opens, 1_700_000_000))  # a regular session (2023-11-15)
    o, c = int(opens[day]), int(closes[day])
    time = np.arange(o, c, 300, dtype=np.int64)
    ends = np.minimum(time + 300, c)
    frac = odds.session_fraction(time, ends, np.full(len(time), o), np.full(len(time), c))
    assert frac[0] == 300 / (c - o)
    assert frac[-1] == 1.0
    assert np.all(np.diff(frac) > 0)
    outside = odds.session_fraction(
        np.array([c]), np.array([c + 300]), np.array([o]), np.array([c])
    )
    assert np.isnan(outside[0])


def test_thin_isotonic_end_blocks_pool_with_their_neighbours() -> None:
    """DT16's review (DT-D3, ADR 0140): three top scores that all hit made p = 1.0; an end block
    pools inward until it holds ``min_end`` points."""
    s = np.linspace(0.1, 0.95, 12)
    y = np.array([0, 0, 0, 0, 0, 0, 1, 0, 1, 1, 1, 1], dtype=np.float64)
    plain = cb.isotonic_fit(s, y)  # blocks: 0 (6 points), 0.5 (2), 1 (4)
    assert plain.y[-1] == 1.0
    pooled = cb.pool_ends(plain, s, 5)  # the top block's 4 < 5: pooled with the 0.5 block
    assert pooled.y.tolist() == pytest.approx([0.0] * 6 + [5 / 6] * 6)
    assert cb.pool_ends(plain, s, 0) == plain
    assert np.all(cb.pool_ends(plain, s, 100).y == y.mean())


@settings(max_examples=60, deadline=None)
@given(st.lists(st.tuples(st.floats(0, 1), st.booleans()), min_size=1, max_size=60),
       st.integers(0, 30))  # fmt: skip
def test_pooled_ends_hold_their_minimum_and_stay_monotone(
    points: list[tuple[float, bool]], min_end: int
) -> None:
    s = np.array([p for p, _ in points])
    y = np.array([float(h) for _, h in points])
    m = cb.pool_ends(cb.isotonic_fit(s, y), s, min_end)
    assert np.all(np.diff(m.y) >= -1e-12)
    fitted = cb.isotonic_predict(m, s)
    assert np.isclose(fitted.mean(), y.mean())  # pooling keeps the weighted mean
    for end in (m.y[0], m.y[-1]):
        held = int(np.isclose(fitted, end).sum())
        assert held >= min(min_end, len(s)) or len(np.unique(m.y)) == 1


# DT17 (ADR 0144, D12): the Diebold-Mariano test of the combined model against the constant.


def hac_loop(d: list[float], lag: int) -> float:
    """The golden scalar loop: the HAC standard error of the mean, term by term."""
    n = len(d)
    mean = sum(d) / n
    x = [v - mean for v in d]
    var = sum(v * v for v in x) / n
    for lag_l in range(1, min(lag, n - 1) + 1):
        gamma = sum(x[t] * x[t - lag_l] for t in range(lag_l, n)) / n
        var += 2 * (1 - lag_l / (lag + 1)) * gamma
    return math.sqrt(max(var, 0.0) / n)


def test_hac_by_hand() -> None:
    d = np.array([1.0, -1.0, 1.0, -1.0])
    # lag 0: the plain standard error, sqrt(var / n) with the population variance 1.
    assert cb.hac_mean_se(d, 0) == pytest.approx(0.5)
    # lag 1: gamma_1 = -3/4, weight 1/2: var = 1 - 3/4 = 1/4, se = sqrt(1/16).
    assert cb.hac_mean_se(d, 1) == pytest.approx(0.25)
    assert math.isnan(cb.hac_mean_se(np.array([0.3]), 5))


@settings(max_examples=80, deadline=None)
@given(st.lists(st.floats(-1, 1), min_size=2, max_size=40), st.integers(0, 50))
def test_hac_matches_the_scalar_loop_and_is_never_negative(d: list[float], lag: int) -> None:
    se = cb.hac_mean_se(np.array(d), lag)
    assert se == pytest.approx(hac_loop(d, lag), rel=1e-9, abs=1e-12)
    assert se >= 0


def test_a_strong_model_beats_the_constant_and_noise_does_not() -> None:
    rng = np.random.default_rng(7)
    n = 2000
    q = rng.uniform(0.1, 0.9, n)
    y = (rng.random(n) < q).astype(np.float64)
    c = np.full(n, y.mean())
    assert cb.skill_lower_bound(q, c, y, 4, 0.95) > 0
    noise = np.clip(c + rng.normal(0, 0.05, n), 0.01, 0.99)
    assert cb.skill_lower_bound(noise, c, y, 4, 0.95) < 0


def test_a_small_lucky_edge_cannot_tell() -> None:
    """DT16's D12: 39 scored rows and a skill of about 0.02 read as beating the constant."""
    rng = np.random.default_rng(4)
    y = (rng.random(39) < 0.4).astype(np.float64)
    c = np.full(39, 0.4)
    agree = rng.random(39) < 0.56  # the model leans the right way on a little over half
    p = np.where(agree == (y == 1), 0.5, 0.3)
    skill = 1 - cb.brier(p, y) / cb.brier(c, y)
    assert 0 < skill < 0.05  # it reads as better than the constant
    low = cb.skill_lower_bound(p, c, y, 19, 0.95)
    assert low < 0  # but the test cannot tell
    assert cb.skill_lower_bound(p, c, y, 19, 0.5) == pytest.approx(skill)  # z = 0
    assert cb.skill_lower_bound(p, c, y, 19, 0.99) < low


def test_no_bound_without_a_constant_loss() -> None:
    y = np.array([1.0, 1.0, 1.0])
    assert math.isnan(cb.skill_lower_bound(y, y, y, 0, 0.95))
