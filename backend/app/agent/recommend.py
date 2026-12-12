r"""A recommendation: what a saved model would do on a symbol at the last closed bar, as an order
ticket (AG1b, ADR 0089). Paper only (CLAUDE.md §10): a model's output, never an order sent.

**The run.** The symbol is a sleeve (``runner.run_sleeve``): the engine from the symbol's first bar
to the cursor, its last close deciding too, on :math:`1/N` of the board's capital (the agent's equal
weight over the board's :math:`N` tickets, Settings > Agents, 5 by default). What that close left is
the ticket:

* an order waiting (``Run.waiting``): an entry (**buy**, **sell short**; **reverse** closes the
  position first), made at the last close or resting since an earlier one, or a **close**;
* else a position held (``Run.held``): **hold**, its levels as they stand;
* else nothing (the board counts these).

**The size and the exits of an entry** are the engine's own (``engine.position_at``) for the bar
after the last, from the sleeve's whole capital at the order's price: a limit's limit, a stop's
stop, and for a market order the last close (the next open is not known yet; the levels move
with the fill). So a ticket's size is what the board's capital buys now, not what a run
compounding since the symbol's first bar would hold. The money at risk is the units times the
stop's distance.

**The expected value after costs** (percent, a log return): with :math:`s` the side the ticket
leaves the sleeve on (0: flat), :math:`E` the forecast's expected return at the profile's horizon
(``families.FORECAST``, the registered ``forecast`` indicator at the last closed bar), :math:`c`
a fill's proportional cost (``Settings.rate``, as the engine's decisions price a fill) and
:math:`k` the fills still to pay (an entry and its exit 2, a reversal 3, a close or a held
position's exit 1):

.. math:: EV = s\,E + 100\,k \ln(1 - c)

**The order of a board:** what needs an action first (entries, closes, orders waiting), then what
is held; within each by :math:`EV` (none: last), ties by the model's holdout result on the symbol
(its net annual return above buy-and-hold's). The evidence is shown; it does not reorder.

The context (regime, volatility percentile, news) is the registered indicators' values at the
last closed bar. Nothing here computes a size, a level, a forecast or a statistic of its own.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from app.analysis.regime import LABELS, Label
from app.api.strategies import SymbolEvidence, Times, bar_times
from app.backtest.engine import Order, Position, position_at
from app.backtest.families import FORECAST
from app.backtest.signals import bar_days
from app.backtest.strategy import OrderKind, TimeInForce

from .runner import SleeveRun

Action = Literal["buy", "sell_short", "reverse", "close", "hold"]
#: The fills a ticket still pays (the module docstring's k).
FILLS: dict[Action, int] = {"buy": 2, "sell_short": 2, "reverse": 3, "close": 1, "hold": 1}


class TicketOrder(BaseModel):
    kind: OrderKind
    price: float | None = Field(description="A limit's limit or a stop's stop; null: market")
    limit: float | None = Field(description="A stop-limit's limit")
    time_in_force: TimeInForce | None = Field(
        description="A priced order's; null: it fills at the next open"
    )
    bars: int | None = Field(description="With `bars`: how many")
    placed: str | int = Field(description="The bar whose close made it, as /api/bars")
    waiting: bool = Field(description="Made at an earlier close and still resting")


class TicketExits(BaseModel):
    """The exit orders that go with the position: prices (an entry's: from its reference)."""

    stop: float | None
    target: float | None
    second_target: float | None = Field(description="Scale out: what the first target leaves")
    first_share: float | None = Field(description="Scale out: % of the units the first closes")
    trailing: float | None = Field(description="The trailing stop's level now")
    break_even: float | None = Field(description="The price that moves the stop to the entry")
    time_stop_bars: int | None


class TicketSize(BaseModel):
    capital: float = Field(description="The sleeve's: 1/count of the board's")
    units: float
    value: float = Field(description="units x the reference price")
    risk: float | None = Field(description="The money lost at the stop; null: no stop")


class TicketHeld(BaseModel):
    side: Literal["long", "short"]
    entry_time: str | int
    entry_price: float
    bars: int = Field(description="Bars since its entry's")
    change: float = Field(description="The last close against the entry, by its side (a ratio)")


class TicketForecast(BaseModel):
    horizon: int = Field(description="Bars ahead: the profile's")
    p_up: float = Field(description="%")
    expected: float = Field(description="%, a log return")


class TicketNews(BaseModel):
    count: float = Field(description="Headlines on the last closed bar")
    unusual: bool
    ratio: float | None = Field(description="Against the usual")


class TicketFilter(BaseModel):
    """The meta-label filter's line (AG6, ADR 0097): shown only, the ticket does not change."""

    status: Literal["ready", "computing", "failed"]
    note: str | None = Field(default=None, description="No filter: why")
    take: bool | None = None
    p: float | None = Field(default=None, description="P(earn): the trade earns after costs")
    model: Literal["none", "linear", "gam"] | None = None
    epv: float | None = Field(default=None, description="Events per parameter at its refit")


class TicketBreak(BaseModel):
    """The relationships lab's line (QB5, ADR 0149): the stock's correlation with its sector ETF
    against its own range, from the stored run; shown only, the ticket does not change."""

    state: Literal["break", "outside", "inside", "no_range"]
    etf: str
    rho: float | None
    lower: float | None
    as_of: date = Field(description="The run's last closed session")


class Ticket(BaseModel):
    symbol: str
    name: str
    action: Action
    side: int = Field(description="The side it leaves the sleeve on: 1 long, -1 short, 0 flat")
    reason: str = Field(description="Why the model closes: exit, time, opposite, session")
    time: str | int = Field(description="The last closed bar, as /api/bars")
    close: float = Field(description="Its close")
    in_sample: bool = Field(description="That bar is within the data the model was chosen on")
    provisional: bool = Field(description="That bar may still change (today's, not final yet)")
    order: TicketOrder | None = Field(description="Null for a hold")
    reference: float | None = Field(
        description="An entry's price for the size and the exits: the order's, or the last close"
    )
    exits: TicketExits | None
    size: TicketSize | None = Field(description="An entry's; null with `unsized`, or no entry")
    unsized: bool = Field(description="An entry the sleeve's capital cannot size (no unit, no VaR)")
    held: TicketHeld | None
    forecast: TicketForecast | None
    expected_value: float | None = Field(description="%, after costs (ADR 0089)")
    regime: Label | None
    volatility_percentile: float | None
    news: TicketNews | None
    evidence: SymbolEvidence | None
    filter: TicketFilter | None = Field(
        default=None, description="The meta-label filter's line (AG6); null: none for a close"
    )
    relation: TicketBreak | None = Field(
        default=None, description="The correlation break line (QB5); null: not in the last run"
    )


def _last(values: object, at: int) -> float | None:
    """A series' value at bar ``at``; None where it has none."""
    value = float(np.asarray(values, dtype=np.float64)[at])
    return value if math.isfinite(value) else None


def _exits(p: Position, r: SleeveRun) -> TicketExits:
    exits = r.frozen.strategy.exits
    return TicketExits(
        stop=p.stop,
        target=p.target,
        second_target=p.target2,
        first_share=None if p.target2 is None else exits.first_share,
        trailing=p.trail,
        break_even=p.even,
        time_stop_bars=exits.time_stop_bars,
    )


def _order(o: Order, r: SleeveRun, times: Times) -> TicketOrder:
    entry = r.frozen.strategy.entry
    priced = o.price is not None
    return TicketOrder(
        kind=o.kind,
        price=o.price,
        limit=o.limit,
        time_in_force=entry.time_in_force if priced else None,
        bars=entry.bars if priced else None,
        placed=times[o.index],
        waiting=o.index < len(r.frame) - 1,
    )


def ticket_of(r: SleeveRun, evidence: SymbolEvidence | None) -> Ticket | None:
    """``r``'s ticket at its last closed bar (the module docstring); None: nothing to do."""
    result, strategy = r.traded.result, r.frozen.strategy
    waiting, held = result.waiting, result.held
    n = len(r.frame)
    last = n - 1
    close = float(r.frame.close[last])
    times = bar_times(r.frame.time, r.interval)
    action: Action
    side = 0 if held is None else held.side
    order = reference = size = None
    position = held
    unsized = False
    if waiting is not None and waiting.action in ("open", "reverse"):
        side = waiting.side
        # A priced reversal whose close has filled is an entry still resting: nothing to close.
        reverse = waiting.action == "reverse" and held is not None
        action = "reverse" if reverse else "buy" if side == 1 else "sell_short"
        order = _order(waiting, r, times)
        reference = close if waiting.price is None else waiting.price
        capital = r.settings.capital
        position = position_at(
            r.traded.market, strategy.exits, strategy.sizing, capital, n, side, reference
        )
        unsized = position is None
        if position is not None:
            risk = None if position.risk is None else position.notional * position.risk
            size = TicketSize(
                capital=capital, units=position.units, value=position.notional, risk=risk
            )
    elif waiting is not None and held is not None:  # a close
        action, side = "close", 0
        order = _order(waiting, r, times)
    elif held is not None:
        action = "hold"
    else:
        return None
    was = None
    if held is not None:
        was = TicketHeld(
            side="long" if held.side == 1 else "short",
            entry_time=times[held.entry_index],
            entry_price=held.entry_price,
            bars=last - held.entry_index,
            change=held.side * (close / held.entry_price - 1),
        )
    forecast, value = _forecast(r, last), None
    if forecast is not None:
        fee = 100 * FILLS[action] * math.log(1 - r.settings.rate)
        value = side * forecast.expected + fee
    data_end = (r.frozen.data_until - date(1970, 1, 1)).days
    bar = int(r.frame.time[last])
    regime, rank, news = _context(r, last)
    return Ticket(
        symbol=r.info.symbol,
        name=r.info.name,
        action=action,
        side=side,
        reason="" if waiting is None else waiting.reason,
        time=times[last],
        close=close,
        in_sample=bool(bar_days(r.frame, r.interval)[last] <= data_end),
        provisional=r.provisional_from is not None and bar >= r.provisional_from,
        order=order,
        reference=reference,
        # A close leaves no position: its exits are no longer orders to keep.
        exits=None if position is None or action == "close" else _exits(position, r),
        size=size,
        unsized=unsized,
        held=was,
        forecast=forecast,
        expected_value=value,
        regime=regime,
        volatility_percentile=rank,
        news=news,
        evidence=evidence,
    )


def _forecast(r: SleeveRun, at: int) -> TicketForecast | None:
    params = FORECAST[r.frozen.strategy.profile]
    try:
        out = r.indicators("forecast", None, params)
    except ValueError:  # bars the forecast cannot read
        return None
    p_up, expected = _last(out["p_up"], at), _last(out["expected"], at)
    if p_up is None or expected is None:
        return None
    return TicketForecast(horizon=int(params["horizon"]), p_up=p_up, expected=expected)


def _context(r: SleeveRun, at: int) -> tuple[Label | None, float | None, TicketNews | None]:
    """The regime, the volatility percentile and the news at bar ``at``: each None where its
    indicator has no value there."""

    def read(indicator: str, *outputs: str) -> list[float | None]:
        try:
            out = r.indicators(indicator, None, {})
        except ValueError:
            return [None] * len(outputs)
        return [_last(out[name], at) for name in outputs]

    (regime,) = read("regime", "regime")
    (rank,) = read("hv_percentile", "rank")
    count, unusual, ratio = read("news", "count", "unusual", "ratio")
    news = None if count is None else TicketNews(count=count, unusual=bool(unusual), ratio=ratio)
    return None if regime is None else LABELS.get(float(np.sign(regime))), rank, news


def ranked(tickets: list[Ticket]) -> list[Ticket]:
    """In a board's order (the module docstring)."""

    def above_holding(t: Ticket) -> float:
        e = t.evidence
        if e is None or e.holdout_return is None or e.holdout_hold_return is None:
            return -math.inf
        return e.holdout_return - e.holdout_hold_return

    def key(t: Ticket) -> tuple[bool, float, float, str]:
        value = -math.inf if t.expected_value is None else t.expected_value
        return t.action == "hold", -value, -above_holding(t), t.symbol

    return sorted(tickets, key=key)
