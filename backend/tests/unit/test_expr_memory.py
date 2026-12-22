"""LK11's memories and events (ADR 0230) on hand vectors: the learn page's worked example, the four
flip-flops, what an undecided bar does to each, a delay range and a guard."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis.expr import parse
from app.analysis.expr_eval import (
    Context,
    compile_expression,
    count_since,
    extreme_since,
    latch,
    then,
    toggle,
    value_when,
)
from app.analysis.missing import stepped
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
        ("latch(close == 12, close == 10)", 1.0),
        ("latch(close == 12, close == 10, 2)", NAN),  # both are further than two bars back
        ("latch(close > 12, rising(close, 1))", 0.0),
        ('latch(close > 12, rising(close, 1), "set")', 1.0),
        ('latch(close > 12, rising(close, 1), "toggle")', 1.0),
        ("toggle(rising(close, 1), close == 10)", 1.0),
        ("count_since(rising(close, 1), close == 10)", 3.0),
        ("count_since(rising(close, 1), close == 13)", 0.0),
        ("value_when(close == 12, high)", 13.0),
        ("value_when(close == 12, close > open)", 0.0),
        ("value_when(close > 20, high)", NAN),
        ("highest_since(close == 12, close)", 13.0),
        ("lowest_since(close == 12, close)", 11.0),
        ("rose(close > 12)", 1.0),
        ("fell(close > 12)", 0.0),
        ("rose(close > 10)", 0.0),
        ("close == 11 then close == 13 within 2 to 3", 1.0),
        ("close == 11 then close == 13 within 2", 1.0),
        ("close == 11 then close == 13 within 2 to 2", 0.0),
        ("close == 10 then close == 13 within 4 while close != 11", 0.0),
        ("close == 10 then close == 13 within 4 while close < 14", 1.0),
        (
            "close == 12 then close == 13 within 4 while close != 12",
            0.0,
        ),  # from the first step's bar
        ("close == 12 then close == 13 within 4 while close != 13", 0.0),  # to the second's
    ],
)
def test_the_worked_example(text: str, want: float) -> None:
    np.testing.assert_equal(_last(text), want)


#: One bar a column: set, reset, both, none, after a start with neither.
SET = np.array([0.0, 1, 0, 0, 0, 1, 1, 0, 1, 0])
RESET = np.array([0.0, 0, 0, 1, 0, 1, 0, 0, 1, 0])


def test_the_flip_flops() -> None:
    np.testing.assert_equal(latch(SET, RESET, 100), [NAN, 1, 1, 0, 0, 0, 1, 1, 0, 0])
    np.testing.assert_equal(latch(SET, RESET, 100, "set"), [NAN, 1, 1, 0, 0, 1, 1, 1, 1, 1])
    np.testing.assert_equal(latch(SET, RESET, 100, "toggle"), [NAN, 1, 1, 0, 0, 1, 1, 1, 0, 0])
    np.testing.assert_equal(toggle(SET, RESET, 100), [NAN, NAN, NAN, 0, 0, 0, 1, 1, 0, 0])
    np.testing.assert_equal(count_since(SET, RESET, 100), [NAN, NAN, NAN, 0, 0, 0, 1, 1, 0, 0])
    x = np.arange(10.0)
    np.testing.assert_equal(value_when(SET, x, 100), [NAN, 1, 1, 1, 1, 5, 6, 6, 8, 8])


def test_an_extreme_since_an_event_reads_every_bar_of_it() -> None:
    event = np.array([0.0, 1, 0, 0, 0, 0, 0, 1])
    x = np.array([9.0, 3, 5, 8, 2, 4, 4, 1])
    np.testing.assert_equal(extreme_since(event, x, 8, np.maximum), [NAN, 3, 5, 8, 8, 8, 8, 1])
    np.testing.assert_equal(extreme_since(event, x, 8, np.minimum), [NAN, 3, 3, 3, 2, 2, 2, 1])
    x[4] = NAN  # undecided until the next event
    np.testing.assert_equal(extreme_since(event, x, 8, np.maximum), [NAN, 3, 5, 8, *[NAN] * 3, 1])


def test_a_memory_is_forgotten_after_its_bars() -> None:
    one, none = np.array([1.0, 0, 0, 0]), np.zeros(4)
    np.testing.assert_equal(latch(one, none, 3), [1, 1, 1, NAN])
    np.testing.assert_equal(value_when(one, np.full(4, 7.0), 3), [7, 7, 7, NAN])
    np.testing.assert_equal(toggle(none, one, 3), [0, 0, 0, NAN])
    # A bit turned over still rests on the bar that last decided it, three bars back.
    np.testing.assert_equal(
        latch(np.array([1.0, 0, 1, 0]), np.array([0.0, 0, 1, 0]), 3, "toggle"), [1, 1, 0, NAN]
    )


def test_an_undecided_input_hides_the_state_until_the_inputs_decide_it_again() -> None:
    on = np.array([1.0, NAN, 0, 1, 0, NAN, 0])
    off = np.array([0.0, 0, 0, 0, NAN, 1, 0])
    np.testing.assert_equal(latch(on, off, 100), [1, NAN, NAN, 1, NAN, 0, 0])
    np.testing.assert_equal(latch(on, off, 100, "set"), [1, NAN, NAN, 1, NAN, NAN, NAN])
    np.testing.assert_equal(count_since(on, off, 100), [NAN, NAN, NAN, NAN, NAN, 0, 0])


def test_a_guard_holds_from_the_first_steps_bar_to_the_seconds() -> None:
    a, b = np.array([1.0, 0, 1, 0, 0, 0]), np.ones(6)
    np.testing.assert_equal(then(a, b, 4, 1, np.ones(6)), then(a, b, 4))
    guard = np.array([1.0, 1, 1, 1, 0, 1])
    np.testing.assert_equal(then(a, b, 4, 1, guard), [NAN, 1, 1, 1, 0, 0])
    np.testing.assert_equal(then(a, b, 4, 2, guard), [NAN, NAN, 1, 1, 0, 0])
    hole = np.array([1.0, NAN, 1, 1, 1, 1])  # behind the nearer first step it does not matter
    np.testing.assert_equal(then(a, b, 4, 1, hole), [NAN, NAN, NAN, 1, 1, 1])


@pytest.mark.parametrize("n", [0, 1, 3])
def test_a_history_shorter_than_the_memory(n: int) -> None:
    none = np.zeros(n)
    for f in (latch, toggle, count_since, value_when):
        assert np.isnan(f(none, none, 5)).all()
    assert np.isnan(then(np.ones(n), np.ones(n), 9, 4, np.ones(n))).all()


def test_only_the_value_remembered_says_whether_it_moves_in_steps() -> None:
    """The Watch board's sigma: the condition that picks the bar is no clock of the value."""
    for text, steps in (
        ("value_when(weekday == 1, close)", False),
        ("highest_since(count(close > 1, 5) > 2, high)", False),
        ("value_when(close > 1, weekday)", True),
        ("count_since(close > 1, close < 1)", True),
    ):
        assert stepped(parse(text)) is steps, text
