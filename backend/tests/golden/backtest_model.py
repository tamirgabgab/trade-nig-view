"""Golden model of the backtest engine (ADR 0037; sizing and the cost model of B3, ADR 0046),
written from the rules, not from the engine.

Plain Python over lists, one explicit phase after another per bar, state in a dict. Slow and
obvious on purpose; the engine must agree with it to 1e-9 on every bar and every trade.

The priced entry orders, the break-even stop and the scale out (AG1a, ADR 0088) are written here
from their rules too: a limit fills only through its price (at the open when the bar opens beyond
it) and pays the commission alone; a stop fills at the worse of its level and the open, as a
market order; a stop-limit past its limit rests there; in the bar an order fills inside, a loss is
taken when it is possible and a gain only when it is certain.
"""

from __future__ import annotations

import math
from typing import Any

from app.backtest.engine import Entry, Fills, Market, Settings
from app.backtest.signals import Signals
from app.backtest.strategy import Exits, Level, Sizing

ORDER = ["reverse", "close", "hold"]


def _level_distance(level: Level | None, price: float, atr: float) -> float | None:
    if level is None:
        return None
    d = price * level.value / 100.0 if level.kind == "percent" else atr * level.value
    if math.isnan(d) or d <= 0:
        return None
    return d


def _side_log(g: float, side: int) -> float:
    if side == 1:
        return math.log(g)
    return math.log(max(2.0 - g, 1e-12))


def _scores(g: float, held: int, cost: float) -> list[float]:
    fee = math.log(1.0 - cost)
    return [2 * fee + _side_log(g, -held), fee, _side_log(g, held)]  # reverse, close, hold


def _pick(values: list[float]) -> str:
    best = 0
    for i in range(1, 3):
        if values[i] > values[best]:
            best = i
    return ORDER[best]


def golden_run(  # noqa: PLR0912, PLR0915 - a model is one long, plain loop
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
    stops: Any = None,  # a stop % of the fill for an entry filled at each bar (NaN: the exits')
    decide_last: bool = False,  # the last close decides too (its order waits for a later bar)
    entry: Entry | None = None,  # the priced order an entry places (None: market, the next open)
) -> dict[str, Any]:
    mode = fills or Fills()
    sz = sizing or Sizing()

    def fires(name: str, t: int, when: str) -> bool:
        """Signal ``name`` fires at bar ``t`` and fills ``when`` (next_open, open or close)."""
        return bool(getattr(signals, name)[t]) and getattr(mode, name) == when

    f = market.frame
    opens, highs, lows, closes = (
        f.open.tolist(),
        f.high.tolist(),
        f.low.tolist(),
        f.close.tolist(),
    )
    n = len(opens)
    times = [int(x) for x in f.time]
    cost = settings.cost
    decision_cost = settings.cost + settings.slippage  # a fill's proportional costs, for decisions
    big_h = settings.reversal_window
    st: dict[str, Any] = {"cash": settings.capital, "pos": None, "order": None, "rest": None}
    trades: list[dict[str, Any]] = []
    orders: list[tuple[int, str, int, str]] = []  # (bar, action, side opened, reason)
    priced: list[tuple[str, float | None, float | None]] = []  # each order's (kind, price, limit)
    executions: list[dict[str, Any]] = []
    equity: list[float] = []
    held: list[bool] = []
    per_period: dict[int, int] = {}
    finished: dict[int, list[tuple[float, int]]] = {1: [], -1: []}  # (log growth, bars)
    events: list[tuple[int, int]] = []
    counts = dict.fromkeys(
        ["skipped", "conflicts", "c_long", "c_short", "c_none", "opp", "rev", "close", "hold"], 0
    )
    counts["unsized"] = 0
    counts["expired"] = 0
    counts["cancelled"] = 0

    def slipped(t: int, buy: int, price: float, where: str) -> float:
        """The price a buy (1) or a sale (-1) fills at: worse by the slippage, and by half the
        measured bid-ask spread of ``where`` in bar ``t`` the fill is: its ``open``, its ``close``,
        or ``inside`` it (a level: the wider of the two ends, since the moment is not known)."""
        spread = highs[t - 1] - lows[t - 1] if t >= 1 else 0.0
        half = 0.0
        if market.half_spread is not None:
            at_open, at_close = market.half_spread[0][t], market.half_spread[1][t]
            if where == "open":
                half = at_open
            elif where == "close":
                half = at_close
            else:
                half = at_open if at_open > at_close else at_close
        price = price + buy * price * settings.slippage + buy * price * half
        price = price + buy * settings.slippage_range * spread
        return price if price > 0 else 0.0  # a sale never fills below zero

    def commission(units: float, value: float) -> float:
        return cost * value + settings.per_unit * units + settings.per_fill

    totals = [0.0, 0.0, 0.0]
    done = 0
    ruined = False

    def finish(t: int, price: float, why: str, count_bar: bool, where: str = "") -> None:
        p = st["pos"]
        if count_bar:
            p["lo"] = min(p["lo"], lows[t])
            p["hi"] = max(p["hi"], highs[t])
        where = where or ("close" if count_bar else "open")
        price = slipped(t, -p["side"], price, where)  # closing a long sells, a short buys
        executions.append(
            {"index": t, "at": where, "side": p["side"], "opening": False, "units": p["units"]}
            | {"price": price, "reason": why}
        )
        value = p["units"] * price
        if p["side"] == 1:
            st["cash"] = st["cash"] + value - commission(p["units"], value)
        else:
            st["cash"] = st["cash"] - value - commission(p["units"], value)
        r = (st["cash"] - p["before"]) / p["notional"]
        nbars = t - p["at"] + 1 if count_bar else t - p["at"]
        if p["side"] == 1:
            mae, mfe = p["lo"] / p["price"] - 1.0, p["hi"] / p["price"] - 1.0
        else:
            mae, mfe = -(p["hi"] / p["price"] - 1.0), -(p["lo"] / p["price"] - 1.0)
        trades.append(
            {
                "side": p["side"],
                "entry_index": p["at"],
                "entry_price": p["price"],
                "exit_index": t,
                # After a scale out: the average price of all the units sold.
                "exit_price": (p["sold"] + value) / p["size"] if p["sold"] > 0 else price,
                "reason": why,
                "bars": nbars,
                "pnl": st["cash"] - p["before"],
                "ret": r,
                "r_multiple": None if p["risk"] is None else r / p["risk"],
                "mae": mae,
                "mfe": mfe,
            }
        )
        finished[p["side"]].append((math.log(max(1.0 + r, 1e-12)), nbars))
        st["pos"] = None

    def enter(  # noqa: PLR0912
        t: int, side: int, price: float, at_close: bool = False, where: str = ""
    ) -> None:
        """``where`` (a priced order's fill): where in the bar it filled, at ``price`` as it is."""
        before = st["cash"]
        if not where:
            price = slipped(t, side, price, "close" if at_close else "open")
        atr = market.atr[t - 1] if t >= 1 else math.nan
        ds = _level_distance(exits.stop, price, atr)
        if stops is not None and stops[t] > 0:  # this entry's own stop
            ds = price * stops[t] / 100
        dt = _level_distance(exits.target, price, atr)
        dtr = _level_distance(exits.trailing, price, atr)
        dt2 = _level_distance(exits.second_target, price, atr)
        if dt is None or dt2 is None or dt2 <= dt:
            dt2 = None  # no second target beyond the first: no scale out
        dbe = _level_distance(exits.break_even, price, atr)
        # The money the size puts in (NaN: it cannot be computed), never more than the equity.
        if sz.kind == "equity":
            money = before * sz.value / 100
        elif sz.kind == "money":
            money = sz.value
        elif sz.kind == "units":
            money = sz.value * price
        elif sz.kind == "risk":
            money = before * sz.value / 100 * price / ds if ds is not None else math.nan
        else:
            vol = market.vol[t - 1] if market.vol is not None and t >= 1 else 0.0
            money = before * sz.value / 100 / vol if vol > 0 else math.nan
        money = min(money, before)
        if sz.var_cap is not None:
            var = market.var_long if side == 1 else market.var_short
            q = var[t - 1] if var is not None and t >= 1 else math.nan
            if math.isnan(q):
                money = math.nan  # no VaR yet
            elif q > 0:
                money = min(money, before * sz.var_cap / 100 / q)  # zero: the cap cannot bind
        units = money / price if money > 0 else 0.0
        if market.whole_units:  # within 1e-12 of a whole number is that number (V7-8)
            units = float(math.floor(units * (1 + 1e-12)))
        if units <= 0:
            counts["unsized"] += 1
            return
        where = where or ("close" if at_close else "open")
        executions.append(
            {"index": t, "at": where, "side": side, "opening": True, "units": units}
            | {"price": price, "reason": ""}
        )
        notional = units * price
        if side == 1:
            st["cash"] = before - notional - commission(units, notional)
        else:
            st["cash"] = before + notional - commission(units, notional)
        st["pos"] = {
            "side": side,
            "units": units,
            "at": t,
            "price": price,
            "before": before,
            "notional": notional,
            "stop": None if ds is None else (price - ds if side == 1 else price + ds),
            "target": None if dt is None else (price + dt if side == 1 else price - dt),
            "trail": None if dtr is None else (price - dtr if side == 1 else price + dtr),
            "trail_d": 0.0 if dtr is None else dtr,
            "risk": None if ds is None else ds / price,
            "lo": price,
            "hi": price,
            "at_close": at_close,
            "target2": None if dt2 is None else (price + dt2 if side == 1 else price - dt2),
            "even": None if dbe is None else (price + dbe if side == 1 else price - dbe),
            "evened": False,
            "sold": 0.0,
            "size": units,
        }
        key = int(market.period[t])
        per_period[key] = per_period.get(key, 0) + 1

    def same_bar(
        t: int, when: str, price: float, count_bar: bool, late: bool, just_closed: int
    ) -> None:
        """Calendar rules filling at this bar's open or close: the exit, then (flat) the entry."""
        # At the open, only a position held from before that open (not one opened by an order now).
        if st["pos"] is not None and (when == "close" or st["pos"]["at"] < t):
            exit_name = "long_exit" if st["pos"]["side"] == 1 else "short_exit"
            if fires(exit_name, t, when):
                just_closed = st["pos"]["side"]
                finish(t, price, "exit", count_bar)
        if st["pos"] is None and st["cash"] > 0 and not late:
            le, se = fires("long_entry", t, when), fires("short_entry", t, when)
            if le and se:
                counts["conflicts"] += 1
                counts["c_none"] += 1
            elif le or se:
                side = 1 if le else -1
                if side == just_closed:
                    return  # the side just closed at this very price: no new entry
                if per_period.get(int(market.period[t]), 0) >= max_trades:
                    counts["skipped"] += 1
                else:
                    enter(t, side, price, when == "close")

    def capped_entry(
        t: int, side: int, price: float, at_close: bool, where: str, r: dict[str, Any]
    ) -> None:
        """The fill of the resting order ``r``. Refused (the trade cap, or no size): the order
        is over all the same, recorded as cancelled."""
        if per_period.get(int(market.period[t]), 0) >= max_trades:
            counts["skipped"] += 1
        else:
            enter(t, side, price, at_close, where)
        if st["pos"] is None:
            assert entry is not None
            orders.append((t, "cancel", side, "refused"))
            priced.append((entry.kind, r["price"], r["limit"]))

    def end_rest(t: int, action: str, why: str) -> None:
        """The resting order ends unfilled: cancelled or expired, counted and recorded."""
        assert entry is not None
        r = st["rest"]
        st["rest"] = None
        orders.append((t, action, r["side"], why))
        priced.append((entry.kind, r["price"], r["limit"]))
        counts["expired" if action == "expire" else "cancelled"] += 1

    def place(t: int, action: str, side: int, why: str) -> None:
        """The order the close of bar ``t`` makes. Without a priced entry, or to close: for the
        next open. Else the entry rests at this close's price from the next bar (a reversal
        still closes at the next open), in place of the order resting."""
        if entry is None or action == "close":
            st["order"] = (action, side, why)
            orders.append((t, action, side, why))
            priced.append(("market", None, None))
            return
        if action == "reverse":
            st["order"] = ("close", 0, why)
        price = float(entry.long[t] if side == 1 else entry.short[t])
        limits = entry.long_limit if side == 1 else entry.short_limit
        limit = None if limits is None else float(limits[t])
        unpriced = math.isnan(price) or price <= 0
        if limit is not None and (math.isnan(limit) or limit <= 0):
            unpriced = True
        if unpriced:  # no price yet: no order (counted with the unsized)
            counts["unsized"] += 1
            if action == "reverse":
                orders.append((t, "close", 0, why))
                priced.append(("market", None, None))
            return
        if st["rest"] is not None:
            r = st["rest"]
            if r["side"] == side and r["price"] == price and r["limit"] == limit:
                r["placed"] = t  # the very same order: its time in force starts again, no more
                return
            if r["side"] == side:
                why = "replace"
            else:
                end_rest(t, "cancel", "opposite")
        st["rest"] = {"side": side, "price": price, "limit": limit, "placed": t, "live": False}
        orders.append((t, action, side, why))
        priced.append((entry.kind, price, limit))

    def work_rest(t: int) -> str:  # noqa: PLR0911, PLR0912 - a rule a branch
        """The resting order in bar ``t``: "" (no fill inside the bar), "with" (filled inside,
        the price moving the side's way: a stop) or "against" (a limit)."""
        assert entry is not None
        r = st["rest"]
        side, kind = r["side"], entry.kind
        sessions = market.frame.session
        if entry.day and sessions is not None and sessions[t] != sessions[r["placed"] + 1]:
            end_rest(t, "expire", "day")  # its session is over (intraday bars)
            return ""
        if kind == "limit_on_close":
            return ""  # phase 4a
        if kind == "limit_on_open":
            good = opens[t] <= r["price"] if side == 1 else opens[t] >= r["price"]
            if good:
                st["rest"] = None
                capped_entry(t, side, opens[t], False, "open", r)
            else:
                end_rest(t, "expire", "unfilled")
            return ""
        if kind == "limit" or r["live"]:  # a limit, or a stop-limit past its stop
            level = r["limit"] if r["live"] else r["price"]
            if side == 1:
                at_open, through = opens[t] < level, lows[t] < level
            else:
                at_open, through = opens[t] > level, highs[t] > level
            if at_open:  # the bar opens beyond the limit: the open, a better price
                st["rest"] = None
                capped_entry(t, side, opens[t], False, "open", r)
                return ""
            if through:  # strictly: a touch fills nothing
                st["rest"] = None
                capped_entry(t, side, level, False, "inside", r)
                return "against"
            return ""
        # A stop (or a stop-limit before its stop): triggered at the open by a gap, else inside.
        stop = r["price"]
        if side == 1:
            gap, hit = opens[t] >= stop, highs[t] >= stop
        else:
            gap, hit = opens[t] <= stop, lows[t] <= stop
        if not gap and not hit:
            return ""
        where = "open" if gap else "inside"
        paid = slipped(t, side, opens[t] if gap else stop, where)
        if kind == "stop_limit":
            within = paid <= r["limit"] if side == 1 else paid >= r["limit"]
        else:
            within = True
        if within:
            st["rest"] = None
            capped_entry(t, side, paid, False, where, r)
            return "" if gap else "with"
        # Past its limit: a limit from here on. In this bar it fills only where the price after
        # the trigger must cross it: the bar's low (a buy) after a trigger at the open, the
        # close after a trigger inside the bar.
        r["live"] = True
        after = (lows[t] if side == 1 else highs[t]) if gap else closes[t]
        crossed = after < r["limit"] if side == 1 else after > r["limit"]
        if crossed:
            st["rest"] = None
            capped_entry(t, side, r["limit"], False, "inside", r)
            return "against"
        return ""

    def take_target(t: int, price: float, where: str) -> None:
        """The target fills at ``price``: the whole position, or (scale out) its first share,
        the rest going on to the second target."""
        p = st["pos"]
        if p["target2"] is None:
            finish(t, price, "target", True, where)
            return
        assert exits.first_share is not None
        part: float = p["units"] * exits.first_share / 100.0
        if market.whole_units:
            part = float(math.floor(part * (1 + 1e-12)))
        p["target"], p["target2"] = p["target2"], None
        if part <= 0:
            return
        paid = slipped(t, -p["side"], price, where)
        executions.append(
            {"index": t, "at": where, "side": p["side"], "opening": False, "units": part}
            | {"price": paid, "reason": "target"}
        )
        value = part * paid
        if p["side"] == 1:
            st["cash"] = st["cash"] + value - commission(part, value)
        else:
            st["cash"] = st["cash"] - value - commission(part, value)
        p["units"] = p["units"] - part
        p["sold"] = p["sold"] + value

    for t in range(start, n):
        # 1. A new session (Day): what is held closes at its open, and no order carries over.
        if bool(market.session_open[t]):
            if st["pos"] is not None:
                finish(t, opens[t], "session", False)
            st["order"] = None
            if st["rest"] is not None:
                end_rest(t, "cancel", "session")
        # 2. Orders made at the last close.
        closed_now = 0  # the side such an order closed at this open
        if st["order"] is not None:
            kind, new_side, why = st["order"]
            st["order"] = None
            if kind in ("close", "reverse") and st["pos"] is not None:
                closed_now = st["pos"]["side"]
                finish(t, opens[t], why, False)
            if kind in ("open", "reverse") and st["cash"] > 0:  # no equity, no entry
                if per_period.get(int(market.period[t]), 0) >= max_trades:
                    counts["skipped"] += 1
                else:
                    enter(t, new_side, opens[t])
        # 2b. Calendar rules that fill at this open (not in the Day profile's last minutes).
        late = t > 0 and bool(market.no_entry[t - 1]) and not bool(market.session_open[t])
        same_bar(t, "open", opens[t], False, late, closed_now)
        # 2c. The priced entry order resting (flat): its fill in this bar, if any.
        how = ""  # "with" or "against": it filled inside the bar, by a stop or by a limit
        if st["rest"] is not None and st["pos"] is None and st["cash"] > 0:
            how = work_rest(t)
        # 3. Stops and targets inside the bar. The stop level is the nearer of the stop and the
        # trailing stop; a stop moved to the entry price is a break-even stop.
        if st["pos"] is not None:
            held_now = True
            p = st["pos"]
            cands = [x for x in (p["stop"], p["trail"]) if x is not None]
            if p["side"] == 1:
                stop = max(cands) if cands else None
            else:
                stop = min(cands) if cands else None
            if stop is not None and stop == p["trail"]:
                why = "trailing"
            elif p["evened"]:
                why = "break_even"
            else:
                why = "stop"
            long = p["side"] == 1
            if how == "":
                # Held from the open: the open first (a gap fills there), then the stop, then
                # the target; with a second target, the first's share and then the rest.
                if stop is not None and (opens[t] <= stop if long else opens[t] >= stop):
                    finish(t, opens[t], why, True, "open")
                else:
                    while st["pos"] is not None and p["target"] is not None:
                        gapped = opens[t] >= p["target"] if long else opens[t] <= p["target"]
                        if not gapped:
                            break
                        take_target(t, opens[t], "open")
                    if st["pos"] is not None:
                        if stop is not None and (lows[t] <= stop if long else highs[t] >= stop):
                            finish(t, stop, why, True, "inside")
                        else:
                            while st["pos"] is not None and p["target"] is not None:
                                got = highs[t] >= p["target"] if long else lows[t] <= p["target"]
                                if not got:
                                    break
                                take_target(t, p["target"], "inside")
            # Entered inside this bar: the open is before the entry. The stop when the bar's
            # extreme reaches it (it may have: the loss is taken). The target only when the
            # price after the entry must have reached it: the bar's extreme after a stop
            # entry (the price was moving that way), only the close after a limit.
            elif stop is not None and (lows[t] <= stop if long else highs[t] >= stop):
                finish(t, stop, why, True, "inside")
            else:
                reach = (highs[t] if long else lows[t]) if how == "with" else closes[t]
                while st["pos"] is not None and p["target"] is not None:
                    got = reach >= p["target"] if long else reach <= p["target"]
                    if not got:
                        break
                    take_target(t, p["target"], "inside")
        else:
            held_now = False
        held.append(held_now)
        # 4. Extremes, the trailing level, the session end.
        if st["pos"] is not None:
            p = st["pos"]
            p["lo"] = min(p["lo"], lows[t])
            p["hi"] = max(p["hi"], highs[t])
            # What the bar reached after the entry: its high and low, or only its close after a
            # limit filled inside it.
            if how == "against":
                top = bottom = closes[t]
            else:
                top, bottom = highs[t], lows[t]
            if p["trail"] is not None:
                if p["side"] == 1:
                    p["trail"] = max(p["trail"], top - p["trail_d"])
                else:
                    p["trail"] = min(p["trail"], bottom + p["trail_d"])
            # Break-even: the gain was reached, so from the next bar the stop is the entry price.
            if p["even"] is not None:
                reached = top >= p["even"] if p["side"] == 1 else bottom <= p["even"]
                if reached:
                    p["stop"] = p["price"]
                    p["even"] = None
                    p["evened"] = True
            if bool(market.session_end[t]):
                finish(t, closes[t], "session", True)
        # 4a. A limit-on-close order: this close when it is at the limit or better, else never.
        if st["rest"] is not None and entry is not None and entry.kind == "limit_on_close":
            r = st["rest"]
            good = closes[t] <= r["price"] if r["side"] == 1 else closes[t] >= r["price"]
            if st["pos"] is None and st["cash"] > 0 and good:
                st["rest"] = None
                capped_entry(t, r["side"], closes[t], True, "close", r)
            else:
                end_rest(t, "expire", "unfilled")
        # 4b. Calendar rules that fill at this close.
        same_bar(t, "close", closes[t], True, bool(market.no_entry[t]), 0)
        # 5. A short's borrow for this bar, then the mark to market.
        p = st["pos"]
        if p is not None and p["side"] == -1 and settings.borrow > 0 and market.bars_per_year > 0:
            st["cash"] -= settings.borrow / market.bars_per_year * p["units"] * closes[t]
        if st["pos"] is None:
            value = st["cash"]
        else:
            p = st["pos"]
            value = st["cash"] + (
                p["units"] * closes[t] if p["side"] == 1 else -p["units"] * closes[t]
            )
        # 5b. The account's idle cash earns the time since the last close: compound interest at
        # the fixed rate, on the cash that is its own (a short's proceeds are not), and it is no
        # part of a trade's profit.
        if settings.calc.cash_interest:
            rate = 1 + settings.calc.risk_free_pct / 100
            passed = times[t] - times[t - 1] if t > 0 else 0
            own = max(min(st["cash"], value), 0.0)
            paid_in = own * (rate ** (passed / (365.25 * 86400)) - 1)
            st["cash"] += paid_in
            value += paid_in
            if st["pos"] is not None:
                st["pos"]["before"] += paid_in
        # Ruin, whichever fill lost the equity (with or without a position left).
        if value <= 0:
            if st["pos"] is not None:
                finish(t, closes[t], "ruin", True)
            ruined = True
            value = st["cash"]
        equity.append(value)
        if ruined:
            while len(equity) < n - start:
                equity.append(value)
                held.append(False)
            break
        if t == n - 1 and not decide_last:
            break
        # 6. Decisions at the close (the signals that fill at the next open).
        last = t == n - 1  # no window after it to look into (hindsight)
        le, se = fires("long_entry", t, "next_open"), fires("short_entry", t, "next_open")
        if st["pos"] is not None:
            p = st["pos"]
            if p["side"] == 1:
                own, opposite = fires("long_exit", t, "next_open"), se and not le
            else:
                own, opposite = fires("short_exit", t, "next_open"), le and not se
            whole = t - p["at"] + (0 if p["at_close"] else 1)  # an entry at a close: from t + 1
            timed = exits.time_stop_bars is not None and whole >= exits.time_stop_bars
            if own or timed:
                why = "exit" if own else "time"
                if opposite and not bool(market.no_entry[t]):
                    place(t, "reverse", -p["side"], why)
                else:
                    place(t, "close", 0, why)
            elif opposite and exits.on_opposite:
                counts["opp"] += 1
                if hindsight and last:
                    choice = "reverse"
                elif hindsight:
                    g = closes[min(t + big_h, n - 1)] / opens[t + 1]
                    choice = _pick(_scores(g, p["side"], decision_cost))
                else:
                    while done < len(events) and events[done][0] + big_h <= t:
                        s0, side0 = events[done]
                        sc = _scores(closes[s0 + big_h] / opens[s0 + 1], side0, decision_cost)
                        for i in range(3):
                            totals[i] += sc[i]
                        done += 1
                    choice = "reverse" if done < settings.decide_after else _pick(totals)
                if choice == "reverse" and bool(market.no_entry[t]):
                    choice = "close"
                if choice == "reverse":
                    counts["rev"] += 1
                    place(t, "reverse", -p["side"], "opposite")
                elif choice == "close":
                    counts["close"] += 1
                    place(t, "close", 0, "opposite")
                else:
                    counts["hold"] += 1
            if opposite:
                events.append((t, p["side"]))
        elif not bool(market.no_entry[t]):
            if le and se:
                counts["conflicts"] += 1
                if hindsight and last:
                    pick = 0
                elif hindsight:
                    g = closes[min(t + big_h, n - 1)] / opens[t + 1]
                    fee = 2 * math.log(1.0 - decision_cost)  # the side's entry and its exit
                    gl, gs = fee + _side_log(g, 1), fee + _side_log(g, -1)
                    pick = 0 if max(gl, gs) <= 0 else (1 if gl >= gs else -1)
                elif (
                    len(finished[1]) < settings.decide_after
                    or len(finished[-1]) < settings.decide_after
                ):
                    pick = 0
                else:
                    # The log rate a bar: the same order as the annual return, no overflow.
                    rate = {}
                    for s in (1, -1):
                        lg = sum(x for x, _ in finished[s])
                        nb = sum(b for _, b in finished[s])
                        rate[s] = lg / nb
                    pick = 0 if rate[1] == rate[-1] else (1 if rate[1] > rate[-1] else -1)
                counts[{1: "c_long", -1: "c_short", 0: "c_none"}[pick]] += 1
                if pick != 0:
                    place(t, "open", pick, "")
            elif le:
                place(t, "open", 1, "")
            elif se:
                place(t, "open", -1, "")
        # 6b. An order resting from an earlier close that this close did not replace: the Day
        # profile's last minutes, the other side's entry or its own side's exit cancel it; its
        # time in force ends it (so many bars; a day order on daily bars lives one bar).
        r = st["rest"]
        if r is not None and entry is not None and r["placed"] < t:
            if r["side"] == 1:
                other, leave = se, fires("long_exit", t, "next_open")
            else:
                other, leave = le, fires("short_exit", t, "next_open")
            if bool(market.no_entry[t]):
                end_rest(t, "cancel", "session")
            elif other:
                end_rest(t, "cancel", "opposite")
            elif leave:
                end_rest(t, "cancel", "exit")
            elif entry.bars is not None and t - r["placed"] >= entry.bars:
                end_rest(t, "expire", "bars")
            elif entry.day and market.frame.session is None:
                end_rest(t, "expire", "day")
    open_at_end, marked = st["pos"] is not None, equity[-1]
    if open_at_end:
        finish(n - 1, closes[n - 1], "end", True)
        equity[-1] = st["cash"]
    return {
        "equity": equity,
        "held": held,
        "trades": trades,
        "counts": counts,
        "open_at_end": open_at_end,
        "marked": marked,
        "orders": orders,
        "priced": priced,
        "executions": executions,
    }
