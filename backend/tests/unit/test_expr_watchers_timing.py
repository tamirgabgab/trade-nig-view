"""NT3's timing (ADR 0166): 100 symbols x 10 expression watchers on 1m bars, a check of every
pair with a new closed bar each, within the same written bound as NT2's on CI's ubuntu runner."""

from __future__ import annotations

import time
from typing import Any

from tests.unit.test_watchers_timing import (
    BOUND_S,
    N_SYMBOLS,
    START,
    _service,  # pyright: ignore[reportPrivateUsage]
    _watch,  # pyright: ignore[reportPrivateUsage]
)

#: Ten one-row rules of expressions, NT2's templates' kinds and more.
EXPRESSIONS = (
    "sma(20) > sma(50) and sma(50) > sma(200) and rising(sma(20), 5) and rising(sma(50), 5) "
    "and rising(sma(200), 5)",
    "cross_above(sma(50), sma(200))",
    "cross_below(keltner(mult=1.5).squeeze, 0.5)",
    "rsi(14) > 70 or rsi(14) < 30",
    "cross_above(ema(close, 9), ema(close, 21))",
    "cross_above(macd().macd, macd().signal)",
    "close > bb(20, 2).upper",
    "zscore(close, 50) > 2 and mean(rsi(14), 20) > 55",
    "slope(sma(20), 10) > 0 and std(pct(close, 1), 30) < 0.5",
    "cross_above(stoch().k, stoch().d) and highest(high, 30) - lowest(low, 30) > atr(14) * 3",
)


def _rule(text: str) -> dict[str, Any]:
    return {"groups": [{"rows": [{"left": {"expr": text}}]}]}


def test_a_thousand_expression_pairs_on_1m_are_checked_within_the_bound(tmp_path: Any) -> None:
    clock = [float(START + 60 * 7000 + 5)]
    symbols = [f"S{i:03d}" for i in range(N_SYMBOLS)]
    service, _ = _service(tmp_path, clock, symbols)
    for i, text in enumerate(EXPRESSIONS):
        _watch(service, i, _rule(text))
    service._check()  # pyright: ignore[reportPrivateUsage]  # the first takes the states
    assert all(len(a.states) == N_SYMBOLS for a in service.snapshot().alerts)
    clock[0] += 60
    began = time.perf_counter()
    service._check()  # pyright: ignore[reportPrivateUsage]
    took = time.perf_counter() - began
    held = service.snapshot().alerts
    assert all(a.note is None and a.active for a in held), [a.note for a in held]
    assert all(s.checked == int(START + 60 * 7000) for a in held for s in a.states.values())
    assert took < BOUND_S, f"{took:.2f} s for {N_SYMBOLS * len(EXPRESSIONS)} pairs"
    service.stop()
