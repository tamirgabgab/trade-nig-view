"""Where a number comes from (WV8, ADR 0273): a tree of the numbers it was computed from, down to
its sources.

A :class:`Fact` is a number with its name. One that was computed holds its ``parts`` and ``how``
they make it, and :func:`made` computes its value from them, so an explanation can never show inputs
that give another number. A ``rule`` (the law's, a fee's) is computed by its own function and says
in words what it does with its parts. A source has no parts: it says where it is from
(``provider``: whose bars, or ``source`` in words), of which day, and what is wrong with it
(``mark``: old, typed by hand, not known).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date
from typing import Literal, TypedDict, Unpack

from pydantic import BaseModel, ConfigDict, Field

How = Literal["sum", "difference", "product", "quotient", "percent", "chain", "rule"]
Kind = Literal["money", "price", "rate", "percent", "share", "quantity", "factor"]


class FactLink(BaseModel):
    """Where a fact is seen or changed: a day's page, a symbol's chart, a section of Settings, a
    tab of the Portfolio."""

    to: Literal["day", "chart", "settings", "portfolio"]
    id: str


class Fact(BaseModel):
    """A number and what made it; a field left out is null or empty."""

    model_config = ConfigDict(frozen=True)

    label: str
    value: float
    kind: Kind = Field(description="How it is shown; a share is a fraction, shown in percent")
    currency: Literal["ILS", "USD"] | None = None
    how: How | None = Field(
        default=None,
        description="How its parts make it, in their order: the first less the others "
        "(difference), the first over the second (quotient; percent: times 100), percents "
        "compounded (chain); null: it is a source",
    )
    rule: str | None = Field(default=None, description="What a rule does with its parts")
    parts: list[Fact] = []
    source: str | None = None
    provider: str | None = Field(default=None, description="Whose bars, as `/bars` names it")
    day: date | None = None
    mark: str | None = Field(default=None, description="Old, typed by hand, or not known")
    link: FactLink | None = None
    notes: list[str] = Field(default=[], description="What is not in it, and why")


class Said(TypedDict, total=False):
    """What is said of a fact beside its name, its value and its parts."""

    kind: Kind
    currency: Literal["ILS", "USD"] | None
    source: str | None
    provider: str | None
    day: date | None
    mark: str | None
    link: FactLink | None
    notes: list[str]


def compute(how: How, values: Sequence[float]) -> float:
    """What ``values`` make (``Fact.how``)."""
    match how:
        case "sum":
            return sum(values)
        case "difference":
            return values[0] - sum(values[1:])
        case "product":
            return math.prod(values)
        case "quotient":
            return values[0] / values[1]
        case "percent":
            return 100.0 * values[0] / values[1]
        case "chain":
            return 100.0 * (math.prod(1.0 + v / 100.0 for v in values) - 1.0)
        case "rule":
            raise ValueError("a rule computes its own value")


def made(label: str, how: How, parts: Sequence[Fact], **said: Unpack[Said]) -> Fact:
    """The fact its ``parts`` make, in the first one's kind and currency unless ``said``."""
    said.setdefault("kind", parts[0].kind)
    said.setdefault("currency", parts[0].currency)
    value = compute(how, [p.value for p in parts])
    return Fact(label=label, value=value, how=how, parts=list(parts), **said)


def ruled(label: str, value: float, rule: str, parts: Sequence[Fact], **said: Unpack[Said]) -> Fact:
    """The fact a rule, in words, makes of its ``parts``."""
    said.setdefault("kind", "money")
    return Fact(label=label, value=value, how="rule", rule=rule, parts=list(parts), **said)


def total(label: str, parts: Sequence[Fact], **said: Unpack[Said]) -> Fact:
    """Their sum; of one part, that part under ``label``: a sum of one row says nothing."""
    if len(parts) == 1:
        return parts[0].model_copy(update={"label": label, **said})
    return made(label, "sum", parts, **said)


def less(label: str, first: Fact, others: Sequence[Fact], **said: Unpack[Said]) -> Fact:
    """``first`` less the ``others`` that are not 0; with none left, the first under ``label``."""
    others = [o for o in others if o.value != 0.0]
    if not others:
        return first.model_copy(update={"label": label, **said})
    return made(label, "difference", [first, *others], **said)
