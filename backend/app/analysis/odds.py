r"""The calibrated odds of a drawn plan (DT11, ADR 0130): the stacked model walked forward by
the calendar, its out-of-sample predictions calibrated on earlier windows only, scored against
each source alone and against a constant.

**Rows.** Every eligible bar :math:`f` played through the drawing's exits (DT1's random bar,
``setup_history.play``): :math:`y = 1` at the target, 0 at the stop (a bar that touches both is
the stop); a bar that hits neither or is still open has no label. Its label is known at its exit
bar :math:`e`; with the embargo of :math:`h` bars it may train a window starting at :math:`F` when
:math:`e + h < F` (purged and embargoed, as AG6's walk, ``walk.trainable``).

**The walk** (answer 11). At each window's first bar :math:`F` (a week of intraday bars, a month of
daily), on the last ``cap`` rows that may train it: no model under ``min_events`` of the smaller
class ("Not enough yet"); else the usable sources (``calibration.usable``), the backward
elimination, the combined fit, each usable source alone, and the constant (the rows' base rate).
The window's rows get their out-of-sample stacked probabilities.

**Calibration** (nested). At :math:`F`, the calibrator is fitted on the stacked probabilities of
the rows of earlier windows whose labels may train :math:`F` (the last ``cap``; ``min_events`` of
the smaller class), and maps the window's: no row is calibrated by a map that saw it. Each source
alone is calibrated the same way; the constant is a probability already.

**Now.** The same on every row known by the origin bar gives the model, its sources and the map,
applied to the origin's own inputs.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from app.analysis import calibration as cb
from app.analysis import meta_models as mm
from app.analysis.walk import trainable
from app.models.bars import FloatArray, IntArray

#: Training and calibration rows per refit at most (the most recent): every row of a daily history,
#: some 64 sessions of 5-minute bars (a 5-minute history since 2016 has some 200,000 rows, and a
#: week's refit on all of them would take minutes).
CAP = 5_000


@dataclass(frozen=True, slots=True)
class Rows:
    """The labelled rows in bar order: the decision bar, the bar its label may train from
    (exit + embargo), the label and the sources' raw columns (NaN: unknown)."""

    start: IntArray
    known: IntArray
    y: FloatArray
    raw: mm.Matrix


@dataclass(frozen=True, slots=True)
class Refit:
    first: int  # the window's first bar
    why: str | None  # no model: why
    n: int
    events: int  # the smaller class
    usable: tuple[int, ...]
    kept: tuple[int, ...]
    stack: cb.Stack | None
    alone: dict[int, cb.Stack] = field(default_factory=dict[int, cb.Stack])
    base: float = math.nan


def not_enough(events: int, min_events: int) -> str:
    return f"Not enough yet ({events} of {min_events} events)"


def refit(
    rows: Rows, first: int, columns: Sequence[IntArray], min_events: int, cap: int = CAP
) -> Refit:
    """The window starting at bar ``first`` (module docstring)."""
    idx = np.flatnonzero(trainable(rows.known, first))[-cap:]
    y = rows.y[idx]
    events = int(min(y.sum(), len(y) - y.sum()))
    if events < min_events:
        return Refit(first, not_enough(events, min_events), len(idx), events, (), (), None)
    raw, start, known = rows.raw[idx], rows.start[idx], rows.known[idx]
    usable = cb.usable(raw, columns)
    kept = cb.eliminate(raw, y, start, known, columns, usable)
    return Refit(
        first,
        None,
        len(idx),
        events,
        usable,
        kept,
        cb.fit_stack(raw, y, columns, kept),
        {k: cb.fit_stack(raw, y, columns, (k,)) for k in usable},
        float(y.mean()),
    )


def calibrated(
    rows: Rows,
    p: FloatArray,
    first: int,
    method: cb.Method,
    platt_below: int,
    min_events: int,
    cap: int = CAP,
) -> cb.Calibrator | None:
    """The map fitted on the out-of-sample ``p`` of the rows that may train ``first``."""
    idx = np.flatnonzero(np.isfinite(p) & trainable(rows.known, first))[-cap:]
    y = rows.y[idx]
    if min(y.sum(), len(y) - y.sum()) < min_events:
        return None
    return cb.calibrator(p[idx], y, method, platt_below)


@dataclass(frozen=True, slots=True)
class Walked:
    refits: list[Refit]
    combined: FloatArray  # calibrated, out of sample (NaN: none)
    alone: dict[int, FloatArray]  # each source's, calibrated
    constant: FloatArray
    raw: FloatArray  # the combined model's before its calibration
    kinds: list[str | None]  # each window's calibrator ("isotonic", "platt" or None)


def walk(
    rows: Rows,
    columns: Sequence[IntArray],
    firsts: IntArray,
    method: cb.Method,
    platt_below: int,
    min_events: int,
    cap: int = CAP,
) -> Walked:
    """The walk and its nested calibration (module docstring)."""
    n, sources = len(rows.y), range(len(columns))
    raw = np.full(n, np.nan)
    single = {k: np.full(n, np.nan) for k in sources}
    constant = np.full(n, np.nan)
    windows = np.searchsorted(rows.start, firsts)
    bounds = list(zip(windows.tolist(), [*windows[1:].tolist(), n], strict=True))
    refits: list[Refit] = []
    for first, (lo, hi) in zip(firsts.tolist(), bounds, strict=True):
        r = refit(rows, first, columns, min_events, cap)
        refits.append(r)
        if r.stack is None or hi <= lo:
            continue
        x = rows.raw[lo:hi]
        raw[lo:hi] = r.stack.predict(x)
        constant[lo:hi] = r.base
        for k, s in r.alone.items():
            single[k][lo:hi] = s.predict(x)
    combined = np.full(n, np.nan)
    alone = {k: np.full(n, np.nan) for k in sources}
    kinds: list[str | None] = []
    for first, (lo, hi) in zip(firsts.tolist(), bounds, strict=True):
        cal = calibrated(rows, raw, first, method, platt_below, min_events, cap)
        kinds.append(None if cal is None else cal.kind)
        if cal is None or hi <= lo:
            continue
        combined[lo:hi] = cal(raw[lo:hi])
        for k in sources:
            c = calibrated(rows, single[k], first, method, platt_below, min_events, cap)
            if c is not None:
                alone[k][lo:hi] = c(single[k][lo:hi])
    return Walked(refits, combined, alone, constant, raw, kinds)


@dataclass(frozen=True, slots=True)
class Now:
    refit: Refit
    calibrator: cb.Calibrator | None
    p: float  # NaN: no model or no calibration yet
    raw: float


def now(
    rows: Rows,
    walked: Walked,
    columns: Sequence[IntArray],
    origin: int,
    x: mm.Matrix,
    method: cb.Method,
    platt_below: int,
    min_events: int,
    cap: int = CAP,
) -> Now:
    """The model on every row known by bar ``origin``, its map from the walk's out-of-sample
    probabilities, at the origin's inputs ``x`` (one row)."""
    r = refit(rows, origin + 1, columns, min_events, cap)
    cal = calibrated(rows, walked.raw, origin + 1, method, platt_below, min_events, cap)
    if r.stack is None:
        return Now(r, cal, math.nan, math.nan)
    p = float(r.stack.predict(x)[0])
    return Now(r, cal, math.nan if cal is None else float(cal(np.array([p]))[0]), p)


# --- the sources' own inputs --------------------------------------------------------------------


def setup_rate(n: int, exit_: IntArray, win: FloatArray) -> FloatArray:
    r"""At each bar :math:`t`, the hit rate of the setup's counted firings closed by then
    (exit bar :math:`\le t`), shrunk by Laplace: :math:`(w + 1) / (k + 2)` (answer 9)."""
    order = np.argsort(exit_, kind="stable")
    e, w = exit_[order], win[order]
    k = np.searchsorted(e, np.arange(n), side="right")
    wins = np.concatenate(([0.0], np.cumsum(w)))[k]
    return (wins + 1) / (k + 2)


def session_fraction(
    time: IntArray, ends: IntArray, opens: IntArray, closes: IntArray
) -> FloatArray:
    r"""The share of the session gone at each bar's end, :math:`(\text{end} - O) / (C - O)` from
    the calendar (DT2's clock); outside a session NaN."""
    span = (closes - opens).astype(np.float64)
    frac = (ends - opens) / np.where(span > 0, span, np.nan)
    return np.where((time >= opens) & (time < closes), frac, np.nan)
