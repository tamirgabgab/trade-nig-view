"""Withdrawals from an account: a starting capital, money taken every month by a rule, and what
is left (``docs/WITHDRAWAL_PLAN.md``). Pure arithmetic on a month grid.

**The grid.** Month date :math:`k = 0..T` is the start day moved by :math:`k` months. For asset
:math:`a` the grid holds :math:`u_{k,a}`, the shekel value on that date of what one unit held at
the start has become (net dividends reinvested); :math:`\\rho_{k,a}`, the cost of the dividends
reinvested in month :math:`k` per starting unit, already divided by the index of the day they
were reinvested on; :math:`\\ell_{k,a}`, the index the cost is linked to (1: nominal, the CPI:
real, the shekel rate: the currency); and :math:`I_k`, the CPI.

**The start.** The capital :math:`V_0` is split by the weights :math:`w_a`: the account holds
:math:`q_a = V_0 w_a / u_{0,a}` units. Its purchase history is not known, so each asset is one
lot whose cost is a share :math:`c` of its value: :math:`b_a = c\\,V_0 w_a / \\ell_{0,a}`
(:math:`c = 0`: everything sold is gain; :math:`c = 1`: only growth from the start is).

**Month** :math:`k \\ge 1`, in this order:

1. the dividends of the month join the cost: :math:`b_a \\leftarrow b_a + q_a \\rho_{k,a}`;
2. the account is worth :math:`V = \\sum_a q_a u_{k,a}`. Selling all of it would bring
   :math:`P = V (1 - \\sigma)` after the sell commission :math:`\\sigma`, a gain of
   :math:`G = P - \\sum_a b_a \\ell_{k,a}`;
3. the account fee is :math:`F = \\min(V,\\ V (1 - (1 - \\mu)^{1/12}) + f)` (yearly management
   fee :math:`\\mu`, monthly fee :math:`f`);
4. a fraction :math:`\\varphi` of every asset is sold. Its gain :math:`\\varphi G` is first set
   against the loss carried from earlier months, :math:`L`; the tax is
   :math:`\\tau \\max(\\varphi G - L, 0)` and :math:`L \\leftarrow \\max(L - \\varphi G, 0)`
   (a loss raises it; nothing is ever refunded). Settings > Tax may drop :math:`L` before a
   month's sale: :func:`forgotten`. What the sale leaves,
   :math:`\\varphi P - \\text{tax}`, pays the fee first and the rest is the income;
5. :math:`q_a` and :math:`b_a` are multiplied by :math:`1 - \\varphi`.

**The fraction sold.**

* *A fixed amount* :math:`N` (net, in shekels of the first day): the month owes
  :math:`N_k = N\\,I_k / I_0` when it is indexed, :math:`N` when not, and :math:`\\varphi` is
  the fraction whose sale leaves :math:`N_k + F`. What a sale leaves is piecewise linear in
  :math:`\\varphi`, with one kink where the carried loss is used up, so
  :math:`\\varphi = (N_k + F)/P` while :math:`\\varphi G \\le L` and
  :math:`\\varphi = (N_k + F - \\tau L) / (P - \\tau G)` beyond it. A fraction above 1 sells
  everything and pays what there is: the first such month is the **depletion month**.
  A sale that would leave less than half an agora sells everything (no dust of rounding stays
  behind to be "paid" the month after).
* *A percent* :math:`p` a year: :math:`\\varphi = p / 12` (more only when the fee alone needs
  more). The balance then does not depend on :math:`c`; only the income does. The withdrawals
  alone never empty the account; a fee larger than what is left can, and so can a percent of
  1,200. The depletion month is then the first month that starts with nothing.
* *A target balance* :math:`T` (TY1, in shekels of the first day when indexed; by default the
  account's value on the first day). With :math:`x_k = I_k / I_0` when indexed (1 when not), on
  each decision month (every month, or months 1, 13, 25... by default) the rule sets
  :math:`w = \\operatorname{clip}((V / x_k - T) / m,\\ w_{min},\\ w_{max})` with :math:`m = 1` or
  12, and holds it until the next decision. The month owes :math:`N_k = \\max(w, 0)\\,x_k` and is
  sold for like a fixed amount (:math:`w_{min} = w_{max}` is the fixed rule). Below the target
  :math:`w < 0` asks for an **injection** :math:`J_k = -w\\,x_k`: money put in from outside. What
  the apartment leaves after the fee and a debt, :math:`(h_k - F - \\text{debt})^+`, pays it
  first; the rest comes from outside, at most the cap :math:`C x_k`. The money that comes in
  joins :math:`h_k` (so it pays the fee before any sale), and what is left of it is invested as
  a new lot, sold last. A month **fails** when the outside part needed more than the cap, when the
  balance after it is below the floor :math:`B x_k`, or as a fixed amount's (not paid in full,
  or an empty account with no apartment); the plan is depleted from its first failed month.
  :math:`w_{min} \\ge -C` never asks more than the cap.
* *Guardrails* (TY2, Guyton and Klinger 2006): an initial yearly rate :math:`g` gives the first
  month's amount :math:`R = g V_0 / 12`, held in shekels of the first day and owed as
  :math:`R\\,x_k` (as a fixed amount). Each decision month after the first year (13, 25...):
  when the last twelve months lost (the product of :math:`V_k / V_{k-1}^{\\text{after}}`, before any
  money comes in, below 1) and the rate :math:`12 R x_k / V` is above :math:`g`, the year's
  inflation is forgone (:math:`R \\leftarrow R\\,x_{k-12}/x_k`, the skip rule); then a rate above
  :math:`g (1 + u)` cuts :math:`R` by :math:`s` (not in the last :math:`P` years), and one below
  :math:`g (1 - u)` raises it by :math:`s`. Rails at infinity and no skip are the fixed rule of
  :math:`g V_0 / 12`. It fails as a fixed amount does.
* *VPW* (TY2): each decision month (1, 13, 25...) sets the gross real amount sold a month,
  :math:`A = (V / x_k - B (1 + m)^{-(n - 1)}) / \\ddot a_n` with :math:`m = (1 + r)^{1/12} - 1`,
  :math:`n` the months left (this one included) and
  :math:`\\ddot a_n = \\sum_{j<n} (1 + m)^{-j}`; month :math:`k` sells
  :math:`\\varphi = A x_k / V` (more only when the fee needs it). On a world that grows by
  :math:`r` a year with no costs the account ends at :math:`B x_T`. Here and in the next rule
  :math:`x_k` is the CPI's rise whatever ``indexed`` says.
* *A percent with a floor and a ceiling* (TY2): :math:`\\varphi = p / 12` clipped so that the gross
  real amount sold, :math:`\\varphi V / x_k`, is within :math:`(1 - f)^{1/12}` and
  :math:`(1 + c)^{1/12}` of the month before's (so at most :math:`-f` and :math:`+c` a year);
  :math:`f = 1` and :math:`c = \\infty` are the percent rule.

**Needs** (TY3, ``Needs``), in shekels of the first day on the month dates: a one-off spending
:math:`E_k`, raised by the CPI and a personal inflation :math:`e` (:math:`E_k I_k / I_0 (1 +
e)^{k/12}`; a fixed amount and guardrails owe their amount raised by :math:`(1 + e)^{k/12}` too); a
one-off sum that comes in, raised by the CPI and invested as a new lot at the month's start; and a
pension, net and raised by the CPI, which joins the month's cash :math:`h_k` (so a rule of an
amount sells less, and a rule of a share adds it to the income). The month's sale also pays
:math:`E_k`, before the income; what it cannot pay of it makes the month short.

**Known purchases** (J4). When the account's lots are known (``Lots``: the units and the cost of
every purchase, oldest first) they replace the one lot of the start, and a sale is **first in,
first out** within each asset: selling :math:`\\varphi` of asset :math:`a` takes its oldest units
first, and realises their own cost. Money invested later is a new lot, sold last. What a sale
leaves still rises with :math:`\\varphi` (a unit never costs more tax than it brings), but it has
a kink at every lot, so the fraction for a net amount is searched for instead of the closed form.
One pooled lot is the account above, unchanged.

*Running totals* (M6). A lot's units shrink only by sales from the front, and a month's
dividends add the same cost :math:`\\rho_{k,a}` to every unit of an asset. So asset :math:`a`
is read from the running totals of its lots in order, :math:`U_j = \\sum_{i<j} q_i` units and
:math:`B_j = \\sum_{i<j} (b_i - q_i R_{m_i})` of cost (:math:`m_i` the month lot :math:`i` was
bought, :math:`R_m = \\sum_{j \\le m} \\rho_{j,a}`), built once, and its position :math:`x`, the
units already sold. With :math:`B(y)` the running cost at position :math:`y` (linear inside a
lot), selling :math:`\\Delta` units costs :math:`(B(x + \\Delta) - B(x) + \\Delta R_k)\\,
\\ell_{k,a}`, and what is held cost :math:`(B(U_M) - B(x) + (U_M - x) R_k)\\,\\ell_{k,a}`. A sale
then reads two lots, not all of them. The fraction is found by Newton steps on the exact slope
of the lot the sale ends in, kept inside a bracket that every step narrows (a halving when a step
would leave it): what a sale leaves is linear between kinks, so a step that stays in its lot
lands on the answer.

**The law's caps** (CR4, ADR 0278). By the law a lot's gain is not its proceeds less its indexed
cost: an index that rose above the gain only cancels it, and one that fell is ignored
(``capital_gains``, the module docstring). With :math:`p` what a unit brings after the sell
commission, :math:`c` its cost as paid (its reinvested dividends in) and :math:`\\hat c` that cost
moved by the index, its result by the cases of ``capital_gains.taxable`` is

.. math::
    t = \\max(p - \\max(c, \\hat c), 0) + \\min(p - \\min(c, \\hat c), 0)
      = p - \\operatorname{median}(p, c, \\hat c).

*Proof.* A rise, :math:`\\hat c \\ge c`: a gain :math:`p \\ge c` is taxed on
:math:`(p - c) - \\min(\\hat c - c,\\ p - c) = \\max(p - \\hat c, 0)`, and a loss :math:`p < c` is
:math:`p - c`. A fall, :math:`\\hat c < c`: a gain is :math:`p - c`, and a loss is
:math:`\\min(p - c - (\\hat c - c), 0) = \\min(p - \\hat c, 0)`. Both are the line above.

So it is a lot's own, and it is neither the sum nor the index of the lots' costs: a plan by the law
carries both costs (``Grid.plain`` and ``Lots.plain`` beside the indexed ones). It is
proportional to the units sold, so a pooled lot keeps the closed form with :math:`G = \\sum_a t_a`;
known lots are read from the running totals of :math:`q_i t_i`, which are built again every month
(the prices and the index moved), and every step of the search still reads two lots. A unit still
never costs more tax than it brings: :math:`t \\le p`. On a flat index :math:`\\hat c = c` and the
result is the nominal one. Money that joins the one pooled lot joins both its costs: the caps are
then on the lot's average, as its first in, first out is.

**Parts** (M6, ``app.planner.retire``). A vehicle can be several parts (``Part``): a study fund
within its ceiling and above it, a provident fund and the account its excess went to. Each part
has its own grid (a fund pays no dividend tax, and its dividends are not cost), lots, fees and a
tax schedule by month: :math:`\\tau_k` on the gain and :math:`\\alpha_k` on everything a sale
brings (a study fund before its lock). The same fraction :math:`\\varphi` of every part is sold
(pro rata to their values), what that leaves is the sum of the parts',
:math:`\\sum_p \\varphi P_p (1 - \\alpha_{p,k}) - \\tau_{p,k} \\max(G_p(\\varphi) - L_p, 0)`, and
the fraction is searched for as above. A fund's fee comes out of its units untaxed (it lowers the
gain), and a fund carries no loss; an account's part pays its fee from the sale, as above.

**Many realizations** (J2) run through the same loop: every array gets a leading axis, one row a
realization, and each step of the month is taken by all of them together (``run_many``). One
plan is a batch of one (``run``).

**Stop and resume** (TY10, ``resume_many``). What the loop carries from a month to the next (the
books, the loss carried, each rule's memory) is a ``State``, taken after a month's sale; a run can
stop after a month and give it, and another can go on from it, on the same plan's grid of all
:math:`T + 1` month dates (the decision months, the CPI's base and the months left are read by
the month's number). A state of one realization spreads over many: the plan against reality runs
its actual past once and goes on from it in every world. The months up to the state's are not
run again: nothing is sold on them and none of them is short.

The sale, its tax and the fee are one event on the month date. (The market account of
``app.planner.market`` charges fees at calendar month ends and taxes everything at the end.)

**An apartment** owned on the first day (J1) adds two series: :math:`h_k`, the cash it gives on
month :math:`k` while it is held (rent received less the mortgage payment and the owner costs;
negative when they are more), and :math:`W_k`, what its sale on month :math:`k` would leave (the
value less the selling costs, the loan with its early-repayment fee, and the betterment tax).

* The account owes the month :math:`D = F - h_k` before any withdrawal: the fee and what the
  apartment does not pay itself. A fixed rule sells for :math:`N_k + D`; a percent rule sells
  :math:`\\max(p / 12, \\text{the fraction for } D)`, and its income is that sale's net plus
  :math:`h_k`. (So under a percent rule the balance ignores :math:`c` only while the
  :math:`p / 12` sale pays :math:`D`.)
* Under a fixed rule a surplus, :math:`h_k - F - N_k > 0`, is invested.
* **The sale** is on the month asked for (*on a date*); whatever the role, on the first month the
  account cannot pay :math:`D` (*forced*); or on the first month it cannot pay :math:`N_k + D`
  (*when empty*). Its month still has :math:`h_k`. :math:`W_k > 0` is invested; a negative
  :math:`W_k` joins :math:`D`, and what the account cannot pay of it stays a debt, paid first in
  the months after and shown as the apartment's (negative) worth until it is.
* **Money invested** buys the plan's weights at the buy commission :math:`\\beta`: asset
  :math:`a` gains :math:`m w_a / ((1 + \\beta) u_{k,a})` units at a cost of
  :math:`m w_a / \\ell_{k,a}` (as an H1 deposit, the commission is part of the cost).
* What is left is the account plus :math:`W_k` while the apartment is held. A month is *short*
  when a fixed amount is not paid in full, or when the account is empty and no apartment is
  left; the plan is *depleted* from the first month of the short run that lasts to the end (a
  short month followed by full ones, as before a forced sale, is counted but is not the end).
* shortcut: a debt left by a sale bears no interest; model a loan's rate if debts ever last.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from enum import StrEnum
from itertools import product

import numpy as np
import numpy.typing as npt

from app.models.bars import FloatArray, IntArray
from app.models.planner import GAINS_TAX_PCT
from app.planner.capital_gains import LossRules, taxable
from app.planner.deposits import add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import (
    MAX_STALE_DAYS,
    AssetData,
    Lot,
    PlanError,
    TaxBase,
    Taxes,
    growth,
    index_level,
)

#: Half an agora: a month short by less is paid in full, and an account worth less is empty.
PAID = 0.005
#: The most a percent rule can sell: everything, every month.
MAX_PERCENT = 12.0
#: Steps of the search for the fraction sold from known lots or parts (Newton's, or halvings).
STEPS = 100
#: The search stops when a sale leaves the amount to this share of it (of a shekel below one),
#: or when its bracket is this narrow.
TOLERANCE = 1e-13
WIDTH = 2.0**-55
#: The most deposits a market plan can hand over lot by lot (every month walks all of them).
MAX_LOTS = 2000


class Rule(StrEnum):
    FIXED = "fixed"
    PERCENT = "percent"
    TARGET = "target"
    GUARDRAILS = "guardrails"
    VPW = "vpw"
    DYNAMIC = "dynamic"


#: The rules that owe the month an amount (the rest sell a share of the account).
OWING = frozenset({Rule.FIXED, Rule.TARGET, Rule.GUARDRAILS})


class Sale(StrEnum):
    """When the apartment is sold (a forced sale aside)."""

    KEPT = "kept"
    ON_DATE = "on_date"
    WHEN_EMPTY = "when_empty"


class Cause(StrEnum):
    """Why it was sold."""

    PLANNED = "planned"
    EMPTY = "empty"
    FORCED = "forced"


@dataclass(frozen=True, slots=True)
class Grid:
    """One realization on the month dates 0..T (see the module docstring); the per-asset arrays
    are ``(T + 1, assets)``."""

    unit: FloatArray
    reinvested: FloatArray
    level: FloatArray
    cpi: FloatArray
    #: By the law alone: ``reinvested`` as paid, in shekels (see **The law's caps**). None: the tax
    #: base has no caps.
    plain: FloatArray | None = None


@dataclass(frozen=True, slots=True, eq=False)
class Needs:
    """Dated needs and money (TY3, see **Needs** in the module docstring): ``(T + 1,)`` arrays in
    shekels of the first day, and the personal inflation above the CPI, a year."""

    spend: FloatArray
    inflow: FloatArray
    pension: FloatArray
    extra: float = 0.0


@dataclass(frozen=True, slots=True)
class Plan:
    capital: float
    weights: Sequence[float] = (1.0,)
    #: The share of the starting capital that is cost; the rest is gain not yet taxed.
    cost_share: float = 0.5
    rule: Rule = Rule.FIXED
    #: A fixed rule: the net amount a month, in shekels of the first day.
    amount: float = 0.0
    #: A fixed amount, and a target rule's amounts, rise with the CPI.
    indexed: bool = True
    #: A percent rule: the yearly fraction of the account that is sold.
    percent: float = 0.0
    sell: float = 0.0
    management: float = 0.0
    monthly_fee: float = 0.0
    gains_tax: float = GAINS_TAX_PCT / 100
    #: The buy commission of money invested (a rent surplus, the apartment's sale).
    buy: float = 0.0
    #: A loss carried from before the first day (a market plan taxed as it goes, M4).
    carried: float = 0.0
    #: The months whose sale forgets the loss carried so far (:func:`forgotten`).
    forget: frozenset[int] = frozenset()
    #: A target rule (TY1): the balance aimed at (None: the account's value on the first day),
    #: the bounds of a month's amount (``low`` below 0 asks for injections), the most that may
    #: come from outside a month, the balance below which a month fails, and a decision every
    #: month instead of once a year.
    target: float | None = None
    low: float = 0.0
    high: float = math.inf
    cap: float = 0.0
    floor: float = 0.0
    monthly: bool = False
    #: Guardrails (TY2): the initial yearly rate, the rails' width either side of it, the cut or
    #: the raise, the skip rule, and the last years with no cut.
    rate: float = 0.05
    rail: float = 0.2
    step: float = 0.1
    skip: bool = True
    protect: float = 15.0
    #: VPW (TY2): the assumed real return a year, and the bequest in shekels of the first day.
    real_return: float = 0.03
    bequest: float = 0.0
    #: A percent with a floor and a ceiling (TY2): the most its real amount rises and falls a year.
    rise: float = 0.05
    fall: float = 0.05
    #: Dated needs, a pension and a personal inflation (TY3).
    needs: Needs | None = None
    #: What each asset's index multiplied by from the capital's purchase to the first day (None: it
    #: is linked from the first day; CR4).
    risen: Sequence[float] | None = None


@dataclass(frozen=True, slots=True)
class Home:
    """An apartment owned on the first day, on the month dates 0..T (see the module docstring)."""

    #: What it gives on month k while it is held: rent received less the mortgage payment and the
    #: owner costs.
    cash: FloatArray
    #: What its sale on month k would leave.
    worth: FloatArray
    role: Sale = Sale.KEPT
    #: The month of a sale on a date, 1..T.
    sell_on: int = 0


@dataclass(frozen=True, slots=True)
class Lots:
    """The purchases behind an account, oldest first: ``(lots, assets)`` arrays for one
    realization (``(N, lots, assets)`` for a batch). ``basis`` is the cost in the units of the
    grid's ``level`` (shekels on the nominal base), ``plain`` the cost as paid (by the law alone,
    with the grid's)."""

    units: FloatArray
    basis: FloatArray
    plain: FloatArray | None = None

    def each(self, change: Callable[[Sequence[FloatArray]], FloatArray], *others: Lots) -> Lots:
        """Lots whose every array is ``change`` of the same array of these lots and ``others``."""
        every = (self, *others)
        plain = [x.plain for x in every if x.plain is not None]
        if len(plain) not in (0, len(every)):
            raise ValueError("Lots by the law and lots that are not cannot be put together")
        return Lots(
            change([x.units for x in every]),
            change([x.basis for x in every]),
            change(plain) if plain else None,
        )


@dataclass(frozen=True, slots=True)
class Part:
    """One part of what a plan withdraws from (see **Parts** in the module docstring): its grid
    and lots (``(N, ...)``), and its terms. The CPI of the first part's grid is the plan's."""

    grid: Grid
    lots: Lots
    #: The month's rate on the taxed gain, and on all that a sale brings, ``(T + 1,)``.
    gains_tax: FloatArray
    whole_tax: FloatArray
    management: float = 0.0
    monthly_fee: float = 0.0
    sell: float = 0.0
    #: The loss carried in, ``(N,)`` (a fund carries none).
    carried: FloatArray | None = None
    #: A fund: its fee comes out of its units untaxed, and it carries no loss.
    fund: bool = False


@dataclass(frozen=True, slots=True)
class Result:
    """One value per month date (index 0 is the start: nothing is sold on it)."""

    #: The account after the month's sale.
    balance: FloatArray
    sold: FloatArray
    commission: FloatArray
    tax: FloatArray
    fee: FloatArray
    #: What reached the hand.
    net: FloatArray
    #: What a rule of an amount owed the month (zeros under a rule of a share).
    due: FloatArray
    #: The month from which the rule is never kept again: a fixed amount not paid in full, or an
    #: account already empty with no apartment (a percent rule gets there only when the fees take
    #: what is left, or when it sells everything); a target rule's first failed month. None: the
    #: last month was kept.
    depleted: int | None
    #: What selling everything on the last date would leave, after the commission and the tax,
    #: the apartment's worth included while it is held.
    liquidation: float
    #: The apartment's worth while it is held (0 from the month it is sold, and without one).
    home: FloatArray
    #: The cash it gave each month while held.
    home_cash: FloatArray
    #: Money put into the account: a surplus of rent, the apartment's sale, an injection.
    invested: FloatArray
    #: A target rule's money from outside (its injections).
    injected: FloatArray
    #: The dated needs paid (TY3).
    spent: FloatArray
    home_sold: int | None = None
    cause: Cause | None = None
    #: Months not kept, and the first of them: with an apartment, a short month can be followed by
    #: full ones again (a forced sale, a sale on a date).
    short: int = 0
    first_short: int | None = None


@dataclass(frozen=True, slots=True)
class Many:
    """``Result`` for N realizations: the series are ``(N, T + 1)``, the rest ``(N,)``. A month
    that is None in ``Result`` is 0 here, and no cause is the empty string."""

    balance: FloatArray
    sold: FloatArray
    commission: FloatArray
    tax: FloatArray
    fee: FloatArray
    net: FloatArray
    due: FloatArray
    depleted: IntArray
    liquidation: FloatArray
    home: FloatArray
    home_cash: FloatArray
    invested: FloatArray
    injected: FloatArray
    spent: FloatArray
    home_sold: IntArray
    cause: npt.NDArray[np.str_]
    short: IntArray
    first_short: IntArray
    #: The first part's lots after the last month, and the loss it carries on.
    held: Lots
    carried: FloatArray


def _repeat[A: np.generic](values: npt.NDArray[A], n: int) -> npt.NDArray[A]:
    """A copy for ``n`` realizations: one realization's row repeated, or the ``n`` rows."""
    if values.shape[0] not in (1, n):
        raise PlanError("A state spreads from one realization or keeps its own")
    return np.repeat(values, n // values.shape[0], axis=0)


@dataclass(slots=True, eq=False)
class State:
    """What the loop over the months carries on after month ``month``'s sale (see **Stop and
    resume** in the module docstring): ``(N,)`` arrays, the books' ``(N, ...)``."""

    month: int
    balance: FloatArray
    books: list[_Pooled | _Running]
    carried: list[FloatArray]
    #: A target's balance aimed at and its amount; Guardrails' amount and the year's growth;
    #: VPW's amount; a floor and a ceiling's amount the month before (see ``_run``).
    aim: FloatArray
    owes: FloatArray
    real: FloatArray
    grew: FloatArray
    pays: FloatArray
    last: FloatArray
    held: npt.NDArray[np.bool_]
    debt: FloatArray
    home_sold: IntArray
    cause: npt.NDArray[np.str_]
    #: The slot before the first part's new money (None: it joins one pooled lot).
    newest: int | None

    def spread(self, n: int) -> State:
        """A copy of its own for ``n`` realizations (a run goes on in place)."""
        rows = {name: _repeat(getattr(self, name), n) for name in STATE_ROWS}
        books = [book.spread(n) for book in self.books]
        return replace(self, books=books, carried=[_repeat(c, n) for c in self.carried], **rows)


#: ``State``'s arrays with a row a realization.
STATE_ROWS = (
    *("balance", "aim", "owes", "real", "grew", "pays", "last", "held", "debt"),
    *("home_sold", "cause"),
)


def assumed_grid(
    months: int, rate: float, cpi: FloatArray, *, real: bool = False, law: bool = False
) -> Grid:
    """One asset that grows by ``rate`` a year (an effective rate, in nominal shekels),
    compounded monthly. ``real``: the cost is linked to the CPI; ``law``: with the law's caps."""
    k = np.arange(months + 1, dtype=np.float64)
    level = cpi[:, None] if real or law else np.ones((months + 1, 1))
    unit: FloatArray = np.power(1.0 + rate, k / 12.0)[:, None]
    none = np.zeros((months + 1, 1))
    return Grid(unit, none, level, cpi, none if law else None)


def sample(
    assets: Sequence[AssetData],
    start: date,
    months: int,
    taxes: Taxes,
    cpi: CpiPath,
    *,
    handed: bool = False,
    until: bool = False,
) -> Grid:
    """The grid of real assets: each month date reads the asset's first bar on or after it.
    ``handed``: the first day reads the last bar on or before it, the bar a market account that
    ends that day is valued on, so a handover on a weekend loses no price move. ``until``: the
    last day reads that bar too, so what is held there is handed on at the next grid's first."""
    days = np.array([day_number(add_months(start, k)) for k in range(months + 1)], dtype=np.int64)
    return sample_days(assets, days, taxes, cpi, handed=handed, until=until)


def sample_days(
    assets: Sequence[AssetData],
    days: IntArray,
    taxes: Taxes,
    cpi: CpiPath,
    *,
    handed: bool = False,
    until: bool = False,
) -> Grid:
    """``sample`` on the given dates (day numbers, increasing)."""
    shape = (len(days), len(assets))
    unit, reinvested, level, plain = (np.empty(shape) for _ in range(4))
    for a, whole in enumerate(assets):
        if days[0] < whole.days[0]:
            first = date(1970, 1, 1) + timedelta(days=int(whole.days[0]))
            can_start = date(1970, 1, 1) + timedelta(days=max(int(x.days[0]) for x in assets))
            raise PlanError(
                f"{whole.symbol} has no data before {first}: start the plan later",
                "withdraw_start",
                can_start,
            )
        # Only the bars from the first day on: the dividend factor is relative to that bar.
        first_bar = int(np.searchsorted(whole.days, int(days[0]), side="left"))
        if handed and (first_bar == len(whole.days) or whole.days[first_bar] != days[0]):
            first_bar -= 1
        cut = slice(first_bar, None)
        asset = replace(
            whole,
            days=whole.days[cut],
            close=whole.close[cut],
            factor=whole.factor[cut],
            fx=whole.fx[cut],
        )
        last = len(asset.days) - 1
        if last < 0 or days[-1] - asset.days[last] > MAX_STALE_DAYS:
            ends = date(1970, 1, 1) + timedelta(days=int(whole.days[-1]))
            raise PlanError(
                f"{whole.symbol} has no data after {ends}: end the plan by then",
                "withdraw_years",
            )
        # A last date on a weekend or a holiday past the data sells on the last bar.
        i = np.minimum(np.searchsorted(asset.days, days, side="left"), last)
        i[0] = 0
        if until:
            i[-1] = max(int(np.searchsorted(asset.days, int(days[-1]), side="right")) - 1, 0)
        if not np.all(np.isfinite(asset.fx[i])):
            raise PlanError(f"No exchange rate for {asset.symbol} on a month date")
        units, _ = growth(asset, taxes.dividend)
        shekel = asset.close * asset.fx
        index = index_level(asset, taxes.base, cpi)
        # The cost of the net dividends reinvested on each bar, per unit held on the first bar.
        bought = np.zeros(len(units))
        bought[1:] = units[:-1] * (units[1:] / units[:-1] - 1.0) * shekel[1:]
        total, paid = np.cumsum(bought / index), np.cumsum(bought)
        unit[:, a] = units[i] * shekel[i]
        reinvested[:, a] = np.diff(total[i], prepend=total[i[0]])
        plain[:, a] = np.diff(paid[i], prepend=paid[i[0]])
        level[:, a] = index[i]
    law = taxes.base is TaxBase.LAW
    return Grid(unit, reinvested, level, cpi.at(days), plain if law else None)


def forgotten(dates: Sequence[date], rules: LossRules) -> frozenset[int]:
    """The months ``1..`` of ``dates`` (0 is the first day) whose sale starts with no carried
    loss by the rules of Settings > Tax: none by the law, the first of each tax year when a loss
    is not carried on, every one when no loss counts (a month's own sales are still one net gain:
    the lots are sold as one). ``dates`` are the entered plan's, on a window of history too."""
    return frozenset(
        k
        for k in range(1, len(dates))
        if not rules.set_off or (not rules.carry and dates[k].year != dates[k - 1].year)
    )


def _fraction(
    need: FloatArray, proceeds: FloatArray, gain: FloatArray, carried: FloatArray, tax: float
) -> FloatArray:
    """The fraction of each account whose sale leaves ``need`` after its tax (at most 1)."""
    nothing = (proceeds <= 0.0) | (need <= 0.0)
    safe = np.where(proceeds > 0.0, proceeds, 1.0)
    untaxed = need / safe
    rest = proceeds - tax * gain
    taxed = np.where(
        rest <= 0.0, 1.0, np.minimum((need - tax * carried) / np.where(rest > 0, rest, 1.0), 1.0)
    )
    below = (gain <= 0.0) | (untaxed * gain <= carried)
    return np.where(nothing, 0.0, np.where(below, np.minimum(untaxed, 1.0), taxed))


def handover(bought: Sequence[Lot], grid: Grid, sell: float) -> Lots:
    """The lots of a market account (``run_market``'s, a block per asset: its deposits, and when
    taxed every year its years' purchases too) on the day it becomes the withdrawal plan's:
    ``grid`` starts on that day. A lot's units are its value
    there; its cost is what the market account would tax it on, the indexed cost less the account
    fees its units already paid, so selling everything on that day pays the same tax. By the law
    both its costs are handed on, less those fees: what is taxed there does not move when the
    proceeds and the two costs move together."""
    assets = grid.unit.shape[1]
    deposits = len(bought) // assets
    if deposits > MAX_LOTS:
        raise PlanError(
            f"A plan of more than {MAX_LOTS} lots an asset (its deposits, and a purchase a year "
            "when taxed every year) cannot be handed over lot by lot: use a capital and a cost "
            "share"
        )

    def table(values: list[float]) -> FloatArray:
        return np.array(values).reshape(assets, deposits).T

    value = table([lot.value for lot in bought])
    # Oldest first: the order of the deposits' own days.
    order = np.argsort([lot.day for lot in bought[:deposits]], kind="stable")
    if grid.plain is None:
        cost = (1.0 - sell) * value - table([lot.gain for lot in bought])
        return Lots((value / grid.unit[0])[order], (cost / grid.level[0])[order])
    return Lots(
        (value / grid.unit[0])[order],
        (table([lot.indexed for lot in bought]) / grid.level[0])[order],
        table([lot.plain for lot in bought])[order],
    )


def taxed_lots(lots: Lots, price: FloatArray, level: FloatArray) -> FloatArray:
    """Each lot's result by the law if all of it is sold at ``price`` a unit, on the index
    ``level`` (see **The law's caps** in the module docstring); both are ``(N, assets)``."""
    assert lots.plain is not None  # noqa: S101 - asked only of a plan by the law
    return taxable(lots.units * price[:, None], lots.plain, lots.basis * level[:, None])


def _weights(
    plan: Plan, assets: int, home: Home | None, shape: tuple[int, int], lots: bool
) -> FloatArray:
    """The plan's weights as shares of the capital, after checking the plan can run."""
    weights = np.asarray(plan.weights, dtype=np.float64)
    if plan.capital < 0 or (plan.capital == 0 and home is None and not lots):
        raise PlanError("The starting capital must be positive (or zero with an apartment)")
    if home is not None:
        if home.cash.shape != shape or home.worth.shape != shape:
            raise PlanError("The apartment's series do not match the plan's months")
        if home.role is Sale.ON_DATE and not 1 <= home.sell_on < shape[1]:
            raise PlanError("The apartment's sale must be on a month of the plan")
    if plan.buy < 0:
        raise PlanError("The buy commission cannot be negative")
    if not 0.0 <= plan.cost_share <= 1.0:
        raise PlanError("The cost share must be between 0 and 100%")
    if plan.amount < 0:
        raise PlanError("The amount cannot be negative")
    if not 0.0 <= plan.sell < 1.0:
        raise PlanError("The sell commission must be below 100%: no sale could pay anything")
    if not 0.0 <= plan.percent <= MAX_PERCENT:
        raise PlanError("The yearly percent sold must be between 0 and 1,200")
    amounts = (0.0 if plan.target is None else plan.target, plan.cap, plan.floor)
    if plan.rule is Rule.TARGET and not (
        all(0.0 <= a < math.inf for a in amounts) and plan.low <= plan.high
    ):
        raise PlanError(
            "A target rule's target, cap and floor must be zero or more, and its least a month "
            "no more than its most"
        )
    _check_dynamic(plan, shape[1])
    if len(weights) != assets or np.any(weights < 0) or weights.sum() <= 0:
        raise PlanError("The weights do not match the assets")
    if plan.risen is not None and len(plan.risen) != assets:
        raise PlanError("The index's rise since the purchase does not match the assets")
    return weights / weights.sum()


def _check_dynamic(plan: Plan, dates: int) -> None:
    """TY2's rules and TY3's needs can run: ``dates`` is the month dates' count, T + 1."""
    if plan.rule is Rule.GUARDRAILS and not (
        0.0 < plan.rate <= MAX_PERCENT
        and plan.rail >= 0.0
        and 0.0 <= plan.step < 1.0
        and plan.protect >= 0.0
    ):
        raise PlanError(
            "Guardrails need an initial rate above 0, rails of 0 or more, a step below 100% and "
            "the years with no cut of 0 or more"
        )
    if plan.rule is Rule.VPW and not (plan.real_return > -1.0 and 0.0 <= plan.bequest < math.inf):
        raise PlanError("VPW needs a return above -100% and a bequest of 0 or more")
    if plan.rule is Rule.DYNAMIC and not (plan.rise >= 0.0 and 0.0 <= plan.fall <= 1.0):
        raise PlanError("A floor and a ceiling need a rise of 0 or more and a fall of 0 to 100%")
    needs = plan.needs
    if needs is not None and not (
        all(
            a.shape == (dates,) and bool(np.all(np.isfinite(a) & (a >= 0.0)))
            for a in (needs.spend, needs.inflow, needs.pension)
        )
        and needs.extra > -1.0
    ):
        raise PlanError(
            "The needs must be amounts of 0 or more on the plan's months, and the personal "
            "inflation above -100%"
        )


class _Pooled:
    """One lot an asset, sold pro rata: the plan's capital at its cost share (``(N, 1, A)``);
    ``plain`` its cost as paid, by the law alone."""

    def __init__(self, lots: Lots) -> None:
        self.units, self.basis, self.plain = lots.units, lots.basis, lots.plain

    def dividends(self, reinvested: FloatArray, plain: FloatArray | None) -> None:
        self.basis += self.units * reinvested[:, None]
        if self.plain is not None and plain is not None:
            self.plain += self.units * plain[:, None]

    def value(self, unit: FloatArray) -> FloatArray:
        return np.einsum("nla,na->n", self.units, unit)

    def gain(self, proceeds: FloatArray, price: FloatArray, level: FloatArray) -> FloatArray:
        """The gain of selling all of it for ``proceeds``, at ``price`` a unit."""
        if self.plain is None:
            return proceeds - np.einsum("nla,na->n", self.basis, level)
        return taxed_lots(Lots(self.units, self.basis, self.plain), price, level).sum(axis=(1, 2))

    def realised(
        self, fraction: FloatArray, gain: FloatArray, proceeds: FloatArray, level: FloatArray
    ) -> tuple[FloatArray, FloatArray]:
        """The gain of selling ``fraction``, and its slope."""
        del proceeds, level  # pro rata: a share of the gain
        return fraction * gain, gain

    def sell(self, fraction: FloatArray) -> None:
        share = fraction[:, None, None]
        self.units *= 1.0 - share
        self.basis *= 1.0 - share
        if self.plain is not None:
            self.plain *= 1.0 - share

    def shrink(self, keep: FloatArray) -> None:
        self.units *= keep[:, None, None]

    def invest(self, units: FloatArray, basis: FloatArray, plain: FloatArray, slot: int) -> None:
        del slot  # new money joins the one lot
        self.units[:, 0] += units
        self.basis[:, 0] += basis
        if self.plain is not None:
            self.plain[:, 0] += plain

    def held(self) -> Lots:
        return Lots(self.units, self.basis, self.plain).each(lambda v: v[0].copy())

    def spread(self, n: int) -> _Pooled:
        return _Pooled(Lots(self.units, self.basis, self.plain).each(lambda v: _repeat(v[0], n)))


class _Running:
    """Known lots read from their running totals (see *Running totals* in the module docstring):
    ``(N, M, A)`` slots oldest first, the position sold to in each asset, and the dividends' cost
    a unit since the first day. The slots from ``used`` on are empty room for money invested later,
    a slot a month in order: the running totals are kept up to the last slot that holds a lot
    (``top``), not through the empty room after it."""

    #: The arrays with a row a realization.
    ROWS: tuple[str, ...] = (
        *("units", "paid", "per_unit", "sum_units", "sum_cost", "at", "lot", "before"),
        *("reinvested", "scale"),
    )

    def __init__(self, units: FloatArray, basis: FloatArray, used: int | None = None) -> None:
        n, slots, assets = units.shape
        self.top = slots if used is None else used
        self.units = np.array(units, dtype=np.float64)
        self.paid = np.where(units > 0, basis, 0.0)
        self.per_unit = np.divide(
            self.paid, self.units, out=np.zeros_like(self.units), where=units > 0
        )
        self.sum_units = np.concatenate(
            [np.zeros((n, 1, assets)), np.cumsum(self.units, axis=1)], axis=1
        )
        self.sum_cost = np.concatenate(
            [np.zeros((n, 1, assets)), np.cumsum(self.paid, axis=1)], axis=1
        )
        self.at = np.zeros((n, assets))
        self.lot = np.zeros((n, assets), dtype=np.int64)
        self.before = np.zeros((n, assets))
        self.reinvested = np.zeros((n, assets))
        self.scale = np.ones(n)
        self.rows: IntArray = np.arange(n)[:, None]
        self.columns: IntArray = np.arange(assets)

    def _take(self, values: FloatArray, lot: IntArray) -> FloatArray:
        """``values[n, lot[n, a], a]`` (a flat read: the arrays are contiguous)."""
        flat = (self.rows * values.shape[1] + lot) * values.shape[2] + self.columns
        return values.reshape(-1)[flat]

    def _running(self, at: FloatArray) -> tuple[FloatArray, FloatArray, IntArray]:
        """The running cost at ``at``, the cost a unit of the lot it is in, and that lot: the last
        slot whose running units are at most ``at``. A sale crosses few lots, so the search
        gallops from the lot the position is in (1, 2, 4... slots on), then halves the step."""
        low = self.lot.copy()
        # The slot after the last lot is empty, with the end's totals (as every empty slot).
        high = np.full_like(low, min(self.top, self.units.shape[1] - 1))
        step = 1
        while True:
            probe = np.minimum(low + step, high)
            fits = self._take(self.sum_units, probe) <= at
            low, high = np.where(fits, probe, low), np.where(fits, high, probe - 1)
            if not (fits & (low < high)).any():
                break
            step *= 2
        while (low < high).any():
            middle = (low + high + 1) // 2
            fits = self._take(self.sum_units, middle) <= at
            low, high = np.where(fits, middle, low), np.where(fits, high, middle - 1)
        per_unit = self._take(self.per_unit, low)
        start = self._take(self.sum_cost, low) + (at - self._take(self.sum_units, low)) * per_unit
        return start, per_unit, low

    def _to(self, fraction: FloatArray) -> FloatArray:
        """The position selling ``fraction`` of every asset moves to."""
        end = self.sum_units[:, self.top]
        return np.where(
            fraction[:, None] >= 1.0, end, self.at + fraction[:, None] * (end - self.at)
        )

    def dividends(self, reinvested: FloatArray, plain: FloatArray | None) -> None:
        del plain  # only by the law
        self.reinvested += reinvested

    def value(self, unit: FloatArray) -> FloatArray:
        return self.scale * ((self.sum_units[:, self.top] - self.at) * unit).sum(axis=1)

    def gain(self, proceeds: FloatArray, price: FloatArray, level: FloatArray) -> FloatArray:
        """The gain of selling all of it for ``proceeds``, at ``price`` a unit."""
        del price
        left = self.sum_units[:, self.top] - self.at
        held = self.sum_cost[:, self.top] - self.before + left * self.reinvested
        return proceeds - (held * level).sum(axis=1)

    def realised(
        self, fraction: FloatArray, gain: FloatArray, proceeds: FloatArray, level: FloatArray
    ) -> tuple[FloatArray, FloatArray]:
        """The gain of selling ``fraction`` first in, first out, and its slope there."""
        del gain
        to = self._to(fraction)
        after, per_unit, _ = self._running(to)
        sold = (after - self.before + (to - self.at) * self.reinvested) * level
        left = self.sum_units[:, self.top] - self.at
        slope = proceeds - (left * (per_unit + self.reinvested) * level).sum(axis=1)
        return fraction * proceeds - sold.sum(axis=1), slope

    def sell(self, fraction: FloatArray) -> None:
        self.at = self._to(fraction)
        self.before, _, self.lot = self._running(self.at)

    def shrink(self, keep: FloatArray) -> None:
        self.scale *= keep

    def invest(self, units: FloatArray, basis: FloatArray, plain: FloatArray, slot: int) -> None:
        del plain
        # A unit held is worth ``scale`` of one (a fund's fees shrink them): the money's units.
        units = units / self.scale[:, None]
        paid = basis - units * self.reinvested
        self.units[:, slot] += units
        self.paid[:, slot] += paid
        self.per_unit[:, slot] = np.divide(
            self.paid[:, slot],
            self.units[:, slot],
            out=np.zeros_like(paid),
            where=self.units[:, slot] > 0,
        )
        self._settle(slot + 1)
        self.sum_units[:, slot + 1 : self.top + 1] += units[:, None]
        self.sum_cost[:, slot + 1 : self.top + 1] += paid[:, None]
        # A position past the old end is now at the new lot's start.
        self.lot = np.minimum(self.lot, slot)

    def _settle(self, top: int) -> None:
        """Carry the end's totals over the empty slots up to ``top``."""
        if top > self.top:
            self.sum_units[:, self.top + 1 : top + 1] = self.sum_units[:, self.top, None]
            self.sum_cost[:, self.top + 1 : top + 1] = self.sum_cost[:, self.top, None]
            self.top = top

    def _left(self) -> FloatArray:
        """Each lot's units not sold yet."""
        self._settle(self.units.shape[1])
        start, end = self.sum_units[:, :-1], self.sum_units[:, 1:]
        return np.clip(end - np.maximum(self.at[:, None], start), 0.0, None)

    def held(self) -> Lots:
        left = self._left()
        return Lots(
            self.scale[:, None, None] * left, left * (self.per_unit + self.reinvested[:, None])
        )

    def spread(self, n: int) -> _Running:
        new = copy.copy(self)
        for name in self.ROWS:
            setattr(new, name, _repeat(getattr(self, name), n))
        new.rows = np.arange(n)[:, None]
        return new


#: Realizations whose lots' results are computed together (``_Capped.gain``).
CACHED = 32


class _Capped(_Running):
    """Known lots by the law (see **The law's caps** in the module docstring): ``linked`` and
    ``paid_unit`` are each lot's two costs a unit, less the dividends' of the days before it, and
    the running totals are of the lots' results at the month's prices, built again by ``gain``. A
    fund is never taxed so: its units are not scaled."""

    ROWS = (*_Running.ROWS, "linked", "paid_unit", "added")

    def __init__(self, lots: Lots, used: int) -> None:
        assert lots.plain is not None  # noqa: S101 - the book of a plan by the law
        super().__init__(lots.units, lots.basis, used)
        self.linked = self.per_unit.copy()
        self.paid_unit = np.divide(
            lots.plain, self.units, out=np.zeros_like(self.units), where=self.units > 0
        )
        self.added = np.zeros_like(self.reinvested)

    def dividends(self, reinvested: FloatArray, plain: FloatArray | None) -> None:
        assert plain is not None  # noqa: S101 - the grid is by the law too
        super().dividends(reinvested, plain)
        self.added += plain

    def gain(self, proceeds: FloatArray, price: FloatArray, level: FloatArray) -> FloatArray:
        # The lots every realization already sold are never read again.
        first = int(self.lot.min())
        here, after = slice(first, self.top), slice(first + 1, self.top + 1)
        self.sum_cost[:, first] = 0.0
        # ``taxable`` as the price less the median of it and the two costs, on arrays that fit in
        # the processor's cache: four times as fast as ``taxable`` on all of them at once.
        assets = self.units.shape[2]
        for start, a in product(range(0, len(self.at), CACHED), range(assets)):
            some = slice(start, start + CACHED)
            at = price[some, None, a]
            paid = self.paid_unit[some, here, a] + self.added[some, None, a]
            linked = self.linked[some, here, a] + self.reinvested[some, None, a]
            linked *= level[some, None, a]
            most = np.maximum(paid, linked)
            counted = np.minimum(np.maximum(np.minimum(paid, linked), at), most)
            each = self.per_unit[some, here, a] = at - counted
            each = self.units[some, here, a] * each
            self.sum_cost[some, after, a] = np.cumsum(each, axis=1)
        self.before, _, _ = self._running(self.at)
        return (self.sum_cost[:, self.top] - self.before).sum(axis=1)

    def realised(
        self, fraction: FloatArray, gain: FloatArray, proceeds: FloatArray, level: FloatArray
    ) -> tuple[FloatArray, FloatArray]:
        del gain, proceeds, level  # ``gain`` read them
        to = self._to(fraction)
        after, each, _ = self._running(to)
        left = self.sum_units[:, self.top] - self.at
        return (after - self.before).sum(axis=1), (left * each).sum(axis=1)

    def invest(self, units: FloatArray, basis: FloatArray, plain: FloatArray, slot: int) -> None:
        paid = self.units[:, slot] * self.paid_unit[:, slot] + plain - units * self.added
        super().invest(units, basis, plain, slot)
        self.linked[:, slot] = self.per_unit[:, slot]
        self.paid_unit[:, slot] = np.divide(
            paid, self.units[:, slot], out=np.zeros_like(paid), where=self.units[:, slot] > 0
        )

    def held(self) -> Lots:
        left = self._left()
        return Lots(
            left,
            left * (self.linked + self.reinvested[:, None]),
            left * (self.paid_unit + self.added[:, None]),
        )


def _book(lots: Lots, months: int = 0) -> _Running:
    """The book of known lots, with room for a purchase in each of ``months``."""
    used = lots.units.shape[1]
    if months:
        room = np.zeros((lots.units.shape[0], months, lots.units.shape[2]))
        lots = lots.each(lambda v: np.concatenate([v[0], room], axis=1))
    return _Running(lots.units, lots.basis, used) if lots.plain is None else _Capped(lots, used)


def _check_caps(grid: Grid, lots: Lots) -> None:
    """Both sides carry the cost as paid, or neither: a side that lost it would drop the caps."""
    if (grid.plain is None) != (lots.plain is None):
        raise ValueError("The grid and the lots must both be by the law, or neither")


def run_many(plan: Plan, grid: Grid, home: Home | None = None, lots: Lots | None = None) -> Many:
    """Run the plan on many realizations at once (see the module docstring): the grid's arrays
    are ``(N, T + 1, assets)`` and ``(N, T + 1)``, the apartment's ``(N, T + 1)``, known lots
    ``(N, lots, assets)``. Every step of the loop over the months is taken by all the
    realizations together."""
    return _many(plan, grid, home, lots)[0]


def resume_many(
    plan: Plan, grid: Grid, state: State | None, stop: int | None = None
) -> tuple[Many, State]:
    """``run_many`` on one account (no apartment, no known lots) from ``state`` (None: the first
    day) to month ``stop`` (None: the last), and the state after it (see **Stop and resume** in
    the module docstring). ``grid`` has the plan's :math:`T + 1` month dates; a state of one
    realization is spread over its N."""
    return _many(plan, grid, None, None, state, stop)


def _many(
    plan: Plan,
    grid: Grid,
    home: Home | None,
    lots: Lots | None,
    begin: State | None = None,
    stop: int | None = None,
) -> tuple[Many, State]:
    n, months, assets = grid.unit.shape[0], grid.unit.shape[1] - 1, grid.unit.shape[2]
    weights = _weights(plan, assets, home, (n, months + 1), lots is not None)
    book: _Pooled | _Running
    paid = plan.cost_share * plan.capital * weights
    start = Lots(
        (plan.capital * weights / grid.unit[:, 0])[:, None],
        ((paid if plan.risen is None else paid * plan.risen) / grid.level[:, 0])[:, None],
        None if grid.plain is None else np.tile(paid, (n, 1, 1)),
    )
    newest = None if lots is None else lots.units.shape[1] - 1
    if begin is not None:
        begin = begin.spread(n)
        book, newest = begin.books[0], begin.newest
    elif lots is None and plan.rule is not Rule.TARGET:
        # One pooled lot: its cost is a share of its value, and new money joins it.
        book = _Pooled(start)
    else:
        # A target rule's injections are lots sold last: the capital is the oldest lot.
        lots = start if lots is None else lots
        _check_caps(grid, lots)
        if lots.units.shape != lots.basis.shape or lots.units.shape[::2] != (n, assets):
            raise PlanError("The lots do not match the realizations and the assets")
        # A lot a month at most can join them: a rent surplus, an apartment's sale.
        book = _book(lots, months)
        newest = lots.units.shape[1] - 1
    terms = Part(
        grid,
        Lots(np.empty(0), np.empty(0)),
        np.full(months + 1, plan.gains_tax),
        np.zeros(months + 1),
        plan.management,
        plan.monthly_fee,
        plan.sell,
        np.full(n, plan.carried),
    )
    return _run(plan, weights, [(book, terms)], home, newest, begin, stop)


def run_parts(plan: Plan, parts: Sequence[Part]) -> Many:
    """Run the plan's rule on the sum of its parts (see **Parts** in the module docstring); the
    plan's capital, cost share, fees and tax are the parts'."""
    grid = parts[0].grid
    n, months = grid.unit.shape[0], grid.unit.shape[1] - 1
    weights = _weights(replace(plan, capital=0.0), grid.unit.shape[2], None, (n, months + 1), True)
    # A target's injections and the needs' money (an inflow, a pension above the amount) join
    # the first part.
    new_money = plan.rule is Rule.TARGET or plan.needs is not None
    books: list[tuple[_Pooled | _Running, Part]] = []
    for j, part in enumerate(parts):
        if part.grid.unit.shape[:2] != (n, months + 1) or part.lots.units.shape[0] != n:
            raise PlanError("The parts do not match the realizations and the months")
        if np.any(part.gains_tax + part.whole_tax >= 1.0):
            raise PlanError("A part's tax must leave something of a sale")
        _check_caps(part.grid, part.lots)
        if part.fund and part.grid.plain is not None:
            raise ValueError("A fund is not taxed by the law's caps on securities")
        carried = np.zeros(n) if part.carried is None or part.fund else part.carried
        # New money is a lot a month at most.
        book = _book(part.lots, months if new_money and j == 0 else 0)
        books.append((book, replace(part, carried=carried)))
    if not new_money:
        return _run(plan, None, books, None, None)[0]
    return _run(plan, weights, books, None, parts[0].lots.units.shape[1] - 1)[0]


def _run(  # noqa: PLR0912, PLR0915 - one loop over the months, as the docstring reads
    plan: Plan,
    weights: FloatArray | None,
    books: list[tuple[_Pooled | _Running, Part]],
    home: Home | None,
    newest: int | None,
    begin: State | None = None,
    stop: int | None = None,
) -> tuple[Many, State]:
    """The months of a plan (``weights``: the first part's, which new money buys; None: none
    comes), from ``begin`` (None: the first day; its books are ``books``') to month ``stop``
    (None: the last), and the state after it."""
    grid = books[0][1].grid
    n, months = grid.unit.shape[0], grid.unit.shape[1] - 1
    keeps = [1.0 - part.sell for _, part in books]
    rates = [1.0 - (1.0 - part.management) ** (1.0 / 12.0) for _, part in books]
    carried = [np.zeros(n) if part.carried is None else part.carried for _, part in books]
    pooled = len(books) == 1 and isinstance(books[0][0], _Pooled)
    fixed = plan.rule is Rule.FIXED
    target = plan.rule is Rule.TARGET
    guard = plan.rule is Rule.GUARDRAILS
    owing = plan.rule in OWING
    needs = plan.needs
    shape = (n, months + 1)
    balance, sold, commission, tax, fee, net, due = (np.zeros(shape) for _ in range(7))
    worth, home_cash, invested, injected, spent = (np.zeros(shape) for _ in range(5))
    balance[:, 0] = _sum([book.value(part.grid.unit[:, 0]) for book, part in books])
    #: A target rule's balance aimed at, and its month's amount :math:`w` until the next decision.
    aim = balance[:, 0] if plan.target is None else np.full(n, plan.target)
    owes = np.zeros(n)
    over = np.zeros(n, dtype=np.bool_)
    #: Guardrails' amount (shekels of the first day) and the year's growth so far; VPW's real
    #: amount sold a month; a floor and a ceiling's real amount sold the month before (TY2).
    real = np.full(n, plan.rate / 12.0) * balance[:, 0]
    grew = np.ones(n)
    pays = np.zeros(n)
    last = np.zeros(n)
    missed = np.zeros(shape, dtype=np.bool_)
    #: The realizations that still hold the apartment.
    held = np.full(n, home is not None)
    #: What a sale left owing (the loan above what it brought) that the account could not pay yet.
    debt = np.zeros(n)
    home_sold = np.zeros(n, dtype=np.int64)
    cause = np.full(n, "", dtype="<U7")
    if home is not None:
        worth[:, 0] = home.worth[:, 0]
    first, end = 0, months if stop is None else stop
    if begin is not None:
        first, carried = begin.month, begin.carried
        balance[:, first] = begin.balance
        aim, owes, real, grew, pays, last = (
            begin.aim,
            begin.owes,
            begin.real,
            begin.grew,
            begin.pays,
            begin.last,
        )
        held, debt, home_sold, cause = begin.held, begin.debt, begin.home_sold, begin.cause

    def invest(money: FloatArray, k: int) -> None:
        # The pooled lot, or the month's own new lot.
        assert weights is not None  # noqa: S101 - only a plan with new money invests
        slot = 0 if newest is None else newest + k
        books[0][0].invest(
            money[:, None] * weights / ((1.0 + plan.buy) * grid.unit[:, k]),
            money[:, None] * weights / grid.level[:, k],
            money[:, None] * weights,
            slot,
        )
        invested[:, k] += money
        commission[:, k] += money * plan.buy / (1.0 + plan.buy)

    def account(k: int) -> list[tuple[FloatArray, FloatArray, FloatArray, FloatArray]]:
        """Each part's value, the proceeds of selling all of it, their gain, and its fee."""
        out: list[tuple[FloatArray, FloatArray, FloatArray, FloatArray]] = []
        for (book, part), keep, rate in zip(books, keeps, rates, strict=True):
            value = book.value(part.grid.unit[:, k])
            proceeds = value * keep
            gain = book.gain(proceeds, part.grid.unit[:, k] * keep, part.grid.level[:, k])
            out.append((value, proceeds, gain, np.minimum(value, value * rate + part.monthly_fee)))
        return out

    def leaves(
        fraction: FloatArray,
        now: list[tuple[FloatArray, FloatArray, FloatArray, FloatArray]],
        k: int,
    ) -> tuple[FloatArray, FloatArray]:
        """What selling ``fraction`` of every part leaves after its tax, and its slope there."""
        got, slope = np.zeros(n), np.zeros(n)
        for (book, part), (_, proceeds, gain, _), loss in zip(books, now, carried, strict=True):
            gained, rising = book.realised(fraction, gain, proceeds, part.grid.level[:, k])
            kept = proceeds * (1.0 - part.whole_tax[k])
            got += fraction * kept - part.gains_tax[k] * np.maximum(gained - loss, 0.0)
            slope += kept - part.gains_tax[k] * (gained > loss) * rising
        return got, slope

    def fraction_for(
        need: FloatArray, now: list[tuple[FloatArray, FloatArray, FloatArray, FloatArray]], k: int
    ) -> FloatArray:
        """The fraction whose sale leaves ``need`` after its tax (at most 1)."""
        proceeds = _sum([p for _, p, _, _ in now])
        if pooled:
            _, _, gain, _ = now[0]
            return _fraction(need, proceeds, gain, carried[0], float(books[0][1].gains_tax[k]))
        nothing = (proceeds <= 0.0) | (need <= 0.0)
        everything = leaves(np.ones(n), now, k)[0] <= need
        if (nothing | everything).all():  # no fraction to look for this month
            return np.where(nothing, 0.0, 1.0)
        # Newton's steps from the untaxed fraction, inside a bracket each step narrows.
        untaxed = _sum(
            [
                p * (1.0 - part.whole_tax[k])
                for (_, part), (_, p, _, _) in zip(books, now, strict=True)
            ]
        )
        fraction = np.clip(need / np.where(untaxed > 0.0, untaxed, 1.0), 0.0, 1.0)
        low, high = np.zeros(n), np.ones(n)
        searching = ~(nothing | everything)
        for _ in range(STEPS):
            got, slope = leaves(fraction, now, k)
            miss = got - need
            low = np.where(searching & (miss < 0.0), fraction, low)
            high = np.where(searching & (miss >= 0.0), fraction, high)
            searching &= (np.abs(miss) > TOLERANCE * np.maximum(need, 1.0)) & (high - low > WIDTH)
            if not searching.any():
                break
            step = fraction - miss / np.where(slope > 0.0, slope, 1.0)
            inside = (step > low) & (step < high)
            fraction = np.where(searching, np.where(inside, step, (low + high) / 2.0), fraction)
        return np.where(nothing, 0.0, np.where(everything, 1.0, fraction))

    for k in range(first + 1, end + 1):
        if k in plan.forget:
            carried = [np.zeros(n) for _ in books]
        for book, part in books:
            plain = part.grid.plain
            book.dividends(part.grid.reinvested[:, k], None if plain is None else plain[:, k])
        now = account(k)
        # A fund's fee comes out of its units, before the month's sale.
        for (book, part), (value, _, _, fee_due) in zip(books, now, strict=True):
            if part.fund:
                book.shrink(1.0 - np.divide(fee_due, value, out=np.zeros(n), where=value > 0))
                fee[:, k] += fee_due
        if any(part.fund for _, part in books):
            now = [
                (v, p, g, np.zeros(n) if part.fund else f)
                for (v, p, g, f), (_, part) in zip(account(k), books, strict=True)
            ]
        value = _sum([v for v, _, _, _ in now])
        fee_due = _sum([f for _, _, _, f in now])
        index = grid.cpi[:, k] / grid.cpi[:, 0] if plan.indexed else np.ones(n)
        # Before any money comes in: what the market did to the account this month.
        before = balance[:, k - 1]
        grew *= np.divide(value, before, out=np.ones(n), where=before > 0.0)
        cpi = grid.cpi[:, k] / grid.cpi[:, 0]
        # A rule's amount and a dated need rise by the personal inflation too (TY3).
        lift = 1.0 if needs is None else (1.0 + needs.extra) ** (k / 12.0)
        need = index * lift
        spend = np.zeros(n) if needs is None else needs.spend[k] * cpi * lift
        if needs is not None and needs.inflow[k] > 0.0:
            invest(needs.inflow[k] * cpi, k)
            now = account(k)
            value = _sum([v for v, _, _, _ in now])
            fee_due = _sum([f for _, _, _, f in now])
        if fixed:
            due[:, k] = plan.amount * need
        if guard:
            if k % 12 == 1 and k > 1:
                year = index / (grid.cpi[:, k - 12] / grid.cpi[:, 0] if plan.indexed else 1.0)
                rate = np.divide(12.0 * real * need, value, out=np.full(n, np.inf), where=value > 0)
                if plan.skip:
                    real = np.where((grew < 1.0) & (rate > plan.rate), real / year, real)
                    rate = np.divide(
                        12.0 * real * need, value, out=np.full(n, np.inf), where=value > 0
                    )
                cutting = months - k + 1 > 12.0 * plan.protect
                real = np.where(
                    cutting & (rate > plan.rate * (1.0 + plan.rail)), real * (1.0 - plan.step), real
                )
                real = np.where(
                    rate < plan.rate * (1.0 - plan.rail), real * (1.0 + plan.step), real
                )
            due[:, k] = real * need
        if k % 12 == 1:
            grew = np.ones(n)
        if target:
            if plan.monthly or k % 12 == 1:
                per = 1.0 if plan.monthly else 12.0
                owes = np.clip((value / index - aim) / per, plan.low, plan.high)
            due[:, k] = np.maximum(owes, 0.0) * index
        rent = np.where(held, home.cash[:, k], 0.0) if home is not None else np.zeros(n)
        # A pension joins the month's cash (TY3): a rule of an amount sells less, one of a share
        # adds it to the income.
        cash = rent if needs is None else rent + needs.pension[k] * cpi
        owed = debt
        if home is not None and held.any():
            duty = fee_due - cash
            everything = leaves(np.ones(n), now, k)[0]
            planned = held & (home.role is Sale.ON_DATE and k == home.sell_on)
            forced = held & ~planned & (duty > 0.0) & (everything < duty - PAID)
            empty = held & ~planned & ~forced & (everything < due[:, k] + spend + duty - PAID)
            empty &= home.role is Sale.WHEN_EMPTY
            selling = planned | forced | empty
            if selling.any():
                cause[planned], cause[forced], cause[empty] = (
                    Cause.PLANNED,
                    Cause.FORCED,
                    Cause.EMPTY,
                )
                held = held & ~selling
                home_sold[selling] = k
                money = np.where(selling, home.worth[:, k], 0.0)
                invest(np.maximum(money, 0.0), k)
                owed = owed + np.maximum(-money, 0.0)
                now = account(k)
                value = _sum([v for v, _, _, _ in now])
                fee_due = _sum([f for _, _, _, f in now])
        inflow = cash
        if target:
            # The apartment's cash left after the fee and a debt pays an injection first.
            wanted = np.maximum(-owes, 0.0) * index - np.maximum(cash - fee_due - owed, 0.0)
            injected[:, k] = np.clip(wanted, 0.0, plan.cap * index)
            over = wanted - injected[:, k] > PAID
            inflow = cash + injected[:, k]
        duty = fee_due - inflow + owed
        if owing:
            fraction = fraction_for(due[:, k] + spend + duty, now, k)
        else:
            # VPW and a floor and a ceiling are real whatever ``indexed`` says.
            if plan.rule is Rule.VPW and k % 12 == 1:
                pays = _vpw(plan, months - k + 1, value / cpi)
            share = _share(plan, value, cpi, pays, last)
            least = fraction_for(duty, now, k)
            fraction = np.where(value > 0, np.maximum(share, least), 0.0)
            if plan.rule is Rule.DYNAMIC:
                last = np.where(value > 0, share * value / cpi, 0.0)
            if (spend > 0.0).any():
                # The need is sold for on top of the share (TY3).
                fraction = np.where(
                    spend > 0.0, fraction_for(leaves(fraction, now, k)[0] + spend, now, k), fraction
                )
        fraction = np.where(
            (1.0 - fraction) * value < PAID, np.where(value > 0, 1.0, 0.0), fraction
        )
        brought: list[FloatArray] = []
        taxed: list[FloatArray] = []
        for j, ((book, part), (worth_j, proceeds, gain, _)) in enumerate(
            zip(books, now, strict=True)
        ):
            gained, _ = book.realised(fraction, gain, proceeds, part.grid.level[:, k])
            brought.append(fraction * proceeds)
            taxed.append(
                part.gains_tax[k] * np.maximum(gained - carried[j], 0.0)
                + part.whole_tax[k] * brought[-1]
            )
            if not part.fund:
                carried[j] = np.maximum(carried[j] - gained, 0.0)
            commission[:, k] += fraction * worth_j * part.sell
            book.sell(fraction)
        tax[:, k] = _sum(taxed)
        available = _sum(brought) - tax[:, k] + inflow - owed
        debt = np.where(available < -PAID, -available, 0.0)
        paid = np.minimum(fee_due, np.maximum(available, 0.0))
        fee[:, k] += paid
        rest = available - paid
        sold[:, k] = fraction * value
        if needs is not None:
            # A dated need is paid before the month's income.
            spent[:, k] = np.minimum(np.maximum(rest, 0.0), spend)
            rest = rest - spent[:, k]
        if owing:
            net[:, k] = np.minimum(np.maximum(rest, 0.0), due[:, k])
            surplus = rest - due[:, k]
            if (surplus > PAID).any():
                invest(np.where(surplus > PAID, surplus, 0.0), k)
        else:
            net[:, k] = np.maximum(rest, 0.0)
        balance[:, k] = _sum([book.value(part.grid.unit[:, k]) for book, part in books])
        home_cash[:, k] = rent
        worth[:, k] = np.where(held, home.worth[:, k], -debt) if home is not None else -debt
        # A fixed amount not paid in full, or nothing left to sell and no apartment.
        missed[:, k] = (
            (due[:, k] - net[:, k] > PAID) | ((value <= 0.0) & ~held) | (spend - spent[:, k] > PAID)
        )
        if target:
            missed[:, k] |= over | (balance[:, k] < plan.floor * index)
    liquidation = worth[:, end]
    for (_, part), (value, proceeds, gain, _), loss in zip(
        books, account(end), carried, strict=True
    ):
        del value
        liquidation = (
            proceeds
            - part.gains_tax[end] * np.maximum(gain - loss, 0.0)
            - part.whole_tax[end] * proceeds
            + liquidation
        )
    # The last month kept (0: none), and the first short one (0: none).
    kept = ~missed[:, 1:]
    last_kept = np.where(kept.any(axis=1), months - np.argmax(kept[:, ::-1], axis=1), 0)
    short = missed.sum(axis=1)
    first_short = np.where(short > 0, np.argmax(missed, axis=1), 0)
    # A target rule fails at its first failed month (it may pay again after it).
    depleted = first_short if target else np.where(last_kept < months, last_kept + 1, 0)
    many = Many(
        balance,
        sold,
        commission,
        tax,
        fee,
        net,
        due,
        depleted,
        liquidation,
        worth,
        home_cash,
        invested,
        injected,
        spent,
        home_sold,
        cause,
        short,
        first_short,
        books[0][0].held(),
        carried[0],
    )
    state = State(
        end, balance[:, end], [book for book, _ in books], carried, aim, owes, real, grew, pays,
        last, held, debt, home_sold, cause, newest,
    )  # fmt: skip
    return many, state


def _share(
    plan: Plan, value: FloatArray, index: FloatArray, pays: FloatArray, last: FloatArray
) -> FloatArray | float:
    """The fraction a rule of a share sells this month (see the module docstring): VPW's
    ``pays``, or the percent held between the month before's real amount ``last`` moved by a
    twelfth of a year's fall and rise."""
    if plan.rule is Rule.VPW:
        return np.minimum(
            np.divide(pays * index, value, out=np.zeros_like(value), where=value > 0), 1.0
        )
    percent = min(plan.percent / 12.0, 1.0)
    if plan.rule is not Rule.DYNAMIC:
        return percent
    # The month before's real amount, moved by at most a twelfth of the year's rise or fall.
    low = last * (1.0 - plan.fall) ** (1.0 / 12.0)
    up = (1.0 + plan.rise) ** (1.0 / 12.0)
    high = last * up if math.isfinite(up) else np.inf
    safe = np.where(value > 0.0, value, 1.0)
    held = np.clip(percent, low * index / safe, high * index / safe)
    return np.where(last > 0.0, np.minimum(held, 1.0), percent)


def _vpw(plan: Plan, left: int, worth: FloatArray) -> FloatArray:
    """VPW's real amount sold a month for the ``left`` months, this one included, from a real
    ``worth``: the annuity due that ends at the bequest."""
    m = (1.0 + plan.real_return) ** (1.0 / 12.0) - 1.0
    v = 1.0 / (1.0 + m)
    due = float(left) if m == 0.0 else (1.0 - v**left) / (1.0 - v)
    return np.maximum((worth - plan.bequest * v ** (left - 1)) / due, 0.0)


def _sum(values: Sequence[FloatArray]) -> FloatArray:
    """The parts' values added, the first part's alone exactly as it is."""
    total = values[0]
    for value in values[1:]:
        total = total + value
    return total


def run(plan: Plan, grid: Grid, home: Home | None = None, lots: Lots | None = None) -> Result:
    """Run the plan on one realization: a batch of one."""
    if home is not None and (home.cash.ndim != 1 or home.worth.ndim != 1):
        raise PlanError("The apartment's series do not match the plan's months")
    many = run_many(
        plan,
        Grid(
            grid.unit[None],
            grid.reinvested[None],
            grid.level[None],
            grid.cpi[None],
            None if grid.plain is None else grid.plain[None],
        ),
        None if home is None else replace(home, cash=home.cash[None], worth=home.worth[None]),
        None if lots is None else lots.each(lambda v: v[0][None]),
    )
    return Result(
        many.balance[0],
        many.sold[0],
        many.commission[0],
        many.tax[0],
        many.fee[0],
        many.net[0],
        many.due[0],
        int(many.depleted[0]) or None,
        float(many.liquidation[0]),
        many.home[0],
        many.home_cash[0],
        many.invested[0],
        many.injected[0],
        many.spent[0],
        int(many.home_sold[0]) or None,
        Cause(str(many.cause[0])) if many.cause[0] else None,
        int(many.short[0]),
        int(many.first_short[0]) or None,
    )
