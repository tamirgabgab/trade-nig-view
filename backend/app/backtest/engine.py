r"""The backtest engine (B1, ADR 0037): one symbol, one strategy, bar by bar.

**Orders.** Signals are read at the close of bar :math:`t`; the orders they make fill at the open
of bar :math:`t + 1`. An entry is refused at its open when the trade cap of that bar's period
(the profile's day, week, month or year) is used up; it is counted, never silently dropped.

**Same-bar fills** (C0, ADR 0038; ``fills``, for calendar rules, which are known before the bar):
a signal of bar :math:`t` that fills at its **open** is taken right after the orders of that open
(an exit first, then, when flat, an entry; not in the Day profile's last minutes); one that fills
at its **close** right after the session end, before the mark. Both entries on one bar take no
side; none takes the side just closed at that same price. Only next-open signals make reversal
decisions and conflicts. The time stop counts whole bars held (a close entry from the next bar).

**Size** (B3, ADR 0046; ``Sizing``, never more than the equity :math:`E`, flat when it enters):
``equity`` :math:`M = E\,v/100`; ``money`` :math:`M = v`; ``units`` :math:`M = v\,p`; ``risk``
:math:`M = E\,v/100 \cdot p/d` (:math:`d` the stop's distance: the stop loses :math:`v\%` of
:math:`E`); ``volatility`` :math:`M = E\,v/100 / \sigma` (:math:`\sigma` the HAR forecast a year at
the bar before); with ``var_cap`` also :math:`M \le E\,k/100 / \mathrm{VaR}` (the side's one-bar
99 % VaR at the bar before). :math:`u = M / p` units, rounded down for stocks and ETFs. A size that
cannot be computed (no stop level, no forecast yet) or rounds to nothing opens nothing (counted).

**Costs:** each fill moves against the order by the slippage (a fraction of the price, and a
fraction of the previous bar's range) and pays the commission: :math:`c` times its traded value,
plus so much a unit and a fill. With a measured spread (``Market.half_spread``, A4b) a fill also
moves by half the bid-ask spread of its instant, a fraction of the price: the bar's open, its
close, or for a level hit inside the bar the wider of the two (when it was hit is not known). A
short pays its borrow a year, a fraction of its value at each close it is held (:math:`b / B` a
bar). The equity is :math:`\text{cash} + s\,u\,P` for side
:math:`s = \pm 1`; with the defaults (all the equity, :math:`c` alone) a long round trip from
:math:`p` to :math:`q` returns :math:`(1-c)\,q/p - c - 1` and a short one
:math:`1 - c - (1+c)\,q/p`. A trade's return is its net profit over its entry's traded value.
The reversal and conflict decisions and the hindsight below take :math:`c` as the commission plus
the slippage by the price.

**Auction fills** (E7, ADR 0077; ``Settings.auction_fills``, ``Market.auction``): every fill at a
session's open takes the listing exchange's official opening auction price, and every fill at a
session's close its official closing one (what market-on-open and market-on-close orders get),
in place of the bar's open and close, and pays no half spread there; the marks and the decisions
read the same prices. A daily bar opens and closes a session; an intraday bar where it starts at
the open or ends at the close. A session end without a stored auction fills at the bar's own
price, as without the setting, and is counted by why (``Decisions.fell_back``).

**Trading halts** (E8, ADR 0078; ``BarFrame.halt``, always on where one is recorded): nothing
fills during a halt. A bar wholly inside one trades nothing: its open's orders and its stops wait
for the next bar, and its signals are not acted on, as it brings no new price (it is marked at its
close, the last price before the halt). A
bar whose close lies in a halt fills nothing at it: the session end and the calendar fills of
that close move to the next bar's open, the first price after the halt. A stop or a target that
a halt inside a bar jumped over (the last price before it on one side of the level, the first
after it on the other) fills at the first price after it. A bar that opens in a halt needs
nothing: its open is the first trade after it. Each fill moved is counted (``Decisions.halted``);
an order decided flat at a held close does not open over the position its moved fills opened.

**Exits inside a bar** (stop, target, trailing stop; levels from the fill price, the ATR of the
signal bar, the trailing level moved by each bar's extreme only after that bar): the open first,
so a gap through a level fills at the open; when the stop and the target are both inside one bar,
the **stop** fills (conservative). A position opened at an open can be stopped in that bar.

**At the close**, in this order: the Day profile's session end (flat at that bar's close; a position
still held at a new session's first open, after an early close, is closed there); then
the signals. In a position its own exit signal or the time stop closes it, and an opposite entry
on that bar reverses it. An opposite entry alone (with ``exits.on_opposite``) is a **reversal
decision**: reverse, close or hold, by what each earned after earlier opposite entries whose
window of :math:`H` bars has ended (:math:`p_0` the next open, :math:`p_1` the close :math:`H` bars
on, :math:`g = p_1 / p_0`):

.. math::
    \text{hold} = \ln g_s,\quad \text{close} = \ln(1-c),\quad
    \text{reverse} = 2\ln(1-c) + \ln g_{-s},\qquad g_{+1} = g,\ g_{-1} = 2 - g

The best mean decides once ``decide_after`` windows have ended; before, it reverses. Flat, when
both entries fire (a **conflict**), the side whose closed trades earned the higher net annual
return :math:`\exp\!\big(\tfrac{\sum \ln(1+r_i)}{\sum b_i}\,B\big) - 1` (bars :math:`b_i`, bars a
year :math:`B`; compared by the log rate, which orders them the same) is taken once each side has
``decide_after`` closed trades; before, neither.

**Hindsight** (``hindsight=True``): the same run, but each reversal and conflict decision is made
with its own **future** window (a conflict's side pays its entry and its exit). Not achievable: a
ceiling to compare with, never a result.

**Ruin:** when a fill leaves no equity (a short gapping through its stop), trading stops there.

A position still open after the last bar is closed at its close (``open_at_end``; the equity
marked at that close before, ``Run.marked``).

**The record** (AG0, ADR 0086): every order a close makes for the next open (``Run.orders``) and
every fill (``Run.executions``: its bar, where in it, the units and the price). With
``decide_last`` the last bar's close decides too, as every other close does: its order waits for
a bar that is not there yet (the paper agent's order for the next open). Nothing else changes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal, Protocol

import numpy as np
import numpy.typing as npt

from app.data.halts import AFTER, BEFORE, FROZEN, HELD_CLOSE
from app.models.bars import BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

from .signals import SIGNAL_NAMES, Signals
from .strategy import Exits, Fill, Level, Sizing

BoolArray = npt.NDArray[np.bool_]
AT_OPEN, AT_CLOSE, INSIDE = 0, 1, 2  # where in its bar a fill happens
Action = Literal["reverse", "close", "hold"]
OrderAction = Literal["open", "close", "reverse"]
ACTIONS: tuple[Action, ...] = ("reverse", "close", "hold")  # ties go to the first


@dataclass(frozen=True, slots=True)
class Fills:
    """When each signal fills: the next open (default) or its own bar's open or close."""

    long_entry: Fill = "next_open"
    long_exit: Fill = "next_open"
    short_entry: Fill = "next_open"
    short_exit: Fill = "next_open"

    def only(self, signals: Signals, when: Fill) -> Signals:
        """The signals that fill ``when`` (the others never fire)."""
        return Signals(
            *(getattr(signals, name) & (getattr(self, name) == when) for name in SIGNAL_NAMES)
        )


#: Why a fill at a session's open or close took the bar's price, not an auction's (E7).
FELL_BACK = ("market", "before_2016", "not_downloaded")


@dataclass(frozen=True, slots=True, eq=False)
class AuctionFills:
    """The prices a run's fills at a session's open and close take (E7): the bars' open and close
    with the official auctions' put in, where each end is an auction's (no spread is paid there),
    and why a session's end has none (0, else 1 + its index in ``FELL_BACK``)."""

    open: FloatArray
    close: FloatArray
    official: tuple[BoolArray, BoolArray]
    missed: tuple[IntArray, IntArray]


class MeasuredSpread(Protocol):
    """Half the measured bid-ask spread of a symbol's bars (``app.backtest.measured``)."""

    def halves(self, info: SymbolInfo, times: IntArray) -> tuple[FloatArray, FloatArray] | None: ...


class RealizedForecast(Protocol):
    """The HAR-RV forecast a volatility sizing reads (E6, ``app.api.realized``)."""

    def variance(self, info: SymbolInfo, frame: BarFrame, interval: Interval) -> FloatArray: ...

    def note(self, info: SymbolInfo) -> str | None: ...


@dataclass(frozen=True, slots=True)
class Settings:
    capital: float = 100_000.0
    cost: float = 0.0005  # commission, a fraction of each fill's traded value
    decide_after: int = 5
    reversal_window: int = 20
    per_unit: float = 0.0  # commission a unit, each fill
    per_fill: float = 0.0  # commission a fill
    slippage: float = 0.0  # a fraction of the price, against each fill
    slippage_range: float = 0.0  # a fraction of the previous bar's high - low, against each fill
    borrow: float = 0.0  # a short's borrow a year, a fraction of its value
    # Half the measured spread, per symbol (A4b); None charges none. Set for intraday runs only.
    spread: MeasuredSpread | None = field(default=None, compare=False)
    # The HAR-RV forecast of a sizing that asks for it (E6); None: such a sizing opens nothing.
    realized: RealizedForecast | None = field(default=None, compare=False)
    # A session's open and close fill at its official auctions where stored (E7).
    auction_fills: bool = False

    def fee(self, units: float, value: float) -> float:
        """The commission of a fill of ``units`` worth ``value``."""
        return self.cost * value + self.per_unit * units + self.per_fill

    def slipped(self, price: float, buy: int, spread: float, half: float = 0.0) -> float:
        """``price`` moved against a buy (1) or a sale (-1); ``spread``: the previous bar's
        high - low; ``half``: half the measured bid-ask spread at the fill, a fraction of the
        price."""
        moved = price * (1 + buy * (self.slippage + half)) + buy * self.slippage_range * spread
        return max(moved, 0.0)  # a sale's slippage takes at most its whole price


@dataclass(frozen=True, slots=True, eq=False)
class Market:
    """The bars and what the profile adds to them, one value per bar."""

    frame: BarFrame
    atr: FloatArray
    period: IntArray  # the trade cap's period of each bar
    session_end: BoolArray  # Day: flat at this bar's close
    no_entry: BoolArray  # Day: a signal on this bar opens nothing
    session_open: BoolArray  # Day: a new session's first bar (flat at its open if still held)
    bars_per_year: float
    whole_units: bool = False  # stocks and ETFs trade in whole units
    vol: FloatArray | None = None  # the volatility forecast a year at each close (sizing)
    var_long: FloatArray | None = None  # one-bar 99 % VaR of a long, a fraction, at each close
    var_short: FloatArray | None = None
    # Half the measured bid-ask spread, a fraction of the price, at each bar's open and at its
    # close (A4b); None charges none.
    half_spread: tuple[FloatArray, FloatArray] | None = None
    auction: AuctionFills | None = None  # with the auction fills (E7)


@dataclass(frozen=True, slots=True)
class Trade:
    side: int
    entry_index: int
    entry_price: float
    exit_index: int
    exit_price: float
    reason: str
    bars: int
    pnl: float
    ret: float  # net of both fills' costs
    r_multiple: float | None  # ret over the initial stop distance (null without a stop)
    mae: float  # the worst move of the position while held (as a return)
    mfe: float  # the best


@dataclass(slots=True)
class Decisions:
    skipped_by_cap: int = 0
    conflicts: int = 0
    conflict_long: int = 0
    conflict_short: int = 0
    conflict_none: int = 0
    opposite: int = 0
    unsized: int = 0  # entries whose size could not be computed or rounded to nothing
    #: Fills at a session's open or close at the bar's price for want of an auction, by why (E7).
    fell_back: dict[str, int] = field(default_factory=dict[str, int])
    halted: int = 0  # fills a trading halt moved (E8)
    reversed: int = 0
    closed: int = 0
    held: int = 0
    #: Mean net annual return of each reversal action over the ended windows (at the end).
    scores: dict[str, float] = field(default_factory=dict[str, float])


@dataclass(frozen=True, slots=True)
class Order:
    """An order made at bar ``index``'s close for the next open: ``side`` the side it opens (0 for
    a close)."""

    index: int
    action: OrderAction
    side: int
    reason: str


@dataclass(frozen=True, slots=True)
class Execution:
    """A fill: bar ``index``, ``at`` its open, its close or inside it; ``side`` the position's,
    ``opening`` an entry (else an exit, with its ``reason``)."""

    index: int
    at: int
    side: int
    opening: bool
    units: float
    price: float
    reason: str


@dataclass(frozen=True, slots=True, eq=False)
class Run:
    equity: FloatArray  # at each close from ``start``
    in_market: BoolArray  # a position was held during the bar
    trades: list[Trade]
    decisions: Decisions
    open_at_end: bool
    marked: float  # the equity at the last close before a position still open was closed there
    orders: list[Order] = field(default_factory=list[Order])
    executions: list[Execution] = field(default_factory=list[Execution])


@dataclass(slots=True)
class _Position:
    side: int
    units: float
    entry_index: int
    entry_price: float
    equity_before: float
    notional: float  # the entry's traded value
    stop: float | None
    target: float | None
    trail: float | None
    trail_distance: float
    risk: float | None
    low: float
    high: float
    at_close: bool = False  # entered at a close: its first whole bar is the next one


def _distance(level: Level | None, price: float, atr: float) -> float | None:
    if level is None:
        return None
    d = price * level.value / 100 if level.kind == "percent" else atr * level.value
    return d if math.isfinite(d) and d > 0 else None  # no ATR yet: no level


def _log_growth(g: float, side: int) -> float:
    """ln of the equity factor of a whole-equity position over a price factor ``g``."""
    return math.log(g) if side == 1 else math.log(max(2.0 - g, 1e-12))


def action_scores(g: float, held: int, cost: float) -> dict[Action, float]:
    """Log growth of each reversal action over one window (``held``: the side being held)."""
    fee = math.log(1.0 - cost)
    return {
        "reverse": 2 * fee + _log_growth(g, -held),
        "close": fee,
        "hold": _log_growth(g, held),
    }


def _best(scores: dict[Action, float]) -> Action:
    return max(ACTIONS, key=lambda a: scores[a])  # max keeps the first of equal ones


def annual(log_rate: float, bars_per_year: float) -> float:
    """``exp(rate B) - 1``, the net annual return of a log rate a bar; inf past a float's range."""
    x = log_rate * bars_per_year
    return math.expm1(x) if x < 700 else math.inf  # noqa: PLR2004 - exp(709) is the float limit


def run(  # noqa: PLR0912, PLR0915 - one bar loop, one state; the docstring is the map
    market: Market,
    signals: Signals,
    exits: Exits,
    max_trades: int,
    settings: Settings,
    start: int = 0,
    *,
    fills: Fills | None = None,
    hindsight: bool = False,
    sizing: Sizing | None = None,
    stops: FloatArray | None = None,
    decide_last: bool = False,
) -> Run:
    """Trade ``signals`` on ``market`` from bar ``start`` (the signals cover all bars).

    ``stops`` (B6's practice): the stop, % of the fill, of an entry filled at each bar; where NaN
    (or without it), the exits' stop. ``decide_last`` (AG0): the last close decides too."""
    size = sizing or Sizing()
    when = fills or Fills()
    at_open, at_close = when.only(signals, "open"), when.only(signals, "close")
    signals = when.only(signals, "next_open")  # the rest of the loop: decisions at the close
    f = market.frame
    o, h, lo, c = f.open, f.high, f.low, f.close
    auction = market.auction
    if auction is not None:  # a session's official open and close in place of the bar's (E7)
        o, c = auction.open, auction.close
    halt = f.halt  # where a trading halt keeps a fill from the bar's price (E8)
    n = len(f)
    # The decisions and the hindsight price a fill at its proportional costs (commission and
    # slippage by the price); the fixed ones, the range slippage and the borrow need the trade.
    cost, horizon = settings.cost + settings.slippage, settings.reversal_window
    bpy = market.bars_per_year
    cash = settings.capital
    pos: _Position | None = None
    pending: tuple[str, int, str] | None = None  # (close | open | reverse, new side, reason)
    carried: int | None = None  # the bar whose close's calendar fills a halt moved to an open
    waited = False  # a halt held the order pending
    trades: list[Trade] = []
    orders: list[Order] = []
    executions: list[Execution] = []
    dec = Decisions()
    cap_used: dict[int, int] = {}
    closed: dict[int, list[tuple[float, int]]] = {1: [], -1: []}
    events: list[tuple[int, int]] = []  # (bar, side held) of each opposite entry
    scored = 0
    sums: dict[Action, float] = dict.fromkeys(ACTIONS, 0.0)
    equity = np.empty(n - start)
    in_market = np.zeros(n - start, dtype=np.bool_)
    ruined = False

    def window(t: int) -> float | None:
        """Price factor from the open after ``t`` to the close ``horizon`` bars on."""
        if t + 1 >= n:
            return None
        return float(c[min(t + horizon, n - 1)] / o[t + 1])

    half_open, half_close = market.half_spread or (None, None)

    def fill(t: int, buy: int, price: float, at: int = AT_OPEN) -> float:
        """The fill of ``price`` at bar ``t``'s open, its close, or a level inside it (which
        pays the wider of the bar's two ends: when it was hit is not known)."""
        half = 0.0
        if half_open is not None and half_close is not None:
            ends = float(half_open[t]), float(half_close[t])
            half = max(ends) if at == INSIDE else ends[at]
        if auction is not None and at != INSIDE and auction.official[at][t]:
            half = 0.0  # an auction's price: no spread to cross (ADR 0055)
        gap = float(h[t - 1] - lo[t - 1]) if t > 0 else 0.0
        return settings.slipped(price, buy, gap, half)

    def fell_back(t: int, at: int) -> None:
        """Count a fill at bar ``t``'s session end that took the bar's price for want of its
        auction (E7), once the fill is made."""
        if auction is not None and at != INSIDE and (why := int(auction.missed[at][t])):
            key = FELL_BACK[why - 1]
            dec.fell_back[key] = dec.fell_back.get(key, 0) + 1

    fee = settings.fee

    def close_at(
        t: int, price: float, reason: str, include_bar: bool, at: int | None = None
    ) -> None:
        """Close at ``price`` in bar ``t``; ``at``: where in the bar (its close when the bar
        counts, else its open)."""
        nonlocal cash, pos
        assert pos is not None  # noqa: S101 - callers check
        if include_bar:
            pos.low, pos.high = min(pos.low, float(lo[t])), max(pos.high, float(h[t]))
        where = int(include_bar) if at is None else at
        price = fill(t, -pos.side, price, where)
        fell_back(t, where)
        executions.append(Execution(t, where, pos.side, False, pos.units, price, reason))
        value = pos.units * price
        cash = cash + pos.side * value - fee(pos.units, value)  # in the golden model's order
        ret = (cash - pos.equity_before) / pos.notional
        bars = t - pos.entry_index + (1 if include_bar else 0)
        down, up = pos.low / pos.entry_price - 1.0, pos.high / pos.entry_price - 1.0
        trades.append(
            Trade(
                side=pos.side,
                entry_index=pos.entry_index,
                entry_price=pos.entry_price,
                exit_index=t,
                exit_price=price,
                reason=reason,
                bars=bars,
                pnl=cash - pos.equity_before,
                ret=ret,
                r_multiple=None if pos.risk is None else ret / pos.risk,
                mae=down if pos.side == 1 else -up,
                mfe=up if pos.side == 1 else -down,
            )
        )
        closed[pos.side].append((math.log(max(1.0 + ret, 1e-12)), bars))
        pos = None

    def units_for(t: int, side: int, price: float, stop: float | None) -> float:
        """The units of an entry at ``price`` (0: none), by ``size`` (the module docstring)."""
        v = size.value
        before = t - 1 if t > 0 else None
        match size.kind:
            case "equity":
                money = cash * v / 100
            case "money":
                money = v
            case "units":
                money = v * price
            case "risk":
                money = cash * v / 100 * price / stop if stop else math.nan
            case "volatility":
                vol = market.vol[before] if market.vol is not None and before is not None else 0.0
                money = cash * v / 100 / vol if vol > 0 else math.nan
        money = min(money, cash)
        if size.var_cap is not None:
            var = market.var_long if side == 1 else market.var_short
            q = float(var[before]) if var is not None and before is not None else math.nan
            if math.isnan(q):  # no VaR yet: no size
                money = math.nan
            elif q > 0:  # a VaR of zero (no losing bar in 250) cannot bind
                money = min(money, cash * size.var_cap / 100 / q)
        if not money > 0:  # NaN too: a size that could not be computed
            return 0.0
        if not market.whole_units:
            return money / price
        # A ratio within 1e-12 of a whole number is that number: 3 units at p is money 3p, and
        # 3p / p can be 2.9999999999999996 in floats (V7-8).
        return math.floor(money / price * (1 + 1e-12))

    def open_at(t: int, side: int, price: float, at_close: bool = False) -> None:
        nonlocal cash, pos
        price = fill(t, side, price, int(at_close))
        atr = float(market.atr[t - 1]) if t > 0 else math.nan
        own = math.nan if stops is None else float(stops[t])
        stop = price * own / 100 if own > 0 else _distance(exits.stop, price, atr)
        target = _distance(exits.target, price, atr)
        trail = _distance(exits.trailing, price, atr)
        units = units_for(t, side, price, stop)
        if units <= 0:
            dec.unsized += 1
            return
        fell_back(t, int(at_close))
        executions.append(Execution(t, int(at_close), side, True, units, price, ""))
        notional = units * price
        before = cash
        cash = cash - side * notional - fee(units, notional)  # a long pays, a short receives
        pos = _Position(
            side=side,
            units=units,
            entry_index=t,
            entry_price=price,
            equity_before=before,
            notional=notional,
            stop=None if stop is None else price - side * stop,
            target=None if target is None else price + side * target,
            trail=None if trail is None else price - side * trail,
            trail_distance=trail or 0.0,
            risk=None if stop is None else stop / price,
            low=price,
            high=price,
            at_close=at_close,
        )
        cap_used[int(market.period[t])] = cap_used.get(int(market.period[t]), 0) + 1

    def enter(t: int, side: int, price: float, at_close: bool = False) -> None:
        """An entry at ``price``, unless the trade cap of bar ``t``'s period is used up."""
        if cap_used.get(int(market.period[t]), 0) >= max_trades:
            dec.skipped_by_cap += 1
        else:
            open_at(t, side, price, at_close)

    def same_bar(
        t: int,
        fired: Signals,
        price: float,
        at_close: bool,
        late: bool,
        left: int,
        signal_bar: int | None = None,
    ) -> None:
        """A calendar rule's exit, then (flat) its entry, at bar ``t``'s open or close: the
        signals of ``signal_bar`` (by default ``t``; the bar before, when a halt moved its close's
        fills to this open).

        An exit at the open takes only a position held from before it: one opened at that same
        open (an order of the last close) would close at its own price, paying two fees. For the
        same reason no entry takes the side that was just closed at this price (``left``).
        """
        i = t if signal_bar is None else signal_bar
        exits_now = fired.long_exit if pos is not None and pos.side == 1 else fired.short_exit
        if pos is not None and (at_close or pos.entry_index < t) and bool(exits_now[i]):
            left = pos.side
            close_at(t, price, "exit", at_close)
        if pos is not None or cash <= 0 or late:
            return
        long_e, short_e = bool(fired.long_entry[i]), bool(fired.short_entry[i])
        if long_e and short_e:
            dec.conflicts += 1
            dec.conflict_none += 1
        elif long_e or short_e:
            side = 1 if long_e else -1
            if side != left:
                enter(t, side, price, at_close)

    def order(t: int, action: OrderAction, side: int, reason: str) -> None:
        """Bar ``t``'s close orders ``action`` at the next open."""
        nonlocal pending
        pending = (action, side, reason)
        orders.append(Order(t, action, side, reason))

    def fills_since(mark: tuple[int, _Position | None]) -> int:
        """The fills since ``mark`` (the trades and the position then): each trade closed, and
        a position opened."""
        return len(trades) - mark[0] + (pos is not None and pos is not mark[1])

    def through(t: int, level: float, toward: int) -> float:
        """Where ``level`` fills in bar ``t``: at the first price after a halt inside the bar
        that jumped over it toward the fill (``toward``: +1 up, -1 down), else at the level."""
        if halt is not None:
            b, a = float(halt[t, BEFORE]), float(halt[t, AFTER])
            if toward * (b - level) < 0 < toward * (a - level):  # never with a NaN
                dec.halted += 1
                return a
        return level

    def risk_exit(t: int) -> None:
        """Stop (or trailing stop) and target inside bar ``t``: the open first, then the stop."""
        assert pos is not None  # noqa: S101 - callers check
        s = pos.side
        levels = [x for x in (pos.stop, pos.trail) if x is not None]
        stop = (max(levels) if s == 1 else min(levels)) if levels else None
        why = "trailing" if stop is not None and stop == pos.trail else "stop"
        first = float(o[t])
        worst, best = (float(lo[t]), float(h[t])) if s == 1 else (float(h[t]), float(lo[t]))
        # s * (price - level) <= 0: the price is at or beyond the level against the position.
        if stop is not None and s * (first - stop) <= 0:
            close_at(t, first, why, True, AT_OPEN)  # a gap through the stop
        elif pos.target is not None and s * (first - pos.target) >= 0:
            close_at(t, first, "target", True, AT_OPEN)
        elif stop is not None and s * (worst - stop) <= 0:
            close_at(t, through(t, stop, -s), why, True, INSIDE)
        elif pos.target is not None and s * (best - pos.target) >= 0:
            close_at(t, through(t, pos.target, s), "target", True, INSIDE)

    def score_ended(t: int) -> None:
        """Add the opposite entries whose window has ended by bar ``t``'s close to the sums."""
        nonlocal scored
        while scored < len(events) and events[scored][0] + horizon <= t:
            s, side = events[scored]
            for a, v in action_scores(float(c[s + horizon] / o[s + 1]), side, cost).items():
                sums[a] += v
            scored += 1

    def reversal(t: int, held: int) -> Action:
        if hindsight:
            g = window(t)
            return "reverse" if g is None else _best(action_scores(g, held, cost))
        score_ended(t)
        return "reverse" if scored < settings.decide_after else _best(sums)

    def conflict(t: int) -> int:
        if hindsight:
            g = window(t)
            if g is None:
                return 0
            fee = 2 * math.log(1.0 - cost)  # a side costs its entry and its exit
            long_, short = fee + _log_growth(g, 1), fee + _log_growth(g, -1)
            return 0 if max(long_, short) <= 0 else (1 if long_ >= short else -1)
        if min(len(closed[1]), len(closed[-1])) < settings.decide_after:
            return 0
        # The log rate a bar orders the sides as their annual returns do, without overflowing.
        rate = {s: sum(r for r, _ in closed[s]) / sum(b for _, b in closed[s]) for s in (1, -1)}
        return 0 if rate[1] == rate[-1] else (1 if rate[1] > rate[-1] else -1)

    for t in range(start, n):
        if halt is not None and halt[t, FROZEN]:  # nothing trades in a bar wholly in a halt
            if pos is not None and market.session_end[t] and pending is None:
                order(t, "close", 0, "session")
            waited = waited or pending is not None
            in_market[t - start] = pos is not None
            equity[t - start] = cash + (0.0 if pos is None else pos.side * pos.units * float(c[t]))
            continue
        before = len(trades), pos  # to count the fills a halt moved to this open
        if market.session_open[t]:  # after a close nobody announced (Day): nothing carries over
            if pos is not None:
                close_at(t, float(o[t]), "session", False)
            pending = carried = None
        left_open = 0  # the side an order of the last close closed at this open
        held_close = halt is not None and bool(halt[t, HELD_CLOSE])
        if carried is not None:  # the last close's calendar fills, which a halt kept from it
            same_bar(t, at_close, float(o[t]), False, bool(market.no_entry[carried]), 0, carried)
            dec.halted += fills_since(before)
            before, carried = (len(trades), pos), None
        if pending is not None:
            action, side, reason = pending
            pending = None
            if pos is not None and action in ("close", "reverse"):
                left_open = pos.side
                close_at(t, float(o[t]), reason, False)
            # No equity: ruined at the mark below. A position: a moved fill opened it (above).
            if action in ("open", "reverse") and cash > 0 and pos is None:
                enter(t, side, float(o[t]))
        if waited:  # the orders a halt held: each fill of theirs a halt moved
            dec.halted += fills_since(before)
            waited = False
        # An entry at this open would fill in the Day profile's last minutes of a session.
        late_open = t > 0 and bool(market.no_entry[t - 1]) and not market.session_open[t]
        same_bar(t, at_open, float(o[t]), False, late_open, left_open)
        if pos is not None:
            in_market[t - start] = True
            risk_exit(t)
        if pos is not None:
            pos.low, pos.high = min(pos.low, float(lo[t])), max(pos.high, float(h[t]))
            if pos.trail is not None:
                d = pos.trail_distance
                pos.trail = (
                    max(pos.trail, float(h[t]) - d)
                    if pos.side == 1
                    else min(pos.trail, float(lo[t]) + d)
                )
            if market.session_end[t]:
                if held_close:  # its close is the last price before a halt: the next open
                    order(t, "close", 0, "session")
                    waited = True
                else:
                    close_at(t, float(c[t]), "session", True)
        if held_close:
            carried = t
        else:
            same_bar(t, at_close, float(c[t]), True, bool(market.no_entry[t]), 0)
        if pos is not None and pos.side == -1 and settings.borrow > 0 and bpy > 0:
            cash -= settings.borrow / bpy * pos.units * float(c[t])  # this bar's borrow
        mark = cash if pos is None else cash + pos.side * pos.units * float(c[t])
        if mark <= 0:  # whichever fill lost it all (a gap at the open, or the close)
            if pos is not None:
                close_at(t, float(c[t]), "ruin", True)
            ruined = True
            mark = cash
        equity[t - start] = mark
        if ruined:
            equity[t - start + 1 :] = mark
            break
        if t == n - 1 and not decide_last:
            continue

        long_e, short_e = bool(signals.long_entry[t]), bool(signals.short_entry[t])
        if pos is not None:
            s = pos.side
            own = bool((signals.long_exit if s == 1 else signals.short_exit)[t])
            # Whole bars held: a position entered at a close starts counting on the next bar.
            held = t - pos.entry_index + (0 if pos.at_close else 1)
            timed = exits.time_stop_bars is not None and held >= exits.time_stop_bars
            opposite = (short_e and not long_e) if s == 1 else (long_e and not short_e)
            if own or timed:
                reason = "exit" if own else "time"
                can_open = opposite and not market.no_entry[t]
                if can_open:
                    order(t, "reverse", -s, reason)
                else:
                    order(t, "close", 0, reason)
            elif opposite and exits.on_opposite:
                dec.opposite += 1
                choice = reversal(t, s)
                if choice == "reverse" and market.no_entry[t]:
                    choice = "close"
                if choice == "reverse":
                    dec.reversed += 1
                    order(t, "reverse", -s, "opposite")
                elif choice == "close":
                    dec.closed += 1
                    order(t, "close", 0, "opposite")
                else:
                    dec.held += 1
            if opposite:
                events.append((t, s))
        elif not market.no_entry[t]:
            if long_e and short_e:
                dec.conflicts += 1
                side = conflict(t)
                if side == 1:
                    dec.conflict_long += 1
                elif side == -1:
                    dec.conflict_short += 1
                else:
                    dec.conflict_none += 1
                if side:
                    order(t, "open", side, "")
            elif long_e or short_e:
                order(t, "open", 1 if long_e else -1, "")

    open_at_end, marked = pos is not None, float(equity[-1])
    if pos is not None:
        close_at(n - 1, float(c[n - 1]), "end", True)
        equity[-1] = cash
    if not hindsight:
        score_ended(n - 1)
        if scored:
            dec.scores = {a: annual(sums[a] / (scored * horizon), bpy) for a in ACTIONS}
    return Run(equity, in_market, trades, dec, open_at_end, marked, orders, executions)
