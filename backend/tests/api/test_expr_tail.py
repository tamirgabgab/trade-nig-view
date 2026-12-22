"""An expression read on NT2's tail (``tail_bars`` of its look-back) gives on its last bar the value
it gives on the whole history (``rtol=1e-9``), on the e2e universe's long daily AAPL: the
look-back of nested calls (``mean(rsi(14), 50)``) is added up right, and the watcher never needs
the whole history."""

from __future__ import annotations

from typing import cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analysis.expr_eval import Context, compile_expression
from app.analysis.watch import tail_bars
from app.backtest.signals import IndicatorSource
from app.data.bar_service import BarService
from app.models.bars import BarFrame, Interval

USER_LINE = (
    "sma(20) > sma(50) and sma(50) > sma(200) and rising(sma(20), 5) and rising(sma(50), 5) "
    "and rising(sma(200), 5)"
)
EXPRESSIONS = (
    USER_LINE,
    "mean(rsi(14), 50)",
    "zscore(ema(close, 20), 30)",
    "slope(macd().hist, 10)",
    "bb(20, 2).upper - bb(20, 2).lower",
    "cross_above(close, highest(close, 20) * 0.98) or atr(14) > mean(atr(14), 100)",
    "std(pct(close, 1), 60) * sqrt(252)",
    "lowest(stoch().k, 14) < 20 and adx() > 25",
    "bars_since(cross_above(ema(close, 20), ema(close, 50)), 249)",
    "count(close > ema(close, 50), 20)",
    "percentile_rank(atr(14), 250)",
    "rsi(14) < 45 then cross_above(close, sma(20)) within 20 then close > sma(50) within 100",
    "schmitt(rsi(14), 40, 55, 250)",
    "at_least(2, schmitt(rsi(14), 45, 55), held(close > sma(50), 5), macd(12, 26, 9) > 0)",
    "score(rsi(14) > 50, 2, close > ema(close, 50), 1, held(rising(close, 1), 3), -0.5)",
    "if(close > sma(200), ema(close, 20), sma(50))",
    "latch(cross_above(close, sma(50)), cross_below(close, sma(50)), 250)",
    'latch(rsi(14) > 55, close < ema(close, 20), 60, "toggle")',
    "toggle(cross_above(close, sma(20)), fell(close > sma(50)), 200)",
    "close - 0.9 * highest_since(rose(close > sma(50)), high, 200)",
    "value_when(cross_above(close, sma(20)), atr(14), 200)",
    "count_since(rising(close, 1), rose(close > sma(50)), 200)",
    "rose(rsi(14) > 50) then close > sma(20) within 2 to 40 while close > ema(close, 100)",
)


def _value(service: BarService, frame: BarFrame, text: str) -> float:
    source = IndicatorSource(frame, Interval.D1, lambda _: frame, [], service.resolve("AAPL"))
    compiled = compile_expression(text, Interval.D1)
    return float(compiled(Context(frame, lambda i, p: source(i, None, p)))[-1])


@pytest.mark.parametrize("text", EXPRESSIONS)
def test_the_tail_gives_the_whole_historys_last_value(e2e_client: TestClient, text: str) -> None:
    service = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    full = service.get_bars("AAPL", Interval.D1, limit=10**9, positive=False).frame
    n = tail_bars(compile_expression(text, Interval.D1).lookback)
    assert len(full) > n
    whole = _value(service, full, text)
    tail = _value(service, full.take(slice(-n, None)), text)
    assert np.isfinite(whole), text
    assert tail == pytest.approx(whole, rel=1e-9, abs=1e-12), text
