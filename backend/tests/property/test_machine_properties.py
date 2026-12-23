"""The state machine (LK14, ADR 0239) against a scalar model that walks one bar at a time and
reads each condition by its own hand, on random machines and bars: the whole history, a run that
begins anywhere, and a watcher that keeps its bar in Idle between checks give one answer."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis.expr_eval import Context
from app.analysis.machine import (
    CANCEL,
    LIMIT,
    UNKNOWN,
    Machine,
    Reader,
    Step,
    compiled,
    run,
    settle,
)
from app.models.bars import BarFrame, Interval
from app.models.machines import StateMachine

Bars = Mapping[str, list[float]]


@dataclass
class Memory:
    """What the scalar model knows of the state it is in."""

    entered: int
    kept: dict[str, float] = field(default_factory=dict[str, float])

    def since(self, bars: Bars, t: int) -> tuple[float, float]:
        return max(bars["high"][self.entered : t + 1]), min(bars["low"][self.entered : t + 1])


Truth = Callable[[Bars, int, Memory], bool]
Number = Callable[[Bars, int, Memory], float]


def _mean(b: Bars, t: int) -> float:  # of four quarters: exact, so a tie is a tie in both
    return sum(b["close"][t - 3 : t + 1]) / 4 if t >= 3 else float("nan")


#: Conditions on the bars alone, and those on what is remembered (an undecided one is not true).
PLAIN: dict[str, Truth] = {
    "close > open": lambda b, t, m: b["close"][t] > b["open"][t],
    "close > lag(high, 1)": lambda b, t, m: t >= 1 and b["close"][t] > b["high"][t - 1],
    "close < lag(low, 1)": lambda b, t, m: t >= 1 and b["close"][t] < b["low"][t - 1],
    "close > mean(close, 4)": lambda b, t, m: b["close"][t] > _mean(b, t),
    "not close > mean(close, 4)": lambda b, t, m: t >= 3 and not b["close"][t] > _mean(b, t),
    "true": lambda b, t, m: True,
    "false": lambda b, t, m: False,
}
READING: dict[str, Truth] = {
    "close > @entry_close": lambda b, t, m: b["close"][t] > b["close"][m.entered],
    "close > @entry_high": lambda b, t, m: b["close"][t] > b["high"][m.entered],
    "close < @entry_low": lambda b, t, m: b["close"][t] < b["low"][m.entered],
    "close > lag(@high_since, 1)": lambda b, t, m: b["close"][t] > m.since(b, t - 1)[0],
    "close <= @low_since": lambda b, t, m: b["close"][t] <= m.since(b, t)[1],
}
LEVEL: dict[str, Truth] = {
    "close > @level": lambda b, t, m: b["close"][t] > m.kept["level"],
    "cross_below(close, @level)": lambda b, t, m: (
        t >= 1 and b["close"][t] < m.kept["level"] and b["close"][t - 1] >= m.kept["level"]
    ),
}
TAKEN: dict[str, Number] = {
    "highest(high, 3)": lambda b, t, m: max(b["high"][t - 2 : t + 1]) if t >= 2 else float("nan"),
    "close": lambda b, t, m: b["close"][t],
}
TAKEN_LATER: dict[str, Number] = {
    "@high_since": lambda b, t, m: m.since(b, t)[0],
    "@entry_close": lambda b, t, m: b["close"][m.entered],
}
CONDITIONS = PLAIN | READING | LEVEL
VALUES = TAKEN | TAKEN_LATER


def golden(
    body: StateMachine, bars: Bars, at: int = 0, state: int = 0, memory: Memory | None = None
) -> tuple[list[int], list[Step]]:
    """The machine a bar at a time, in ``state`` at the close of bar ``at``."""
    names = ["Idle", *(s.name for s in body.states)]
    memory = memory or Memory(at)
    states, steps = [state], list[Step]()
    for t in range(at + 1, len(bars["close"])):
        here = None if state == 0 else body.states[state - 1]
        moves = body.start if here is None else here.moves
        to, cause = None, 0
        if (
            here is not None
            and body.cancel is not None
            and CONDITIONS[body.cancel](bars, t, memory)
        ):
            to, cause = "Idle", CANCEL
        for k, move in enumerate(moves):
            if to is None and CONDITIONS[move.when](bars, t, memory):
                to, cause = move.to, k
        if to is None and here is not None and t - memory.entered == here.limit:
            to, cause = here.after, LIMIT
        if to is not None:
            state = names.index(to)
            new = {} if state == 0 else {
                r.name: VALUES[r.expr](bars, t, memory) for r in body.states[state - 1].remember
            }  # fmt: skip
            memory = Memory(t, {} if state == 0 else memory.kept | new)
            steps.append(Step(t, state, cause, memory.kept))
        states.append(state)
    return states, steps


@st.composite
def machines(draw: st.DrawFn) -> StateMachine:
    """A machine of one to four states. The first keeps ``level``, and every start goes to it, so
    each state may read it; the time limits go back towards Idle."""
    n = draw(st.integers(1, 4))
    names = [f"S{i}" for i in range(n)]
    conditions = st.sampled_from([*CONDITIONS])

    def moves(i: int) -> list[dict[str, str]]:
        found = [
            {"when": draw(conditions), "to": draw(st.sampled_from(["Idle", *names]))}
            for _ in range(draw(st.integers(0, 3)))
        ]
        return [*found, *([{"when": draw(conditions), "to": names[i + 1]}] if i + 1 < n else [])]

    states = [
        {
            "name": names[i],
            "moves": moves(i),
            "limit": draw(st.integers(1, 6)),
            "after": draw(st.sampled_from(["Idle", *names[:i]])),
            "ring": i == n - 1,
            "remember": [{"name": "level", "expr": draw(st.sampled_from([*TAKEN]))}]
            if i == 0
            else [{"name": "peak", "expr": draw(st.sampled_from([*VALUES]))}]
            if draw(st.booleans())
            else [],
        }
        for i in range(n)
    ]
    starts = draw(st.lists(st.sampled_from([*PLAIN]), min_size=1, max_size=2))
    return StateMachine.model_validate({
        "start": [{"when": c, "to": names[0]} for c in starts],
        "states": states,
        "cancel": draw(st.none() | conditions),
    })  # fmt: skip


#: Quarters, so a rescaling by a power of two is exact and ties are frequent.
STEPS = st.lists(st.integers(-6, 6), min_size=12, max_size=90)


def frame_of(steps: list[int]) -> BarFrame:
    close = 100 + np.cumsum(np.array(steps, dtype=np.float64)) / 4
    open_ = np.concatenate(([100.0], close[:-1]))
    wick = np.array([(k * 7 % 5) / 4 for k in range(len(close))])
    return BarFrame.from_columns(
        time=np.arange(len(close), dtype=np.int64) * 86_400, open=open_,
        high=np.maximum(open_, close) + wick, low=np.minimum(open_, close) - wick[::-1],
        close=close, volume=close,
    )  # fmt: skip


def lists(frame: BarFrame) -> Bars:
    return {k: getattr(frame, k).tolist() for k in ("open", "high", "low", "close")}


def context(frame: BarFrame) -> Context:
    return Context(frame, lambda i, p: {})


def machine(body: StateMachine) -> Machine:
    return compiled(body, Interval.D1)


def same(got: list[Step], want: list[Step], scale: float = 1.0) -> None:
    """The same steps, on prices ``scale`` times the golden ones."""
    assert [s[:3] for s in got] == [s[:3] for s in want]
    for a, b in zip(got, want, strict=True):
        np.testing.assert_equal(a.kept, {k: v * scale for k, v in b.kept.items()})


@settings(deadline=None)
@given(machines(), STEPS)
def test_the_run_is_the_scalar_model(body: StateMachine, bars: list[int]) -> None:
    frame = frame_of(bars)
    states, steps = golden(body, lists(frame))
    track = run(machine(body), context(frame), idle=0)
    assert track.states.tolist() == states
    same(track.steps, steps)
    assert track.idle == max(t for t, s in enumerate(states) if s == 0)


@settings(deadline=None)
@given(machines(), STEPS, st.data())
def test_it_settles_only_where_every_start_agrees(
    body: StateMachine, bars: list[int], data: st.DataObject
) -> None:
    """From any state, at any age, with anything remembered, at the close of bar ``at``."""
    frame = frame_of(bars)
    m = machine(body)
    at = data.draw(st.integers(8, len(bars) - 1), label="at")
    settled = settle(m, Reader(context(frame)), at + 1)
    if settled is None:
        return
    state = data.draw(st.integers(0, len(body.states)), label="state")
    limit = 1 if state == 0 else body.states[state - 1].limit
    age = data.draw(st.integers(0, limit - 1), label="age")
    close = float(frame.close[at])
    memory = Memory(at - age, {k: close + data.draw(st.integers(-8, 8)) / 4 for k in LEVELS})
    states, _ = golden(body, lists(frame), at, state, memory)
    assert states[settled - at] == 0


LEVELS = ("level", "peak")


@settings(deadline=None)
@given(machines(), STEPS, st.data())
def test_a_tail_is_not_known_or_the_whole_historys(
    body: StateMachine, bars: list[int], data: st.DataObject
) -> None:
    frame = frame_of(bars)
    m = machine(body)
    states, steps = golden(body, lists(frame))
    cut = data.draw(st.integers(0, len(bars) - 8), label="cut")
    part = run(m, context(frame.take(slice(cut, None))), begin=m.lookback - 1)
    known = np.flatnonzero(part.states != UNKNOWN)
    if len(known) == 0:
        assert part.idle is None
        return
    first = int(known[0])
    assert part.states[first] == 0
    assert part.states[first:].tolist() == states[first + cut :]
    same([s._replace(at=s.at + cut) for s in part.steps], [s for s in steps if s.at > first + cut])


@settings(deadline=None)
@given(machines(), STEPS, st.data())
def test_checks_that_keep_the_bar_in_idle_walk_the_same_way(
    body: StateMachine, bars: list[int], data: st.DataObject
) -> None:
    """Each check reads a tail from a few bars before the bar it kept, on prices that a split may
    have halved since; it finds every step once."""
    frame = frame_of(bars)
    m = machine(body)
    _, steps = golden(body, lists(frame))
    idle, done, scale = 0, 0, 1.0
    while done < len(bars) - 1:
        checked, done = done, data.draw(st.integers(done + 1, len(bars) - 1), label="check")
        scale *= data.draw(st.sampled_from([1.0, 0.5]), label="split")
        cut = max(0, idle - m.lookback)
        now = frame.take(slice(cut, done + 1))
        halved = {k: getattr(now, k) * scale for k in ("open", "high", "low", "close")}
        track = run(m, context(BarFrame.from_columns(time=now.time, volume=now.volume, **halved)),
                    idle=idle - cut)  # fmt: skip
        found = [s._replace(at=s.at + cut) for s in track.steps if s.at + cut > checked]
        same(found, [s for s in steps if checked < s.at <= done], scale)
        assert track.idle is not None
        idle = track.idle + cut


def test_a_start_that_is_always_true_is_never_known() -> None:
    body = StateMachine.model_validate(
        {
            "start": [{"when": "true", "to": "A"}],
            "states": [{"name": "A", "limit": 3, "ring": True}],
        }
    )
    track = run(machine(body), context(frame_of([1] * 60)))
    assert (track.states == UNKNOWN).all()
    assert track.idle is None


@pytest.mark.parametrize("n", [0, 1])
def test_no_bars_is_not_known(n: int) -> None:
    body = StateMachine.model_validate(
        {"start": [{"when": "true", "to": "A"}], "states": [{"name": "A", "ring": True}]}
    )
    assert run(machine(body), context(frame_of([1] * 12).take(slice(0, n)))).idle is None
