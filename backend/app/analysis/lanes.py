r"""The Logic analyzer (LK9, ADR 0221): a rule as 0/1 lanes on every bar, and its firings.

A lane is a condition of a watcher's rule, or a part of an expression, over the bars: true (1),
false (0) or undecided (a value it reads is missing, ``-``). Nothing is judged here again:

* **the rows and the groups** are ``watch.verdicts``' own arrays, the rule's lane their result;
* **an expression's parts** are the board's (``board.read_rule``): each gate's part compiled on the
  same bars, with the label the board writes. A gate's lane is the whole gate compiled, not the
  join of the lanes under it (a test compares the two on every bar);
* **the firings** are ``watch.step`` over the rule's lane, from the first bar of the history: a
  mark on a bar does not move when older bars are loaded.

**The marks**, on closed bars only:

* ``fired``: the watcher's log has a firing on this bar. The log is what happened, so it is drawn
  whatever the rule computes today (a price corrected since, a state taken after a pause);
* ``would``: the rule fires here and the log has nothing (before the watcher existed, while it was
  off, or older than the log keeps);
* ``swallowed``: the rule became true and did not fire: inside the cooldown, not armed again yet,
  or false again before it held for its bars. That last one stands on the bar that ended the run,
  so a mark at bar :math:`t` reads bars :math:`\le t` only.

**The lanes shown** (:func:`shown`): the rule, its groups and their rows, at most
:data:`MAX_LANES`; an expression's parts are folded until it is opened, and a folded group makes
room; past them ``skip`` gives the next ones, the rule's lane staying first. A rule of one row is
that row alone, opened.

**A bus** (:func:`arranged`, LK9b) is lanes the user read as one value: it stands right under the
rule's lane in their place, with their states side by side in the rule's order, and opens to show
them. A lane is known by its place in the rule's tree, which is the rule's own: the same on every
symbol and with every way of writing its numbers. A watcher's rule never changes once it is made.

**A state machine** (LK15) has one lane: its state after each bar's close, by its number
(``machine_history.lane``). Every entry of a state that rings is a mark, and none is swallowed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal, NamedTuple

import numpy as np
from pydantic import BaseModel, Field

from app.analysis.board import Series, read_rule
from app.analysis.watch import (
    Int8Array,
    RuleInputs,
    Swallowed,
    WatchState,
    WatchTrigger,
    fell_short,
    holding,
    step,
    truths_of,
    verdicts,
)
from app.display import Kind, fmt, plural
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.screens import Gate, ScreenFilters

MAX_LANES = 12

MarkKind = Literal["fired", "would", "swallowed"]


class LaneBit(BaseModel):
    """A lane inside a bus."""

    id: int
    label: str
    states: str


class LaneStates(BaseModel):
    """What the characters of a state machine's lane say."""

    names: list[str] = Field(description="Each state's name, by its number")
    again: list[int] = Field(
        description="The bars on which the state it was in is entered again: a new stay begins"
    )


class Lane(BaseModel):
    """One condition over the bars, a bus of several, or a state machine's state."""

    id: int = Field(description="Its place in the rule's whole tree; -n: the request's bus n")
    under: list[int] = Field(description="The ids of the lanes over it, but for the rule's own")
    depth: int
    label: str
    states: str = Field(
        description="One character a bar: 1 true, 0 false, - undecided (empty: a bus); a state "
        "machine's: the state's number, - not known"
    )
    bits: list[LaneBit] | None = Field(
        default=None, description="A bus's lanes, the first the leftmost bit"
    )
    machine: LaneStates | None = Field(
        default=None, description="It is a state machine's: its states"
    )
    kind: Kind = Field(description="How its values are written")
    left: list[float | None] | None = Field(
        default=None, description="The left side's value on each bar (null: a constant, a gate)"
    )
    right: list[float | None] | None = Field(
        default=None, description="The right side's, when it is not a constant"
    )
    folds: bool = Field(description="It has conditions under it that fold")
    open: bool = Field(description="They are shown")


class LaneMark(BaseModel):
    """A firing, or an edge that did not fire (module docstring)."""

    at: int = Field(description="The bar's place in `time`")
    kind: MarkKind
    text: str


class Item(NamedTuple):
    """A lane before it is written out: its place in the tree and its series."""

    depth: int
    label: str
    kind: Kind
    truths: FloatArray
    left: FloatArray | None = None
    right: FloatArray | None = None


class Entry(NamedTuple):
    """An item in its place on screen: its ``Lane.id``, and a bus's lanes."""

    id: int
    item: Item
    bits: Sequence[int] = ()


class Firing(NamedTuple):
    """How a rule's edges become firings (a watcher's own; an expression's every edge)."""

    trigger: WatchTrigger = "every"
    hold_bars: int = 1
    rearm_bars: int = 1
    cooldown: int = 0


def lanes_of(
    filters: ScreenFilters,
    inputs: RuleInputs,
    frame: BarFrame,
    interval: Interval,
    window: slice,
    *,
    decimals: int | None = None,
    sectors: Sequence[str] = (),
) -> tuple[list[Item], Int8Array]:
    """The rule's whole tree, each lane on the bars of ``window``, and the rule's verdicts on
    every bar of ``frame``."""
    rows: list[Int8Array] = []
    groups: list[Int8Array] = []
    kept: list[Series] = []

    def keep(s: Series) -> None:  # the window's bars only: a long history is not held per lane
        cut = [None if x is None else x[window].copy() for x in (s.left, s.right)]
        kept.append(Series(s.truths[window].copy(), *cut))

    with np.errstate(all="ignore"):
        v = verdicts(filters.groups, frame, inputs.outputs, rows, groups)
        rule = read_rule(
            filters, inputs, frame, interval, rows,
            atr=lambda: None, decimals=decimals, sectors=sectors, keep=keep,
        )  # fmt: skip
    under: list[list[Item]] = [[] for _ in groups]
    for c, s in zip(rule.conditions, kept, strict=True):
        under[c.group].append(Item(c.depth, c.label, c.kind, *s))
    if len(rows) == 1 and not isinstance(filters.groups[0].join, Gate):
        return under[0], v
    several = len(groups) > 1
    out = [Item(0, "Rule" if several else f"Rule: {rule.groups[0].label}", "count",
                truths_of(v)[window])]  # fmt: skip
    for group, held, items in zip(rule.groups, groups, under, strict=True):
        if several:
            out.append(Item(1, group.label, "count", truths_of(held)[window]))
        out += [i._replace(depth=i.depth + 1 + several) for i in items]
    return out, v


def arranged(items: Sequence[Item], buses: Mapping[int, Sequence[int]]) -> list[Entry]:
    """The rule's lane, the buses with their lanes under them, then the rest of the tree. A lane
    is in the first bus that names it, without the lanes under it that are in one themselves; the
    rule's own is in none, and a bus of fewer than two lanes of this rule is none."""
    bus_of: dict[int, int] = {}
    for bus, wanted in sorted(buses.items()):
        members = sorted({at for at in wanted if 0 < at < len(items)} - bus_of.keys())
        if len(members) > 1:
            bus_of |= dict.fromkeys(members, bus)
    under: dict[int, list[int]] = {at: [] for at in bus_of}  # a bus's lane and what it opens to
    rest: list[int] = []
    path: list[int] = []  # the buses' lanes above this one
    for at, item in enumerate(items):
        while path and items[path[-1]].depth >= item.depth:
            path.pop()
        if at in bus_of:
            path.append(at)
        (under[path[-1]] if path else rest).append(at)
    out = [Entry(0, items[0])]
    for bus in sorted(set(bus_of.values())):
        members = [at for at, of in bus_of.items() if of == bus]
        label = f"Bus of {plural(len(members), 'lane')}"
        out.append(Entry(-bus, Item(1, label, "count", np.empty(0)), members))
        for m in members:
            for at in under[m]:
                depth = items[at].depth - items[m].depth + 2
                out.append(Entry(at, items[at]._replace(depth=depth)))
    return out + [Entry(at, items[at]) for at in rest[1:]]


def shown(
    items: Sequence[Item],
    toggled: Sequence[int],
    several: bool,
    skip: int = 0,
    buses: Mapping[int, Sequence[int]] | None = None,
) -> tuple[list[Lane], int]:
    """The lanes on screen and how many more are open after them (module docstring). ``toggled``:
    the lanes turned from how they start (a group open, an expression and a bus folded);
    ``several``: the rule has groups of its own under it; ``skip``: the open lanes passed over
    after the rule's; ``buses``: each bus's lanes, by its number."""
    flips = set(toggled)
    entries = arranged(items, buses or {})
    lanes: list[Lane] = []
    passed = more = 0
    hidden_under: int | None = None  # inside a folded lane of this depth
    under: list[Entry] = []  # the lanes over this one, but for the rule's
    for at, entry in enumerate(entries):
        lane, item, bits = entry
        while under and under[-1].item.depth >= item.depth:
            under.pop()
        over = [x.id for x in under]
        if at > 0:
            under.append(entry)
        if hidden_under is not None and item.depth > hidden_under:
            continue
        hidden_under = None
        parts = at + 1 < len(entries) and entries[at + 1].item.depth > item.depth
        starts_open = several and item.depth == 1 and lane >= 0
        is_open = parts and (at == 0 or starts_open != (lane in flips))
        if parts and not is_open:
            hidden_under = item.depth
        if at > 0 and passed < skip:
            passed += 1
            continue
        if len(lanes) == MAX_LANES:
            more += 1
            continue
        lanes.append(Lane(
            id=lane, under=over, depth=item.depth, label=item.label, kind=item.kind,
            states=states_of(item.truths), left=None if item.left is None else values_of(item.left),
            right=None if item.right is None else values_of(item.right),
            bits=[LaneBit(id=b, label=items[b].label, states=states_of(items[b].truths))
                  for b in bits] or None,
            folds=parts and at > 0, open=is_open,
        ))  # fmt: skip
    return lanes, more


def states_of(truths: FloatArray) -> str:
    codes = np.where(np.isnan(truths), ord("-"), np.where(truths == 1, ord("1"), ord("0")))
    return codes.astype(np.uint8).tobytes().decode("ascii")


def values_of(y: FloatArray) -> list[float | None]:
    return [float(v) if np.isfinite(v) else None for v in y.tolist()]


def marks_of(
    v: Int8Array, firing: Firing, first: int, logged: Mapping[int, str], *, watcher: bool
) -> list[LaneMark]:
    """The marks on the closed bars ``v`` from bar ``first`` on, placed from it; ``logged``: the
    log's firings, by bar (one past ``v`` is not of these bars)."""
    swallowed: list[Swallowed] = []
    _, fires = step(
        v, WatchState(checked=0), hold=holding(v, firing.hold_bars), trigger=firing.trigger,
        rearm_bars=firing.rearm_bars, cooldown=firing.cooldown, swallowed=swallowed,
    )  # fmt: skip
    marks: dict[int, tuple[MarkKind, str]] = {
        at: (
            "swallowed",
            f"Not fired: true on {fmt(bars, 'count')} of {plural(firing.hold_bars, 'bar')} in a "
            "row",
        )
        for at, bars in fell_short(v, firing.hold_bars)
    }
    for s in swallowed:
        marks[s.at] = ("swallowed", _why(s, firing))
    for at in fires:
        marks[at] = (
            "would",
            "Would have fired: not in the log" if watcher else "Became true",
        )
    for at, text in logged.items():
        marks[at] = ("fired", text)
    return [
        LaneMark(at=at - first, kind=kind, text=text)
        for at, (kind, text) in sorted(marks.items())
        if first <= at < len(v)
    ]


def fired_at(v: Int8Array, firing: Firing, logged: Mapping[int, str]) -> list[int]:
    """The bars ``marks_of`` marks as a firing, in the log or not (an expression's: where it
    becomes true), on all of the closed bars ``v`` (Find, WV1)."""
    _, fires = step(
        v, WatchState(checked=0), hold=holding(v, firing.hold_bars), trigger=firing.trigger,
        rearm_bars=firing.rearm_bars, cooldown=firing.cooldown,
    )  # fmt: skip
    return sorted({*fires, *(at for at in logged if at < len(v))})


def _why(s: Swallowed, firing: Firing) -> str:
    if s.cool > 0:
        bar = firing.cooldown - s.cool + 1
        return (
            f"Not fired: bar {fmt(bar, 'count')} of {fmt(firing.cooldown, 'count')} of the cooldown"
        )
    return (
        f"Not fired: re-arm, {fmt(s.false_run, 'count')} of "
        f"{plural(firing.rearm_bars, 'false bar')} in a row"
    )
