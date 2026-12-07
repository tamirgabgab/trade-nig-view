r"""Conformal ranges for the move over h bars (DT11, ADR 0130): split conformal on the walk's
out-of-sample residuals, plain and normalised by the volatility.

**The move.** :math:`y_t = \ln(C_{t+h} / C_t)`, known at bar :math:`t + h`; its point forecast
:math:`m_t` (F1's expected return, or 0: a random walk).

**Split conformal.** With the calibration rows' scores :math:`r_i = |y_i - m_i|` (normalised:
:math:`r_i = |y_i - m_i| / \sigma_i`, :math:`\sigma` the bar's volatility), :math:`n` of them, and
the coverage :math:`1 - \alpha`, the radius is the :math:`k`-th smallest score,

.. math:: k = \lceil (n + 1)(1 - \alpha) \rceil, \qquad
   [\,m_t - \hat q,\; m_t + \hat q\,] \quad (\text{normalised: } m_t \pm \hat q\, \sigma_t)

and none when :math:`k > n` (too few rows: no range is invented). If the scores of the
calibration rows and of the new row are exchangeable, :math:`P(y_t \in \text{range}) \ge 1 - \alpha`
(Vovk, Lei et al.); a market's residuals are only roughly so, which is why the coverage measured
out of sample is shown beside the stated one.

**The walk.** At each window's first bar :math:`F`, the calibration rows are those whose move was
known ``embargo`` bars before :math:`F` (``known < F``: purged and embargoed, as the stacking),
the last ``cap`` of them; the window's rows get that radius. The row now gets the radius of every
row known by the origin.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray, IntArray


def rank(n: int, coverage: float) -> int | None:
    """The order statistic of ``n`` scores that covers ``coverage``; None when beyond ``n``."""
    k = math.ceil((n + 1) * coverage - 1e-12)
    return k if 1 <= k <= n else None


def radius(scores: FloatArray, coverage: float, min_n: int) -> float:
    """The split-conformal radius of ``scores``; NaN under ``min_n`` scores or beyond them."""
    k = rank(len(scores), coverage)
    if len(scores) < min_n or k is None:
        return math.nan
    return float(np.partition(scores, k - 1)[k - 1])


def scores(y: FloatArray, centre: FloatArray, scale: FloatArray | None) -> FloatArray:
    r = np.abs(y - centre)
    return r if scale is None else r / scale


@dataclass(frozen=True, slots=True)
class Walked:
    lo: FloatArray  # each row's range (NaN: none)
    hi: FloatArray
    n: IntArray  # the calibration rows behind it


def walk(
    y: FloatArray,
    centre: FloatArray,
    scale: FloatArray | None,
    known: IntArray,
    firsts: IntArray,
    coverage: float,
    min_n: int,
    cap: int,
) -> Walked:
    """Each window's rows' ranges from the rows known before it (module docstring); rows are
    bars, ``firsts`` the windows' first bars (the last window runs to the end), and ``known``
    rises with the row (``t + h`` and the embargo)."""
    rows = len(y)
    s = scores(y, centre, scale)
    ok = np.isfinite(s)
    lo, hi = np.full(rows, np.nan), np.full(rows, np.nan)
    used = np.zeros(rows, dtype=np.int64)
    ends = [*firsts[1:].tolist(), rows]
    cand = np.flatnonzero(ok)  # their ``known`` rises with the row
    for first, end in zip(firsts.tolist(), ends, strict=True):
        calib = cand[: np.searchsorted(known[cand], first)][-cap:]
        q = radius(s[calib], coverage, min_n)
        at = slice(first, end)
        width = q if scale is None else q * scale[at]
        lo[at], hi[at] = centre[at] - width, centre[at] + width
        used[at] = len(calib)
    return Walked(lo, hi, used)


def now(
    y: FloatArray,
    centre: FloatArray,
    scale: FloatArray | None,
    known: IntArray,
    at: int,
    coverage: float,
    min_n: int,
    cap: int,
) -> tuple[float, float, int]:
    """Row ``at``'s range from every row known by it (``known <= at``), and their count."""
    s = scores(y, centre, scale)
    calib = np.flatnonzero(np.isfinite(s) & (known <= at))[-cap:]
    q = radius(s[calib], coverage, min_n)
    width = q if scale is None else q * scale[at]
    return float(centre[at] - width), float(centre[at] + width), len(calib)


def covered(y: FloatArray, lo: FloatArray, hi: FloatArray) -> tuple[int, int]:
    """(rows inside their range, rows with a range and a known move)."""
    have = np.isfinite(lo) & np.isfinite(y)
    return int(np.count_nonzero((lo[have] <= y[have]) & (y[have] <= hi[have]))), int(have.sum())
