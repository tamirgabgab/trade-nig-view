r"""Purging and the embargo of a walk forward, shared by AG6's meta-label filter (ADR 0097) and
DT11's odds (ADR 0130).

A label is known at its exit bar :math:`e`; with an embargo of :math:`H` bars it may train a model
fitted at :math:`F` only when :math:`c_{e+H} < F`, :math:`c` the clock the walk runs on (bar times
for AG6, bar numbers for DT11). A label still open, or whose embargo runs past the last bar, never
trains (``NEVER``).
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from app.models.bars import IntArray

NEVER = np.iinfo(np.int64).max


def known_at(exit_: IntArray, embargo: int, clock: IntArray) -> IntArray:
    """:math:`c_{e+H}` of each label, ``NEVER`` past the clock's end."""
    at = exit_ + embargo
    inside = at < len(clock)
    return np.where(inside, clock[np.minimum(at, len(clock) - 1)], NEVER).astype(np.int64)


def trainable(known: IntArray, first: int) -> npt.NDArray[np.bool_]:
    """The labels that may train a model fitted at ``first`` (purged and embargoed)."""
    return known < first
