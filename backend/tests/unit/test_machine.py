"""The state machine (LK14, ADR 0240) on hand vectors, and what it refuses."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import Context
from app.analysis.machine import CANCEL, LIMIT, MERGED, Machine, compiled, run
from app.analysis.machine_watch import kept, rings, stands, tail, told, walk
from app.analysis.watch import MAX_TAIL, WatchState
from app.models.bars import BarFrame, Interval
from app.models.machines import MachineStands, StateMachine

#: A close above the last three highs, a fall back to that level, then a close over the pullback.
PULLBACK: dict[str, Any] = {
    "start": [{"when": "close > lag(highest(high, 3), 1)", "to": "Breakout"}],
    "states": [
        {"name": "Breakout", "limit": 4, "moves": [{"when": "low <= @level", "to": "Pullback"}],
         "remember": [{"name": "level", "expr": "lag(highest(high, 3), 1)"}]},
        {"name": "Pullback", "limit": 3, "after": "Idle",
         "moves": [{"when": "close > @entry_high", "to": "Continuation"}]},
        {"name": "Continuation", "limit": 2, "ring": True,
         "remember": [{"name": "stop", "expr": "@low_since"}]},
    ],
    "cancel": "close < @level - 2",
}  # fmt: skip


def machine(**changes: Any) -> Machine:
    return compiled(StateMachine.model_validate({**PULLBACK, **changes}), Interval.D1)


def context(closes: list[float]) -> Context:
    close = np.array(closes)
    frame = BarFrame.from_columns(
        time=np.arange(len(close), dtype=np.int64) * 86_400, open=close,
        high=close + 0.5, low=close - 0.5, close=close, volume=close,
    )  # fmt: skip
    return Context(frame, lambda i, p: {})


#                 0   1   2   3   4   5     6     7   8   9   10
WAY = [10.0, 10, 10, 12, 13, 10.5, 11.5, 11.5, 11, 11, 11]


def test_the_worked_example() -> None:
    """The highs of 10.5 are the level: bar 3 closes over it, bar 5's low is under it, bar 6
    closes over bar 5's high; two bars later the last state's limit ends it."""
    m, ctx = machine(), context(WAY)
    track = run(m, ctx, idle=2)
    assert [(s.at, s.state, s.cause) for s in track.steps] == [
        (3, 1, 0), (5, 2, 0), (6, 3, 0), (8, 0, LIMIT)
    ]  # fmt: skip
    assert track.states.tolist() == [-1, -1, 0, 1, 1, 2, 3, 3, 0, 0, 0]
    assert [dict(s.kept) for s in track.steps] == [
        {"level": 10.5}, {"level": 10.5}, {"level": 10.5, "stop": 10.0}, {}
    ]  # fmt: skip
    assert told(m, track, 2, 2) == (
        "Continuation (Idle → Breakout → Pullback → Continuation); level 10.50; stop 10.00"
    )


def test_a_cancel_wins_over_a_move_on_the_same_bar() -> None:
    m = machine(cancel="low <= @level")
    track = run(m, context(WAY), idle=2)
    assert (track.steps[1].at, track.steps[1].state, track.steps[1].cause) == (5, 0, CANCEL)


def test_a_move_comes_before_the_limit_on_the_same_bar() -> None:
    limited = [{**PULLBACK["states"][0], "limit": 2}, *PULLBACK["states"][1:]]
    track = run(machine(states=limited), context(WAY), idle=2)
    assert track.steps[1][:3] == (5, 2, 0)
    track = run(machine(states=limited), context([10.0, 10, 10, 12, 13, 12, 10.5]), idle=2)
    assert track.steps[1][:3] == (5, 0, LIMIT)


def test_where_it_stands() -> None:
    m, ctx = machine(), context(WAY[:5])
    shown, rule = stands(m, ctx, run(m, ctx, idle=2), Interval.D1, atr=lambda: 1.0, decimals=2)
    assert shown.model_dump() == {
        "state": "Breakout", "bars": 1, "left": 3, "after": "Idle",
        "remembered": [{"name": "level", "value": 10.5, "price": True}],
    }  # fmt: skip
    (c,) = rule.conditions
    assert c.label == "→ Pullback: low <= @level"
    assert (c.left, c.right, c.gap, c.atr, c.met, rule.needed) == (12.5, 10.5, 2.0, 2.0, False, 1)


def test_an_unknown_state_has_no_conditions() -> None:
    m, ctx = machine(start=[{"when": "true", "to": "Breakout"}], cancel=None), context(WAY)
    shown, rule = stands(m, ctx, run(m, ctx), Interval.D1, atr=lambda: None, decimals=2)
    assert shown == MachineStands(state=None)
    assert rule.conditions == []


def test_the_tail_holds_every_limit_in_a_row_or_the_bar_that_is_kept() -> None:
    m = machine()
    assert tail(m, None) == 500 + 9
    assert tail(m, WatchState(checked=0, since=0, idle=True, away=80)) == 580
    assert tail(m, WatchState(checked=0, since=0, idle=True, away=10_000)) == MAX_TAIL


def _state(name: str, **more: Any) -> dict[str, Any]:
    return {"name": name, "ring": True, **more}


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ({"states": [_state("A"), _state("a")]}, "same name"),
        ({"states": [_state("idle")]}, "same name"),
        ({"states": [_state("A", moves=[{"when": "true", "to": "B"}])]}, "A: there is no state B"),
        ({"start": [{"when": "true", "to": "Idle"}], "states": [_state("A")]}, "another state"),
        ({"states": [_state("A"), _state("B")]}, "B: nothing goes to it"),
        ({"states": [_state("A", after="A")]}, "A: its time limits never lead back to Idle"),
        ({"states": [_state("A", after="B"), _state("B", after="A")]}, "never lead back"),
        ({"states": [{"name": "A"}]}, "mark at least one state"),
        ({"states": [_state("A", limit=0)]}, "limit"),
        ({"states": [_state("A", limit=251)]}, "limit"),
        ({"states": [_state("A", remember=[{"name": "low_since", "expr": "close"}])]},
         "remembered by itself"),
        ({"states": [_state("A", remember=[{"name": "x", "expr": "close"}] * 2)]}, "twice"),
        ({"states": [_state("A", remember=[{"name": "X", "expr": "close"}])]},
         "@X: a remembered value's name is small letters"),
        ({"states": []}, "Idle needs a row, and a state"),
        ({"start": [], "states": [_state("A")]}, "Idle needs a row"),
    ],
)  # fmt: skip
def test_a_machine_it_refuses(body: dict[str, Any], why: str) -> None:
    with pytest.raises(ValidationError, match=why):
        StateMachine.model_validate({"start": [{"when": "true", "to": "A"}], **body})


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ({"cancel": "close"}, "Cancel: a number is not true or false"),
        ({"cancel": "close < @stop"}, "Cancel: @stop is not remembered here; remembered: @entry_c"),
        ({"start": [{"when": "close > @entry_high", "to": "Breakout"}]},
         "Idle, row 1: @entry_high: only a state machine's own"),
        ({"start": [{"when": "close >", "to": "Breakout"}]}, "col 8: Idle, row 1: "),
        # Pullback may be reached from Idle, where there is no level
        ({"start": [*PULLBACK["start"], {"when": "close > 11", "to": "Pullback"}],
          "cancel": None,
          "states": [*PULLBACK["states"][:2],
                     {**PULLBACK["states"][2], "remember": [{"name": "x", "expr": "@level"}]}]},
         "Continuation, @x: @level is not remembered here"),
        ({"states": [{**PULLBACK["states"][0],
                      "remember": [{"name": "level", "expr": "@entry_close"}]},
                     *PULLBACK["states"][1:]]}, "Breakout, @level: @entry_close"),
        ({"states": [{**PULLBACK["states"][0], "remember": [{"name": "level", "expr": "true"}]},
                     *PULLBACK["states"][1:]]}, "Breakout, @level: a true or false is not"),
    ],
)  # fmt: skip
def test_a_condition_it_refuses(body: dict[str, Any], why: str) -> None:
    with pytest.raises(ExpressionError) as e:
        machine(**body)
    assert why in e.value.detail


def test_a_way_back_to_an_earlier_state_is_settled() -> None:
    """Two states that go to each other by what they remember: the bars read tell the values of a
    way that began in them, so it is known once those from before the bars are gone."""
    body = {
        "start": [{"when": "close < lag(lowest(low, 3), 1)", "to": "Low"}],
        "states": [
            {"name": "Low", "limit": 5, "moves": [{"when": "low > @low_since", "to": "Steady"}]},
            {"name": "Steady", "limit": 3, "ring": True,
             "remember": [{"name": "floor", "expr": "@low_since"}],
             "moves": [{"when": "low < @floor", "to": "Low"}]},
        ],
    }  # fmt: skip
    m, ctx = compiled(StateMachine.model_validate(body), Interval.D1), context([10.0] * 14)
    track = run(m, ctx)
    # From before the bars: in Low to bar 4, then in Steady to bar 7 at the latest. Its floor is not
    # known, so it may go back to Low on that bar; that Low's own low is, so only its limit ends
    # it.
    assert track.states.tolist() == [-1] * 12 + [0, 0]


#: Long and Short go to each other at a crossing of 10, and Idle only starts the first.
REVERSAL: dict[str, Any] = {
    "start": [{"when": "cross_above(close, 10)", "to": "Long"}],
    "states": [
        {"name": "Long", "limit": 5, "ring": True,
         "moves": [{"when": "cross_below(close, 10)", "to": "Short"}]},
        {"name": "Short", "limit": 5, "ring": True,
         "moves": [{"when": "cross_above(close, 10)", "to": "Long"}]},
    ],
}  # fmt: skip


def test_states_that_never_go_back_to_idle_are_known_once_the_ways_meet() -> None:
    """A Long and a Short that each last until the other: Idle is never sure, but from bar 6, the
    second crossing up, each way is in a Long that began there. Its firing is one of that bar, and
    the later checks walk from the same bar."""
    m = compiled(StateMachine.model_validate(REVERSAL), Interval.D1)
    #         0  1   2  3  4   5  6   7   8  9  10  11
    closes = [9, 11, 9, 9, 11, 9, 11, 11, 9, 9, 11, 9.0]
    track = run(m, context(closes))
    # The state before the bars is gone at bar 4 at the latest, by its limit; one of them was in
    # Idle until bar 4's crossing up, when the others go to Long too.
    assert track.states.tolist() == [-1] * 4 + [1, 2, 1, 1, 2, 2, 1, 2]
    assert track.steps[0] == (4, 1, MERGED, {})
    assert (track.since, track.idle) == (0, False)
    assert rings(m, track, 0) == list(range(len(track.steps)))
    assert told(m, track, 0, 2) == "Long (… → Long)"
    assert told(m, track, 2, 2) == "Long (… → Long → Short → Long)"
    assert told(m, track, 5, 2) == "Short (… → Short → Long → Short → Long → Short)"

    ctx = context(closes[:8])
    state = kept(m, walk(m, ctx, None, whole=True), ctx.frame.time)
    assert (state.since, state.idle, state.away) == (0, False, 7)
    again = walk(m, context(closes), state, whole=True)
    assert again.states.tolist() == track.states.tolist()


def test_a_value_set_on_one_of_the_ways_is_not_remembered() -> None:
    """Straight from Idle there is no level in B, so B does not have the one that A set."""
    body = {
        "start": [{"when": "close > 20", "to": "A"}, {"when": "close > 10", "to": "B"}],
        "states": [
            {"name": "A", "moves": [{"when": "close < 15", "to": "B"}],
             "remember": [{"name": "level", "expr": "close"}]},
            {"name": "B", "ring": True},
        ],
    }  # fmt: skip
    m, ctx = compiled(StateMachine.model_validate(body), Interval.D1), context([9.0, 21, 14])
    track = run(m, ctx, idle=0)
    assert [dict(s.kept) for s in track.steps] == [{"level": 21.0}, {}]
    assert told(m, track, 1, 2) == "B (Idle → A → B)"
    shown, _ = stands(m, ctx, track, Interval.D1, atr=lambda: None, decimals=2)
    assert shown.model_dump()["remembered"] == []


def test_a_long_condition_stands_on_the_board() -> None:
    """Its text is within the limit as it was typed, and over it with the spaces of ours."""
    long = " and ".join(["high<lowest(low,3)"] * 20)
    assert len(long) <= 500
    moves = [{"when": long, "to": "Pullback"}]
    m = machine(states=[{**PULLBACK["states"][0], "moves": moves}, *PULLBACK["states"][1:]])
    ctx = context(WAY[:5])
    shown, rule = stands(m, ctx, run(m, ctx, idle=2), Interval.D1, atr=lambda: 1.0, decimals=2)
    assert shown.state == "Breakout"
    assert rule.conditions[0].label == f"→ Pullback: {long}"
