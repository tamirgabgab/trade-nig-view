"""A watcher's state machine (LK14, ADR 0240) as it is saved: named states, what moves it from one
to another, how long it may stay, and what it remembers on the way. ``app.analysis.machine`` runs
it."""

from __future__ import annotations

import re
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.analysis.expr import MAX_LENGTH

#: The state every machine starts in, and goes back to.
IDLE = "Idle"
#: What each state remembers by itself: its first bar's close, high and low, and the highest high
#: and lowest low since, that bar and the current one included.
AUTOMATIC = ("entry_close", "entry_high", "entry_low", "high_since", "low_since")
MAX_STATES = 8
MAX_MOVES = 6
MAX_REMEMBERED = 4
DEFAULT_LIMIT, MAX_LIMIT = 20, 250

StateName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=24)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_LENGTH)]


class Move(BaseModel):
    """``when`` a true/false expression holds, go ``to`` a state."""

    model_config = ConfigDict(extra="forbid")

    when: Text
    to: StateName


class Remember(BaseModel):
    """A number taken on the bar a state is entered, read later as ``@name``."""

    model_config = ConfigDict(extra="forbid")

    name: str
    expr: Text

    @field_validator("name")
    @classmethod
    def _name(cls, name: str) -> str:
        if re.fullmatch(r"[a-z][a-z0-9_]{0,15}", name) is None:
            raise ValueError(
                f"@{name}: a remembered value's name is small letters, digits and _, a letter "
                "first, 16 at the most"
            )
        return name


class MachineState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: StateName
    moves: list[Move] = Field(
        default_factory=list[Move], max_length=MAX_MOVES, description="Read in their order"
    )
    limit: int = Field(
        default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="The most bars it stays"
    )
    after: StateName = Field(default=IDLE, description="Where it goes when they have passed")
    ring: bool = Field(default=False, description="Entering it fires the watcher")
    remember: list[Remember] = Field(default_factory=list[Remember], max_length=MAX_REMEMBERED)

    @model_validator(mode="after")
    def _names(self) -> Self:
        names = [r.name for r in self.remember]
        if len(set(names)) < len(names):
            raise ValueError(f"{self.name}: a name is remembered twice")
        for name in names:
            if name in AUTOMATIC:
                raise ValueError(f"{self.name}: @{name} is remembered by itself: pick another name")
        return self


class StateMachine(BaseModel):
    """Every state but Idle, which is always there: ``start`` is what leaves it."""

    model_config = ConfigDict(extra="forbid")

    start: list[Move] = Field(max_length=MAX_MOVES)
    states: list[MachineState] = Field(max_length=MAX_STATES)
    cancel: Text | None = Field(
        default=None, description="In every state but Idle, read first: back to Idle"
    )

    @model_validator(mode="after")
    def _whole(self) -> Self:
        if not self.states or not self.start:
            raise ValueError(f"{IDLE} needs a row, and a state for it to go to")
        names = [IDLE, *(s.name for s in self.states)]
        if len({n.casefold() for n in names}) < len(names):
            raise ValueError(f"two states have the same name ({IDLE} is always there)")
        ways = {IDLE: [m.to for m in self.start]}
        ways |= {s.name: [*(m.to for m in s.moves), s.after] for s in self.states}
        for name, targets in ways.items():
            for to in targets:
                if to not in ways:
                    raise ValueError(f"{name}: there is no state {to}")
        if IDLE in ways[IDLE]:
            raise ValueError(f"{IDLE}: a start goes to another state")
        reached, todo = {IDLE}, [IDLE]
        while todo:
            new = set(ways[todo.pop()]) - reached
            reached |= new
            todo += new
        after = {s.name: s.after for s in self.states}
        for s in self.states:
            if s.name not in reached:
                raise ValueError(f"{s.name}: nothing goes to it")
            end = s.name
            for _ in after:
                end = after.get(end, IDLE)
            if end != IDLE:
                raise ValueError(f"{s.name}: its time limits never lead back to {IDLE}")
        if not any(s.ring for s in self.states):
            raise ValueError("mark at least one state to ring on entering, or it never fires")
        return self


class StateCover(BaseModel):
    """How often a state was reached, how it was left and for how long it was held (LK15)."""

    name: str
    bars: int = Field(description="Closed bars it was in it")
    entries: int = Field(description="Times it was entered (Idle: gone back to)")
    moves: list[int] = Field(description="Times each of its rows moved it on, in their order")
    cancelled: int = Field(description="Times the cancel took it out")
    timed_out: int = Field(description="Times its time limit did")
    stay: float | None = Field(description="The median bars of its stays that ended (null: none)")
    longest: int | None = Field(description="The longest of them")
    here: int = Field(description="Symbols that are in it at their last closed bar")


class Coverage(BaseModel):
    """A state machine counted over its closed bars."""

    first: str | int | None = Field(description="The oldest bar read (null: none)")
    last: str | int | None = Field(description="The newest")
    bars: int = Field(description="Closed bars read")
    unknown: int = Field(description="Of them, those on which its state is not known")
    states: list[StateCover] = Field(description="Idle first")


class Remembered(BaseModel):
    name: str
    value: float | None = Field(description="null: it had no value on the entry's bar")
    price: bool


class MachineStands(BaseModel):
    """Where a watcher's machine stands at the last closed bar (NT6's board)."""

    state: str | None = Field(
        description="null: not known. The bars read do not tell it: more than one is possible"
    )
    bars: int | None = Field(
        default=None, description="Closed bars since it was entered (null: Idle, or not known)"
    )
    left: int | None = Field(default=None, description="Bars before its time limit")
    after: str | None = Field(default=None, description="Where it goes then")
    remembered: list[Remembered] = Field(default_factory=list[Remembered])
