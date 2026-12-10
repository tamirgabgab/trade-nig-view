r"""A regular buyer, an ESPP buyer and an RSU holder from one day :math:`t_0` (ES3a, ADR 0109).

The chart's Equity compare panel, and later ES3c's sweep, ES3 and ES4, follow three people from the
same day: one who bought a share at the price :math:`R_0 = S_{t_0}`, one whose ESPP bought it at
:math:`E_0 = P_{t_0}` (``espp_price``), and one granted RSUs worth :math:`A = A_{t_0}` (the 30-day
reference value). At every later bar :math:`t` each one's value, gross and net gain under section
102 (``equity_rules``; every rule ``verified=False`` until ES7):

* **Regular:** :math:`g_r = S_t - R_0`, :math:`\text{net}_r = (1-c)\,g_r` (a loss offset at
  :math:`c`).
* **ESPP**, with the work-income part :math:`W = S_{t_0} - E_0` (the whole discount, the
  lookback's gain included): :math:`g_e = S_t - E_0`.

  * Before the 24 months: a gain is all work income, :math:`\text{net}_e = (1-m)\,g_e`; a loss is
    offset at :math:`c`.
  * From the 24 months' date: :math:`w = \min(W, \max(g_e, 0))`, :math:`k = g_e - w`,
    :math:`\text{net}_e = g_e - m\,w - c\,k`.
  * The 24 months run from the purchase :math:`t_0` (Israel, the default) or from the offering
    start :math:`t_0 - L` (``start="offering"``, the US way; only the date moves).
* **RSU** (nothing paid): before the 24 months from the grant :math:`t_0`,
  :math:`\text{net}_u = (1-m)\,S_t`; from them :math:`w = \min(A, S_t)`, :math:`k = S_t - w`,
  :math:`\text{net}_u = S_t - m\,w - c\,k`. With vesting, the lot vests :math:`V` months after
  :math:`t_0` (the values are computed before it too, marked unvested).

**Per share or the same amount** :math:`X`: :math:`X/R_0`, :math:`X/E_0` and :math:`X/A` shares
(fractions). The % are per share: regular against :math:`R_0`, ESPP against :math:`E_0`, the RSU
as a share of :math:`A` (its gross :math:`S_t/A`, so 100 % = :math:`A`). The annual %
:math:`(1+R)^{365/\text{days}} - 1` from 30 days held (none for the RSU, whose cost is 0).

**The break-even** of :math:`p` (a fraction) for the ESPP buyer: gross :math:`x = E_0(1+p)`; net
before the 24 months :math:`x = E_0(1 + p/(1-m))` for :math:`p \ge 0`, :math:`E_0(1 + p/(1-c))`
for :math:`p < 0`; after them, for :math:`p < 0` the same, else :math:`x = E_0 + pE_0/(1-m)` while
:math:`pE_0 \le (1-m)W`, otherwise :math:`x = E_0 + W + (pE_0 - (1-m)W)/(1-c)`. The regular
buyer's: :math:`R_0(1+p)` gross, :math:`R_0(1 + p/(1-c))` net. The RSU's, keeping :math:`q` of
:math:`A`: gross :math:`qA`; net before :math:`qA/(1-m)`; after, :math:`qA/(1-m)` while
:math:`qA \le (1-m)A`, else :math:`A + (qA - (1-m)A)/(1-c)`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from app.indicators.espp_price import add_months
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.models.equity import OFFERING_MONTHS, PERIOD_START, PeriodStart
from app.planner.equity_rules import CAPITAL_RATE, HOLDING_MONTHS, RULES, TOP_RATE

Start = PeriodStart
BoolArray = npt.NDArray[np.bool_]
#: The rules the comparison applies (``equity_rules``).
RULE_IDS = ("split_work", "split_capital", "rsu_work", "espp_work", "holding_period",
            "early_sale", "capital_loss")  # fmt: skip
#: The annual % is shown from this many days held.
ANNUAL_FROM_DAYS = 30


@dataclass(frozen=True, slots=True)
class Terms:
    """The panel's choices (rates as fractions)."""

    capital_rate: float = CAPITAL_RATE
    marginal_rate: float = TOP_RATE
    start: Start = PERIOD_START
    lookback_months: int = OFFERING_MONTHS
    #: Months from the grant to the RSU lot's vest; None = no vesting (sellable at once).
    vesting_months: int | None = None
    #: The same amount for each, in the symbol's currency; None = per share.
    amount: float | None = None
    #: The ESPP's (and the regular buyer's) break-even return, and the RSU's kept share of A.
    p: float = 0.0
    q: float = 1.0


@dataclass(frozen=True, slots=True)
class Buyer:
    shares: float
    cost: float
    value: FloatArray
    gross: FloatArray
    net: FloatArray
    gross_pct: FloatArray
    net_pct: FloatArray
    annual_gross: FloatArray
    annual_net: FloatArray


@dataclass(frozen=True, slots=True)
class BreakEven:
    gross: float
    #: Net before the 24 months' date and from it (equal for the regular buyer).
    net_before: float
    net_after: float


@dataclass(frozen=True, slots=True)
class Comparison:
    #: The bars from t0 on (UTC epoch seconds) and the calendar days held at each.
    time: IntArray
    days: FloatArray
    r0: float
    e0: float
    #: The ESPP's work-income part S_{t0} - E0.
    w: float
    #: The RSU's grant value (None without 30 earlier days).
    a: float | None
    #: The ESPP's 24 months' date, the RSU's (from the grant) and its vest (None: no vesting).
    capital_time: int
    rsu_capital_time: int
    vest_time: int | None
    regular: Buyer
    espp: Buyer
    rsu: Buyer | None
    regular_breakeven: BreakEven
    espp_breakeven: BreakEven
    rsu_breakeven: BreakEven | None
    verified: bool


def annual(ret: FloatArray, days: FloatArray) -> FloatArray:
    r""":math:`(1+R)^{365/\text{days}} - 1` from ``ANNUAL_FROM_DAYS`` days held, else NaN."""
    out = np.full(len(ret), np.nan, dtype=np.float64)
    ok = (days >= ANNUAL_FROM_DAYS) & (1.0 + ret > 0)
    out[ok] = (1.0 + ret[ok]) ** (365.0 / days[ok]) - 1.0
    return out


def espp_net(
    gain: FloatArray, w: float | FloatArray, after: BoolArray, c: float, m: float | FloatArray
) -> FloatArray:
    """The ESPP buyer's net gain per share (``after``: from the 24 months' date)."""
    work = np.where(after, np.minimum(w, np.maximum(gain, 0.0)), np.maximum(gain, 0.0))
    return gain - m * work - c * (gain - work)


def rsu_net(
    price: FloatArray, a: float | FloatArray, after: BoolArray, c: float, m: float | FloatArray
) -> FloatArray:
    """The RSU holder's net per share: all work income before the date, the split from it."""
    work = np.where(after, np.minimum(a, price), price)
    return price - m * work - c * (price - work)


def _buyer(
    shares: float, cost: float, value: FloatArray, net: FloatArray, base: float, days: FloatArray
) -> Buyer:
    gross = value - cost
    gross_pct, net_pct = gross / base / shares, net / base / shares
    return Buyer(
        shares, cost, value, gross, net, gross_pct, net_pct, annual(gross_pct, days),
        annual(net_pct, days),
    )  # fmt: skip


def espp_breakeven(e0: float, w: float, p: float, c: float, m: float) -> BreakEven:
    loss = e0 * (1 + p / (1 - c))
    before = loss if p < 0 else e0 * (1 + p / (1 - m))
    if p < 0:
        after = loss
    elif p * e0 <= (1 - m) * w:
        after = e0 + p * e0 / (1 - m)
    else:
        after = e0 + w + (p * e0 - (1 - m) * w) / (1 - c)
    return BreakEven(e0 * (1 + p), before, after)


def rsu_breakeven(a: float, q: float, c: float, m: float) -> BreakEven:
    before = q * a / (1 - m)
    after = before if q * a <= (1 - m) * a else a + (q * a - (1 - m) * a) / (1 - c)
    return BreakEven(q * a, before, after)


def equity_compare(
    time: IntArray, source: FloatArray, i0: int, e0: float, a: float | None, terms: Terms
) -> Comparison:
    """The three buyers from bar ``i0`` (``source``: the indicator's :math:`S`; ``e0``, ``a``:
    :math:`P_{t_0}` and :math:`A_{t_0}` from ``espp_price``)."""
    c, m = terms.capital_rate, terms.marginal_rate
    t = np.asarray(time[i0:], dtype=np.int64)
    s = np.asarray(source[i0:], dtype=np.float64)
    t0, r0 = int(t[0]), float(s[0])
    days = (t - t0) / SECONDS_PER_DAY
    w = r0 - e0
    start = t0 if terms.start == "purchase" else int(add_months(t[:1], -terms.lookback_months)[0])
    capital_time = int(add_months(np.array([start]), HOLDING_MONTHS)[0])
    rsu_capital_time = int(add_months(t[:1], HOLDING_MONTHS)[0])
    vest_time = (
        None if terms.vesting_months is None else int(add_months(t[:1], terms.vesting_months)[0])
    )
    x = terms.amount
    n_r = 1.0 if x is None else x / r0
    n_e = 1.0 if x is None else x / e0
    regular = _buyer(n_r, n_r * r0, n_r * s, n_r * (1 - c) * (s - r0), r0, days)
    espp = _buyer(
        n_e, n_e * e0, n_e * s, n_e * espp_net(s - e0, w, t >= capital_time, c, m), e0, days
    )
    rsu = None
    if a is not None:
        n_u = 1.0 if x is None else x / a
        net = n_u * rsu_net(s, a, t >= rsu_capital_time, c, m)
        value = n_u * s
        # The RSU's % are of its grant value: the gross S_t/A (100 % = A), the net net/A.
        rsu = Buyer(
            n_u, 0.0, value, value, net, value / a / n_u, net / a / n_u,
            np.full(len(s), np.nan), np.full(len(s), np.nan),
        )  # fmt: skip
    p = terms.p
    return Comparison(
        time=t,
        days=days,
        r0=r0,
        e0=e0,
        w=w,
        a=a,
        capital_time=capital_time,
        rsu_capital_time=rsu_capital_time,
        vest_time=vest_time,
        regular=regular,
        espp=espp,
        rsu=rsu,
        regular_breakeven=BreakEven(r0 * (1 + p), r0 * (1 + p / (1 - c)), r0 * (1 + p / (1 - c))),
        espp_breakeven=espp_breakeven(e0, w, p, c, m),
        rsu_breakeven=None if a is None else rsu_breakeven(a, terms.q, c, m),
        verified=all(r.verified for r in RULES if r.id in RULE_IDS),
    )
