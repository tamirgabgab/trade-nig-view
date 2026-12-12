r"""Correlation breaks (QB5, ADR 0149): a stock's rolling correlation with its sector's ETF falling
below its own conformal range.

Pure functions of arrays: nothing here reads the cache or knows a symbol.

**The correlation** over the last :math:`w` daily log returns of the stock and its ETF on their
common days (``app.analysis.sectors.rolling_correlation``: NaN while the window is not full or
holds a missing return), on Fisher's scale, where its sampling spread hardly depends on its level:

.. math:: z_t = \operatorname{artanh} \rho_t = \tfrac12 \ln \frac{1 + \rho_t}{1 - \rho_t}

**The range** at day :math:`t` (one-sided: only a fall is a break, the user's choice). Its
calibration rows are the stock's own past values :math:`z_i` whose windows end before day
:math:`t`'s window starts, :math:`i \le t - w` (no shared return: purged), those of the
last ``cap`` such days that are finite, :math:`n` in all. With the score :math:`-z_i` (a low
correlation scores high) and the coverage :math:`1 - \alpha`, split conformal gives the lower bound

.. math:: L_t = z_{(n + 1 - k)}, \qquad k = \lceil (n + 1)(1 - \alpha) \rceil

(:math:`z_{(j)}` the :math:`j`-th smallest), none when :math:`k > n` or :math:`n` is under
``min_n``; :math:`z_t < L_t` is outside the range. Its conformal p-value is

.. math:: p_t = \frac{1 + \#\{i : z_i \le z_t\}}{n + 1}

and :math:`z_t < L_t` exactly when :math:`p_t \le \alpha` up to the rank's rounding. If the rows
were exchangeable, :math:`P(z_t < L_t) \le \alpha`; overlapping windows are not, which is why the
coverage measured on the stock's last ``measured`` days is kept beside the stated one
(``walk``).

**A scan** of many stocks (``app.backtest.evaluation.fdr``): each p-value's Benjamini-Hochberg
q-value over the stocks of the scan; a **break** is a stock outside its range whose q-value is at
most Settings > Quant's :math:`q`. A stock outside its range that fails it is shown as such, not
as a break.

Every value at day :math:`t` uses the returns up to :math:`t` only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.analysis.sectors import rolling_correlation
from app.models.bars import FloatArray, IntArray

#: Calibration rows below this, no range (half a year of daily values).
MIN_N = 126
#: The last days the coverage is measured on (a year).
MEASURED = 252
#: |rho| is clipped here before artanh (a correlation of exactly 1 is no spread at all).
RHO_MAX = 1 - 1e-9


@dataclass(frozen=True, slots=True)
class Walked:
    """Per day of the stock (NaN: no range that day)."""

    z: FloatArray
    lower: FloatArray  # L_t on Fisher's scale
    p: FloatArray
    n: IntArray  # the calibration rows behind it


def fisher(rho: FloatArray) -> FloatArray:
    """:math:`\\operatorname{artanh} \\rho`, NaN kept."""
    return np.arctanh(np.clip(rho, -RHO_MAX, RHO_MAX))


def rolling_z(a: FloatArray, b: FloatArray, window: int) -> FloatArray:
    """The rolling correlation of two return series on Fisher's scale."""
    return fisher(rolling_correlation(a, b, window))


def walk(
    z: FloatArray,
    window: int,
    coverage: float,
    cap: int,
    min_n: int = MIN_N,
    rows: int | None = None,
) -> Walked:
    """The range and p-value of each of the last ``rows`` days (all days: None), each from its
    own calibration rows (module docstring)."""
    t = len(z)
    rows = t if rows is None else min(rows, t)
    lower, p = np.full(t, np.nan), np.full(t, np.nan)
    used = np.zeros(t, dtype=np.int64)
    if rows == 0:
        return Walked(z, lower, p, used)
    # Calibration of day t: z[t - window - cap + 1 : t - window + 1]; padded in front with NaN so
    # every day has a full slice of ``cap`` (NaN sorts last and is not counted).
    padded = np.concatenate([np.full(cap + window - 1, np.nan), z])
    first = t - rows
    sl = sliding_window_view(padded, cap)[first : first + rows]
    ordered = np.sort(sl, axis=1)
    n = np.isfinite(ordered).sum(axis=1)
    k = np.ceil((n + 1) * coverage - 1e-12).astype(np.int64)
    ok = (n >= min_n) & (k <= n) & (k >= 1)
    at = np.clip(n - k, 0, cap - 1)
    low = np.take_along_axis(ordered, at[:, None], axis=1)[:, 0]
    now = z[first:]
    below = (ordered <= now[:, None]).sum(axis=1)
    lower[first:] = np.where(ok, low, np.nan)
    p[first:] = np.where(ok & np.isfinite(now), (1 + below) / (n + 1), np.nan)
    used[first:] = np.where(ok, n, 0)
    return Walked(z, lower, p, used)


def outside(z: float, lower: float) -> bool:
    return math.isfinite(z) and math.isfinite(lower) and z < lower


def measured(w: Walked, days: int = MEASURED) -> tuple[int, int]:
    """(days inside their range, days with a range) over the last ``days``."""
    z, lo = w.z[-days:], w.lower[-days:]
    have = np.isfinite(z) & np.isfinite(lo)
    return int(np.count_nonzero(z[have] >= lo[have])), int(have.sum())
