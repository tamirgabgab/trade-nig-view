r"""A budget split over a list by weights (DT4, ADR 0126). Pure.

With a budget :math:`B`, a buffer :math:`b` (a share of :math:`B`, kept back), weights
:math:`w_i \ge 0`, a cap :math:`V` a slice and a minimum slice :math:`m`:

1. the room is :math:`R = (1 - b) B`;
2. the active slices get :math:`R\, w_i / \sum w` (weights renormalised over the active ones);
3. a slice above :math:`V` is cut to :math:`V` and fixed; the excess is shared by the slices not
   fixed in proportion to their weights; repeated until none is above (water filling);
4. the smallest slice under :math:`m` is dropped (it gets 0), and steps 2 and 3 run again on the
   others; repeated until every slice left is at least :math:`m`.

What no slice can take (every one at the cap) stays unspent beside the buffer. The result never
spends more than :math:`R`, no slice exceeds :math:`V`, and a dropped slice gets nothing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

Why = Literal["capped", "dropped"]


@dataclass(frozen=True, slots=True)
class Slice:
    amount: float
    why: Why | None


@dataclass(frozen=True, slots=True)
class Split:
    room: float  # the budget less the buffer
    slices: tuple[Slice, ...]
    unspent: float  # the room no slice could take


def _fill(
    room: float, weights: Sequence[float], active: list[int], cap: float | None
) -> list[float]:
    """Step 2 and 3 on ``active``: proportional shares with each capped at ``cap``."""
    out = [0.0] * len(weights)
    free: list[int] = [i for i in active if weights[i] > 0]
    left = room
    while free:
        total = sum(weights[i] for i in free)
        over = [i for i in free if cap is not None and left * (weights[i] / total) > cap]
        if not over:
            for i in free:
                out[i] = left * (weights[i] / total)
            break
        for i in over:
            out[i] = cap or 0.0
            left -= cap or 0.0
        free = [i for i in free if i not in over]
    return out


def split(
    budget: float,
    weights: Sequence[float],
    buffer_pct: float,
    cap: float | None,
    minimum: float | None,
) -> Split:
    """The slices of ``budget`` (module docstring); ``cap``/``minimum`` None: off."""
    room = max(budget, 0.0) * (1 - buffer_pct / 100)
    active = [i for i, w in enumerate(weights) if w > 0]
    while True:
        amounts = _fill(room, weights, active, cap)
        small = [i for i in active if minimum is not None and amounts[i] < minimum]
        if not small:
            break
        active.remove(min(small, key=lambda i: (amounts[i], i)))
    slices = tuple(
        Slice(
            amounts[i],
            "dropped"
            if weights[i] > 0 and i not in active
            else "capped"
            if cap is not None and i in active and amounts[i] >= cap * (1 - 1e-12)
            else None,
        )
        for i in range(len(weights))
    )
    return Split(room, slices, room - sum(amounts))
