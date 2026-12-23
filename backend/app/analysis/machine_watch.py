"""A watcher's check of one symbol when its rule is a state machine (LK14, ADR 0240): the bars it
reads, the walk from what it kept, the firing's words and its row on the live board.
``app.analysis.machine`` is the engine."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import numpy.typing as npt

from app.analysis import board
from app.analysis.expr_eval import Context, Values
from app.analysis.machine import MERGED, UNKNOWN, Machine, Track, remembered, run
from app.analysis.watch import (
    MAX_TAIL,
    TAIL_LENGTHS,
    Int8Array,
    RuleInputs,
    WatchState,
    tail_bars,
    value_text,
    verdicts,
)
from app.models.bars import Interval
from app.models.machines import MachineStands, Remembered
from app.models.screens import ScreenFilters

#: The states a firing's message names on the way to the one entered; more are cut with "…".
SHOWN_STATES = 5


def tail(m: Machine, state: WatchState | None) -> int:
    """The bars a check reads: a rule's tail, and before it the bars that every limit in a row
    takes (the way to one state that is known), or those since the bar the watcher kept."""
    away = 0 if state is None else state.away
    return min(MAX_TAIL, tail_bars(m.lookback) + max(_limits(m), away))


def _limits(m: Machine) -> int:
    return sum(s.limit for s in m.states)


def walk(m: Machine, ctx: Context, state: WatchState | None, *, whole: bool) -> Track:
    """The machine over the bars read: from the bar the watcher kept, else from the first on which
    its state is known. ``whole``: they are all the symbol's bars; otherwise the first of them
    only warm the averages up (half of :func:`tail_bars`' look-backs).

    A kept bar that is far back gives way to a nearer one from which the state was already known at
    the last check: a machine whose states go to each other may not be in Idle again, and each
    check would read more bars than the one before it."""
    times = ctx.frame.time
    begin = 0 if whole else min(TAIL_LENGTHS // 2 * m.lookback, len(times) // 2)
    if state is not None and state.since is not None:
        at = int(np.searchsorted(times, state.since))
        if begin <= at < len(times) and int(times[at]) == state.since:
            near = len(times) - 1 - _limits(m)
            if near > at:
                track = run(m, ctx, begin=near)
                if track.states[times <= state.checked][-1] != UNKNOWN:
                    return track
            return run(m, ctx, idle=at) if state.idle else run(m, ctx, begin=at)
    return run(m, ctx, begin=begin)


def kept(m: Machine, track: Track, times: npt.NDArray[np.int64]) -> WatchState:
    """What the watcher keeps to the next check."""
    now, since = int(track.states[-1]), track.since
    return WatchState(
        checked=int(times[-1]),
        met=now != UNKNOWN and m.states[now].ring,
        since=None if since is None else int(times[since]),
        idle=track.idle,
        away=0 if since is None else len(times) - 1 - since,
    )


def rings(m: Machine, track: Track, first: int) -> list[int]:
    """The steps, from bar ``first`` on, that enter a state marked to ring."""
    return [k for k, s in enumerate(track.steps) if s.at >= first and m.states[s.state].ring]


def left_ringing(m: Machine, track: Track) -> npt.NDArray[np.bool_]:
    """The bars on which the machine is known to be in no state marked to ring: where a follow-up
    that exits when the rule is false exits."""
    ringing = np.array([s.ring for s in m.states])
    return (track.states != UNKNOWN) & ~ringing[track.states]


def told(m: Machine, track: Track, k: int, decimals: int | None) -> str:
    """Step ``k`` as its firing's message says it: the state, the way to it, what it remembers."""
    way: list[str] = []
    start = "…" if track.steps[0].cause == MERGED else m.states[0].name
    for s in reversed(track.steps[: k + 1]):
        if s.state == 0:
            start = m.states[0].name
            break
        way.insert(0, m.states[s.state].name)
    if len(way) > SHOWN_STATES:
        start, way = "…", way[-SHOWN_STATES:]
    step = track.steps[k]
    here = m.states[step.state]
    numbers = [
        f"{name} "
        + value_text(v, None, "price" if here.names[name] else "number",
                     decimals=decimals, sectors=())
        for name, v in step.kept.items()
    ]  # fmt: skip
    return "; ".join([f"{here.name} ({' → '.join([start, *way])})", *numbers])


def stands(
    m: Machine,
    ctx: Context,
    track: Track,
    interval: Interval,
    *,
    atr: Callable[[], float | None],
    decimals: int | None,
) -> tuple[MachineStands, board.BoardRule]:
    """Where the machine stands at the last bar, and the moves out of its state as the board
    shows a rule's rows: any one of them is enough."""
    n = len(ctx.frame)
    now = int(track.states[-1])
    if now == UNKNOWN:
        return MachineStands(state=None), board.BoardRule()
    here = m.states[now]
    if now == 0:
        shown = MachineStands(state=here.name)
    else:
        step = track.steps[-1]
        ctx = replace(ctx, remembered=remembered(ctx.frame, slice(0, n), step.at, step.kept))
        bars = n - 1 - step.at
        shown = MachineStands(
            state=here.name, bars=bars, left=here.limit - bars, after=m.states[here.after].name,
            remembered=[
                Remembered(name=k, value=v if np.isfinite(v) else None, price=here.names[k])
                for k, v in step.kept.items()
            ],
        )  # fmt: skip
    if not here.moves:
        return shown, board.BoardRule()
    filters = ScreenFilters.model_validate({
        "groups": [{
            "op": "or" if len(here.moves) > 1 else "and",
            "rows": [{"left": {"expr": w.text}} for w in here.moves],
        }]
    })  # fmt: skip
    exprs = {w.text: w.when for w in here.moves}
    inputs = RuleInputs([], [], [Values({}, exprs, ctx)], exprs, ctx)
    held: list[Int8Array] = []
    verdicts(filters.groups, ctx.frame, inputs.outputs, held)
    rule = board.read_rule(
        filters, inputs, ctx.frame, interval, held, atr=atr, decimals=decimals,
        remembered=here.names,
    )  # fmt: skip
    ways = iter(here.moves)
    for c in rule.conditions:
        if c.depth == 0:
            c.label = f"→ {m.states[next(ways).to].name}: {c.label}"
    return shown, rule
