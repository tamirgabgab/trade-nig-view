"""AG6 (ADR 0097): the meta-label filter's models as a DUT. Scalar golden models of the IRLS (both
designs), of V(lambda) and of one Fellner-Schall step, the B-splines and the penalties; a planted
line found by model 1, a planted U found by the GAM and missed by model 1; the rule and its
hysteresis; properties (ranks: any increasing map of a feature changes nothing)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import meta_models as mm

RTOL, ATOL = 1e-9, 1e-12


# --- Scalar golden models -------------------------------------------------------------------------


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting, one float at a time."""
    n = len(b)
    m = [[*row, rhs] for row, rhs in zip(a, b, strict=True)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    out = [0.0] * n
    for r in range(n - 1, -1, -1):
        out[r] = (m[r][n] - sum(m[r][k] * out[k] for k in range(r + 1, n))) / m[r][r]
    return out


def _inverse(a: list[list[float]]) -> list[list[float]]:
    n = len(a)
    cols = [_solve(a, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def _logdet(a: list[list[float]]) -> float:
    """ln det of a positive definite matrix (elimination, no pivot needed)."""
    m = [row[:] for row in a]
    n, out = len(m), 0.0
    for c in range(n):
        out += math.log(m[c][c])
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n):
                m[r][k] -= f * m[c][k]
    return out


def _sigma(e: float) -> float:
    e = min(max(e, -mm.ETA_MAX), mm.ETA_MAX)
    return 1.0 / (1.0 + math.exp(-e))


def _objective(
    x: list[list[float]], y: list[float], w: list[float], s: list[list[float]], b: list[float]
) -> float:
    p = len(b)
    out = 0.0
    for xi, yi, wi in zip(x, y, w, strict=True):
        eta = sum(xi[j] * b[j] for j in range(p))
        out += wi * (yi * eta - (max(eta, 0.0) + math.log1p(math.exp(-abs(eta)))))
    return out - 0.5 * sum(b[j] * s[j][k] * b[k] for j in range(p) for k in range(p))


def _hessian(
    x: list[list[float]], w: list[float], s: list[list[float]], b: list[float]
) -> list[list[float]]:
    p = len(b)
    h = [row[:] for row in s]
    for xi, wi in zip(x, w, strict=True):
        mu = _sigma(sum(xi[j] * b[j] for j in range(p)))
        for j in range(p):
            for k in range(p):
                h[j][k] += xi[j] * wi * mu * (1 - mu) * xi[k]
    return h


def _irls(
    x: list[list[float]], y: list[float], w: list[float], s: list[list[float]]
) -> tuple[list[float], list[list[float]]]:
    """Newton's method on the penalised log-likelihood, a scalar loop, to round-off."""
    p = len(x[0])
    mean = sum(wi * yi for wi, yi in zip(w, y, strict=True)) / sum(w)
    b = [math.log(mean / (1 - mean))] + [0.0] * (p - 1)
    for _ in range(200):
        g = [-sum(s[j][k] * b[k] for k in range(p)) for j in range(p)]
        for xi, yi, wi in zip(x, y, w, strict=True):
            mu = _sigma(sum(xi[j] * b[j] for j in range(p)))
            for j in range(p):
                g[j] += xi[j] * wi * (yi - mu)
        step = _solve(_hessian(x, w, s, b), g)
        value = _objective(x, y, w, s, b)
        while _objective(x, y, w, s, [bj + sj for bj, sj in zip(b, step, strict=True)]) < value:
            step = [v / 2 for v in step]
        b = [bj + sj for bj, sj in zip(b, step, strict=True)]
        if max(abs(v) for v in step) <= 1e-15 * (1 + max(abs(v) for v in b)):
            break
    return b, _hessian(x, w, s, b)


def _bspline(r: float, i: int, k: int) -> float:
    """Cox-de Boor: B_{i,k}(r) on the knots (j - 3) h."""
    h = 1 / (mm.BASIS - mm.DEGREE)
    t = [(j - mm.DEGREE) * h for j in range(mm.BASIS + mm.DEGREE + 1)]
    if k == 0:
        return 1.0 if t[i] <= r < t[i + 1] else 0.0
    left = (r - t[i]) / (t[i + k] - t[i]) * _bspline(r, i, k - 1)
    right = (t[i + k + 1] - r) / (t[i + k + 1] - t[i + 1]) * _bspline(r, i + 1, k - 1)
    return left + right


def _data(n: int, seed: int) -> tuple[mm.Matrix, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    raw = rng.normal(size=(n, 2))
    raw[rng.random(n) < 0.2, 1] = np.nan  # an unknown value: its flag column
    eta = 0.8 * raw[:, 0] - 0.4
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(np.float64)
    w = rng.uniform(0.2, 1.0, n)
    return raw, y, w


def _lists(m: np.ndarray) -> list[list[float]]:
    return [[float(v) for v in row] for row in m]


# --- Golden ---------------------------------------------------------------------------------------


def test_the_b_splines_are_cox_de_boor_s() -> None:
    r = np.array([0.0, 0.03, 0.2, 0.5, 0.71, 0.999, 1.0 - 1e-12, np.nan])
    got = mm.bspline(r)
    for row, x in zip(got, r, strict=True):
        want = [0.0] * mm.BASIS if np.isnan(x) else [_bspline(x, i, 3) for i in range(mm.BASIS)]
        np.testing.assert_allclose(row, want, rtol=RTOL, atol=ATOL)
        assert np.isnan(x) or math.isclose(float(row.sum()), 1.0, rel_tol=1e-12)


@pytest.mark.parametrize("kind", ["linear", "gam"])
def test_the_irls_is_the_scalar_newton_s(kind: mm.Kind) -> None:
    raw, y, w = _data(60, 1)
    d = mm.design(kind, raw, (0, 1))
    x = d.columns(raw)
    blocks = d.penalties()
    lambdas = np.linspace(0.6, 2.4, len(blocks))
    s = mm.total(blocks, lambdas, x.shape[1])
    b, h = mm.irls(x, y, w, s)
    gb, gh = _irls(_lists(x), y.tolist(), w.tolist(), _lists(s))
    np.testing.assert_allclose(b, gb, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(np.linalg.inv(h), _inverse(gh), rtol=RTOL, atol=ATOL)


def test_the_penalties_rank_and_pseudo_determinant() -> None:
    eye = mm.penalty(1, np.eye(3))
    assert (eye.lo, eye.hi, eye.rank, eye.logdet) == (1, 4, 3, 0.0)
    raw, _, _ = _data(80, 2)
    z = mm.design("gam", raw, (0,)).bases[0]
    d = np.diff(np.eye(mm.BASIS), n=2, axis=0) @ z
    curve = mm.penalty(1, z.T @ mm.second_differences(mm.BASIS) @ z)
    # Its non-zero eigenvalues are those of (DZ)(DZ)': ln det of that one, a scalar loop.
    assert curve.rank == mm.BASIS - 2
    assert math.isclose(curve.logdet, _logdet(_lists(d @ d.T)), rel_tol=RTOL)


@pytest.mark.parametrize("kind", ["linear", "gam"])
def test_v_and_one_fellner_schall_step_are_the_formulas(kind: mm.Kind) -> None:
    raw, y, w = _data(70, 3)
    d = mm.design(kind, raw, (0, 1))
    x, blocks = d.columns(raw), d.penalties()
    lambdas = np.linspace(0.5, 3.0, len(blocks))
    s = mm.total(blocks, lambdas, x.shape[1])
    b, h = mm.irls(x, y, w, s)
    xs, bs, hs, ss = _lists(x), b.tolist(), _lists(h), _lists(s)
    p = len(bs)
    ll = _objective(xs, y.tolist(), w.tolist(), [[0.0] * p for _ in range(p)], bs)
    quad = sum(bs[j] * ss[j][k] * bs[k] for j in range(p) for k in range(p))
    prior = sum(blk.rank * math.log(k) + blk.logdet for k, blk in zip(lambdas, blocks, strict=True))
    want = ll - 0.5 * quad + 0.5 * prior - 0.5 * _logdet(hs)
    assert math.isclose(mm.evidence(x, y, w, b, h, blocks, lambdas), want, rel_tol=RTOL)
    cov = _inverse(hs)
    step = mm.fellner_schall(b, np.linalg.inv(h), blocks, lambdas)
    for j, (k, blk) in enumerate(zip(lambdas, blocks, strict=True)):
        cols = range(blk.lo, blk.hi)
        sj = [[float(blk.s[a - blk.lo][c - blk.lo]) for c in cols] for a in cols]
        bj = [bs[a] for a in cols]
        q = sum(bj[a] * sj[a][c] * bj[c] for a in range(len(bj)) for c in range(len(bj)))
        trace = sum(cov[a][c] * sj[c - blk.lo][a - blk.lo] for a in cols for c in cols)
        assert math.isclose(step[j], (blk.rank - k * trace) / q, rel_tol=RTOL)


@pytest.mark.parametrize("kind", ["linear", "gam"])
def test_the_lambdas_fitted_are_the_fellner_schall_fixed_point(kind: mm.Kind) -> None:
    raw, y, w = _data(400, 4)
    model = mm.train(kind, raw, y, w, (0, 1))
    d, f = model.design, model.fit
    x, blocks = d.columns(raw), d.penalties()
    # One more update does not move them (but where one is held at its bound) ...
    again = mm.fellner_schall(f.beta, f.cov, blocks, f.lambdas)
    np.testing.assert_allclose(np.log(again), np.log(f.lambdas), atol=1e-5)
    # ... V rose from where it started, and the mode is the IRLS' at them.
    start = np.full(len(blocks), mm.LAMBDA_START)
    b0, h0 = mm.irls(x, y, w, mm.total(blocks, start, x.shape[1]))
    assert f.evidence >= mm.evidence(x, y, w, b0, h0, blocks, start)
    b, _ = mm.irls(x, y, w, mm.total(blocks, f.lambdas, x.shape[1]))
    np.testing.assert_allclose(b, f.beta, rtol=1e-7, atol=1e-9)
    # The edf is tr(H^-1 X'WX): the posterior's columns.
    mu = mm.expit(x @ f.beta)
    xwx = (x.T * (w * mu * (1 - mu))) @ x
    assert f.edf == pytest.approx(float(np.trace(f.cov @ xwx)), rel=1e-9)


# --- Planted relations ----------------------------------------------------------------------------


def _planted(n: int, seed: int, shape: str) -> tuple[mm.Matrix, np.ndarray, np.ndarray]:
    """Two features, uniform; y from the first (a line or a U), the second noise."""
    rng = np.random.default_rng(seed)
    raw = rng.uniform(size=(n, 2))
    x = raw[:, 0]
    eta = 3 * (x - 0.5) if shape == "line" else 14 * (x - 0.5) ** 2 - 1.2
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(np.float64)
    return raw, y, np.ones(n)


def test_model_one_finds_a_planted_line() -> None:
    raw, y, w = _planted(2000, 5, "line")
    f = mm.train("linear", raw, y, w, (0, 1)).fit
    z = f.beta / np.sqrt(np.diag(f.cov))
    assert z[1] > 8  # the line, standardised rank against y
    assert abs(z[2]) < 3  # the noise
    assert f.lambdas[0] < 10  # a weak prior: the evidence keeps the slope


def test_the_gam_finds_a_planted_u_that_model_one_misses() -> None:
    raw, y, w = _planted(2000, 6, "u")
    gam = mm.train("gam", raw, y, w, (0, 1))
    line = mm.train("linear", raw, y, w, (0, 1))
    grid = np.column_stack([np.linspace(0.02, 0.98, 25), np.full(25, 0.5)])
    g, lin = gam.predict(grid), line.predict(grid)
    assert g[0] > g[12] + 0.4  # the U
    assert g[-1] > g[12] + 0.4
    assert np.ptp(lin) < 0.1  # a line cannot bend: nearly flat
    effect, sd = mm.effect(gam, 0, grid[:, 0])
    assert effect[0] - effect[12] > 4 * max(sd[0], sd[12])
    flat, _ = mm.effect(gam, 1, grid[:, 0])
    assert np.ptp(flat) < 0.3  # the noise's curve stays near flat
    # Out of sample, the GAM's log loss is the lower.
    test, ty, _ = _planted(2000, 7, "u")

    def loss(p: np.ndarray) -> float:
        return float(-np.mean(ty * np.log(p) + (1 - ty) * np.log(1 - p)))

    assert loss(gam.predict(test)) < loss(line.predict(test)) - 0.05


# --- The rule -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("epv", "previous", "kind"),
    [
        (9.99, None, "linear"),
        (10.0, None, "gam"),
        (9.99, "none", "linear"),  # after no filter, from 10 again
        (10.0, "none", "gam"),
        (11.99, "linear", "linear"),  # after the linear model: up from 12
        (12.0, "linear", "gam"),
        (8.0, "gam", "gam"),  # after the GAM: down under 8
        (7.99, "gam", "linear"),
    ],
)
def test_the_rule_and_its_hysteresis(epv: float, previous: mm.Choice | None, kind: str) -> None:
    assert mm.choose(epv, previous) == kind


def _six(n: int, seed: int) -> tuple[mm.Matrix, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    raw = rng.uniform(size=(n, 6))
    eta = 3 * (raw[:, 0] - 0.5)
    y = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(np.float64)
    ret = np.where(y == 1, 0.02, -0.01)
    return raw, y, np.ones(n), ret


def test_the_rule_picks_none_then_linear_then_the_gam_as_trades_come() -> None:
    raw, y, w, ret = _six(3000, 8)
    events = np.minimum(np.cumsum(y), np.cumsum(1 - y))

    def at(k: int) -> mm.Refit:
        n = int(np.searchsorted(events, k)) + 1
        return mm.refit(raw[:n], y[:n], w[:n], ret[:n], None)

    few = at(49)
    assert (few.choice, few.why, few.model) == ("none", "Not enough yet (49 of 50 events)", None)
    # Six curves have 7 edf at least: 60 events are under 10 a parameter.
    some = at(60)
    assert some.choice == "linear"
    assert some.epv is not None
    assert some.epv < mm.DEFAULT_MINIMUMS.epv_gam
    many = at(1000)
    assert many.choice == "gam"
    assert many.epv is not None
    assert many.epv >= mm.DEFAULT_MINIMUMS.epv_gam
    assert (many.win, many.loss) == (pytest.approx(0.02), pytest.approx(0.01))


def test_a_feature_known_on_too_few_trades_is_left_out() -> None:
    raw, y, w, ret = _six(600, 9)
    raw[raw[:, 5] > 0.25, 5] = np.nan  # known on about a quarter
    raw[:, 4] = 7.0  # constant
    r = mm.refit(raw, y, w, ret, None)
    assert (r.kept, r.left_out) == ((0, 1, 2, 3), (4, 5))
    assert mm.refit(np.full((600, 2), np.nan), y, w, ret, None).why == (
        "No feature is known on enough of the trades"
    )


def test_take_when_the_expected_net_return_is_above_zero() -> None:
    raw, y, w, ret = _six(600, 10)
    r = mm.refit(raw, y, w, ret, None)  # W = 2 %, L = 1 %: take above p = 1/3
    assert r.take(np.array([0.33, 0.34])).tolist() == [False, True]


# --- Properties -----------------------------------------------------------------------------------


@settings(max_examples=12, deadline=None)
@given(st.integers(0, 10_000), st.sampled_from(["linear", "gam"]))
def test_an_increasing_map_of_a_feature_changes_nothing(seed: int, kind: mm.Kind) -> None:
    raw, y, w = _planted(300, seed, "line")
    raw[::7, 1] = np.nan
    moved = np.column_stack([np.exp(5 * raw[:, 0]), raw[:, 1] ** 3 - 4])
    a, b = mm.train(kind, raw, y, w, (0, 1)), mm.train(kind, moved, y, w, (0, 1))
    test = np.random.default_rng(seed + 1).uniform(size=(50, 2))
    tm = np.column_stack([np.exp(5 * test[:, 0]), test[:, 1] ** 3 - 4])
    pa = a.predict(test)
    np.testing.assert_array_equal(pa, b.predict(tm))
    assert np.all((pa > 0) & (pa < 1))


@settings(max_examples=20, deadline=None)
@given(st.lists(st.floats(-1e6, 1e6), min_size=1, max_size=40), st.floats(-1e7, 1e7))
def test_a_rank_is_the_share_below_and_half_the_ties(values: list[float], x: float) -> None:
    ref = np.sort(np.array(values))
    want = (int(np.count_nonzero(ref < x)) + 0.5 * int(np.count_nonzero(ref == x))) / len(ref)
    assert mm.ranks(ref, np.array([x]))[0] == pytest.approx(want, abs=1e-15)
