r"""The agents' defaults (DEF7, ADR 0134): one constant per value.

Every default is today's, so an account, a board or a step that names none reads as before DEF7.
Settings > Agents fills the forms of a new account (Start account, Portfolio, New agent) and sets
a new board and the service's step; an account already started keeps the capital, the limits and
the target volatility of its definition, and so its hash and its P&L (the user's answer 2).

* **A paper account's capital** is in shekels (AG2); a board without an account is sized on
  dollars, as a backtest is.
* **The limits** of a new account, by profile (AG4, the user's answer 66): 100 % exposure is no
  leverage; the daily loss is a Day or Swing account's only.
* **The board** (AG1b, AG4): its :math:`N` first tickets, each sized on :math:`1/N` of the
  capital; risk parity gives each :math:`\tau / (N \sigma)`.
* **The service's step** (AG2): how often the accounts and the boards are looked at.
* **The background task's hours** (``scripts/install-agents.ps1``): local time, weekdays, from
  ``BACKGROUND_FROM`` for ``BACKGROUND_HOURS``; Israel's 15:00 to 00:00 covers New York's session
  in summer and winter.
"""

from __future__ import annotations

from app.backtest.portfolio import Limits
from app.backtest.profiles import ProfileId

#: A new paper account's starting money, in shekels.
ACCOUNT_CAPITAL = 100_000.0
#: A board with no account is sized on this, in dollars.
BOARD_CAPITAL = 100_000.0
#: Risk parity's volatility a year: a new agent's or portfolio's, and a new board's, %.
TARGET_VOLATILITY_PCT = 10.0
BOARD_TARGET_VOLATILITY_PCT = 10.0
#: The board's tickets.
RECOMMENDATIONS = 5
RECOMMENDATIONS_RANGE = (1, 20)
#: The service's step, s (the screen polls at the same pace).
POLL_S = 30
POLL_CHOICES = (10, 15, 30, 60, 120)
#: The background task's window: from this local hour, for this many hours.
BACKGROUND_FROM = 15
BACKGROUND_HOURS = 9

#: A new account's limits, by profile.
LIMITS: dict[ProfileId, Limits] = {
    ProfileId.DAY: Limits(
        max_exposure_pct=100,
        max_symbol_pct=25,
        max_positions=8,
        daily_loss_pct=2,
        kill_drawdown_pct=10,
    ),
    ProfileId.SWING: Limits(
        max_exposure_pct=100,
        max_symbol_pct=25,
        max_positions=10,
        daily_loss_pct=3,
        kill_drawdown_pct=15,
    ),
    ProfileId.POSITION: Limits(
        max_exposure_pct=100, max_symbol_pct=25, max_positions=12, kill_drawdown_pct=20
    ),
    ProfileId.LONG_TERM: Limits(
        max_exposure_pct=100, max_symbol_pct=30, max_positions=12, kill_drawdown_pct=25
    ),
}


def share_words(n: int) -> str:
    """Each ticket's share of the capital in words: "a fifth" for five (today's text)."""
    return {1: "all", 2: "a half", 3: "a third", 4: "a quarter", 5: "a fifth"}.get(n, f"1/{n}")
