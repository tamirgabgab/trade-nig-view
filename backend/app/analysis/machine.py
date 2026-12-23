r"""The state machine of a watcher (LK14, ADR 0240): named states over the closed bars.

**The clock is the bar's close.** At the close of bar :math:`t` a machine in a state that it entered
on a bar before :math:`t` reads, in this order:

1. **cancel** (in every state but Idle): back to Idle;
2. the state's **moves**, in their order: the first whose condition is true;
3. its **limit** :math:`L`: entered on bar :math:`e`, it leaves at :math:`t = e + L` for the state
   ``after``. A move on that bar comes first, so the next step can come 1 to :math:`L` bars after
   :math:`e`, as ``a then b within L``.

One of them at most happens on a bar. A condition that is undecided moves nothing, and the limit
goes on counting. Idle reads its starts only and has no limit; a start that is true again on the
way is not read.

**What it remembers.** A state's values are taken at the close of the bar it is entered on, from
what was remembered before that bar's move (registers on one clock edge): ``peak = @high_since``
keeps the high of the state that is left. In a condition a remembered value is one number, the same
on every bar the condition looks back over; ``@high_since`` and ``@low_since`` are the running
extremes from the entry's bar, that bar and the current one included. Going back to Idle forgets
everything. A name is refused where a way from Idle comes that has not set it (:func:`compiled`).

**A state that does not depend on where the bars begin.** The state at :math:`t` follows from all
the bars before it, and a watcher reads a tail of them. So a run does not guess: from its first bar
on it follows *every* way the machine could have gone (:func:`settle`): each state it could be in
already, then each that those lead to. What a way remembers is worked out where the bars read tell
it; a condition on a value from before them is taken as either true or false. From the first bar on
which every way has come together, in Idle or in one state entered on one bar with the same values,
the machine is there whatever came before, and one path follows. Until then its state is not known.
Two runs that began on different bars therefore never disagree: each is not known, or the one that
the whole history gives (a property test).

Only a value that is still read keeps ways apart: one that no condition reads on any way onward, by
itself or through another value, is left out where it is not known (:attr:`State.holds`).

``app.analysis.machine_watch`` has what a watcher keeps from one check to the next.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import NamedTuple

import numpy as np
import numpy.typing as npt

from app.analysis.expr import ExpressionError
from app.analysis.expr_eval import Compiled, Context, compile_expression
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.machines import AUTOMATIC, IDLE, Move, StateMachine

#: The state of a bar on which it is not known.
UNKNOWN = -1
#: What moved the machine, beside the number of its move. ``MERGED``: more than one, since several
#: ways came together there.
CANCEL, LIMIT, MERGED = -1, -2, -3
NO, YES, EITHER = 0, 1, 2
#: The most ways :func:`settle` follows; a machine with more is not known on the bars read.
MAX_WAYS = 1000

#: What a way remembers, by name; None: a value from before the bars read.
Kept = tuple[tuple[str, float | None], ...]


class Way(NamedTuple):
    when: Compiled
    to: int
    text: str  #: as it is saved


@dataclass(frozen=True, slots=True)
class State:
    name: str
    moves: tuple[Way, ...]
    limit: int  # Idle: 0, none
    after: int
    ring: bool
    remember: tuple[tuple[str, Compiled], ...]
    #: The names its conditions may read, each with whether it is a price.
    names: Mapping[str, bool]
    #: The values it sets itself and those that are still read from here on; true: these.
    holds: Mapping[str, bool]


@dataclass(frozen=True, slots=True)
class Machine:
    states: tuple[State, ...]  # Idle first
    cancel: Compiled | None
    #: The most bars a condition or a remembered value reads, its own included.
    lookback: int
    indicators: frozenset[str]  # what they compute


class Step(NamedTuple):
    """The machine entered ``state`` on bar ``at``, by its ``cause`` (a move's number, ``CANCEL``,
    ``LIMIT`` or ``MERGED``), with ``kept`` remembered (the automatic ones left out)."""

    at: int
    state: int
    cause: int
    kept: Mapping[str, float]


class Track(NamedTuple):
    states: npt.NDArray[np.int8]  # each bar's, at its close
    #: Its first is ``MERGED``, the state it was found in, when that is not Idle.
    steps: list[Step]
    since: int | None  # the last bar known to be in Idle


# ------------------------------------------------------------------------------------ the check


def _known(body: StateMachine) -> dict[str, frozenset[str]]:
    """The names set on every way from Idle to each state, before its own."""
    own = {s.name: frozenset(r.name for r in s.remember) for s in body.states}
    everything = frozenset[str]().union(*own.values())
    before = {IDLE: frozenset[str]()} | {s.name: everything for s in body.states}
    ways = [(IDLE, m.to) for m in body.start]
    ways += [(s.name, to) for s in body.states for to in (*(m.to for m in s.moves), s.after)]
    changed = True
    while changed:
        changed = False
        for a, b in ways:
            left = frozenset[str]() if a == IDLE else before[a] | own[a]
            if b != IDLE and not before[b] <= left:
                before[b] &= left
                changed = True
    return before


def _held(states: Sequence[State], cancel: Compiled | None) -> list[dict[str, bool]]:
    """Each state's ``holds``."""
    read = [
        {k for c in [cancel, *(w.when for w in s.moves)] if c is not None for k in c.remembered}
        for s in states
    ]
    read[0] = set()  # Idle forgets everything
    changed = True
    while changed:
        before = [len(names) for names in read]
        for names, s in zip(read[1:], states[1:], strict=True):
            for to in {*(w.to for w in s.moves), s.after}:
                own = dict(states[to].remember)
                names.update(read[to] - own.keys())
                names.update(k for n, c in own.items() if n in read[to] for k in c.remembered)
        changed = before != [len(names) for names in read]
    return [
        {k: k in names for k in s.names if k in dict(s.remember) or k in names - {*AUTOMATIC}}
        for names, s in zip(read, states, strict=True)
    ]


@lru_cache(maxsize=128)
def _compiled(text: str, interval: Interval) -> Machine:
    body = StateMachine.model_validate_json(text)
    before = _known(body)
    entered = {IDLE: {m.to for m in body.start}}
    from_idle = entered[IDLE]
    index = {name: i for i, name in enumerate([IDLE, *(s.name for s in body.states)])}
    prices = dict.fromkeys(AUTOMATIC, True)

    def one(where: str, text: str, kind: str, names: Mapping[str, bool]) -> Compiled:
        try:
            c = compile_expression(text, interval, remembered=names)
        except ExpressionError as e:
            raise ExpressionError(e.column, f"{where}: {e.message}") from None
        if c.kind != kind:
            raise ExpressionError(
                1,
                f"{where}: a number is not true or false: compare it (e.g. > 0)"
                if kind == "bool"
                else f"{where}: a true or false is not a number to remember",
            )
        return c

    def moves(name: str, body: Sequence[Move], names: Mapping[str, bool]) -> tuple[Way, ...]:
        return tuple(
            Way(one(f"{name}, row {k}", m.when, "bool", names), index[m.to], m.when)
            for k, m in enumerate(body, 1)
        )

    def taken(names: Mapping[str, bool]) -> dict[str, list[tuple[str, Compiled]]]:
        """Each state's remembered values. The state that is left has its automatic ones, Idle
        has none."""
        out: dict[str, list[tuple[str, Compiled]]] = {}
        for s in body.states:
            read = {k: v for k, v in names.items() if k in before[s.name]}
            if s.name not in from_idle:
                read = {**prices, **read}
            out[s.name] = [
                (r.name, one(f"{s.name}, @{r.name}", r.expr, "number", read)) for r in s.remember
            ]
        return out

    # Whether a name is a price is its expressions': read once with none of them known as one.
    every = {r.name: False for s in body.states for r in s.remember}
    for values in taken(every).values():
        for name, c in values:
            every[name] = c.price
    remember = taken(every)

    states = [State(IDLE, moves(IDLE, body.start, {}), 0, 0, False, (), {}, {})]
    for s in body.states:
        own = before[s.name] | {r.name for r in s.remember}
        names = {**prices, **{k: v for k, v in every.items() if k in own}}
        states.append(
            State(
                s.name,
                moves(s.name, s.moves, names),
                s.limit,
                index[s.after],
                s.ring,
                tuple(remember[s.name]),
                names,
                {},
            )
        )
    shared = [s.names for s in states[1:]]
    cancel = None
    if body.cancel is not None:
        names = {k: v for k, v in shared[0].items() if all(k in other for other in shared)}
        cancel = one("Cancel", body.cancel, "bool", names)
    reads = [w.when for s in states for w in s.moves]
    reads += [c for s in states for _, c in s.remember] + ([] if cancel is None else [cancel])
    found = [replace(s, holds=h) for s, h in zip(states, _held(states, cancel), strict=True)]
    used = frozenset(i for c in reads for i in c.indicators)
    return Machine(tuple(found), cancel, max(c.lookback for c in reads), used)


def compiled(body: StateMachine, interval: Interval) -> Machine:
    """``body`` checked and compiled for ``interval``'s bars; an ``ExpressionError`` names the
    state, the condition and the column."""
    return _compiled(body.model_dump_json(), interval)


# -------------------------------------------------------------------------------------- the run


def remembered(
    frame: BarFrame, part: slice, entered: int, kept: Mapping[str, float]
) -> dict[str, FloatArray]:
    """What the state entered on bar ``entered`` remembers, on the bars of ``part`` (module
    docstring): the running extremes have no value before that bar."""
    lo, end = part.start, part.stop
    numbers = {
        **kept,
        "entry_close": frame.close[entered],
        "entry_high": frame.high[entered],
        "entry_low": frame.low[entered],
    }
    names = {k: np.full(end - lo, v) for k, v in numbers.items()}
    for k, extreme, of in (
        ("high_since", np.maximum, frame.high),
        ("low_since", np.minimum, frame.low),
    ):
        since = extreme.accumulate(of[entered:end])
        names[k] = np.full(end - lo, np.nan)
        names[k][max(entered - lo, 0) :] = since[max(lo - entered, 0) :]
    return names


class Reader:
    """The machine's conditions on one symbol's bars."""

    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self.bars = len(ctx.frame)
        self._whole: dict[str, FloatArray] = {}  # those that read nothing remembered, by text

    def whole(self, c: Compiled) -> FloatArray:
        if c.text not in self._whole:
            self._whole[c.text] = c(self.ctx)
        return self._whole[c.text]

    def true(self, c: Compiled) -> npt.NDArray[np.bool_]:
        return self.whole(c) == 1

    def on(
        self, c: Compiled, first: int, last: int, entered: int, kept: Mapping[str, float]
    ) -> FloatArray:
        """``c`` on bars ``first`` to ``last``, in the state entered on bar ``entered`` with
        ``kept`` remembered."""
        if not c.remembered:
            return self.whole(c)[first : last + 1]
        lo = max(0, first - c.lookback + 1)
        part = slice(lo, last + 1)
        names = remembered(self.ctx.frame, part, entered, kept)

        def ind(spec_id: str, params: Mapping[str, object]) -> Mapping[str, FloatArray]:
            return {k: v[part] for k, v in self.ctx.ind(spec_id, params).items()}

        ctx = replace(self.ctx, frame=self.ctx.frame.take(part), ind=ind, remembered=names)
        return c(ctx)[first - lo :]


class _Ways:
    """Every way a machine could have gone since the bars began (:func:`settle`)."""

    def __init__(self, m: Machine, reader: Reader) -> None:
        self.m, self.reader = m, reader
        #: By bar: the states that some way enters on it, each with what it remembers then.
        self.entered: list[set[tuple[int, Kept]]] = [set() for _ in range(reader.bars)]
        self.idle: set[int] = set()  # the bars on which some way goes back to Idle
        self.starts = _starts(m, reader)

    def follow(self, s: int, kept: Kept, entered: int | None, first: int) -> int:
        """State ``s`` from bar ``first`` on, entered on the bar before it or (``entered`` None)
        on any bar before it: every state it could go to, and the first bar at whose close it is
        certain to have left (the number of bars: not yet)."""
        here, cancel = self.m.states[s], self.m.cancel
        reads = [*([] if cancel is None else [(cancel, 0)]), *((w.when, w.to) for w in here.moves)]
        limit = first + here.limit - 1
        last = min(limit, self.reader.bars - 1)
        codes = [self.code(when, first, last, entered, kept) for when, _ in reads]
        for t in range(first, last + 1):
            for (_, to), code in zip(reads, codes, strict=True):
                if code[t - first] != NO:
                    self.go(t, to, entered, kept)
                if code[t - first] == YES:
                    return t
            if t == limit or entered is None:
                self.go(t, here.after, entered, kept)
        return limit if last == limit else self.reader.bars

    def code(
        self, c: Compiled, first: int, last: int, entered: int | None, kept: Kept
    ) -> list[int]:
        """``YES`` or ``NO`` on each bar; ``EITHER`` when it reads a value that is not known."""
        if first > last or not _tells(c, entered, kept):
            return [EITHER] * (last - first + 1)
        return (self.on(c, first, last, entered, kept) == 1).astype(int).tolist()

    def on(self, c: Compiled, first: int, last: int, entered: int | None, kept: Kept) -> FloatArray:
        known = {k: v for k, v in kept if v is not None}
        return self.reader.on(c, first, last, first if entered is None else entered, known)

    def go(self, t: int, to: int, entered: int | None, kept: Kept) -> None:
        """A way enters state ``to`` on bar ``t``; from Idle it goes on to the next start."""
        if to == 0:
            self.idle.add(t)
            k = int(np.searchsorted(self.starts, t, side="right"))
            if k == len(self.starts):
                return
            t, entered, kept = int(self.starts[k]), None, ()
            to = self.m.states[0].moves[_start(self.m, self.reader, t)].to
        here = self.m.states[to]
        now = dict(kept)
        for name, c in here.remember:
            v = float(self.on(c, t, t, entered, kept)[0]) if _tells(c, entered, kept) else None
            now[name] = math.nan if v is not None and math.isnan(v) else v  # one nan equals itself
        self.entered[t].add((to, tuple((k, now.get(k)) for k in here.holds)))


def _tells(c: Compiled, entered: int | None, kept: Kept) -> bool:
    """Whether what ``c`` reads is all known."""
    known = {k for k, v in kept if v is not None}
    return known.union(() if entered is None else AUTOMATIC).issuperset(c.remembered)


def _starts(m: Machine, reader: Reader) -> npt.NDArray[np.intp]:
    """The bars on which a machine in Idle starts."""
    starts = np.zeros(reader.bars, dtype=np.bool_)
    for way in m.states[0].moves:
        starts |= reader.true(way.when)
    return np.flatnonzero(starts)


def _start(m: Machine, reader: Reader, t: int) -> int:
    """The number of the start that is taken on bar ``t``."""
    return next(i for i, w in enumerate(m.states[0].moves) if reader.true(w.when)[t])


class Settled(NamedTuple):
    """Where the machine is at the close of bar ``at``, whatever came before the bars read: in Idle,
    or in the ``state`` that it entered on that bar with ``kept`` remembered."""

    at: int
    state: int
    kept: Mapping[str, float]


def settle(m: Machine, reader: Reader, begin: int) -> Settled | None:
    """The first bar from ``begin`` on at whose close every state the machine could have been in at
    the close of the bar before ``begin`` has led to one (module docstring); None: there is
    none."""
    ways = _Ways(m, reader)
    ways.go(begin - 1, 0, None, ())
    starts = set(ways.starts.tolist())
    # For each way that may be in a state, the first bar on which it has left. In one already, since
    # any bar that its limit allows: nothing it remembers is known.
    there = [
        ways.follow(s, tuple((k, None) for k in here.holds), None, begin)
        for s, here in enumerate(m.states[1:], 1)
    ]
    idle, followed = True, 0  # whether some way is in Idle
    for t in range(begin, reader.bars):
        idle = t in ways.idle or (idle and t not in starts)
        there = [gone for gone in there if gone > t]
        there += [ways.follow(s, kept, t, t + 1) for s, kept in ways.entered[t]]
        followed += len(ways.entered[t])
        if followed > MAX_WAYS:
            return None
        if not there:
            return Settled(t, 0, {})
        # Ways come together on the bar they enter a state on: they do not end.
        if len(there) == len(ways.entered[t]) == 1 and not idle:
            ((s, kept),) = ways.entered[t]
            if not any(v is None and m.states[s].holds[k] for k, v in kept):
                return Settled(t, s, {k: v for k, v in kept if v is not None})
    return None


def run(m: Machine, ctx: Context, *, begin: int = 0, found: Settled | None = None) -> Track:
    """The machine over the bars of ``ctx``, from where it was ``found``, or (None) from the bar
    that settles it, looked for from ``begin`` on."""
    reader = Reader(ctx)
    n = reader.bars
    states = np.full(n, UNKNOWN, dtype=np.int8)
    found = found or settle(m, reader, begin)
    if found is None:
        return Track(states, [], None)
    starts = _starts(m, reader)
    at, s, kept = found  # in state ``s`` since bar ``at``
    steps = [] if s == 0 else [Step(at, s, MERGED, kept)]
    last: int | None = None  # the newest bar in Idle
    while True:
        here = m.states[s]
        if s == 0:
            k = int(np.searchsorted(starts, at, side="right"))
            t = int(starts[k]) if k < len(starts) else n
            cause = 0 if t == n else _start(m, reader, t)
            last = t - 1
        else:
            t, cause = _leaves(m, reader, s, at, kept)
        states[at:t] = s
        if t == n:
            return Track(states, steps, last)
        to = 0 if cause == CANCEL else here.after if cause == LIMIT else here.moves[cause].to
        new: dict[str, float] = {
            name: float(reader.on(c, t, t, at, kept)[0])
            for name, c in m.states[to].remember
            if {*kept, *AUTOMATIC}.issuperset(c.remembered)  # else it is not known, nor read later
        }
        # A value that only some of the ways to a state have set is not remembered in it, and one
        # that the state sets again is never the old one.
        again = {name for name, _ in m.states[to].remember}
        old = {k: v for k, v in kept.items() if k in m.states[to].names and k not in again}
        kept = old | new
        steps.append(Step(t, to, cause, kept))
        s, at = to, t


def _leaves(
    m: Machine, reader: Reader, s: int, entered: int, kept: Mapping[str, float]
) -> tuple[int, int]:
    """The bar on which the machine leaves state ``s``, and by what (the number of bars: not
    yet)."""
    here = m.states[s]
    end = entered + here.limit
    first, last = entered + 1, min(end, reader.bars - 1)
    if first <= last:
        reads = ([] if m.cancel is None else [m.cancel]) + [w.when for w in here.moves]
        if reads:
            true = np.stack([reader.on(c, first, last, entered, kept) == 1 for c in reads])
            hit = np.flatnonzero(true.any(axis=0))
            if len(hit):
                which = int(np.argmax(true[:, hit[0]])) - (m.cancel is not None)
                return first + int(hit[0]), which  # -1: CANCEL
    return (end, LIMIT) if end < reader.bars else (reader.bars, LIMIT)
