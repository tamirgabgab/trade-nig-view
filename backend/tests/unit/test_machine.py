"""The state machine (LK14, ADR 0240) on hand vectors, and what it refuses."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest.mock import Mock

import numpy as np
import pytest
from pydantic import ValidationError

from app.analysis import machine_watch
from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import Context
from app.analysis.machine import CANCEL, LIMIT, MERGED, UNKNOWN, Machine, Settled, compiled, run
from app.analysis.machine_watch import kept, rings, stands, tail, told, walk
from app.analysis.watch import Entered, WatchState
from app.models.bars import BarFrame, Interval
from app.models.machines import MachineStands, StateMachine
from tests.golden.harness import golden_frames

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


IN_IDLE = Settled(0, 0, {})


def context(closes: list[float], first: int = 0) -> Context:
    close = np.array(closes)
    frame = BarFrame.from_columns(
        time=(first + np.arange(len(close), dtype=np.int64)) * 86_400, open=close,
        high=close + 0.5, low=close - 0.5, close=close, volume=close,
    )  # fmt: skip
    return Context(frame, lambda i, p: {})


#                 0   1   2   3   4   5     6     7   8   9   10
WAY = [10.0, 10, 10, 12, 13, 10.5, 11.5, 11.5, 11, 11, 11]


def test_the_worked_example() -> None:
    """The highs of 10.5 are the level: bar 3 closes over it, bar 5's low is under it, bar 6
    closes over bar 5's high; two bars later the last state's limit ends it."""
    m, ctx = machine(), context(WAY)
    track = run(m, ctx, found=Settled(2, 0, {}))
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
    track = run(m, context(WAY), found=Settled(2, 0, {}))
    assert (track.steps[1].at, track.steps[1].state, track.steps[1].cause) == (5, 0, CANCEL)


def test_a_move_comes_before_the_limit_on_the_same_bar() -> None:
    limited = [{**PULLBACK["states"][0], "limit": 2}, *PULLBACK["states"][1:]]
    track = run(machine(states=limited), context(WAY), found=Settled(2, 0, {}))
    assert track.steps[1][:3] == (5, 2, 0)
    track = run(
        machine(states=limited), context([10.0, 10, 10, 12, 13, 12, 10.5]), found=Settled(2, 0, {})
    )
    assert track.steps[1][:3] == (5, 0, LIMIT)


def test_where_it_stands() -> None:
    m, ctx = machine(), context(WAY[:5])
    shown, rule = stands(
        m, ctx, run(m, ctx, found=Settled(2, 0, {})), Interval.D1, atr=lambda: 1.0, decimals=2
    )
    assert shown.model_dump() == {
        "state": "Breakout", "bars": 1, "left": 3, "after": "Idle",
        "remembered": [{"name": "level", "value": 10.5, "price": True}],
    }  # fmt: skip
    (c,) = rule.conditions
    assert c.label == "→ Pullback: low <= @level"
    assert (c.left, c.right, c.gap, c.atr, c.met, rule.needed) == (12.5, 10.5, 2.0, 2.0, False, 1)


@pytest.mark.parametrize("bars", [4, 9])  # into Breakout, back to Idle
def test_on_the_bar_that_moved_it_the_rows_are_not_counted(bars: int) -> None:
    """They are read from the next bar on: one that is true now moves nothing yet (LK16)."""
    m = machine(start=[{"when": "close > 0", "to": "Breakout"}])
    ctx = context(WAY[:bars])
    track = run(m, ctx, found=Settled(2, 0, {}))
    assert track.steps[-1].at == bars - 1
    _, rule = stands(m, ctx, track, Interval.D1, atr=lambda: 1.0, decimals=2)
    assert rule.conditions != []
    assert (rule.met, rule.total, rule.needed, rule.deciding, rule.groups) == (None,) * 4 + ([],)


def test_an_unknown_state_has_no_conditions() -> None:
    m, ctx = machine(start=[{"when": "true", "to": "Breakout"}], cancel=None), context(WAY)
    shown, rule = stands(m, ctx, run(m, ctx), Interval.D1, atr=lambda: None, decimals=2)
    assert shown == MachineStands(state=None)
    assert rule.conditions == []


def test_the_tail_holds_every_limit_in_a_row() -> None:
    assert tail(machine()) == 500 + 9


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


def test_the_first_bar_of_a_history_may_move_it() -> None:
    """Nothing is known at the close before it, and that bar's close takes Idle and Up both to Up:
    known from the first bar on, and not in Idle there."""
    up = {"when": "close > 10", "to": "Up"}
    body = {"start": [up], "states": [{"name": "Up", "limit": 3, "ring": True, "moves": [up]}]}
    track = run(
        compiled(StateMachine.model_validate(body), Interval.D1), context([11, 9, 9, 9.0, 9])
    )
    assert track.states.tolist() == [1, 1, 1, 0, 0]
    assert track.steps == [(0, 1, MERGED, {}), (3, 0, LIMIT, {})]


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
    the later checks go on from the state they kept."""
    m = compiled(StateMachine.model_validate(REVERSAL), Interval.D1)
    #         0  1   2  3  4   5  6   7   8  9  10  11
    closes = [9, 11, 9, 9, 11, 9, 11, 11, 9, 9, 11, 9.0]
    track = run(m, context(closes))
    # The state before the bars is gone at bar 4 at the latest, by its limit; one of them was in
    # Idle until bar 4's crossing up, when the others go to Long too.
    assert track.states.tolist() == [-1] * 4 + [1, 2, 1, 1, 2, 2, 1, 2]
    assert track.steps[0] == (4, 1, MERGED, {})
    assert track.since is None
    assert rings(m, track, 0) == list(range(len(track.steps)))
    assert told(m, track, 0, 2) == "Long (… → Long)"
    assert told(m, track, 2, 2) == "Long (… → Long → Short → Long)"
    assert told(m, track, 5, 2) == "Short (… → Short → Long → Short → Long → Short)"

    ctx = context(closes[:8])
    state = kept(m, walk(m, ctx, None, whole=True), ctx.frame)
    assert state.since is None
    assert state.entered == Entered(state="Long", at=int(ctx.frame.time[4]), close=11, kept={})
    again = walk(m, context(closes), state, whole=True)
    assert again.states.tolist() == track.states.tolist()


#: Up remembers the level that it began at, and Dip and On go to each other below and above it.
ROUND: dict[str, Any] = {
    "start": [{"when": "close > 100", "to": "Up"}],
    "states": [
        {"name": "Up", "moves": [{"when": "close < lag(close, 1)", "to": "Dip"}],
         "remember": [{"name": "level", "expr": "close"},
                      {"name": "none", "expr": "1 / (close - close)"}]},
        {"name": "Dip", "moves": [{"when": "close > lag(close, 1)", "to": "On"}]},
        {"name": "On", "ring": True, "moves": [{"when": "close < lag(close, 1)", "to": "Dip"}]},
    ],
    "cancel": "close < @level * 0.5",
}  # fmt: skip


def _split(closes: list[float], t: int) -> list[float]:
    """Halved from the check of bar 150 on."""
    return [c * (0.5 if t >= 150 else 1) for c in closes[: t + 1]]


def _corrected(closes: list[float], t: int) -> list[float]:
    """The newest bar's close is a quarter off until the next check."""
    return [*closes[:t], closes[t] + 0.25]


def _late(closes: list[float], t: int) -> list[float]:
    """A dividend on bar 150, that the bars before it are adjusted for from bar 155 on."""
    return [c * (0.998 if k >= 150 or t >= 155 else 1) for k, c in enumerate(closes[: t + 1])]


@pytest.mark.parametrize(("read", "scale"), [(_split, 0.5), (_corrected, 1), (_late, 0.998)])
def test_a_level_from_before_the_bars_read_is_kept(
    read: Callable[[list[float], int], list[float]], scale: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The bars read tell neither the level nor, without it, the state. The watcher keeps both,
    whatever becomes of the bars."""
    m = compiled(StateMachine.model_validate(ROUND), Interval.D1)
    monkeypatch.setattr(machine_watch, "tail", Mock(return_value=20))
    closes = [100.0, 101] + [99 + k % 2 for k in range(200)] + [51, 50, 49]
    whole = run(m, context(closes), found=IN_IDLE)
    assert whole.steps[-1] == (len(closes) - 2, 0, CANCEL, {})  # 50 is under 101 / 2
    state, rung = WatchState(checked=0, since=0), 0
    for t in range(1, len(closes)):
        first = max(0, t - 39)
        ctx = context(read(closes, t)[first:], first)
        if first > 1:  # past the start, nothing but what was kept tells the state
            assert (run(m, ctx).states == UNKNOWN).all()
        track = walk(m, ctx, state, whole=first == 0)
        assert track.states[-1] == whole.states[t]
        rung += len(rings(m, track, len(ctx.frame) - 1))
        state = kept(m, track, ctx.frame)
        state = WatchState.model_validate_json(state.model_dump_json())
        assert (state.entered is None) == (t < 11 or track.states[-1] == 0)
        if state.entered is not None:
            level = 101 * (scale if t >= 155 else 0.5 if (t >= 150 and scale == 0.5) else 1)
            assert state.entered.kept == {"level": pytest.approx(level), "none": None}
    assert rung == len(rings(m, whole, 0)) > 90


def test_a_value_set_again_from_one_not_known_is_not_the_old_one() -> None:
    body = {
        **ROUND,
        "cancel": None,
        "states": [
            {**ROUND["states"][0], "remember": [{"name": "base", "expr": "close"}]},
            {**ROUND["states"][1], "remember": [{"name": "mark", "expr": "@base"}]},
            {**ROUND["states"][2], "remember": [{"name": "mark", "expr": "close"}]},
        ],
    }
    m = compiled(StateMachine.model_validate(body), Interval.D1)
    closes = [99.0 + k % 2 for k in range(60)]
    closes[21] = 101
    track = run(m, context(closes), begin=5)
    assert [dict(s.kept) for s in track.steps[-2:]] == [{}, {"mark": 100.0}]


def test_a_value_that_is_not_read_does_not_hide_the_state() -> None:
    """``level`` above, with nothing that reads it: from the fall after bar 21, where a machine in
    Idle starts too, every way is in Dip. It is left out until it is set again."""
    m = compiled(StateMachine.model_validate({**ROUND, "cancel": None}), Interval.D1)
    assert [dict(s.holds) for s in m.states] == [{}, {"level": False, "none": False}, {}, {}]
    closes = [99.0 + k % 2 for k in range(60)]
    closes[21] = 101
    track = run(m, context(closes), begin=5)
    known = int(np.argmax(track.states != UNKNOWN))
    assert known == 22
    assert track.steps[-1].kept == {}
    again = compiled(StateMachine.model_validate(ROUND), Interval.D1)
    assert (run(again, context(closes), begin=5).states == UNKNOWN).all()
    assert told(m, track, len(track.steps) - 1, 2).startswith("On (")
    assert len(rings(m, track, known)) > 10


def test_what_a_value_is_made_of_is_read_too() -> None:
    body = {
        "start": [{"when": "close > 100", "to": "A"}],
        "states": [
            {"name": "A", "moves": [{"when": "close < 90", "to": "B"}],
             "remember": [{"name": "x", "expr": "close"}, {"name": "y", "expr": "close"}]},
            {"name": "B", "moves": [{"when": "close > 95", "to": "C"}],
             "remember": [{"name": "z", "expr": "@x * 2"}, {"name": "shown", "expr": "@y"}]},
            {"name": "C", "ring": True, "moves": [{"when": "close > @z", "to": "Idle"}]},
        ],
    }  # fmt: skip
    m = compiled(StateMachine.model_validate(body), Interval.D1)
    assert [dict(s.holds) for s in m.states[1:]] == [
        {"x": True, "y": False}, {"z": True, "shown": False}, {"z": True},
    ]  # fmt: skip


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
    track = run(m, ctx, found=IN_IDLE)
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
    shown, rule = stands(
        m, ctx, run(m, ctx, found=Settled(2, 0, {})), Interval.D1, atr=lambda: 1.0, decimals=2
    )
    assert shown.state == "Breakout"
    assert rule.conditions[0].label == f"→ Pullback: {long}"


def test_a_machine_with_long_limits_is_known_over_a_long_history() -> None:
    """Many ways are followed before they come together (LK16): over 1,000 of them on these bars,
    and the lane was empty where the Watch board, on a tail, knew the state."""
    up = "close > lag(highest(high, 20), 1)"
    body: dict[str, Any] = {
        "start": [{"when": up, "to": "Breakout"}],
        "states": [
            {"name": "Breakout", "limit": 250, "ring": True,
             "remember": [{"name": "level", "expr": "lag(highest(high, 20), 1)"}],
             "moves": [{"when": "low <= @level", "to": "Pullback"},
                       {"when": up, "to": "Breakout"}]},
            {"name": "Pullback", "limit": 250,
             "moves": [{"when": "close < @level * 0.95", "to": "Idle"},
                       {"when": "close > lag(@high_since, 1)", "to": "Continuation"}]},
            {"name": "Continuation", "limit": 250, "ring": True,
             "moves": [{"when": up, "to": "Breakout"},
                       {"when": "close < @level", "to": "Pullback"}]},
        ],
    }  # fmt: skip
    m = compiled(StateMachine.model_validate(body), Interval.D1)
    track = run(m, Context(golden_frames()["data/AAPL"], lambda i, p: {}))
    assert (track.states[1000:] != UNKNOWN).all()
