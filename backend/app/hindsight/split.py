"""An equal split: the plain thing to compare the best route with (MX3a, ADR 0281)."""

from __future__ import annotations

from dataclasses import replace

from app.hindsight.dates import nodes
from app.hindsight.spec import Order, Plan, Rhythm
from app.planner.deposits import day_number
from app.planner.market import MAX_STALE_DAYS


def even_split(plan: Plan) -> list[Order]:
    """Every deposit, on its first trading day, split evenly between the stocks that trade then,
    each held to the end. A stock that stops trading is sold on its last bar, and its money joins
    the next deposit."""
    at = nodes(replace(plan, buy=Rhythm(0, None, deposits=True), switch=Rhythm(0)))
    end = day_number(plan.end)
    orders: list[Order] = []
    for day in at.days[at.buys].tolist():
        trading = [k for k, a in enumerate(plan.assets) if a.days[0] <= day < a.days[-1]]
        for k in trading:
            last = int(plan.assets[k].days[-1])
            until = last if last < end - MAX_STALE_DAYS else end
            orders.append(Order(day, k, until, share=1.0 / len(trading)))
    return orders
