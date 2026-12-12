"""A drawing's line for its alert (LP5, ADR 0154): the price a trend line, a ray, a horizontal
line, a channel's edge or a rectangle's zone has at a bar, as the chart draws it.

**Bar index, not time.** ``ChartEngine`` places an anchor at a fractional bar index and draws a
straight line between anchors in index (``frontend/src/drawings/anchors.ts``): a night or a weekend
is one bar step. The anchor's index on bar opens :math:`t_0 < \\dots < t_{n-1}`:

.. math::

    x(t) = \\begin{cases}
      (t - t_0) / s_{start} & t < t_0 \\\\
      n - 1 + (t - t_{n-1}) / s_{end} & t \\ge t_{n-1} \\\\
      i + (t - t_i) / (t_{i+1} - t_i) & t_i \\le t < t_{i+1}
    \\end{cases}

with :math:`s_{start} = t_1 - t_0` and :math:`s_{end} = t_{n-1} - t_{n-2}` (a day with fewer than
two bars, or a step that is not positive).

**The scale.** The chart's y is affine in the price (normal and percent scales) or in its
logarithm (log scale), so the line is straight in :math:`y = p` or :math:`y = \\ln p`. Through the
anchors :math:`(x_a, y_a)`, :math:`(x_b, y_b)`:

.. math::  y(x) = y_a + \\frac{y_b - y_a}{x_b - x_a}(x - x_a), \\qquad p(x) = y \\text{ or } e^{y}

**A channel** (anchors A, B, C) is the line AB and its parallel through C, shifted by
:math:`d = y_c - y_{AB}(x_c)`; the upper edge is the one with the larger y. Both are drawn as
segments between A and B. **A rectangle** is a zone between its two prices, from its first anchor
to its second.

**Its span.** A trend line, a channel and a rectangle live between their anchors; a ray and a
horizontal ray from their first anchor on; an extended line and a horizontal line always. Outside
the span a line has no price (NaN): ``status`` says whether the bar is before it or past its end.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import numpy as np
import numpy.typing as npt

from app.models.bars import SECONDS_PER_DAY, Interval

FloatArray = npt.NDArray[np.float64]
Status = Literal["before", "active", "ended"]
#: The drawings an alert can follow, in the order the form lists them.
KINDS = (
    "horizontal_line",
    "horizontal_ray",
    "trend_line",
    "ray",
    "extended_line",
    "parallel_channel",
    "rectangle",
)


class ShapeError(ValueError):
    """A drawing an alert cannot follow, with the reason in words."""


def logical(times: FloatArray, t: npt.ArrayLike) -> FloatArray:
    """The fractional bar index of each instant ``t`` on bar opens ``times`` (module docstring);
    NaN without bars."""
    t = np.asarray(t, dtype=np.float64)
    n = len(times)
    if n == 0:
        return np.full(t.shape, np.nan)
    first, last = float(times[0]), float(times[-1])
    start = _step(float(times[1] - times[0])) if n > 1 else SECONDS_PER_DAY
    end = _step(float(times[-1] - times[-2])) if n > 1 else SECONDS_PER_DAY
    i = np.clip(np.searchsorted(times, t, side="right") - 1, 0, max(n - 2, 0))
    width = times[np.minimum(i + 1, n - 1)] - times[i]
    inside = i + (t - times[i]) / np.where(width > 0, width, 1.0)
    return np.where(
        t < first, (t - first) / start, np.where(t >= last, n - 1 + (t - last) / end, inside)
    )


def _step(step: float) -> float:
    return step if step > 0 else SECONDS_PER_DAY


def bar_of(times: FloatArray, now: float, interval: Interval) -> int:
    """The index of the bar ``now`` falls in, as the chart shows it: the last bar opened by
    ``now``, or the next one once that bar's span has ended (a new bar not loaded yet is one bar
    on, whatever the night or weekend before it)."""
    k = int(np.searchsorted(times, now, side="right")) - 1
    if k < 0:
        return 0
    return k + 1 if now >= _bar_end(float(times[k]), interval) else k


def _bar_end(open_s: float, interval: Interval) -> float:
    if interval.is_intraday:
        return open_s + interval.seconds
    if interval is Interval.D1:
        return open_s + SECONDS_PER_DAY
    if interval is Interval.W1:
        return open_s + 7 * SECONDS_PER_DAY
    opened = datetime.fromtimestamp(open_s, UTC)
    year, month = divmod(opened.month, 12)
    return datetime(opened.year + year, month + 1, 1, tzinfo=UTC).timestamp()


def _status(x: float, start: float, end: float) -> Status:
    return "before" if x < start else "ended" if x > end else "active"


@dataclass(frozen=True, slots=True)
class Line:
    """A straight line in (bar index, y): ``y = y0 + slope*(x - x0)``, y the price or its log."""

    x0: float
    y0: float
    slope: float
    start: float
    end: float
    log: bool

    def price(self, x: npt.ArrayLike) -> FloatArray:
        """The line's price at bar indices ``x``; NaN outside its span, and +inf where a log line
        is too steep for a float (no price reaches it)."""
        x = np.asarray(x, dtype=np.float64)
        y = self.y0 + self.slope * (x - self.x0)
        y = np.where((x < self.start) | (x > self.end), np.nan, y)
        if not self.log:
            return y
        with np.errstate(over="ignore"):
            return np.exp(y)

    def status(self, x: float) -> Status:
        return _status(x, self.start, self.end)


@dataclass(frozen=True, slots=True)
class Zone:
    """A rectangle's prices, between bar indices ``start`` and ``end``."""

    low: float
    high: float
    start: float
    end: float

    def inside(self, price: float) -> bool:
        return self.low <= price <= self.high

    def status(self, x: float) -> Status:
        return _status(x, self.start, self.end)


def shape(
    kind: str,
    points: Sequence[tuple[float, float]],
    times: FloatArray,
    *,
    log: bool,
    edge: str | None = None,
) -> Line | Zone:
    """The line (or zone) of a drawing of ``kind`` with (time, price) anchors ``points`` on bar
    opens ``times``; ``edge``: a channel's ``upper`` or ``lower``. ShapeError for a drawing an
    alert cannot follow."""
    if kind not in KINDS:
        raise ShapeError(f"A {kind.replace('_', ' ')} cannot have an alert")
    if len(times) == 0:
        raise ShapeError("No bars to place the drawing on")
    xs = [float(x) for x in logical(times, [p[0] for p in points])]
    ps = [p[1] for p in points]
    if kind == "rectangle":
        return Zone(min(ps[:2]), max(ps[:2]), min(xs[:2]), max(xs[:2]))
    if log and min(ps) <= 0:
        raise ShapeError("A log chart's line needs prices above 0")
    ys = [math.log(p) for p in ps] if log else ps
    if kind in ("horizontal_line", "horizontal_ray"):
        return Line(
            xs[0], ys[0], 0.0, xs[0] if kind == "horizontal_ray" else -math.inf, math.inf, log
        )
    (xa, xb), (ya, yb) = xs[:2], ys[:2]
    if xa == xb:
        raise ShapeError("Its two anchors are on the same bar: the line has no slope")
    slope = (yb - ya) / (xb - xa)
    if kind == "ray" and xb < xa:
        raise ShapeError("The ray points into the past: it never reaches a new bar")
    if kind == "parallel_channel":
        if edge not in ("upper", "lower"):
            raise ShapeError("Pick the channel's upper or lower edge")
        shift = ys[2] - (ya + slope * (xs[2] - xa))
        ya += shift if (shift > 0) == (edge == "upper") else 0.0
    start, end = {
        "ray": (xa, math.inf),
        "extended_line": (-math.inf, math.inf),
    }.get(kind, (min(xa, xb), max(xa, xb)))
    return Line(xa, ya, slope, start, end, log)
