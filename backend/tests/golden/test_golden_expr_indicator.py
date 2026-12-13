"""The Expression indicators (NT3): the line equals the compiled expression and its scalar golden
model on every bar of every golden data set (``rtol=1e-9, atol=1e-12``), a true/false one is
drawn as 1/0 with gaps where undecided, no value changes when later bars arrive, the warm-up and
the chart's look-back follow the text, and the calendar comes from the symbol."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import Context, compile_expression
from app.indicators.catalog import CATALOG
from app.indicators.registry import bind_symbol, resolve_params
from app.models.bars import Interval
from app.models.symbols import SymbolInfo
from tests.golden import expr_models as g
from tests.golden.harness import check_no_lookahead, compare, golden_frames

FRAMES = golden_frames()
IDS = ("expr", "expr_price")


@pytest.mark.parametrize("spec_id", IDS)
@pytest.mark.parametrize("name", sorted(FRAMES))
def test_the_line_against_its_scalar_loop(spec_id: str, name: str) -> None:
    frame = FRAMES[name]
    close = [float(v) for v in frame.close]
    run = CATALOG[spec_id].run
    compare(run(frame, {"expression": "mean(close, 7)"})["value"], g.mean(close, 7))
    compare(run(frame, {"expression": "slope(close, 9)"})["value"], g.slope(close, 9))
    compare(
        run(frame, {"expression": "close > open"})["value"],
        g.compare(">", close, [float(v) for v in frame.open]),
    )


@pytest.mark.parametrize("name", sorted(FRAMES))
def test_the_line_is_the_compiled_expression(name: str) -> None:
    frame = FRAMES[name]
    text = "zscore(ema(close, 20), 30) > 1 or mean(rsi(14), 50) < 45"
    want = compile_expression(text, Interval.D1)(
        Context(frame, lambda i, p: CATALOG[i].run(frame, p))
    )
    got = CATALOG["expr"].run(frame, {"expression": text})["value"]
    np.testing.assert_array_equal(got, want)
    assert set(np.unique(got[np.isfinite(got)])) == {0.0, 1.0}
    assert np.isnan(got[:10]).all()  # undecided while both sides warm up


@pytest.mark.parametrize("spec_id", IDS)
def test_no_value_changes_when_later_bars_arrive(spec_id: str) -> None:
    frame = FRAMES["data/AAPL"]
    n = len(frame)
    for text in ("close", "cross_above(sma(20), sma(50))", "mean(rsi(14), 50) - lag(close, 3)"):
        check_no_lookahead(CATALOG[spec_id], frame, {"expression": text}, [60, n // 2, n - 2])


def test_the_warm_up_and_the_look_back_follow_the_text() -> None:
    spec = CATALOG["expr"]
    params = spec.defaults()
    assert spec.warmup({**params, "expression": "mean(rsi(14), 50)"}) == 63
    assert spec.warmup(params) == 0  # close
    ema = CATALOG["ema"]
    long_ema = {**params, "expression": "mean(ema(close, 200), 10)"}
    assert spec.lookback(long_ema) == ema.total_lookback(resolve_params(ema, {"length": 200})) + 9


def test_a_bad_text_is_refused_where_it_is_wrong() -> None:
    frame = FRAMES["data/AAPL"]
    with pytest.raises(ExpressionError, match="col 9"):
        CATALOG["expr"].run(frame, {"expression": "close > "})
    with pytest.raises(ExpressionError, match="written out"):
        CATALOG["expr"].run(frame, {"expression": "$trend"})
    with pytest.raises(ExpressionError, match="cannot be used inside"):
        CATALOG["expr"].run(frame, {"expression": "expr()"})


def test_the_calendar_comes_from_the_symbol() -> None:
    frame = FRAMES["data/AAPL"]
    spec = CATALOG["expr"]
    us = SymbolInfo(symbol="AAPL", display="AAPL", name="Apple", type="stock", group="US",
                    exchange="NASDAQ", timezone="America/New_York")  # fmt: skip
    params = bind_symbol(spec, {**spec.defaults(), "expression": 'days_to("holiday")'}, us)
    assert params["calendar"] == "nyse"
    bound = spec.run(frame, params)["value"]
    assert np.isfinite(bound[-500:]).any()
    plain = spec.run(frame, {"expression": 'days_to("holiday")'})["value"]
    assert np.isnan(plain).all()  # Monday to Friday has no NYSE holidays
