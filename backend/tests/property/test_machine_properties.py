"""The state machine (LK14, ADR 0240) against a scalar model that walks one bar at a time and
reads each condition by its own hand, on random machines and bars: the whole history, a run that
begins anywhere, and a watcher that keeps one bar between checks give one answer."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from unittest.mock import patch

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import machine_watch
from app.analysis.expr_eval import Context
from app.analysis.machine import (
    CANCEL,
    LIMIT,
    MERGED,
    UNKNOWN,
    Machine,
    Reader,
    Settled,
    Step,
    compiled,
    run,
    settle,
)
from app.analysis.machine_history import Count, cut
from app.analysis.machine_watch import kept, walk
from app.analysis.watch import WatchState
from app.models.bars import BarFrame, Interval
from app.models.machines import AUTOMATIC, StateMachine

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
    """A machine of one to four states; the time limits go back towards Idle. The first keeps
    ``level``. When every start goes to it each state may read it; else none does, and what is
    kept is set on some of the ways to a state only."""
    n = draw(st.integers(1, 4))
    names = [f"S{i}" for i in range(n)]
    level = draw(st.booleans(), label="every start goes to the first")
    conditions = st.sampled_from([*CONDITIONS] if level else [*PLAIN, *READING])
    values = VALUES if level else TAKEN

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
            else [{"name": "peak", "expr": draw(st.sampled_from([*values]))}]
            if draw(st.booleans())
            else [],
        }
        for i in range(n)
    ]
    starts = draw(st.lists(st.sampled_from([*PLAIN]), min_size=1, max_size=2))
    return StateMachine.model_validate({
        "start": [
            {"when": c, "to": names[0] if level or i == 0 else names[-1]}
            for i, c in enumerate(starts)
        ],
        "states": states,
        "cancel": draw(st.none() | conditions),
    })  # fmt: skip


#: Quarters, so a rescaling by a power of two is exact and ties are frequent.
STEPS = st.lists(st.integers(-6, 6), min_size=12, max_size=90)
LONG = st.lists(st.integers(-6, 6), min_size=60, max_size=160)
BACK = 8  # how far back a check looks for the state that it keeps: over the longest limit


IN_IDLE = Settled(0, 0, {})
#: The scalar model in Idle before the first bar, which may move it: one of the ways that a run
#: which does not know its state follows. (In Idle at that bar's close is not one of them when every
#: way leaves it there.)
BEFORE = -1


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


def same(m: Machine, got: list[Step], want: list[Step], scale: float = 1.0) -> None:
    """The same steps, on prices ``scale`` times the golden ones; a state remembers what every way
    to it has set, and may not know a value that is not read again."""
    assert [s[:2] for s in got] == [s[:2] for s in want]
    assert all(a.cause in (b.cause, MERGED) for a, b in zip(got, want, strict=True))
    for a, b in zip(got, want, strict=True):
        here = m.states[a.state]
        assert {k for k, read in here.holds.items() if read} <= a.kept.keys() <= here.names.keys()
        np.testing.assert_equal(a.kept, {k: b.kept[k] * scale for k in a.kept})


@settings(deadline=None)
@given(machines(), STEPS)
def test_the_run_is_the_scalar_model(body: StateMachine, bars: list[int]) -> None:
    frame = frame_of(bars)
    states, steps = golden(body, lists(frame))
    m = machine(body)
    track = run(m, context(frame), found=IN_IDLE)
    assert track.states.tolist() == states
    same(m, track.steps, steps)
    assert MERGED not in [s.cause for s in track.steps]
    for s in track.steps:
        assert s.kept.keys() == m.states[s.state].names.keys() - {*AUTOMATIC}
    assert track.since == max(t for t, s in enumerate(states) if s == 0)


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
    states, steps = golden(body, lists(frame), at, state, memory)
    assert states[settled.at - at] == settled.state
    if settled.state != 0:
        last = [s for s in steps if s.at <= settled.at][-1]
        same(m, [Step(settled.at, settled.state, MERGED, settled.kept)], [last])


LEVELS = ("level", "peak")


@settings(deadline=None)
@given(machines(), STEPS, st.data())
def test_a_tail_is_not_known_or_the_whole_historys(
    body: StateMachine, bars: list[int], data: st.DataObject
) -> None:
    frame = frame_of(bars)
    m = machine(body)
    states, steps = golden(body, lists(frame), BEFORE)
    states = states[1:]
    cut = data.draw(st.integers(0, len(bars) - 8), label="cut")
    part = run(m, context(frame.take(slice(cut, None))), begin=m.lookback - 1)
    known = np.flatnonzero(part.states != UNKNOWN)
    if len(known) == 0:
        return
    first = int(known[0])
    assert part.states[first:].tolist() == states[first + cut :]
    # In Idle, or in a state from the step into it on.
    at = first if part.states[first] == 0 else part.steps[0].at - 1
    assert (part.states[first] == 0) == (MERGED not in [s.cause for s in part.steps])
    same(
        m,
        [s._replace(at=s.at + cut) for s in part.steps],
        [s for s in steps if s.at > at + cut],
    )


@settings(deadline=None)
@given(machines(), LONG, st.data())
def test_checks_walk_the_same_way_on_whatever_they_read(
    body: StateMachine, bars: list[int], data: st.DataObject
) -> None:
    """Each check reads as few bars as hold what it kept, or more, on prices that a split may have
    halved since the last one; it finds every step once. A state that was not known at first, once
    it is known, is known in every later check."""
    frame = frame_of(bars)
    m = machine(body)
    was = data.draw(st.booleans(), label="known")
    states, steps = golden(body, lists(frame), 0 if was else BEFORE)
    states = states[-len(bars) :]
    state = WatchState(checked=0, since=0) if was else None
    done, scale = 0, 1.0
    while done < len(bars) - 1:
        checked, done = done, min(len(bars) - 1, done + data.draw(st.integers(1, 9), label="new"))
        scale *= data.draw(st.sampled_from([1.0, 1.0, 0.5]), label="split")
        reads = 2 * (BACK + 1 + done - checked) + data.draw(st.integers(0, 30), label="more")
        cut = max(0, done + 1 - reads)
        now = frame.take(slice(cut, done + 1))
        halved = {k: getattr(now, k) * scale for k in ("open", "high", "low", "close")}
        now = BarFrame.from_columns(time=now.time, volume=now.volume, **halved)
        track = walk(m, context(now), state, whole=cut == 0)
        # as it is stored
        with patch.object(machine_watch, "tail", return_value=2 * BACK):
            state = WatchState.model_validate_json(kept(m, track, now).model_dump_json())
        if track.states[-1] == UNKNOWN:
            assert not was
            continue
        assert track.states[-1] == states[done]
        if was:
            found = [s._replace(at=s.at + cut) for s in track.steps if s.at + cut > checked]
            same(m, found, [s for s in steps if checked < s.at <= done], scale)
        was = True


@settings(deadline=None)
@given(machines(), STEPS, st.data())
def test_the_counts_are_the_scalar_models(
    body: StateMachine, bars: list[int], data: st.DataObject
) -> None:
    """LK15: what is counted up to any bar (a replay's) is what the scalar model did by then, a bar
    at a time; and it adds up."""
    frame = frame_of(bars)
    m = machine(body)
    n = data.draw(st.integers(1, len(bars)), label="bars")
    states, steps = golden(body, lists(frame.take(slice(0, n))))
    count = Count(m)
    count.add(cut(run(m, context(frame), found=IN_IDLE), n), frame.time[:n])
    moved = {s.at: s for s in steps}
    for i, got in enumerate(count.coverage(Interval.D1).states):
        entered = [t for t in range(1, n) if t in moved and states[t] == i]
        left = [moved[t].cause for t in range(1, n) if t in moved and states[t - 1] == i]
        stays = [next(u for u in moved if u > t) - t for t in entered if any(u > t for u in moved)]
        assert got.name == m.states[i].name
        assert (got.bars, got.entries) == (states.count(i), len(entered))
        assert got.moves == [left.count(k) for k in range(len(m.states[i].moves))]
        assert (got.cancelled, got.timed_out) == (left.count(CANCEL), left.count(LIMIT))
        assert got.longest == max(stays, default=None)
        assert got.stay == (float(np.median(stays)) if stays else None)
        assert got.here == (states[-1] == i)
        # Every entry left or is there still; Idle was there before the first bar too.
        exits = sum(got.moves) + got.cancelled + got.timed_out
        assert got.entries + (i == 0) == exits + got.here
        if i > 0:
            assert max(stays, default=0) <= m.states[i].limit
            assert got.bars == sum(stays) + (n - entered[-1] if got.here else 0)


@settings(deadline=None)
@given(machines(), STEPS)
def test_a_run_that_was_found_in_a_state_adds_up(body: StateMachine, bars: list[int]) -> None:
    """Where the bars begin in the middle, the first state is entered on a known bar by a row that
    is not: an entry that no row counts."""
    m = machine(body)
    frame = frame_of(bars)
    track, count = run(m, context(frame)), Count(m)
    count.add(track, frame.time)
    got = count.coverage(Interval.D1)
    assert (got.bars, got.unknown) == (len(bars), np.count_nonzero(track.states == UNKNOWN))
    assert sum(c.bars for c in got.states) + got.unknown == got.bars
    found_idle = track.states[track.states != UNKNOWN][:1].tolist() == [0]
    for i, c in enumerate(got.states):
        exits = sum(c.moves) + c.cancelled + c.timed_out
        assert c.entries + (i == 0 and found_idle) == exits + c.here


@settings(deadline=None)
@given(machines(), STEPS, st.data())
def test_only_the_bars_that_count_are_counted(
    body: StateMachine, bars: list[int], data: st.DataObject
) -> None:
    """Two parts of the history add up to the whole of it."""
    m = machine(body)
    frame = frame_of(bars)
    track = run(m, context(frame), found=IN_IDLE)
    part = np.array(data.draw(st.lists(st.booleans(), min_size=len(bars), max_size=len(bars))))
    whole, split = Count(m), Count(m)
    whole.add(track, frame.time)
    split.add(track, frame.time, part)
    split.add(track, frame.time, ~part)
    assert whole.coverage(Interval.D1) == split.coverage(Interval.D1)


def test_a_start_that_is_always_true_is_never_known() -> None:
    body = StateMachine.model_validate(
        {
            "start": [{"when": "true", "to": "A"}],
            "states": [{"name": "A", "limit": 3, "ring": True}],
        }
    )
    track = run(machine(body), context(frame_of([1] * 60)))
    assert (track.states == UNKNOWN).all()
    assert track.since is None


@pytest.mark.parametrize("n", [0, 1])
def test_no_bars_is_not_known(n: int) -> None:
    body = StateMachine.model_validate(
        {"start": [{"when": "true", "to": "A"}], "states": [{"name": "A", "ring": True}]}
    )
    assert run(machine(body), context(frame_of([1] * 12).take(slice(0, n)))).since is None
