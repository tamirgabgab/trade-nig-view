"""A watcher's check of one symbol when its rule is a state machine (LK14, ADR 0240): the bars it
reads, the walk from what it kept, the firing's words and its row on the live board.
``app.analysis.machine`` is the engine."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace

import numpy as np
import numpy.typing as npt

from app.analysis import board
from app.analysis.expr_eval import Context, Values
from app.analysis.machine import MERGED, UNKNOWN, Machine, Settled, Track, remembered, run
from app.analysis.watch import (
    MAX_TAIL,
    TAIL_LENGTHS,
    Entered,
    Int8Array,
    RuleInputs,
    WatchState,
    tail_bars,
    value_text,
    verdicts,
)
from app.models.bars import BarFrame, Interval
from app.models.machines import MachineStands, Remembered
from app.models.screens import ScreenFilters

#: The states a firing's message names on the way to the one entered; more are cut with "…".
SHOWN_STATES = 5


def tail(m: Machine) -> int:
    """The bars a check reads: a rule's tail, and before it the bars that every limit in a row
    takes (the way to one state that is known)."""
    return min(MAX_TAIL, tail_bars(m.lookback) + sum(s.limit for s in m.states))


def walk(m: Machine, ctx: Context, state: WatchState | None, *, whole: bool) -> Track:
    """The machine over the bars read, from what the watcher kept: the last bar in Idle; when that
    is no longer in the bars read, a state it entered since; else from the first bar on which its
    state is known. ``whole``: they are all the symbol's bars; otherwise the first of them only
    warm the averages up (half of :func:`tail_bars`' look-backs).

    Everything it has remembered since that bar is taken again from the bars, so a split or a
    dividend rescales it with them. What it already remembered there it has as numbers. After an
    adjustment (that bar's close has changed) the bars are asked first, and only where they do not
    tell the state are the prices among them rescaled as the close was.
    """
    times, close = ctx.frame.time, ctx.frame.close
    begin = 0 if whole else min(TAIL_LENGTHS // 2 * m.lookback, len(times) // 2)

    def bar(time: int | None) -> int | None:
        at = len(times) if time is None else int(np.searchsorted(times, time))
        return at if begin <= at < len(times) and int(times[at]) == time else None

    since = None if state is None else bar(state.since)
    if since is not None:
        return run(m, ctx, found=Settled(since, 0, {}))
    was = None if state is None else state.entered
    at = None if was is None else bar(was.at)
    if state is None or was is None or at is None:
        return run(m, ctx, begin=begin)
    moved = float(close[at]) / was.close if was.close else 1.0
    if moved != 1:
        track = run(m, ctx, begin=begin)
        if (track.states[times <= state.checked] != UNKNOWN).any():
            return track
    s = next(i for i, here in enumerate(m.states) if here.name == was.state)
    # shortcut: a value that is not marked as a price (close - 2 * atr(14)) stays as it was, when
    # expressions can say how they scale.
    kept = {
        k: math.nan if v is None else v * moved if m.states[s].names[k] else v
        for k, v in was.kept.items()
    }
    return run(m, ctx, found=Settled(at, s, kept))


def kept(m: Machine, track: Track, frame: BarFrame) -> WatchState:
    """What the watcher keeps to the next check. Of the states entered since Idle it is the oldest
    in the newer half of a check's bars: still read after a gap, and at least 125 bars back (half
    of 500 bars and every limit, less the longest limit), where a close is no longer corrected and
    an adjustment that comes late still shows."""
    now, near, entered = int(track.states[-1]), len(frame) - 1 - tail(m) // 2, None
    if now > 0 and (track.since is None or track.since < near):
        step = next((s for s in track.steps if s.at >= near), track.steps[-1])
        entered = Entered(
            state=m.states[step.state].name,
            at=int(frame.time[step.at]),
            close=float(frame.close[step.at]),
            kept={k: v if math.isfinite(v) else None for k, v in step.kept.items()},
        )
    return WatchState(
        checked=int(frame.time[-1]),
        met=now != UNKNOWN and m.states[now].ring,
        since=None if track.since is None else int(frame.time[track.since]),
        entered=entered,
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
    shows a rule's rows: any one of them is enough. On the bar that brought it there they have
    their values, and are not counted: the machine reads them from the next bar on."""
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
    if track.steps and track.steps[-1].at == n - 1:
        rule = board.BoardRule(conditions=rule.conditions)
    return shown, rule
