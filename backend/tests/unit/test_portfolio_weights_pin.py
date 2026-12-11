"""QB2a (ADR 0143): the three weightings before QB2a (equal, fixed, risk parity) keep their
numbers exactly. The values were taken from ``combine`` on ``main`` before the round."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from app.backtest.portfolio import combine
from tests.property.test_portfolio_properties import sleeve

VOLS = [0.1, 0.2, 0.3, 0.4]
FIXED = [0.1, 0.2, 0.3, 0.15]
WEIGHTS: dict[str, Callable[[int, int], float]] = {
    "equal": lambda _i, _k: 1 / 4,
    "fixed": lambda i, _k: FIXED[i],
    "risk_parity": lambda i, _k: 0.1 / (4 * VOLS[i]),
}


@pytest.mark.parametrize(
    ("name", "last", "total"),
    [
        ("equal", 1367.834589102451, 78269.21949273025),
        ("fixed", 1217.8302492072878, 70771.99099500368),
        ("risk_parity", 1162.3588493052503, 67435.77037286283),
    ],
)
def test_the_weightings_before_qb2a_are_unchanged(name: str, last: float, total: float) -> None:
    c = combine([sleeve(s) for s in (11, 22, 33, 44)], 1000.0, WEIGHTS[name])
    assert float(c.equity[-1]) == last
    assert float(c.equity.sum()) == total
    assert c.taken.tolist() == [2, 6, 4, 4]
