r"""The calculation and backtest defaults (DEF6, ADR 0131): one constant per value.

Every default is today's value, so a run that names none reads as before DEF6. A run from the
screen names only what differs (as ``history_limit``, DEF5) and its result records what it used;
the leaderboard's rows, the saved models, the paper accounts and the agent's evaluation keep these
constants (the user's answer 13), except the leaderboard's minimum trades and holdout.

* **Annualisation** (:class:`Calc`): the bars a year :math:`B` the volatility, the Sharpe and the
  Sortino are scaled by. ``measured``: the bars over the calendar years they span (365.25 days,
  today's); ``calendar_365``: the same over years of 365 days, :math:`B \cdot 365 / 365.25`;
  ``trading_252``: 252 trading days a year times the bars a trading day (a coin trades every day:
  365). The engine (a short's borrow, a sizing by volatility) and the CAGR keep the measured one.
* **The risk-free rate** :math:`r_f` (a year): each bar's :math:`r_{f,b} = (1 + r_f)^{1/B} - 1`
  is taken off the returns of the Sharpe and the Sortino (the Sortino's target too). 0: today's.
* **Interest on idle cash** (BT1, ADR 0259): with ``cash_interest`` the same rate is paid on the
  run's idle cash, bar by bar over the time that passed, and it is that interest which is taken off
  the returns (``app.backtest.cash``), in the leaderboard's and the agents' numbers too. Off: a run
  from before BT1. A new run from the screen earns Settings' rate, 2% at first
  (``NEW_RISK_FREE_PCT``).
* **Sigma**: the sample deviation (n - 1, today's) or the population one (n), in a run's metrics
  only; indicators keep the population one of their specs.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Annualisation = Literal["measured", "calendar_365", "trading_252"]
Sigma = Literal["sample", "population"]
ProfileId = Literal["day", "swing", "position", "long_term"]
#: The spread a fill pays (A4b): none, the bid-ask gap, or what trades paid.
SpreadMode = Literal["off", "quoted", "paid"]

#: The VaR levels Settings offers, and the Risk card's three of today.
VAR_LEVEL_CHOICES = (0.8, 0.9, 0.95, 0.975, 0.99, 0.995)
VAR_LEVELS = (0.9, 0.95, 0.99)
MAX_VAR_LEVELS = 3
#: Monte Carlo: the resamples of the luck check and of the agent's band, and their seed.
DRAWS_CHOICES = (200, 500, 1_000, 2_000, 5_000, 10_000)
DRAWS = 1_000
SEED = 0
SEED_MAX = 2**31 - 1
#: The share of the history held out (the leaderboard's and Ideas'), %.
HOLDOUT_PCT = 30
HOLDOUT_RANGE = (10, 50)
#: A "cuts risk" model's deepest fall, at most this % of holding's (BT1).
RISK_FALL_PCT = 50
RISK_FALL_RANGE = (10, 100)
#: The share of its Sharpe a row keeps in a test of its robustness passport to pass it, % (BT3).
PASSPORT_KEEP_PCT = 50
PASSPORT_KEEP_RANGE = (10, 100)
#: The out-of-sample trades a leaderboard row needs.
MIN_TRADES = 30
MIN_TRADES_RANGE = (10, 200)
#: A run's starting money, in the symbol's currency.
CAPITAL = 100_000.0
#: Commission a fill, % of its value: a stock's, and a coin's on the forms (E5, ADR 0070).
COST_PCT = 0.05
CRYPTO_COST_PCT = 0.25
#: The risk-free rate a new run opens with (Settings > Calculations, BT1), % a year.
NEW_RISK_FREE_PCT = 2.0
#: The trader profile Strategy and the shared profile open on.
PROFILE: ProfileId = "position"
#: The spread the user's forms send (a request without one pays none, ``off``).
FORM_SPREAD: SpreadMode = "quoted"


def _levels(levels: list[float]) -> list[float]:
    if any(v not in VAR_LEVEL_CHOICES for v in levels):
        raise ValueError(f"each level one of {', '.join(str(v) for v in VAR_LEVEL_CHOICES)}")
    if len(set(levels)) != len(levels):
        raise ValueError("each level at most once")
    return sorted(levels)


#: Up to three VaR levels, each one of the choices, kept in order.
VarLevels = Annotated[
    list[float], Field(min_length=1, max_length=MAX_VAR_LEVELS), AfterValidator(_levels)
]


def _draws(value: int) -> int:
    if value not in DRAWS_CHOICES:
        raise ValueError(f"must be one of {', '.join(str(d) for d in DRAWS_CHOICES)}")
    return value


Draws = Annotated[int, AfterValidator(_draws)]
Seed = Annotated[int, Field(ge=0, le=SEED_MAX)]
HoldoutPct = Annotated[int, Field(ge=HOLDOUT_RANGE[0], le=HOLDOUT_RANGE[1])]
RiskFallPct = Annotated[int, Field(ge=RISK_FALL_RANGE[0], le=RISK_FALL_RANGE[1])]
PassportKeepPct = Annotated[int, Field(ge=PASSPORT_KEEP_RANGE[0], le=PASSPORT_KEEP_RANGE[1])]
MinTrades = Annotated[int, Field(ge=MIN_TRADES_RANGE[0], le=MIN_TRADES_RANGE[1])]


class Calc(BaseModel):
    """How a run's metrics are annualised and measured (the module docstring)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    annualisation: Annualisation = "measured"
    risk_free_pct: float = Field(default=0, ge=0, le=20, description="A year, %")
    sigma: Sigma = "sample"
    cash_interest: bool = Field(
        default=False,
        description="The run's idle cash earns `risk_free_pct`, and the risk-adjusted numbers "
        "read the return above it (BT1); false: a run from before",
    )


#: Today's way: what a run without ``calc`` uses.
DEFAULT_CALC = Calc()
