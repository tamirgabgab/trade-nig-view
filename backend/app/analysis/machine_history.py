"""A state machine over a symbol's whole history (LK15, ADR 0241): one run of
``app.analysis.machine`` on its closed bars, from which the lane under the chart, the diagram and
the counts are all cut.

**Counted from the steps**, never from runs of equal bars: a move may lead to its own state, which
is a new entry. A step enters one state on a known bar and leaves the state before it by a move, the
cancel or the limit. The first step may be ``MERGED`` (every way led into that state on that bar,
not all from the same one): an entry that no state is left by. A stay is the bars from an entry to
the next step; the last one has not ended and has no length. So of each state but Idle

    entries = moves + cancelled + timed out + (1 if it is in it now)

and Idle has one exit more than that where the run was found in it.
"""

from __future__ import annotations

import hashlib
import statistics
import threading
from bisect import bisect_left
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, fields

import numpy as np
import numpy.typing as npt

from app.analysis.expr_eval import Context
from app.analysis.lanes import Lane, LaneMark, LaneStates
from app.analysis.machine import CANCEL, LIMIT, MERGED, UNKNOWN, Machine, Track, run
from app.analysis.machine_watch import rings
from app.backtest.signals import IndicatorSource
from app.models.bars import BarFrame
from app.models.machines import StateCover, StateMachine

#: The bars a run reads, the newest: 10 years of 5m bars, 2 of 1m.
MAX_BARS = 200_000
#: The runs kept: a pan of the chart or another bar of the diagram reads the same one.
KEPT = 4

_runs: OrderedDict[bytes, Track] = OrderedDict()
_lock = threading.Lock()


def _key(body: StateMachine, source: IndicatorSource) -> bytes:
    """What a run reads: the machine, the symbol and every value of its bars."""
    symbol = "" if source.info is None else source.info.symbol
    h = hashlib.blake2b(f"{symbol} {source.interval} {body.model_dump_json()}".encode())
    for column in fields(BarFrame):
        values = getattr(source.frame, column.name)
        if values is not None:
            h.update(column.name.encode())
            h.update(np.ascontiguousarray(values).tobytes())
    return h.digest()


def track(body: StateMachine, m: Machine, source: IndicatorSource, ctx: Context) -> Track:
    """``m`` (``body`` compiled) over all of ``source``'s bars, kept for the next one that asks."""
    key = _key(body, source)
    with _lock:
        if key in _runs:
            _runs.move_to_end(key)
            return _runs[key]
    found = run(m, ctx)
    if not source.read_peers:  # another symbol's bars are not in the key
        with _lock:
            _runs[key] = found
            while len(_runs) > KEPT:
                _runs.popitem(last=False)
    return found


def cut(t: Track, n: int) -> Track:
    """The run as it was at the close of its ``n``-th bar: no state reads a later one."""
    idle = np.flatnonzero(t.states[:n] == 0)
    steps = t.steps[: bisect_left(t.steps, n, key=lambda s: s.at)]
    return Track(t.states[:n], steps, int(idle[-1]) if len(idle) else None)


def steps_in(t: Track, window: slice) -> slice:
    """The places in ``t.steps`` of the steps on ``window``'s bars."""
    ends = (window.start, window.stop)
    return slice(*(bisect_left(t.steps, at, key=lambda s: s.at) for at in ends))


def lane(m: Machine, t: Track, window: slice) -> Lane:
    """Its state on each bar of ``window``, as the Logic analyzer draws it."""
    part = t.states[window]
    codes = np.where(part == UNKNOWN, ord("-"), ord("0") + part)
    return Lane(
        id=0, under=[], depth=0, label="State", kind="count", folds=False, open=False,
        states=codes.astype(np.uint8).tobytes().decode("ascii"),
        machine=LaneStates(
            names=[s.name for s in m.states],
            again=[
                s.at - window.start for s in t.steps[steps_in(t, window)]
                if s.at > 0 and t.states[s.at - 1] == s.state
            ],
        ),
    )  # fmt: skip


def marks(m: Machine, t: Track, first: int, logged: Mapping[int, str]) -> list[LaneMark]:
    """A mark on every entry of a state that rings from bar ``first`` on, placed from it.
    ``logged``: the log's firings by bar; one of them stands whatever the bars say today."""
    entered = {t.steps[k].at: m.states[t.steps[k].state].name for k in rings(m, t, first)}
    out: list[LaneMark] = []
    for at in sorted(entered.keys() | {at for at in logged if first <= at < len(t.states)}):
        on = f" on entering {entered[at]}" if at in entered else ""
        fired = logged.get(at)
        out.append(
            LaneMark(at=at - first, kind="would", text=f"Would have fired{on}: not in the log")
            if fired is None
            else LaneMark(at=at - first, kind="fired", text=fired.replace("Fired", f"Fired{on}", 1))
        )
    return out


@dataclass(slots=True)
class Tally:
    """One state, counted over one symbol's history or several (module docstring)."""

    moves: list[int]  #: by each of its rows
    bars: int = 0
    entries: int = 0
    cancelled: int = 0
    timed_out: int = 0
    here: int = 0  #: the symbols that are in it at their last bar
    stays: list[int] = field(default_factory=list[int])  #: those that have ended, in bars


def tallies(m: Machine) -> list[Tally]:
    return [Tally([0] * len(s.moves)) for s in m.states]


def tally(t: Track, into: Sequence[Tally], counted: npt.NDArray[np.bool_] | None = None) -> None:
    """Add a run to ``into``; ``counted``: the bars that count (missing: all). A step counts by its
    own bar, a stay by the bar it began on."""
    n = len(t.states)
    on = np.ones(n, dtype=np.bool_) if counted is None else counted
    for s, tallied in enumerate(into):
        tallied.bars += int(np.count_nonzero((t.states == s) & on))
    before = 0
    for k, step in enumerate(t.steps):
        if on[step.at]:
            entered, left = into[step.state], into[before]
            entered.entries += 1
            if k + 1 < len(t.steps):
                entered.stays.append(t.steps[k + 1].at - step.at)
            if step.cause == CANCEL:
                left.cancelled += 1
            elif step.cause == LIMIT:
                left.timed_out += 1
            elif step.cause != MERGED:
                left.moves[step.cause] += 1
        before = step.state
    if n and t.states[-1] != UNKNOWN:
        into[int(t.states[-1])].here += 1


def cover(m: Machine, tallied: Sequence[Tally]) -> list[StateCover]:
    """The counts as they are answered, Idle first."""
    return [
        StateCover(
            name=s.name, bars=c.bars, entries=c.entries, moves=c.moves, cancelled=c.cancelled,
            timed_out=c.timed_out, here=c.here, longest=max(c.stays, default=None),
            stay=statistics.median(c.stays) if c.stays else None,
        )
        for s, c in zip(m.states, tallied, strict=True)
    ]  # fmt: skip
