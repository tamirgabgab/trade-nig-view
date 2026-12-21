"""LK6's functions of time and sequence (ADR 0215) on hand vectors: the learn page's worked
example, and what an undecided bar does to each."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis.expr_eval import (
    BARS_SINCE,
    Context,
    bars_since,
    compile_expression,
    count,
    then,
    within,
)
from app.analysis.watch import UNDECIDED, WatchState, step
from app.models.bars import BarFrame, Interval

NAN = float("nan")


def _last(text: str) -> float:
    close = np.array([10.0, 11.0, 12.0, 11.0, 13.0])
    frame = BarFrame.from_columns(
        time=np.arange(5, dtype=np.int64) * 86_400,
        open=close, high=close + 1, low=close - 1, close=close, volume=close,
    )  # fmt: skip
    return float(compile_expression(text, Interval.D1)(Context(frame, lambda i, p: {}))[-1])


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("count(rising(close, 1), 4)", 3.0),
        ("count(rising(close, 1), 5)", NAN),
        ("within(close < 12, 2)", 1.0),
        ("bars_since(close == 12)", 2.0),
        ("bars_since(close == 12, 2)", NAN),
        ("bars_since(close == 13)", 0.0),
        ("falling(close, 1) then rising(close, 1) within 2", 1.0),
        ("rising(close, 1) then falling(close, 1) within 4", 0.0),
        ("close == 13 then close == 13 within 4", 0.0),  # the same bar is not a sequence
        ("within(close == 13, 4) and close == 13", 1.0),
        ("close == 11 then close == 12 within 1 then close == 13 within 2", 1.0),
        ("close == 11 then close == 12 within 1 then close == 13 within 1", 0.0),
        ("percentile_rank(close, 4)", 100.0),
        ("percentile_rank(-close, 4)", 0.0),
        ("if(close > 12, high, low)", 14.0),
        ("if(lag(close, 5) > 1, 7, 7)", NAN),
        ("if(close > 12, close, lag(close, 5))", 13.0),
        ("clip(close, 0, 12)", 12.0),
        ("clip(close, 14, close + 5)", 14.0),
        ("clip(close, close, 12)", NAN),
        ("sign(change(close, 2)) + sign(change(-close, 1))", 0.0),
        ("sign(close - 13)", 0.0),
    ],
)
def test_the_worked_example(text: str, want: float) -> None:
    np.testing.assert_equal(_last(text), want)


def test_an_undecided_bar_is_never_read_as_false() -> None:
    c = np.array([NAN, 0.0, 0.0, 1.0, 0.0, NAN, 0.0, 0.0, 1.0])
    np.testing.assert_equal(within(c, 3), [NAN, NAN, NAN, 1, 1, 1, NAN, NAN, 1])
    np.testing.assert_equal(count(c, 2), [NAN, NAN, 0, 1, 1, NAN, NAN, 0, 1])
    np.testing.assert_equal(bars_since(c, BARS_SINCE), [NAN, NAN, NAN, 0, 1, NAN, NAN, NAN, 0])
    b = np.ones(9)
    np.testing.assert_equal(then(c, b, 2), [NAN, NAN, NAN, 0, 1, 1, NAN, NAN, 0])
    np.testing.assert_equal(then(c, np.zeros(9), 2), np.zeros(9))


def test_a_watcher_on_bars_since_fires_on_every_event() -> None:
    """An event further back than ``bars_since`` looks makes a comparison false, not undecided: the
    watcher re-arms and fires again."""
    close = np.full(60, 10.0)
    close[[10, 30, 50]] = 20.0
    frame = BarFrame.from_columns(
        time=np.arange(60, dtype=np.int64) * 86_400,
        open=close, high=close, low=close, close=close, volume=close,
    )  # fmt: skip
    ctx = Context(frame, lambda i, p: {})
    for text in (
        "bars_since(close == 20, 5) <= 3",
        "bars_since(close == 20, 5) < 5",
        "within(close == 20, 4)",
    ):
        verdicts = compile_expression(text, Interval.D1)(ctx)
        v = np.where(np.isnan(verdicts), UNDECIDED, verdicts).astype(np.int8)
        _, fired = step(v, WatchState(checked=0), trigger="rearm", rearm_bars=3, cooldown=0)
        assert fired == [10, 30, 50], text
    number = compile_expression("bars_since(close == 20, 5)", Interval.D1)(ctx)
    assert np.isnan(number[20])  # the number itself has no value there


@pytest.mark.parametrize("n", [0, 1, 3])
def test_a_history_shorter_than_the_window(n: int) -> None:
    false = np.zeros(n)
    for f in (within, count, bars_since):
        assert np.isnan(f(false, 5)).all()
