r"""The pre-trade check (DT5, ADR 0126): PASS or BLOCK, every reason with its fix. Pure: it reads
its inputs and the exchange calendar only.

A ticket is checked against

* **max loss**: its loss at the stop :math:`L = u\,|P - S|` at most the max loss a trade;
* **reward:risk**: :math:`|T - P| / |P - S|` at least the minimum;
* **the day's risk**: :math:`\sum L` of today's entries and the ticket at most the day's limit (the
  losses at the stops: every stop hit is the worst day);
* **trades today**: today's entries and the ticket at most the day's count;
* **the entry window** (09:45 to 15:30 New York by default): on an early close its end moves to the
  close less the same margin as on a full day (16:00 less 15:30, so 12:30 on a 13:00 close); a coin
  has none; futures, forex and Tel Aviv are not checked (ADR 0124);
* **duplicates**: the same symbol on the same side today (an entry of the day or a position
  held; a paper trade closed today is none, DT-D2);
* **the price's age**: a fresh price older than the limit is not trusted;
* **Kelly**: 0 at the lower bound is no edge; **the ladder**: the loss at most its cap of the max
  loss; **the correlated bet**: :math:`L + \sum_j \rho^+_j L_j` at most the max loss
  (``position_size``).

A ticket on the other side of a position held is an **exit**: every reason is only a warning, an
exit is never blocked. A list is checked in order as if each ticket that passed had filled: it
joins today's entries before the next is checked.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from app.analysis import position_size as ps
from app.analysis.position_size import OpenRisk, correlated_loss, stricter
from app.analysis.session_clock import parse_time
from app.data.trading_calendar import TIMEZONES, calendar_for, nyse_session_at
from app.display import fmt
from app.models.settings import CheckSettings, SizingSettings
from app.models.symbols import SymbolInfo

Code = Literal[
    "stop_side",
    "size",
    "max_loss",
    "reward_risk",
    "day_risk",
    "trades",
    "window",
    "closed",
    "duplicate",
    "exit",
    "price_age",
    "no_price",
    "kelly",
    "ladder",
    "correlated",
    "window_unchecked",
    "earnings",
    "odds",
]
#: The regular session's close on the exchange's clock: the window's margin is measured from it.
REGULAR_CLOSE = time(16, 0)


@dataclass(frozen=True, slots=True)
class Entry:
    """Today's entry (the list's, or a paper account's fill of the day) or a position held."""

    symbol: str
    side: int
    entry: float
    stop: float | None
    units: float
    today: bool  # entered today (counts in the day's risk and trades)
    loss: float  # at the stop (a position without one: its 1-day 99% VaR)
    held: bool = False  # a position the account holds: only it makes the other side an exit
    closed: bool = False  # a paper trade closed today: the day's risk and trades, not the bet


def open_bet(
    entries: Sequence[Entry], rho: Sequence[float], side: int
) -> tuple[list[OpenRisk], list[float]]:
    """The entries the correlated bet of a ticket on ``side`` counts, with their rho: a trade
    closed today is in the day's risk and trades only (ADR 0126; DT16's review, DT-D2); a rho not
    measured (NaN) counts whole, rho+ = 1, the cautious side (DT-D6)."""
    kept = [(e, r) for e, r in zip(entries, rho, strict=True) if not e.closed]
    return (
        [OpenRisk(e.symbol, e.side, e.loss) for e, _ in kept],
        [r if math.isfinite(r) else float(side * e.side) for e, r in kept],
    )


@dataclass(frozen=True, slots=True)
class Ticket:
    symbol: str
    side: int
    entry: float  # the price sized at
    stop: float
    target: float
    units: float
    price_age: float | None  # seconds; None: no price at all
    kelly: float | None = None  # f at the lower bound (None: not computed)
    cap: float = 1.0  # the ladder's cap, a share of the max loss
    level: str = "thin"
    rho: tuple[float, ...] = ()  # to each of the context's entries, in order

    @property
    def loss(self) -> float:
        return self.units * abs(self.entry - self.stop)


@dataclass(frozen=True, slots=True)
class Reason:
    code: Code
    block: bool
    text: str
    fix: str


@dataclass(frozen=True, slots=True)
class Verdict:
    passed: bool
    exit: bool
    reasons: tuple[Reason, ...]
    loss: float
    day_risk: float  # today's entries' losses with this one
    correlated: float  # this one's loss and what correlated entries add


def window(info: SymbolInfo, now: float, s: CheckSettings) -> tuple[float, float] | str:
    """The entry window holding ``now``'s session (UTC s), or why there is none: ``"always"`` (a
    coin), ``"closed"`` (no session now), ``"unchecked"`` (a calendar the clock does not model)."""
    cal = calendar_for(info)
    if cal == "always":
        return "always"
    if cal != "nyse":
        return "unchecked"
    session = nyse_session_at(now)
    if session is None:
        return "closed"
    return session_window(session[0], session[1], s)


def session_window(opens: float, closes: float, s: CheckSettings) -> tuple[float, float]:
    """The entry window (UTC s) of the NYSE session opening at ``opens`` and closing at
    ``closes``: an early close moves its end to the close less the regular margin."""
    zone = ZoneInfo(TIMEZONES["nyse"])
    day = datetime.fromtimestamp(opens, zone).date()

    def at(hhmm: time) -> float:
        return datetime.combine(day, hhmm, zone).timestamp()

    start = at(time(*parse_time(s.window_start)))
    end = at(time(*parse_time(s.window_end)))
    margin = at(REGULAR_CLOSE) - end
    return start, min(end, closes - margin)


def trading_day(info: SymbolInfo, at: float) -> str:
    """The exchange's date of ``at`` (a coin's: the UTC date)."""
    cal = calendar_for(info)
    zone = UTC if cal == "always" else ZoneInfo(TIMEZONES.get(cal, TIMEZONES["nyse"]))
    return datetime.fromtimestamp(at, zone).date().isoformat()


def _age(seconds: float) -> str:
    """An age in its unit: minutes, hours, else days (one of a unit singular)."""
    n, unit = (
        (seconds / 60, "minute")
        if seconds < 90 * 60
        else (seconds / 3600, "hour")
        if seconds < 36 * 3600
        else (seconds / 86_400, "day")
    )
    text = fmt(n, "count")
    return f"{text} {unit}" if text == "1" else f"{text} {unit}s"


def _hhmm(t: float) -> str:
    return datetime.fromtimestamp(t, ZoneInfo(TIMEZONES["nyse"])).strftime("%H:%M")


def check(  # noqa: PLR0912, PLR0915 - one ticket's every rule, each a few lines
    ticket: Ticket,
    entries: Sequence[Entry],
    info: SymbolInfo,
    now: float,
    account: float,
    sizing: SizingSettings,
    s: CheckSettings,
    currency: str = "$",
) -> Verdict:
    """The verdict on ``ticket`` with ``entries`` (today's and those held; module docstring)."""

    def cash(v: float) -> str:
        return fmt(v, "money", currency=currency)

    out: list[Reason] = []
    risk = (ticket.entry - ticket.stop) * ticket.side
    loss = ticket.loss
    # Today's list records entries, not closes: only a held position makes this an exit.
    opposite = [
        e for e in entries if e.held and e.symbol == ticket.symbol and e.side == -ticket.side
    ]
    is_exit = bool(opposite)
    if is_exit:
        out.append(
            Reason(
                "exit",
                False,
                f"{ticket.symbol} is held on the other side: this is an exit, only warned",
                "Nothing to fix: an exit is never blocked",
            )
        )
    if not risk > 0:
        out.append(
            Reason(
                "stop_side",
                True,
                "The stop is on the wrong side of the entry",
                "Put a long's stop below the entry, a short's above",
            )
        )
    max_loss = stricter(sizing.max_loss_pct, sizing.max_loss_usd, account)
    if max_loss is not None and loss > max_loss * (1 + 1e-9):
        out.append(
            Reason(
                "max_loss",
                True,
                f"The loss at the stop, {cash(loss)}, is above the max loss a trade, "
                f"{cash(max_loss)}",
                "Fewer units, or a stop closer to the entry",
            )
        )
    rr = (ticket.target - ticket.entry) * ticket.side / risk if risk > 0 else math.nan
    if risk > 0 and not ps.reward_risk_ok(rr, sizing.min_reward_risk):
        out.append(
            Reason(
                "reward_risk",
                True,
                f"Reward:risk is {fmt(rr, 'ratio')}, "
                f"{'just ' if fmt(rr, 'ratio') == fmt(sizing.min_reward_risk, 'ratio') else ''}"
                f"under the minimum {fmt(sizing.min_reward_risk, 'ratio')}",
                "A farther target or a closer stop; at a fresh price the move may have happened",
            )
        )
    today = [e for e in entries if e.today]
    day_risk = sum(e.loss for e in today) + loss
    day_limit = stricter(s.day_loss_pct, s.day_loss_usd, account)
    if day_limit is not None and day_risk > day_limit * (1 + 1e-9):
        out.append(
            Reason(
                "day_risk",
                True,
                f"Today's losses at the stops with this one, {cash(day_risk)}, are above the "
                f"day's limit, {cash(day_limit)}",
                "A smaller size, or wait for tomorrow",
            )
        )
    if s.trades_a_day is not None and len(today) + 1 > s.trades_a_day:
        out.append(
            Reason(
                "trades",
                True,
                f"This would be trade {fmt(len(today) + 1, 'count')} today; the limit is "
                f"{fmt(s.trades_a_day, 'count')}",
                "Wait for tomorrow, or raise Trades a day in Settings, Day trading",
            )
        )
    span = window(info, now, s)
    if span == "closed":
        out.append(
            Reason(
                "closed",
                True,
                "The market is closed now",
                "Check again in a session",
            )
        )
    elif span == "unchecked":
        out.append(
            Reason(
                "window_unchecked",
                False,
                "The entry window is not checked: this market's sessions are not modelled",
                "Mind the session's hours yourself",
            )
        )
    elif isinstance(span, tuple) and not span[0] <= now <= span[1]:
        out.append(
            Reason(
                "window",
                True,
                f"Now is outside the entry window, {_hhmm(span[0])} to {_hhmm(span[1])} New York",
                "Enter inside the window (Settings, Day trading, Pre-trade check)",
            )
        )
    same = [
        e
        for e in entries
        if e.today and not e.closed and e.symbol == ticket.symbol and e.side == ticket.side
    ]  # a trade closed today is no duplicate (DT-D2)
    if same:
        out.append(
            Reason(
                "duplicate",
                True,
                f"{ticket.symbol} was already entered {'long' if ticket.side == 1 else 'short'} "
                "today",
                "Remove the earlier entry from Today's entries if it was not taken",
            )
        )
    limit_min = sizing.quote_max_age_min
    if ticket.price_age is None:
        out.append(
            Reason(
                "no_price",
                True,
                "No fresh price: sized at the plan's entry",
                "Check again while the market trades and its price streams",
            )
        )
    elif ticket.price_age > limit_min * 60:
        out.append(
            Reason(
                "price_age",
                True,
                f"The price is {_age(ticket.price_age)} old (at most "
                f"{fmt(limit_min, 'count')} minutes)",
                "Check again with a fresh price",
            )
        )
    if ticket.kelly is not None and ticket.kelly <= 0:
        out.append(
            Reason(
                "kelly",
                True,
                "No edge at the lower bound: the hit rate's interval does not clear break-even",
                "More firings, or a setup with a wider edge (the History tab)",
            )
        )
    if max_loss is not None and ticket.cap < 1 and loss > ticket.cap * max_loss * (1 + 1e-9):
        out.append(
            Reason(
                "ladder",
                True,
                f"The evidence is {ticket.level}: its cap is {fmt(ticket.cap, 'fraction')} of "
                f"the max loss, {cash(ticket.cap * max_loss)}",
                "A smaller size, or stronger evidence (more firings, a narrower interval)",
            )
        )
    corr = loss
    if len(ticket.rho) == len(entries):
        corr += correlated_loss(ticket.side, *open_bet(entries, ticket.rho, ticket.side))
    if max_loss is not None and corr > max_loss * (1 + 1e-9) and corr > loss:
        out.append(
            Reason(
                "correlated",
                True,
                f"With the correlated entries the bet loses {cash(corr)} at the stops, above "
                f"the max loss, {cash(max_loss)}",
                "A smaller size: correlated positions are one bet",
            )
        )
    if ticket.units <= 0 and not any(r.block for r in out):  # else those reasons say why
        out.append(
            Reason("size", True, "The size is 0", "See the limits' table: the binding one gave 0")
        )
    if is_exit:
        out = [replace(r, block=False) for r in out]
    return Verdict(
        passed=not any(r.block for r in out),
        exit=is_exit,
        reasons=tuple(out),
        loss=loss,
        day_risk=day_risk,
        correlated=corr,
    )
