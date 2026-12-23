r"""The state machine of a watcher (LK14, ADR 0238): named states over the closed bars.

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
the bars before it, and a watcher reads a tail of them. So a run does not guess: from its first
bar on it follows *every* state the machine could be in, at every age (:func:`settle`), taking a
condition on a remembered value as either true or false. From the first bar on which only Idle is
left, the machine is in Idle whatever came before, and one path follows from there. Until then its
state is not known. Two runs that began on different bars therefore never disagree: each is not
known, or the one that the whole history gives (a property test).

A watcher keeps the last bar on which its machine was in Idle and walks again from there at each
check: that bar is all of its state. The remembered prices are taken again from the bars, so a
split or a dividend that rescales them does not leave an old price behind.
"""

from __future__ import annotations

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
#: What moved the machine, beside the number of its move.
CANCEL, LIMIT = -1, -2
NO, YES, EITHER = 0, 1, 2


class Way(NamedTuple):
    when: Compiled
    to: int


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


@dataclass(frozen=True, slots=True)
class Machine:
    states: tuple[State, ...]  # Idle first
    cancel: Compiled | None
    #: The most bars a condition or a remembered value reads, its own included.
    lookback: int


class Step(NamedTuple):
    """The machine entered ``state`` on bar ``at``, by its ``cause`` (a move's number, ``CANCEL``
    or ``LIMIT``), with ``kept`` remembered (the automatic ones left out)."""

    at: int
    state: int
    cause: int
    kept: Mapping[str, float]


class Track(NamedTuple):
    states: npt.NDArray[np.int8]  # each bar's, at its close
    steps: list[Step]
    #: The last bar on which it was in Idle (None: its state is not known on the last bar).
    idle: int | None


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
            Way(one(f"{name}, move {k}", m.when, "bool", names), index[m.to])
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

    states = [State(IDLE, moves(IDLE, body.start, {}), 0, 0, False, (), {})]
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
            )
        )
    shared = [s.names for s in states[1:]]
    cancel = None
    if body.cancel is not None:
        names = {k: v for k, v in shared[0].items() if all(k in other for other in shared)}
        cancel = one("Cancel", body.cancel, "bool", names)
    reads = [w.when for s in states for w in s.moves]
    reads += [c for s in states for _, c in s.remember] + ([] if cancel is None else [cancel])
    return Machine(tuple(states), cancel, max(c.lookback for c in reads))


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

    def code(self, c: Compiled) -> list[int]:
        """``YES`` or ``NO`` on each bar; ``EITHER`` when it reads what is remembered."""
        if c.remembered:
            return [EITHER] * self.bars
        return self.true(c).astype(int).tolist()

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


def settle(m: Machine, reader: Reader, begin: int) -> int | None:
    """The first bar from ``begin`` on at whose close the machine is in Idle whatever state it was
    in at the close of the bar before ``begin`` (module docstring); None: there is none.

    The states it could be in are one bit for each age (0: entered on this bar): a bar shifts
    them, and a bit past the limit leaves by it."""
    cancel = [NO] * reader.bars if m.cancel is None else reader.code(m.cancel)
    moves = [[(reader.code(w.when), w.to) for w in s.moves] for s in m.states]
    ages = [1, *((1 << s.limit) - 1 for s in m.states[1:])]  # Idle has one bit
    for t in range(begin, reader.bars):
        new = [0] * len(ages)
        for s, old in enumerate(ages):
            if not old:
                continue
            stop = NO if s == 0 else cancel[t]
            if stop != NO:
                new[0] = 1
            if stop == YES:
                continue
            for code, to in moves[s]:
                if code[t] != NO:
                    new[to] |= 1
                if code[t] == YES:
                    break
            else:
                if s == 0:
                    new[0] = 1
                    continue
                older, limit = old << 1, m.states[s].limit
                if older >> limit:
                    new[m.states[s].after] |= 1
                new[s] |= older & ((1 << limit) - 1)
        ages = new
        if not any(ages[1:]):
            return t
    return None


def run(m: Machine, ctx: Context, *, idle: int | None = None, begin: int = 0) -> Track:
    """The machine over the bars of ``ctx``: from bar ``idle``, at whose close it was in Idle, or
    (None) from the bar that settles it, looked for from ``begin`` on."""
    reader = Reader(ctx)
    n = reader.bars
    states = np.full(n, UNKNOWN, dtype=np.int8)
    at = settle(m, reader, begin) if idle is None else idle
    if at is None:
        return Track(states, [], None)
    starts = np.zeros(n, dtype=np.bool_)
    for way in m.states[0].moves:
        starts |= reader.true(way.when)
    bars = np.flatnonzero(starts)
    steps: list[Step] = []
    kept: dict[str, float] = {}
    s, last = 0, at  # in state ``s`` since bar ``at``; ``last``: the newest bar in Idle
    while True:
        here = m.states[s]
        if s == 0:
            k = int(np.searchsorted(bars, at, side="right"))
            t = int(bars[k]) if k < len(bars) else n
            cause = 0 if t == n else next(
                i for i, w in enumerate(here.moves) if reader.true(w.when)[t]
            )  # fmt: skip
            last = t - 1
        else:
            t, cause = _leaves(m, reader, s, at, kept)
        states[at:t] = s
        if t == n:
            return Track(states, steps, last)
        to = 0 if cause == CANCEL else here.after if cause == LIMIT else here.moves[cause].to
        new = {name: float(reader.on(c, t, t, at, kept)[0]) for name, c in m.states[to].remember}
        kept = {**kept, **new} if to else {}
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
