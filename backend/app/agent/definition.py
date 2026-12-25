r"""An agent's definition, its snapshot when it starts, and the hash that keeps it (AG0, ADR 0086).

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

**Weights and limits (AG4, ADR 0094).** The account weighs its sleeves equally (:math:`1/N`, as
before AG4), by a fixed weight a strategy (its % of the equity, shared by its symbols), or by risk
parity (:math:`\tau / (N \sigma)`, ``portfolio``); its ``limits`` gate the entries
(``portfolio.admit``) and stop it at a drawdown (``runner``). Each AG4 field at its default is left
out of the hash: a definition from before hashes as it did. A live account's ``portfolio`` is one of
the Portfolio card's (several models, its own name) and not a profile's account.

**The measured spread (AG8).** With the spread on, the first run also freezes each intraday
symbol's spread curve as it read it (``spreads``, in the hash): the table rolls on with the clock,
and a past fill would change its price with it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import date
from typing import Annotated, Literal, Self, cast

import numpy as np
from pydantic import BaseModel, Field, field_validator, model_validator

from app.api.backtest import BacktestSettings
from app.backtest.account import Role
from app.backtest.portfolio import Limits
from app.backtest.profiles import ProfileId
from app.backtest.strategy import Strategy, stable_json
from app.backtest.trend_portfolio import Rhythm, Way
from app.data.spread_profile import Column, SpreadCurve
from app.models.agents import TARGET_VOLATILITY_PCT
from app.models.bars import Interval
from app.models.layouts import DocumentName

Symbol = Annotated[str, Field(min_length=1, max_length=20)]

#: How the account weighs its sleeves at their entries (AG4; ERC and HRP: QB2a, ADR 0143).
Weighting = Literal["equal", "fixed", "risk_parity", "erc", "hrp", "capped"]

#: Sleeves (a strategy on a symbol) an agent may hold: each is a run of the engine at every step.
MAX_SLEEVES = 50


class AgentStrategy(BaseModel):
    strategy: DocumentName = Field(description="A saved strategy's name")
    symbols: list[Symbol] = Field(min_length=1, max_length=MAX_SLEEVES)
    interval: Interval | None = Field(
        default=None, description="A decision interval of the strategy's profile; null = its first"
    )
    weight: float | None = Field(
        default=None, gt=0, le=100, description="Fixed weights: its % of the equity, its symbols'"
    )


class Shekels(BaseModel):
    """A live account's shekels: the dollar sleeve it trades is ``capital / rate`` (AG2)."""

    capital: float = Field(gt=0, le=1e12, description="ILS at the start")
    rate: float = Field(gt=0, description="X_0: shekels per dollar, the last BoI rate before")
    rate_day: date = Field(description="The day of that rate")
    portfolio: bool = Field(
        default=False, description="The Portfolio card's (AG4), not a profile's account"
    )


class TrendLine(BaseModel):
    times: list[Annotated[int, Field(ge=2, le=504)]] = Field(
        min_length=1, max_length=8, description="Trading days"
    )
    rhythm: Rhythm


class TrendPlan(BaseModel):
    """What a trend portfolio's account trades (BT4), as its row on the Portfolio board stood
    when it opened."""

    way: Way
    symbols: list[Symbol] = Field(min_length=2, max_length=40)
    lines: list[TrendLine] = Field(
        min_length=1,
        max_length=5,
        description="Traded side by side, each on an equal part of the capital: one, or the "
        "average's one a rhythm",
    )
    until: date = Field(description="The last day of the data its row read: in-sample")
    record: str = Field(description="Its row's daily returns, among the models' records")
    role: Role = Field(description="The role its row was judged by")
    passes: bool = Field(description="Its row did what that role asks, out of sample")
    robust: bool | None = Field(
        description="Its row passed every robustness test it ran (BT3); null: they were not run"
    )
    holdout: bool | None = Field(
        default=None,
        description="Its row did its role on the holdout too; null: it was not run there, or not "
        "kept (an account opened before BT6)",
    )

    @property
    def name(self) -> str:
        return f"Trend portfolio · {self.way.capitalize()}"


class AgentDefinition(BaseModel):
    profile: ProfileId = Field(
        description="A label: whose account this is. Each strategy trades by its own profile"
    )
    strategies: list[AgentStrategy] = Field(
        max_length=MAX_SLEEVES, description="At least one; none for a trend portfolio's account"
    )
    trend: TrendPlan | None = Field(
        default=None, description="A trend portfolio's account (BT4), in place of strategies"
    )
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
    weighting: Weighting = Field(
        default="equal", description="Each sleeve's share of the equity at its entries (AG4)"
    )
    target_volatility_pct: float = Field(
        default=TARGET_VOLATILITY_PCT,
        gt=0,
        le=100,
        description="Risk parity's volatility a year, shared by all",
    )
    limits: Limits | None = Field(default=None, description="The risk limits (AG4); null: none")
    stop_below_band: bool = Field(
        default=False,
        description="The stop rule (BT4), set before it opened: its record under its expected "
        "band pauses it",
    )

    @property
    def symbols(self) -> list[str]:
        """Every symbol it trades, each once."""
        if self.trend is not None:
            return self.trend.symbols
        return list(dict.fromkeys(x for s in self.strategies for x in s.symbols))

    @field_validator("limits")
    @classmethod
    def _off(cls, limits: Limits | None) -> Limits | None:
        """Every limit off: none (the account trades as before AG4, and hashes so)."""
        return None if limits is None or not limits.model_dump(exclude_none=True) else limits

    @model_validator(mode="after")
    def _window(self) -> Self:
        if self.mode == "replay" and (self.end is None or self.end < self.start):
            raise ValueError("a replay needs an end on or after its start")
        if self.mode == "forward" and self.end is not None:
            raise ValueError("a forward agent has no end: it runs to the last closed bar")
        if self.account is not None and self.mode != "forward":
            raise ValueError("a live account runs forward")
        if (self.trend is None) == (not self.strategies):
            raise ValueError("an agent trades strategies, or a trend portfolio: one of the two")
        if self.trend is not None and (self.account is None or self.limits is not None):
            raise ValueError("a trend portfolio is a live account, without risk limits")
        if self.stop_below_band and self.account is None:
            raise ValueError("the stop rule is a live account's")
        if sum(len(s.symbols) for s in self.strategies) > MAX_SLEEVES:
            raise ValueError(f"at most {MAX_SLEEVES} sleeves (a strategy on a symbol)")
        weights = [s.weight for s in self.strategies]
        if self.weighting != "fixed" and any(w is not None for w in weights):
            raise ValueError("a strategy's weight is for fixed weights only")
        if self.weighting == "fixed" and sum(w or 0 for w in weights) > 100:  # noqa: PLR2004 - all of it
            raise ValueError("the fixed weights add up to more than 100% (no leverage)")
        if self.weighting == "fixed" and None in weights:
            raise ValueError("fixed weights need a weight for each strategy")
        return self


class Frozen(BaseModel):
    """A strategy as the agent froze it."""

    name: str
    strategy: Strategy
    data_until: date = Field(description="The last day of the data it was made on: in-sample")
    source_sha256: str | None = Field(default=None, description="A Python strategy's file")


class FrozenSpread(BaseModel):
    """A symbol's ``SpreadCurve`` as an agent's first run read it."""

    column: Column
    slots: list[float]
    bps: list[float]
    years: list[int]
    ratio: list[float]
    sessions: int
    as_of: int
    always: bool = False

    @classmethod
    def of(cls, c: SpreadCurve) -> FrozenSpread:
        arrays = {k: getattr(c, k).tolist() for k in ("slots", "bps", "years", "ratio")}
        return cls(column=c.column, sessions=c.sessions, as_of=c.as_of, always=c.always, **arrays)

    def curve(self) -> SpreadCurve:
        f, i = np.float64, np.int64
        return SpreadCurve(
            self.column,
            np.array(self.slots, f),
            np.array(self.bps, f),
            np.array(self.years, i),
            np.array(self.ratio, f),
            self.sessions,
            self.as_of,
            self.always,
        )


#: Each symbol's frozen curve (None: it had no table then); the whole None: the spread is off, or
#: the agent started before AG8.
Spreads = Mapping[str, FrozenSpread | None] | None


def digest(definition: AgentDefinition, frozen: list[Frozen], spreads: Spreads = None) -> str:
    """The SHA-256 of all that decides the agent's trades (its name does not)."""
    dumped = definition.model_dump(mode="json")
    # Frozen: the defaults before each field was added, never Settings' (ADR 0134).
    _drop(dumped, account=None, weighting="equal", target_volatility_pct=10, limits=None)
    _drop(dumped, trend=None, stop_below_band=False)
    for s in dumped["strategies"]:
        _drop(s, weight=None)
    if dumped.get("account") is not None:
        _drop(dumped["account"], portfolio=False)
    if dumped.get("trend") is not None:
        _drop(dumped["trend"], holdout=None)
    settings = cast("dict[str, dict[str, object]]", dumped["settings"])
    _drop(settings["calc"], cash_interest=False)
    _drop(
        cast("dict[str, object]", settings),
        calc={"annualisation": "measured", "risk_free_pct": 0, "sigma": "sample"},
    )
    hashed: dict[str, object] = {
        "agent": 1,
        "definition": dumped,
        "frozen": [
            f.model_dump(mode="json") | {"strategy": stable_json(f.strategy)} for f in frozen
        ],
    }
    if spreads is not None:  # none: hashed as before AG8
        hashed["spreads"] = {
            k: None if v is None else v.model_dump(mode="json") for k, v in spreads.items()
        }
    canonical = json.dumps(
        hashed,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def _drop(dumped: dict[str, object], **defaults: object) -> None:
    """A field added later, at its default, as if it were not there: the hash of a definition
    made before it does not move."""
    for key, default in defaults.items():
        if dumped.get(key) == default:
            del dumped[key]
