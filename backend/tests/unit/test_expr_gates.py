"""LK7's gates, Schmitt trigger and ``held`` (ADR 0217) on hand vectors, the laws that tie them to
LK6's functions, and the texts they refuse."""

from __future__ import annotations

from itertools import product

import numpy as np
import pytest

from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import (
    Context,
    at_least,
    compile_expression,
    held,
    kleene,
    reaches,
    schmitt,
    score,
)
from app.models.bars import BarFrame, Interval

NAN = float("nan")
#: Every combination of three three-valued conditions, one a bar.
THREE = [np.array(c) for c in zip(*product((1.0, 0.0, NAN), repeat=3), strict=True)]


def _series(text: str, close: list[float]) -> list[float]:
    x = np.array(close)
    frame = BarFrame.from_columns(
        time=np.arange(len(x), dtype=np.int64) * 86_400,
        open=x, high=x + 1, low=x - 1, close=x, volume=x,
    )  # fmt: skip
    return compile_expression(text, Interval.D1)(Context(frame, lambda i, p: {})).tolist()


def test_a_schmitt_trigger_keeps_its_state_inside_the_band() -> None:
    close = [33.0, 29.0, 31.0, 34.0, 35.0, 36.0, 34.0, 31.0, 29.5, 30.0]
    got = _series("schmitt(close, 30, 35)", close)
    # not known before the first bar outside 30 to 35; 35 itself is still inside
    np.testing.assert_equal(got, [NAN, 1, 1, 1, 1, 0, 0, 0, 1, 1])
    plain = _series("close < 30", close)
    assert plain == [0, 1, 0, 0, 0, 0, 0, 0, 1, 0]  # what it flickers to without the band
    mirror = _series("schmitt(-close, -30, -35)", close)
    np.testing.assert_equal(mirror, got)


def test_a_schmitt_trigger_forgets_after_its_bars_and_an_undecided_bar_hides_its_state() -> None:
    np.testing.assert_equal(schmitt(np.array([1.0, 5.0, 5.0, 5.0]), 2, 8, 3), [1, 1, 1, NAN])
    np.testing.assert_equal(
        schmitt(np.array([1.0, NAN, 5.0, 9.0, 5.0]), 2, 8, 100), [1, NAN, NAN, 0, 0]
    )


def test_a_score_and_its_threshold() -> None:
    close = [10.0, 11.0, 12.0, 9.0]
    text = "score(close > 10, 2, rising(close, 1), 0.7, close < 10, 0.1)"
    np.testing.assert_equal(_series(text, close), [NAN, 2.7, 2.7, 0.1])
    # bar 0: rising is undecided, the score is 0 or 0.7
    np.testing.assert_equal(_series(f"{text} >= 0.5", close), [NAN, 1, 1, 0])
    np.testing.assert_equal(_series(f"{text} >= 0.8", close), [0, 1, 1, 0])
    np.testing.assert_equal(_series(f"0.8 > {text}", close), [1, 0, 0, 1])
    # 0.7 + 0.1 is 0.8, though not in floating point
    assert _series("score(close > 1, 0.7, close > 2, 0.1) >= 0.8", close) == [1, 1, 1, 1]
    assert _series("score(close > 1, 2, close > 11, -1.5)", close) == [2, 2, 0.5, 2]


def test_the_gates_are_and_and_or_at_their_ends() -> None:
    np.testing.assert_equal(at_least(1, THREE), kleene("or", THREE))
    np.testing.assert_equal(at_least(3, THREE), kleene("and", THREE))
    # 2 of 3, by hand: true with two true, false with two false, else undecided
    want = [
        1.0 if v.count(1) >= 2 else 0.0 if v.count(0) >= 2 else NAN
        for v in product((1.0, 0.0, NAN), repeat=3)
    ]
    np.testing.assert_equal(at_least(2, THREE), want)
    np.testing.assert_equal(reaches(">=", THREE, [1, 1, 1], 2), want)
    # where the score is a number, its comparison is that number's
    whole = score(THREE, [2, 0.7, -1.5])
    sure = ~np.isnan(whole)
    np.testing.assert_equal(
        reaches(">", THREE, [2, 0.7, -1.5], 0.5)[sure], (whole[sure] > 0.5).astype(float)
    )


def test_held_for_one_bar_is_the_condition_and_one_false_bar_decides_it() -> None:
    c = np.array([1.0, 1.0, NAN, 1.0, 0.0, NAN, 1.0, 1.0])
    np.testing.assert_equal(held(c, 1), c)
    np.testing.assert_equal(held(c, 2), [NAN, 1, NAN, NAN, 0, 0, NAN, 1])


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("at_least(0, close > 1, close > 2)", "first value must be 1 to 2, got 0"),
        ("at_least(3, close > 1, close > 2)", "first value must be 1 to 2, got 3"),
        ("at_least(close, close > 1, close > 2)", "whole number"),
        ("at_least(1, close > 1)", "takes 3 to 21 values, got 2"),
        ("at_least(1, close, close > 2)", "at_least needs a true/false"),
        ("score(close > 1, 2)", "takes 4 to 40 values, got 2"),
        ("score(close > 1, 2, close > 3, 1, close > 4)", "pairs: score(condition, weight, ...)"),
        ("score(2, close > 1, 1, close > 3)", "score's weight must be a number written"),
        ("score(close > 1, 2, close > 3, 1001)", "at most 1000 in size"),
        ("score(close, 2, close > 3, 1)", "score needs a true/false"),
        ("score(close > 1, 2, close > 3, 1) and close > 1", "'and' needs a true/false"),
        ("schmitt(close, 30, 30)", "must differ"),
        ("schmitt(close, 30, sma(20))", "must be numbers written in the text"),
        ("schmitt(close, open, 3)", "must be numbers written in the text"),
        ("schmitt(close > 1, 0, 1)", "schmitt needs a number"),
        ("schmitt(close, 30, 35, 251)", "schmitt's bars must be 1 to 250"),
        ("schmitt(mean(close, 200), 30, 35)", "add up to 298 bars"),
        ("held(close, 3)", "held needs a true/false"),
        ("held(close > 1)", "held takes 2 values, got 1"),
    ],
)
def test_what_they_refuse_and_where(text: str, says: str) -> None:
    with pytest.raises(ExpressionError) as e:
        compile_expression(text, Interval.D1)
    assert says in e.value.detail
    assert 1 <= e.value.column <= len(text)


@pytest.mark.parametrize(
    ("text", "kind", "lookback"),
    [
        ("at_least(2, close > sma(20), rising(close, 5), close > open)", "bool", 20),
        ("score(close > sma(20), 1, rising(close, 30), 2)", "number", 31),
        ("schmitt(rsi(14), 30, 35)", "bool", 15 + 99),
        ("schmitt(rsi(14), 70, 65, 250)", "bool", 15 + 249),
        ("held(close > sma(20), 5)", "bool", 24),
    ],
)
def test_the_kind_and_the_look_back(text: str, kind: str, lookback: int) -> None:
    c = compile_expression(text, Interval.D1)
    assert (c.kind, c.lookback) == (kind, lookback)
