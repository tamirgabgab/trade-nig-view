"""Golden model of the backtest engine (ADR 0037; sizing and the cost model of B3, ADR 0046),
written from the rules, not from the engine.

Plain Python over lists, one explicit phase after another per bar, state in a dict. Slow and
obvious on purpose; the engine must agree with it to 1e-9 on every bar and every trade.
"""

from __future__ import annotations

import math
from typing import Any

from app.backtest.engine import Fills, Market, Settings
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
    cost = settings.cost
    decision_cost = settings.cost + settings.slippage  # a fill's proportional costs, for decisions
    big_h = settings.reversal_window
    st: dict[str, Any] = {"cash": settings.capital, "pos": None, "order": None}
    trades: list[dict[str, Any]] = []
    orders: list[tuple[int, str, int, str]] = []  # (bar, action, side opened, reason)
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
                "exit_price": price,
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

    def enter(t: int, side: int, price: float, at_close: bool = False) -> None:  # noqa: PLR0912
        before = st["cash"]
        price = slipped(t, side, price, "close" if at_close else "open")
        atr = market.atr[t - 1] if t >= 1 else math.nan
        ds = _level_distance(exits.stop, price, atr)
        if stops is not None and stops[t] > 0:  # this entry's own stop
            ds = price * stops[t] / 100
        dt = _level_distance(exits.target, price, atr)
        dtr = _level_distance(exits.trailing, price, atr)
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
        where = "close" if at_close else "open"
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

    for t in range(start, n):
        # 1. A new session (Day): what is held closes at its open, and no order carries over.
        if bool(market.session_open[t]):
            if st["pos"] is not None:
                finish(t, opens[t], "session", False)
            st["order"] = None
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
        # 3. Stops and targets inside the bar.
        if st["pos"] is not None:
            held_now = True
            p = st["pos"]
            if p["side"] == 1:
                cands = [x for x in (p["stop"], p["trail"]) if x is not None]
                stop = max(cands) if cands else None
                why = "trailing" if stop is not None and stop == p["trail"] else "stop"
                if stop is not None and opens[t] <= stop:
                    finish(t, opens[t], why, True, "open")
                elif p["target"] is not None and opens[t] >= p["target"]:
                    finish(t, opens[t], "target", True, "open")
                elif stop is not None and lows[t] <= stop:
                    finish(t, stop, why, True, "inside")
                elif p["target"] is not None and highs[t] >= p["target"]:
                    finish(t, p["target"], "target", True, "inside")
            else:
                cands = [x for x in (p["stop"], p["trail"]) if x is not None]
                stop = min(cands) if cands else None
                why = "trailing" if stop is not None and stop == p["trail"] else "stop"
                if stop is not None and opens[t] >= stop:
                    finish(t, opens[t], why, True, "open")
                elif p["target"] is not None and opens[t] <= p["target"]:
                    finish(t, opens[t], "target", True, "open")
                elif stop is not None and highs[t] >= stop:
                    finish(t, stop, why, True, "inside")
                elif p["target"] is not None and lows[t] <= p["target"]:
                    finish(t, p["target"], "target", True, "inside")
        else:
            held_now = False
        held.append(held_now)
        # 4. Extremes, the trailing level, the session end.
        if st["pos"] is not None:
            p = st["pos"]
            p["lo"] = min(p["lo"], lows[t])
            p["hi"] = max(p["hi"], highs[t])
            if p["trail"] is not None:
                if p["side"] == 1:
                    p["trail"] = max(p["trail"], highs[t] - p["trail_d"])
                else:
                    p["trail"] = min(p["trail"], lows[t] + p["trail_d"])
            if bool(market.session_end[t]):
                finish(t, closes[t], "session", True)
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
                    st["order"] = ("reverse", -p["side"], why)
                else:
                    st["order"] = ("close", 0, why)
                action, side, reason = st["order"]
                orders.append((t, action, side, reason))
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
                    st["order"] = ("reverse", -p["side"], "opposite")
                    orders.append((t, *st["order"]))
                elif choice == "close":
                    counts["close"] += 1
                    st["order"] = ("close", 0, "opposite")
                    orders.append((t, *st["order"]))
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
                    st["order"] = ("open", pick, "")
            elif le:
                st["order"] = ("open", 1, "")
            elif se:
                st["order"] = ("open", -1, "")
            if st["order"] is not None:
                action, side, reason = st["order"]
                orders.append((t, action, side, reason))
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
        "executions": executions,
    }
