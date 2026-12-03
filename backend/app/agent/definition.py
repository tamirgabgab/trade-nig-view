"""An agent's definition, its snapshot when it starts, and the hash that keeps it (AG0, ADR 0086).

An agent trades saved strategies on their symbols, from one capital, on paper only. Until its first
run it is a draft (edited freely); the first run **freezes** it: each strategy is copied whole
(``Frozen``), with the last day of the data it was made on (``data_until``: a saved model's, or
the day the strategy was last saved) and, for a Python strategy, the SHA-256 of its file. The
hash is the SHA-256 of the canonical JSON of all that decides a trade (the definition without its
name, and the copies); the journal's first row keeps it. Every later run computes it again and
refuses to go on when anything changed (a definition, a copy, a Python file): a change is a new
agent.

A **live account** (AG2, ADR 0090) is a forward agent with an ``account`` block: its capital in
shekels, converted to dollars once at the Bank of Israel's rate before its start (``rate``, the
dollar sleeve's :math:`X_0`). A definition without one hashes as before AG2.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.api.backtest import BacktestSettings
from app.backtest.profiles import ProfileId
from app.backtest.strategy import Strategy, stable_json
from app.models.bars import Interval
from app.models.layouts import DocumentName

Symbol = Annotated[str, Field(min_length=1, max_length=20)]

#: Sleeves (a strategy on a symbol) an agent may hold: each is a run of the engine at every step.
MAX_SLEEVES = 50


class AgentStrategy(BaseModel):
    strategy: DocumentName = Field(description="A saved strategy's name")
    symbols: list[Symbol] = Field(min_length=1, max_length=MAX_SLEEVES)
    interval: Interval | None = Field(
        default=None, description="A decision interval of the strategy's profile; null = its first"
    )


class Shekels(BaseModel):
    """A live account's shekels: the dollar sleeve it trades is ``capital / rate`` (AG2)."""

    capital: float = Field(gt=0, le=1e12, description="ILS at the start")
    rate: float = Field(gt=0, description="X_0: shekels per dollar, the last BoI rate before")
    rate_day: date = Field(description="The day of that rate")


class AgentDefinition(BaseModel):
    profile: ProfileId = Field(
        description="A label: whose account this is. Each strategy trades by its own profile"
    )
    strategies: list[AgentStrategy] = Field(min_length=1, max_length=MAX_SLEEVES)
    currency: Literal["USD"] = Field(
        default="USD", description="The account's: its symbols trade in it (others: AG2)"
    )
    settings: BacktestSettings = Field(
        default_factory=BacktestSettings, description="The capital and the costs"
    )
    start: date = Field(description="The first session traded")
    mode: Literal["replay", "forward"] = Field(
        description="replay: a window of the past, to `end`; forward: to the last closed bar now"
    )
    end: date | None = Field(default=None, description="A replay's last session (inclusive)")
    account: Shekels | None = Field(
        default=None, description="A live account in shekels (AG2); null: an agent of AG0"
    )

    @model_validator(mode="after")
    def _window(self) -> Self:
        if self.mode == "replay" and (self.end is None or self.end < self.start):
            raise ValueError("a replay needs an end on or after its start")
        if self.mode == "forward" and self.end is not None:
            raise ValueError("a forward agent has no end: it runs to the last closed bar")
        if self.account is not None and self.mode != "forward":
            raise ValueError("a live account runs forward")
        if sum(len(s.symbols) for s in self.strategies) > MAX_SLEEVES:
            raise ValueError(f"at most {MAX_SLEEVES} sleeves (a strategy on a symbol)")
        return self


class Frozen(BaseModel):
    """A strategy as the agent froze it."""

    name: str
    strategy: Strategy
    data_until: date = Field(description="The last day of the data it was made on: in-sample")
    source_sha256: str | None = Field(default=None, description="A Python strategy's file")


def digest(definition: AgentDefinition, frozen: list[Frozen]) -> str:
    """The SHA-256 of all that decides the agent's trades (its name does not)."""
    dumped = definition.model_dump(mode="json")
    if dumped["account"] is None:  # an agent of AG0: its hash as it was
        del dumped["account"]
    canonical = json.dumps(
        {
            "agent": 1,
            "definition": dumped,
            "frozen": [
                f.model_dump(mode="json") | {"strategy": stable_json(f.strategy)} for f in frozen
            ],
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()
