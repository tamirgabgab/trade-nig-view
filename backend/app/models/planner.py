r"""The Planner's defaults (DEF8, ADR 0138): one constant per value.

Every default is the value before DEF8, so a run or a plan that names none reads as before.
Settings > Planner fills the forms of a new plan, and a request that sends no worlds, seed, block
or inflation takes Settings' (``app.api.planner``); a run records the values it used, and
a saved plan keeps its own.

* **The worlds** of a simulation: Compare's and Withdraw's, and both phases of a retirement's
  (about twice as slow a world). Compare takes up to ``WORLDS_MAX``; Withdraw and a retirement up to
  ``STUDY_WORLDS_MAX``. Equity's Worlds shares the worlds, the seed and the block (DEF9 gives it its
  own setting).
* **The seed** draws the worlds; the "draw at random" path of a plan's inflation, fill and
  apartment value keeps its own fixed seed (the user's answer 7).
* **The block** of a block bootstrap, in months, up to ``BLOCK_MAX`` everywhere.
* **Inflation**: assumed (an AR(1) of the yearly rate, :math:`\pi_y = \mu + \phi(\pi_{y-1} - \mu)
  + \sigma\varepsilon_y`, ``app.planner.inflation``) or the CBS index.
* **Taxes** of a new plan: the capital gains' (the market account's gains and the savings funds'
  and Withdraw's gains tax) and the dividends'; the betterment tax of an apartment's sale.
* **Losses** (RM0, ADR 0216): what a tax year does with them, for the real portfolio's tax by year
  and a plan taxed every year (Settings > Tax); a request that names none takes Settings'.
* **A retirement**: the age a study fund unlocks 3 years in from, a provident fund as a lump sum
  or an annuity, and a study fund's rate on all it gives before its lock (the top marginal rate).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.data.issuers import Country, IssuerKind
from app.planner.capital_gains import LAW, LossRules
from app.planner.objective import Kind, Objective

WORLDS = 1_000
RETIRE_WORLDS = 500
WORLDS_MIN = 10
WORLDS_MAX = 10_000
STUDY_WORLDS_MAX = 5_000
WORLDS_SEED = 1
BLOCK_MONTHS = 12
BLOCK_MAX = 120

InflationMode = Literal["assumed", "historical"]
INFLATION_MODE: InflationMode = "assumed"
INFLATION_MEAN_PCT = 2.5

GAINS_TAX_PCT = 25.0
DIVIDEND_TAX_PCT = 25.0
BETTERMENT_TAX_PCT = 25.0


class IssuerIn(BaseModel):
    """What a security is to the tax (RM0, ``app.data.issuers.Issuer``)."""

    model_config = ConfigDict(extra="forbid")

    kind: IssuerKind = Field(description="A share, or a fund (an ETF is one)")
    country: Country = Field(description="Where its issuer is, not where it trades")


class LossSettings(BaseModel):
    """What a tax year does with its losses (``capital_gains.LossRules``): the law's by default,
    stricter or more lenient by the user's choice."""

    model_config = ConfigDict(extra="forbid")

    set_off: bool = Field(
        default=LAW.set_off, description="Losses against gains; off: every gain is taxed whole"
    )
    foreign_first: bool = Field(
        default=LAW.foreign_first,
        description="A loss from abroad first against gains and dividends from abroad",
    )
    dividends: bool = Field(
        default=LAW.dividends, description="Also against the year's dividends (their tax is back)"
    )
    funds: bool = Field(
        default=LAW.funds, description="Also against what an Israeli fund or ETF paid out"
    )
    carry: bool = Field(default=LAW.carry, description="The rest goes on to later years")
    pro_rata_credit: bool = Field(
        default=LAW.pro_rata_credit,
        description="Of the tax withheld abroad on a dividend, credit only the part of what a loss "
        "left; off: all of it, up to Israel's tax",
    )

    def rules(self) -> LossRules:
        return LossRules(**self.model_dump())


Provident = Literal["lump_sum", "annuity"]
PROVIDENT: Provident = "lump_sum"
RETIREMENT_AGE = 67
EARLY_STUDY_TAX_PCT = 47.0

#: Compare's Simulate and a retirement's two phases run in the background from this many worlds
#: (0: always, as before DEF8); below it, in the request, with no progress or Cancel.
BACKGROUND_FROM_WORLDS = 0


# The objective (TY0, ADR 0199): what a study counts as better (``app.planner.objective``).
ObjectiveKind = Literal[
    "end_value",
    "average",
    "withdrawals",
    "present_value",
    "consumption",
    "worst_year",
    "goal",
    "drawdown",
    "slope",
]


class ObjectiveDefaults(BaseModel):
    """The objective a study ranks by, and its parameters (Settings > Planner keeps a new plan's;
    the default is the end value, so a study reads as before TY0)."""

    model_config = ConfigDict(extra="forbid")

    kind: ObjectiveKind = "end_value"
    discount_pct: float = Field(default=2.0, ge=-10, le=20, description="Real, a year")
    bequest: float = Field(default=0.5, ge=0, le=10, description="The weight of what is left")
    gamma: float = Field(default=2.0, ge=0, le=20, description="CRRA risk aversion")
    penalty: float = Field(default=1.0, ge=0, le=10, description="The share a full drawdown takes")
    years: int = Field(default=5, ge=1, le=50, description="The slope's last years")


class ObjectiveIn(ObjectiveDefaults):
    goal: float | None = Field(
        default=None,
        ge=0,
        description="Real shekels; null: the money put in (Compare), the start (Withdraw)",
    )

    def objective(self) -> Objective:
        return Objective(
            kind=Kind(self.kind),
            discount=self.discount_pct / 100,
            bequest=self.bequest,
            gamma=self.gamma,
            penalty=self.penalty,
            years=float(self.years),
            goal=self.goal,
        )


class ObjectiveValue(BaseModel):
    kind: ObjectiveKind = Field(description="The objective used")
    value: float
