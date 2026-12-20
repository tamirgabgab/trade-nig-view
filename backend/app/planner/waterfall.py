"""The waterfall (TY9, ADR 0207): from the money an option put in to what it is worth at the end.

Nominal, the steps add up to the option's end value :math:`W` exactly:

.. math::

    W = O + U - \\tau - C_p - \\sum I - \\sum L - \\sum K + \\sum R + (V_s - P) - s V_s - e B_s
        - \\beta_s + (N - D)

:math:`O` the option's own money before the end day (its apartment's equity, purchase costs,
payments, owner costs less rent, a debt its early sale left, its deposits; a month of surplus counts
less), :math:`U` its top-ups to the budget (a surplus included), :math:`\\tau` the purchase tax,
:math:`C_p` the other purchase costs, :math:`I`, :math:`L`, :math:`K`, :math:`R` each held month's
interest, loan indexation, owner costs and rent, :math:`V_s` the value on the sale's day,
:math:`P` the price, :math:`s` the selling cost, :math:`e` the early repayment fee on the balance
:math:`B_s`, :math:`\\beta_s` the betterment tax, :math:`N` the account's net value and :math:`D`
all it was given (an early sale's proceeds too). The principal repaid is no step: it is in
:math:`O` and comes back in the apartment's equity, as :math:`B_s = P - E + \\sum L - \\sum
\\text{principal}`. The end day's own bills are in :math:`I`, :math:`K`, :math:`R` and not in
:math:`O`: the end value settles them in cash. The account splits as
:math:`N - D = G - F_d - F_c - F_a - T_d - T_g`, the deposit fees, commissions, account fees,
dividend tax and gains tax, :math:`G` what the mix grew, dividends in, before them (the rest).

Real, each step is in shekels of the first day at its date, :math:`\\delta(d) =
\\text{CPI}(d_0) / \\text{CPI}(d)`: own money and top-ups on their days, the purchase on the first
month date, interest, indexation, owner costs and rent on each month date, the sale's items on its
day, the account's on the end day; and an Inflation step
:math:`\\sum_i s_i (\\delta(d_T) - \\delta(d_i))`, so the real steps add up to
:math:`W \\delta(d_T)`, the real end value.
"""

from __future__ import annotations

import numpy as np

from app.models.bars import FloatArray
from app.planner.deposits import day_number
from app.planner.scenario import PairResult, Side, SideResult

#: Every step, in the order shown.
STEPS = (
    "own",
    "top_up",
    "purchase_tax",
    "purchase_costs",
    "interest",
    "indexation",
    "owner_costs",
    "rent",
    "appreciation",
    "selling",
    "early_fee",
    "betterment",
    "deposit_fees",
    "commissions",
    "account_fees",
    "dividend_tax",
    "gains_tax",
    "growth",
    "inflation",
)


def option_steps(result: PairResult, side: Side, out: SideResult) -> dict[str, tuple[float, float]]:
    """One option's steps: nominal and real, by :data:`STEPS`' keys."""
    base = float(result.cpi.at(int(result.days[0])))

    def deflate(days: list[int] | np.ndarray) -> FloatArray:
        return base / result.cpi.at(np.asarray(days, dtype=np.int64))

    last = float(deflate([day_number(result.end)])[0])
    dated: dict[str, tuple[float, FloatArray, FloatArray]] = {}

    def put(key: str, amounts: FloatArray, days: list[int] | np.ndarray) -> None:
        dated[key] = (float(amounts.sum()), amounts, deflate(days))

    put("own", out.own, result.days)
    put("top_up", out.top_up, result.days)
    home, plan = out.home, side.home
    if home is not None and plan is not None:
        t = len(home.dates) - 1
        months = [day_number(d) for d in home.dates]
        bought, sold = months[:1], months[-1:]
        put("purchase_tax", np.array([-home.purchase_tax]), bought)
        put("purchase_costs", np.array([home.purchase_tax - home.purchase_costs]), bought)
        put("interest", -home.mortgage.interest[:t], months[1:])
        put("indexation", -home.mortgage.linkage[:t], months[1:])
        put("owner_costs", -home.costs[1:], months[1:])
        put("rent", home.rent[1:], months[1:])
        value, balance = float(home.value[-1]), float(home.balance[-1])
        put("appreciation", np.array([value - float(home.value[0])]), sold)
        put("selling", np.array([-plan.selling * value]), sold)
        put("early_fee", np.array([-plan.early_repayment * balance]), sold)
        put("betterment", np.array([-float(home.betterment[-1])]), sold)
    steps = {
        key: (total, float((amounts * at).sum())) for key, (total, amounts, at) in dated.items()
    }
    market = out.market
    if market is not None:
        costs = {
            "deposit_fees": market.deposit_fees,
            "commissions": market.commissions,
            "account_fees": market.account_fees,
            "dividend_tax": market.dividend_tax,
            "gains_tax": market.tax,
        }
        steps.update({key: (-cost, -cost * last) for key, cost in costs.items()})
        growth = market.net_value - market.deposited + sum(costs.values())
        steps["growth"] = (growth, growth * last)
    lost = sum(float((amounts * (last - at)).sum()) for _, amounts, at in dated.values())
    steps["inflation"] = (0.0, lost)
    return {key: steps[key] for key in STEPS if key in steps}
