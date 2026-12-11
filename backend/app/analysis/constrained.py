r"""Optimal weights under constraints, solved numerically in numpy (QB2b, ADR 0145; the research:
``docs/QB2_RESEARCH.md`` §3). No ``scipy`` at runtime (Smart App Control).

Every problem here is a quadratic over the budget :math:`\mathbf 1^\top w = 1`,

.. math::

    \min_w \; \tfrac12 w^\top Q w - q^\top w \;(+\; \kappa\lVert w - p\rVert_1)

with :math:`Q = \Sigma` (a period's covariance) and :math:`q = \mu/\lambda` (the mean-variance
optimum for the risk aversion :math:`\lambda`, as ``frontier.optimum``; :math:`q = 0` is minimum
variance), under one of:

* **long-only and a cap** :math:`0 \le w_i \le c` (``capped``; :math:`c \ge 1/N`), solved by
  projected gradient: the projection onto the capped simplex is Duchi et al.'s (2008) with the
  cap, a root of one multiplier;
* **an** :math:`L_1` **limit** :math:`\lVert w\rVert_1 \le \delta` (``l1_limited``; Brodie et al.
  2009): :math:`\delta = 1` is long-only, :math:`\delta = 1.6` is 130/30. When the closed form's
  :math:`\lVert w\rVert_1 \le \delta` it is the answer; otherwise the limit binds, and with
  :math:`w = u - v`, :math:`u, v \ge 0`, :math:`\mathbf 1^\top u = (\delta + 1)/2`,
  :math:`\mathbf 1^\top v = (\delta - 1)/2` the feasible set is two scaled simplices (a point
  with :math:`\lVert w\rVert_1 < \delta` is reached by adding the same amount to :math:`u_i` and
  :math:`v_i`), so the gradient step is projected onto each;
* **an** :math:`L_1` **cost on the turnover** :math:`\kappa\lVert w - p\rVert_1` from the weights
  :math:`p` held before, with the cap (``capped`` with ``p``): proximal gradient, whose step
  :math:`\arg\min \tfrac12\lVert w - z\rVert^2 + t\kappa\lVert w - p\rVert_1` on the capped
  budget is, for the budget's multiplier :math:`\nu`,
  :math:`w_i(\nu) = \mathrm{clip}(p_i + \mathrm{soft}(z_i + \nu - p_i,\, t\kappa),\, 0,\, c)`,
  nondecreasing and piecewise linear in :math:`\nu`: :math:`\nu` is found exactly between two
  of its breakpoints (``project``). A soft threshold followed by a projection is not this step;
* :math:`L_2`: still closed form, :math:`\Sigma \to \Sigma + \eta I` (``ridge``): from minimum
  variance (:math:`\eta = 0`) to 1/N (:math:`\eta \to \infty`).

**Exact to rounding.** The gradient iterations (FISTA with restarts, step :math:`1/L`,
:math:`L` the largest eigenvalue of :math:`Q`) find which weights sit on a bound (or on
:math:`p`); then the KKT system on the others is solved directly (``_polish_box``,
``_polish_l1``) and kept only if it satisfies every KKT condition (``kkt_box``, ``kkt_l1``):
otherwise the iterations go on. A warm start (the previous month's weights) usually makes the
first try exact.

**The mean absolute deviation** (``mad``; Konno and Yamazaki 1991):
:math:`\min \tfrac1T\sum_t \lvert a_t^\top w\rvert` with :math:`a_t = r_t - \bar r`, long-only
with the cap: a linear program, solved by iteratively reweighted least squares, each step a
``capped`` problem with :math:`Q = A^\top \mathrm{diag}(1/\max(\lvert Aw\rvert, \epsilon))A/T`.
IRLS reaches the LP's vertex only in the limit, so each step tries the vertex it approaches
directly and keeps it with a dual certificate of optimality (``_vertex_mad``).
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray

#: Gradient steps between two tries of the exact step.
BLOCK = 25
#: Guesses of the active set at each try: solve its KKT system, project, classify again.
GUESSES = 8
#: The active-set method's steps at most, a weight; a step shorter than this (in weight) is none.
ACTIVE_STEPS = 10
STEP_TOL = 1e-13
#: Gradient steps at most (a try every ``BLOCK``).
MAX_STEPS = 20_000
#: A weight this close to a bound (or to ``p``) is tried on it, relative to the weights' scale.
SNAP = 1e-7
#: The KKT conditions' tolerance, relative to the gradient's scale; the budget's.
KKT_TOL = 1e-10
BUDGET_TOL = 1e-12
#: IRLS steps at most (only a start for the pivots), and the floor of
#: :math:`\lvert a_t^\top w\rvert` relative to its scale.
MAD_STEPS = 60
MAD_FLOOR = 1e-6
#: IRLS steps between two tries of the simplex method's pivots.
MAD_TRY = 5
#: The simplex method's pivots at most from IRLS's vertex, and its dual certificate's tolerance
#: (the multipliers are scaled to 1).
PIVOTS = 500
DUAL_TOL = 1e-9


@dataclass(frozen=True, slots=True)
class Solution:
    w: FloatArray
    nu: float  # the budget's multiplier
    theta: float  # the L1 limit's multiplier (0 elsewhere)
    steps: int  # gradient steps taken
    exact: bool  # the KKT system was solved and checked


def project(
    z: FloatArray, total: float, hi: float, p: FloatArray | None = None, k: float = 0.0
) -> FloatArray:
    r""":math:`\arg\min_w \tfrac12\lVert w - z\rVert^2 + k\lVert w - p\rVert_1` subject to
    :math:`\sum w = \text{total}`, :math:`0 \le w \le \text{hi}` (``hi`` may be ``inf``;
    ``total`` within :math:`[0, N\cdot\text{hi}]`). Exact: the sum is piecewise linear in the
    multiplier between its breakpoints (module docstring)."""
    anchor = np.zeros_like(z) if p is None else p

    def at(nu: FloatArray) -> FloatArray:  # weights for each multiplier, (len(nu), N)
        y = z[None, :] + nu[:, None] - anchor[None, :]
        soft = np.sign(y) * np.maximum(np.abs(y) - k, 0.0)
        return np.clip(anchor[None, :] + soft, 0.0, hi)

    # Every kink of every coordinate, as a multiplier: where y - p = +-k, where the unclipped
    # value meets 0 or hi (on either branch); a superset is harmless.
    edges = [anchor - k, anchor + k, -k + 0 * z, k + 0 * z]
    if math.isfinite(hi):
        edges += [hi - k + 0 * z, hi + k + 0 * z]
    nus = np.unique(np.concatenate([e - z for e in edges]))
    sums = at(nus).sum(axis=1)
    j = int(np.searchsorted(sums, total))  # sums is nondecreasing in nu
    if j == 0:  # below every kink all are at 0
        nu = float(nus[0])
    elif j == len(nus):  # above every kink all are free (no cap): slope N
        nu = float(nus[-1]) + (total - float(sums[-1])) / len(z)
    else:
        s0, s1 = float(sums[j - 1]), float(sums[j])
        n0, n1 = float(nus[j - 1]), float(nus[j])
        nu = n1 if s1 == s0 else n0 + (total - s0) * (n1 - n0) / (s1 - s0)
    return at(np.array([nu]))[0]


def _largest_eigenvalue(q_mat: FloatArray) -> float:
    return float(np.linalg.eigvalsh(q_mat)[-1])


def _fista(
    q_mat: FloatArray,
    q: FloatArray,
    w0: FloatArray,
    prox: Callable[[FloatArray, float], FloatArray],
    smooth_l: float,
    steps: int,
) -> FloatArray:
    """``steps`` accelerated proximal-gradient steps from ``w0`` (O'Donoghue and Candès' restart
    when the objective's gradient turns against the momentum)."""
    step = 1.0 / smooth_l
    x = w0
    y = w0
    t = 1.0
    for _ in range(steps):
        x_new = prox(y - step * (q_mat @ y - q), step)
        if float((y - x_new) @ (x_new - x)) > 0:  # restart
            t = 1.0
            y = x_new
        else:
            t_new = (1 + math.sqrt(1 + 4 * t * t)) / 2
            y = x_new + (t - 1) / t_new * (x_new - x)
            t = t_new
        x = x_new
    return x


def _scale(q_mat: FloatArray, q: FloatArray, k: float) -> float:
    return float(np.abs(q_mat).max()) + float(np.abs(q).max(initial=0.0)) + k


def kkt_box(
    q_mat: FloatArray,
    q: FloatArray,
    w: FloatArray,
    cap: float,
    p: FloatArray | None = None,
    k: float = 0.0,
) -> float:
    r"""How far ``w`` is from the KKT conditions of the capped problem (0: none; module
    docstring). With :math:`g = Qw - q`, each weight bounds the budget's multiplier :math:`\nu`:
    if it can go up (:math:`w_i < c`), :math:`g_i + \nu + k\sigma^+_i \ge 0`; if it can go down
    (:math:`w_i > 0`), :math:`-(g_i + \nu) + k\sigma^-_i \ge 0`, with the slopes of
    :math:`k\lvert w_i - p_i\rvert` either way (:math:`\sigma^+ = +1` from :math:`w_i \ge p_i`,
    else :math:`-1`; :math:`\sigma^- = +1` from :math:`w_i \le p_i`, else :math:`-1`). The gap is
    the largest lower bound less the smallest upper one, with the budget's and the bounds'
    violations."""
    anchor = np.zeros_like(w) if p is None else p
    g = q_mat @ w - q
    up = np.where(w >= anchor, 1.0, -1.0)
    down = np.where(w <= anchor, 1.0, -1.0)
    lower = np.where(w < cap, -g - k * up, -np.inf)
    upper = np.where(w > 0, -g + k * down, np.inf)
    gap = float(lower.max() - upper.min())
    return max(gap, abs(float(w.sum()) - 1), float(-w.min()), float(w.max()) - cap, 0.0)


def _polish_box(
    q_mat: FloatArray,
    q: FloatArray,
    w: FloatArray,
    cap: float,
    p: FloatArray | None,
    k: float,
) -> tuple[FloatArray, float, bool] | None:
    """The KKT system on the weights off the bounds (and off ``p``), as ``w`` places them:
    (its answer, the budget's multiplier, whether it meets every condition); None when singular."""
    n = len(w)
    snap = SNAP * max(cap if math.isfinite(cap) else 1.0, 1.0 / n)
    anchor = np.zeros(n) if p is None else p
    low = w <= snap
    high = ~low & (w >= cap - snap)
    kink = ~low & ~high & (np.abs(w - anchor) <= snap) if k > 0 else np.zeros(n, dtype=bool)
    free = ~(low | high | kink)
    fixed = np.where(low, 0.0, np.where(high, cap, anchor))
    s = np.sign(w - anchor) if k > 0 else np.zeros(n)
    f = np.flatnonzero(free)
    out = np.where(free, 0.0, fixed)
    rest = 1.0 - float(out.sum())
    if f.size:
        m = np.zeros((f.size + 1, f.size + 1))
        m[: f.size, : f.size] = q_mat[np.ix_(f, f)]
        m[: f.size, f.size] = 1.0
        m[f.size, : f.size] = 1.0
        rhs = np.append(q[f] - q_mat[f] @ out - k * s[f], rest)
        try:
            x = np.linalg.solve(m, rhs)
        except np.linalg.LinAlgError:
            return None
        out[f] = x[: f.size]
        nu = float(x[f.size])
        if k > 0 and (np.sign(out[f] - anchor[f]) != s[f]).any():
            return out, nu, False
    elif abs(rest) > BUDGET_TOL:
        return None
    else:  # every weight fixed: the multiplier anywhere in its interval
        nu = float(-(q_mat @ out - q).mean())
    return out, nu, kkt_box(q_mat, q, out, cap, p, k) <= KKT_TOL * _scale(q_mat, q, k)


def _active_set(
    q_mat: FloatArray, q: FloatArray, cap: float, w: FloatArray
) -> tuple[FloatArray, float] | None:
    r"""The primal active-set method (Nocedal and Wright 2006, algorithm 16.3) for the capped
    problem without the turnover cost, from the feasible ``w``: on the weights off their bounds,
    the step to the minimum on the budget (:math:`Q_{FF}d_F + \nu\mathbf 1 = -g_F`,
    :math:`\mathbf 1^\top d_F = 0`); taken up to the first bound it meets (that weight is held
    there); at the minimum, a weight held at 0 with :math:`g_i + \nu < 0` or at the cap with
    :math:`g_i + \nu > 0` is released (the most violated first). Finite; None when the system is
    singular or the steps run out. (Projected gradient alone took thousands of steps at the
    condition numbers of these covariances.)"""
    n = len(w)
    w = w.copy()
    at = np.where(w <= 0.0, -1, np.where(w >= cap, 1, 0))
    w[at == -1], w[at == 1] = 0.0, cap
    tol = KKT_TOL * _scale(q_mat, q, 0.0)
    for _ in range(ACTIVE_STEPS * n):
        g = q_mat @ w - q
        f = np.flatnonzero(at == 0)
        if f.size:
            m = np.zeros((f.size + 1, f.size + 1))
            m[: f.size, : f.size] = q_mat[np.ix_(f, f)]
            m[: f.size, f.size] = 1.0
            m[f.size, : f.size] = 1.0
            try:
                x = np.linalg.solve(m, np.append(-g[f], 0.0))
            except np.linalg.LinAlgError:
                return None
            d, nu = x[: f.size], float(x[f.size])
        else:
            d = np.zeros(0)
            # Every weight on a bound: the multiplier in its interval, or the most violated out.
            nu = float(
                np.clip(-g[at == -1].min(initial=np.inf), -np.inf, -g[at == 1].max(initial=-np.inf))
            )
            if not math.isfinite(nu):
                nu = float(-g[at == -1].min()) if (at == -1).any() else float(-g[at == 1].max())
        if f.size and float(np.abs(d).max()) > STEP_TOL:
            with np.errstate(divide="ignore", invalid="ignore"):
                room = np.where(d < 0, w[f] / -d, np.where(d > 0, (cap - w[f]) / d, np.inf))
            j = int(np.argmin(room))
            step = min(1.0, float(room[j]))
            w[f] += step * d
            if step < 1.0:
                hit = int(f[j])
                at[hit] = -1 if d[j] < 0 else 1
                w[hit] = 0.0 if d[j] < 0 else cap
            continue
        bad = np.where(at == -1, -(g + nu), np.where(at == 1, g + nu, 0.0))
        worst = int(np.argmax(bad))
        if bad[worst] <= tol:
            return w, nu
        at[worst] = 0
    return None


def capped(
    cov: FloatArray,
    q: FloatArray | None = None,
    cap: float = 1.0,
    p: FloatArray | None = None,
    k: float = 0.0,
    w0: FloatArray | None = None,
) -> Solution:
    r"""Long-only weights under ``cap`` (with the turnover cost ``k`` from ``p``) minimising
    :math:`\tfrac12 w^\top\Sigma w - q^\top w + k\lVert w - p\rVert_1` (module docstring).
    ``cap`` below :math:`1/N` is raised to it."""
    n = len(cov)
    cap = max(cap, 1.0 / n)
    q = np.zeros(n) if q is None else q
    start = np.full(n, 1.0 / n) if w0 is None else project(w0, 1.0, cap)

    def prox(z: FloatArray, t: float) -> FloatArray:
        return project(z, 1.0, cap, p, t * k)

    if k == 0:
        found = _active_set(cov, q, cap, start)
        if found is not None and kkt_box(cov, q, found[0], cap) <= KKT_TOL * _scale(cov, q, 0.0):
            return Solution(found[0], found[1], 0.0, 0, True)
    smooth_l = _largest_eigenvalue(cov)
    w = start
    taken = 0
    while True:
        guess = w
        for _ in range(GUESSES):  # the active set's guesses: solve, project, classify again
            tried = _polish_box(cov, q, guess, cap, p, k)
            if tried is None:
                break
            if tried[2]:
                return Solution(tried[0], tried[1], 0.0, taken, True)
            guess = project(tried[0], 1.0, cap, p, 0.0)
        if taken >= MAX_STEPS:
            return Solution(w, math.nan, 0.0, taken, False)
        w = _fista(cov, q, w, prox, smooth_l, BLOCK)
        taken += BLOCK


def kkt_l1(q_mat: FloatArray, q: FloatArray, w: FloatArray, delta: float) -> float:
    r"""How far ``w`` is from the KKT conditions of the :math:`L_1`-limited problem:
    :math:`g + \nu\mathbf 1 + \theta s = 0` on the weights off zero (signs :math:`s`),
    :math:`\lvert g_i + \nu\rvert \le \theta` on those at zero, :math:`\theta \ge 0`, with the
    budget and the limit; :math:`(\nu, \theta)` by least squares on the first."""
    g = q_mat @ w - q
    scale = max(float(np.abs(w).max()), 1e-300)
    on = np.abs(w) > SNAP * scale
    s = np.sign(w)
    if on.any():
        a = np.column_stack([np.ones(int(on.sum())), s[on]])
        (nu, theta), *_ = np.linalg.lstsq(a, -g[on], rcond=None)
        stat = float(np.abs(g[on] + nu + theta * s[on]).max())
    else:
        nu, theta, stat = 0.0, 0.0, 0.0
    slack = delta - float(np.abs(w).sum())
    zero = float((np.abs(g[~on] + nu) - theta).max(initial=0.0))
    return max(
        stat,
        zero,
        float(-theta),
        abs(float(w.sum()) - 1),
        -slack,
        abs(theta * slack) if theta > 0 else 0.0,
        0.0,
    )


def _polish_l1(
    q_mat: FloatArray, q: FloatArray, w: FloatArray, delta: float
) -> tuple[FloatArray, float, float] | None:
    """The KKT system with the limit binding on the weights off zero, as ``w`` places them."""
    n = len(w)
    on = np.abs(w) > SNAP * max(float(np.abs(w).max()), 1.0 / n)
    f = np.flatnonzero(on)
    s = np.sign(w[f])
    m = np.zeros((f.size + 2, f.size + 2))
    m[: f.size, : f.size] = q_mat[np.ix_(f, f)]
    m[: f.size, f.size] = 1.0
    m[: f.size, f.size + 1] = s
    m[f.size, : f.size] = 1.0
    m[f.size + 1, : f.size] = s
    rhs = np.concatenate([q[f], [1.0, delta]])
    try:
        x = np.linalg.solve(m, rhs)
    except np.linalg.LinAlgError:
        return None
    out = np.zeros(n)
    out[f] = x[: f.size]
    if (np.sign(out[f]) != s).any() or x[f.size + 1] < 0:
        return None
    if kkt_l1(q_mat, q, out, delta) > KKT_TOL * _scale(q_mat, q, 0.0):
        return None
    return out, float(x[f.size]), float(x[f.size + 1])


def _active_set_l1(
    q_mat: FloatArray, q: FloatArray, delta: float, w: FloatArray
) -> tuple[FloatArray, float, float] | None:
    r"""The primal active-set method for the :math:`L_1` limit from the feasible ``w``: each
    weight positive, negative or held at zero; on the weights off zero, with their signs
    :math:`s`, the step to the minimum on the budget and, while it binds, on
    :math:`s^\top w = \delta` (multipliers :math:`\nu, \theta`); taken up to the first weight
    that reaches zero (held there) or, when the limit is not binding, up to the limit. At the
    minimum a weight held at zero with :math:`\lvert g_i + \nu\rvert > \theta` is released to
    the side :math:`-\mathrm{sign}(g_i + \nu)`, and a binding limit with :math:`\theta < 0` is
    let go. None when singular or out of steps."""
    n = len(w)
    w = w.copy()
    s = np.sign(w)
    binding = float(np.abs(w).sum()) >= delta * (1 - 1e-12)
    tol = KKT_TOL * _scale(q_mat, q, 0.0)
    for _ in range(ACTIVE_STEPS * n):
        g = q_mat @ w - q
        f = np.flatnonzero(s != 0)
        rows = f.size + 1 + int(binding)
        m = np.zeros((rows, rows))
        m[: f.size, : f.size] = q_mat[np.ix_(f, f)]
        m[: f.size, f.size] = 1.0
        m[f.size, : f.size] = 1.0
        if binding:
            m[: f.size, f.size + 1] = s[f]
            m[f.size + 1, : f.size] = s[f]
        try:
            x = np.linalg.solve(m, np.concatenate([-g[f], np.zeros(rows - f.size)]))
        except np.linalg.LinAlgError:
            return None
        d, nu = x[: f.size], float(x[f.size])
        theta = float(x[f.size + 1]) if binding else 0.0
        if float(np.abs(d).max(initial=0.0)) > STEP_TOL:
            with np.errstate(divide="ignore", invalid="ignore"):
                room = np.where(s[f] * d < 0, np.abs(w[f]) / np.abs(d), np.inf)
            j = int(np.argmin(room))
            step, hit = min(1.0, float(room[j])), int(f[j])
            rise = float(s[f] @ d)
            if not binding and rise > 0:
                to_limit = (delta - float(np.abs(w).sum())) / rise
                if to_limit < step:
                    step, hit, binding = to_limit, -1, True
            w[f] += step * d
            if step < 1.0 and hit >= 0:
                w[hit], s[hit] = 0.0, 0.0
            continue
        if binding and theta < -tol:
            binding = False
            continue
        zero = np.flatnonzero(s == 0)
        bad = np.abs(g[zero] + nu) - theta
        if zero.size == 0 or float(bad.max()) <= tol:
            return w, nu, theta
        worst = int(zero[int(np.argmax(bad))])
        s[worst] = -np.sign(g[worst] + nu)
    return None


def _on_the_limit(free: FloatArray, delta: float) -> FloatArray:
    r"""The point of the segment from 1/N to ``free`` (:math:`\lVert\cdot\rVert_1 > \delta`)
    with :math:`\lVert w\rVert_1 = \delta`: the norm is convex along it, 1 at 1/N."""
    n = len(free)
    low, high = 0.0, 1.0
    for _ in range(60):
        mid = (low + high) / 2
        if float(np.abs((1 - mid) / n + mid * free).sum()) < delta:
            low = mid
        else:
            high = mid
    return (1 - low) / n + low * free


def l1_limited(
    cov: FloatArray, q: FloatArray | None = None, delta: float = 1.6, w0: FloatArray | None = None
) -> Solution:
    r"""Weights with :math:`\lVert w\rVert_1 \le \delta` minimising
    :math:`\tfrac12 w^\top\Sigma w - q^\top w` (module docstring); :math:`\delta \ge 1`
    (:math:`\delta = 1` is long-only: ``capped`` with no cap)."""
    n = len(cov)
    q = np.zeros(n) if q is None else q
    if delta <= 1.0:
        return capped(cov, q, 1.0, w0=w0)
    free = _unconstrained(cov, q)
    if float(np.abs(free).sum()) <= delta:
        return Solution(free, math.nan, 0.0, 0, True)
    feasible = (
        w0 is not None
        and abs(float(w0.sum()) - 1) <= BUDGET_TOL
        and float(np.abs(w0).sum()) <= delta * (1 + 1e-12)
    )
    begin = w0 if feasible and w0 is not None else _on_the_limit(free, delta)
    found = _active_set_l1(cov, q, delta, begin)
    if found is not None and kkt_l1(cov, q, found[0], delta) <= KKT_TOL * _scale(cov, q, 0.0):
        return Solution(found[0], found[1], found[2], 0, True)
    up, down = (delta + 1) / 2, (delta - 1) / 2
    start = free if w0 is None else w0
    u = project(np.maximum(start, 0.0), up, math.inf)
    v = project(np.maximum(-start, 0.0), down, math.inf)
    smooth_l = 2 * _largest_eigenvalue(cov)
    lifted_q = np.block([[cov, -cov], [-cov, cov]])
    lifted = np.concatenate([q, -q])

    def prox(z: FloatArray, t: float) -> FloatArray:
        return np.concatenate([project(z[:n], up, math.inf), project(z[n:], down, math.inf)])

    uv = np.concatenate([u, v])
    taken = 0
    while True:
        w = uv[:n] - uv[n:]
        polished = _polish_l1(cov, q, w, delta)
        if polished is not None:
            return Solution(polished[0], polished[1], polished[2], taken, True)
        if taken >= MAX_STEPS:
            return Solution(w, math.nan, math.nan, taken, False)
        uv = _fista(lifted_q, lifted, uv, prox, smooth_l, BLOCK)
        taken += BLOCK


def _unconstrained(cov: FloatArray, q: FloatArray) -> FloatArray:
    r""":math:`\arg\min \tfrac12 w^\top\Sigma w - q^\top w` on the budget: with
    :math:`q = \mu/\lambda` the closed form's ``frontier.optimum`` (minimum variance for
    :math:`q = 0`)."""
    x = np.linalg.solve(cov, np.column_stack([np.ones(len(q)), q]))
    x1, xq = x[:, 0], x[:, 1]
    a = float(x1.sum())
    return x1 / a + xq - float(xq.sum()) / a * x1


def ridge(cov: FloatArray, q: FloatArray | None, eta: float) -> FloatArray:
    r""":math:`\Sigma \to \Sigma + \eta I` in the closed form (module docstring): the optimum of
    :math:`\tfrac12 w^\top(\Sigma + \eta I)w - q^\top w`; ``eta`` in the covariance's units (a
    period's variance)."""
    n = len(cov)
    return _unconstrained(cov + eta * np.eye(n), np.zeros(n) if q is None else q)


def mad_of(r: FloatArray, w: FloatArray) -> float:
    r""":math:`\tfrac1T\sum_t\lvert (r_t - \bar r)^\top w\rvert`, a period."""
    return float(np.abs((r - r.mean(axis=0)) @ w).mean())


def _vertex_mad(  # noqa: PLR0911, PLR0912, PLR0915 - one pivot loop, its state in one place
    a: FloatArray, w: FloatArray, cap: float
) -> FloatArray | None:
    r"""The LP's optimal vertex, from the one ``w`` approaches, by the simplex method's pivots
    (as Barrodale and Roberts' for :math:`L_1` regression).

    A vertex: :math:`\mathbf 1^\top x = 1`, the weights in :math:`L` at 0 and in :math:`H` at
    the cap, :math:`a_t^\top x = 0` for :math:`t \in Z`, :math:`N` equations. It is optimal
    when :math:`\tfrac1T(\sum_{t \notin Z}\mathrm{sign}(a_t^\top x)a_t + \sum_{t \in Z}
    \beta_t a_t) + \nu\mathbf 1 - \sum_L\lambda_i e_i + \sum_H\lambda_i e_i = 0` holds with
    :math:`\lvert\beta_t\rvert \le 1` and :math:`\lambda \ge 0` (the dual certificate).
    Otherwise the most violated one is released (its row's right side moved by
    :math:`\mathrm{sign}\,\beta_t`, or the weight off its bound), which lowers the objective
    along that edge at the rate :math:`1 - \lvert\beta_t\rvert` (or :math:`\lambda_i`), and the
    exact minimum along the edge (the piecewise-linear objective's first breakpoint where the
    slope turns non-negative, or a bound) is the next vertex. None when the start is no vertex
    or the pivots run out."""
    t, n = a.shape
    snap = SNAP * cap
    lows = [int(i) for i in np.flatnonzero(w <= snap)]
    highs = [int(i) for i in np.flatnonzero((w > snap) & (w >= cap - snap))]
    need = n - 1 - len(lows) - len(highs)
    if need < 0:
        return None
    zs = [int(i) for i in np.argsort(np.abs(a @ w), kind="stable")[:need]]
    eye = np.eye(n)
    tol = KKT_TOL * max(cap, 1.0)
    for _ in range(PIVOTS):
        m = np.vstack([np.ones((1, n)), eye[lows], eye[highs], a[zs]])
        rhs = np.concatenate(
            [[1.0], np.zeros(len(lows)), np.full(len(highs), cap), np.zeros(len(zs))]
        )
        try:
            x = np.linalg.solve(m, rhs)
        except np.linalg.LinAlgError:
            return None
        if x.min() < -tol or x.max() > cap + tol:
            return None
        rho = a @ x
        others = np.ones(t, dtype=bool)
        others[zs] = False
        g: FloatArray = np.sign(rho[others]) @ a[others] / t
        dual: FloatArray = np.column_stack([a[zs].T / t, np.ones(n), -eye[:, lows], eye[:, highs]])
        try:
            y: FloatArray = np.linalg.solve(dual, -g)
        except np.linalg.LinAlgError:
            return None
        beta: FloatArray = y[: len(zs)]
        lam: FloatArray = y[len(zs) + 1 :]
        # Bland's rule (no cycling on a degenerate vertex): the violation with the lowest key, a
        # bound by its weight's index, a residual by N + its row.
        bounds = [*lows, *highs]
        keys = [bounds[j] for j in range(len(lam)) if lam[j] < -DUAL_TOL]
        keys += [n + zs[j] for j in range(len(zs)) if abs(beta[j]) - 1 > DUAL_TOL]
        if not keys:
            return np.clip(x, 0.0, cap)
        key = min(keys)
        target = np.zeros(n)
        if key >= n:  # release a zero residual, towards beta's side
            j = zs.index(key - n)
            target[1 + len(bounds) + j] = float(np.sign(beta[j]))
            zs.pop(j)
        else:  # release a weight from its bound, inwards
            j = bounds.index(key)
            target[1 + j] = 1.0 if j < len(lows) else -1.0
            (lows if j < len(lows) else highs).remove(key)
        d = np.linalg.solve(m, target)
        # The longest step inside the bounds, and the residuals' breakpoints before it.
        with np.errstate(divide="ignore", invalid="ignore"):
            room = np.where(d < 0, x / -d, np.where(d > 0, (cap - x) / d, np.inf))
        limit = float(room.min())
        delta = a @ d
        flat = ~others | (rho == 0)  # residuals at zero grow either way
        with np.errstate(divide="ignore", invalid="ignore"):
            cross = np.where(delta != 0, -rho / delta, np.inf)
        ahead = np.flatnonzero((cross > 0) & (cross < limit) & ~flat)
        slope = float(g @ d + np.abs(delta[flat]).sum() / t)  # at 0+, below 0
        step, entering = limit, -1
        for i in ahead[np.argsort(cross[ahead], kind="stable")]:
            slope += 2 * abs(float(delta[i])) / t
            if slope >= 0:
                step, entering = float(cross[i]), int(i)
                break
        if entering >= 0:
            zs.append(entering)
        else:
            if not math.isfinite(limit):
                return None
            hit = int(np.argmin(room))
            moved = x[hit] + step * d[hit]
            (lows if moved <= cap / 2 else highs).append(hit)
    return None


def mad(r: FloatArray, cap: float = 1.0, w0: FloatArray | None = None) -> Solution:
    r"""Long-only weights under ``cap`` with the least mean absolute deviation of the returns
    ``r`` (:math:`T \times N`): IRLS until the vertex it approaches is certified optimal
    (``_vertex_mad``; module docstring)."""
    t, n = r.shape
    cap = max(cap, 1.0 / n)
    if cap * n <= 1 + 1e-12:  # only 1/N fits
        return Solution(np.full(n, 1.0 / n), math.nan, 0.0, 0, True)
    a = r - r.mean(axis=0)
    w = np.full(n, 1.0 / n) if w0 is None else project(w0, 1.0, cap)
    floor = MAD_FLOOR * float(np.abs(a).max())
    taken = 0
    for step in range(MAD_STEPS):
        if step % MAD_TRY == 0:
            vertex = _vertex_mad(a, w, cap)
            if vertex is not None:
                return Solution(vertex, math.nan, 0.0, taken, True)
        weights = 1.0 / np.maximum(np.abs(a @ w), floor)
        found = capped((a * weights[:, None]).T @ a / t, None, cap, w0=w)
        taken += found.steps
        w = found.w
    return Solution(w, math.nan, 0.0, taken, False)


def effective_count(w: FloatArray) -> float:
    r"""The effective number of holdings :math:`1/\sum w_i^2` (``nan`` for a short book's
    weights summing to zero)."""
    s = float((w * w).sum())
    return 1.0 / s if s > 0 else math.nan


def implied_returns(cov: FloatArray, w: FloatArray, risk_aversion: float) -> FloatArray:
    r"""Reverse optimisation: :math:`\pi = \lambda\Sigma w`, the means under which ``w`` is the
    unconstrained mean-variance optimum for :math:`\lambda` (Black and Litterman 1992), up to a
    constant added to all (the budget's multiplier)."""
    return risk_aversion * (cov @ w)


def frontier_q(mu: FloatArray, risk_aversion: float) -> FloatArray:
    r""":math:`q = \mu/\lambda` (0 when :math:`\lambda = \infty`: minimum variance)."""
    return mu / risk_aversion if math.isfinite(risk_aversion) else np.zeros_like(mu)
