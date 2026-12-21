r"""Golden models of LK5 (ADR 0214): the normalised rotation and the quadrant as a number, scalar
loops written from the formulas in ``app.analysis.sectors`` and ``app.indicators.rotation``,
sharing no code with them. The plain rotation's is ``sector_models.golden_rotation`` (E3)."""

from __future__ import annotations

import math
from collections.abc import Sequence

from tests.golden.sector_models import golden_rotation

NAN = math.nan


def golden_normalized(
    price: Sequence[float], benchmark: Sequence[float], strength: int, momentum: int
) -> tuple[list[float], list[float]]:
    x, y = golden_rotation(price, benchmark, strength, momentum)
    relative = [p / b if p > 0 and b > 0 else NAN for p, b in zip(price, benchmark, strict=True)]
    out_x: list[float] = []
    out_y: list[float] = []
    for t in range(len(relative)):
        sigma = NAN
        if t >= strength:
            moves = [
                math.log(relative[k] / relative[k - 1]) for k in range(t - strength + 1, t + 1)
            ]
            mean = math.fsum(moves) / strength
            sigma = 100 * math.sqrt(math.fsum((m - mean) ** 2 for m in moves) / strength)
        out_x.append(100 + (x[t] - 100) / sigma)
        out_y.append(100 + (y[t] - 100) / sigma)
    return out_x, out_y


def golden_quadrants(x: Sequence[float], y: Sequence[float]) -> list[float]:
    out: list[float] = []
    for a, b in zip(x, y, strict=True):
        if math.isnan(a) or math.isnan(b):
            out.append(NAN)
        elif a >= 100:
            out.append(1.0 if b >= 100 else 2.0)
        else:
            out.append(4.0 if b >= 100 else 3.0)
    return out
