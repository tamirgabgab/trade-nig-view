r"""An employee's equity plans as lots, taxed a year over every lot together (ES3 and ES4, ADRs
0113 and 0114).

One engine for every lot source: ES3's ESPP purchases (``espp_lots``) and ES4's RSU vests
(``rsu_lots``, its docstring has the grants and the vesting). A lot
is a number of shares acquired on a bar for a price paid :math:`E` a share (0 for an RSU), with a
section 102 reference value :math:`R` a share (the purchase day's price for an ESPP, answer 9;
the grant's 30-day mean for an RSU) and the date its 24 months end. Every rule is
``equity_rules``'. Defaults to start from, not tax advice.

**The ESPP's offerings** (``docs/ES_PLAN.md``, "Answers (2026-12-05, before ES3 and ES4)"):
back-to-back offerings of :math:`L` months from the first one's start :math:`t_s`; offering
:math:`k` runs from :math:`t_s + kL` to its purchase at :math:`t_s + (k+1)L` (calendar months,
``add_months``), each date the last bar on or before it. Its price is ``espp_price``'s,

.. math::
    E_k = (1 - d)\,\min(S_{\text{start}_k}, S_{\text{purchase}_k}).

Each month of the offering puts the share :math:`c` of that month's gross salary
:math:`M\,(1+g)^{y-y_0}` (its calendar year :math:`y`) aside in shekels, with no interest; the
sum and the cash carried :math:`C_k` are converted on the purchase day at the rate :math:`x`
(shekels per unit of the stock's currency; 1 for a shekel stock): :math:`D_k = (\sum + C_k)/x`.
With the \$25,000 limit (a dollar stock only, section 423) the year's purchases valued at their
offering start keep under it: :math:`n_k S_{\text{start}_k} \le 25{,}000 - U_y`; what the limit
leaves, :math:`D_k - \min(D_k, n^{\max} E_k)`, is refunded. The shares are
:math:`n_k = \lfloor \min(D_k, n^{\max}E_k)/E_k \rfloor` (or the fraction), and the leftover is
carried to the next offering, refunded at once, or 0 with fractions; the last carry is refunded.

**A lot's split at a sale** on bar :math:`j` with the price :math:`S_j` (``equity_rules``): the
gain :math:`G = S_j - E`; from the 24 months' date the work-income part is
:math:`w = \min(\max(R - E, 0), \max(G, 0))`, before it :math:`w = \max(G, 0)`; the capital part
:math:`k = G - w`. Both are in the stock's currency and converted at the sale day's rate
:math:`x_j` (the user's choice, 2026-12-05, replacing M4's indexation for these lots; the law's
when the company chose the exchange rate, ``foreign_share``). Without a trustee (``3i``, section
102(c)) the discount :math:`(R - E)` is salary on the purchase day (at its rate) and the gain from
:math:`R` is capital: :math:`w = 0`, :math:`k = S_j - R`.

**Linked to the CPI** (``cpi``, ES7, ADR 0275; the law's when the company did not choose the
exchange rate): :math:`E` and the benefit :math:`R - E` are shekels of the day they were set,
:math:`b` (an ESPP's purchase, an RSU's grant), moved to the sale by the index :math:`I`. With
:math:`c = I_j/I_b`, a share's real result :math:`G` is ``capital_gains.taxable`` of the proceeds
:math:`S_j x_j`, the cost :math:`E x_b` and its linked :math:`E x_b c` (a rise of the index never
makes a gain a loss), and from the 24 months' date

.. math::
    w = \min(\max(R - E, 0)\,x_b\,c,\ \max(G, 0)), \qquad k = G - w

(before it :math:`w = \max(G, 0)`), in shekels already. A lot without a trustee is not moved.

**A year's tax** over every lot sold in it (and every no-trustee purchase): with the year's salary
:math:`12M_y`, its lots' work income :math:`W_y` and capital gains :math:`K_y` (each lot's
:math:`k^+`),

.. math::
    T_y = \text{year\_tax}(12M_y, W_y, K_y) - \text{year\_tax}(12M_y, 0, 0)

(ES1's engine, National Insurance against the year's twelve ceilings). Each lot carries the share
of each kind its base gives it: the income tax and National Insurance by :math:`w_i/W_y`, the
capital tax by :math:`k_i^+/K_y` (exactly :math:`0.25\,k_i^+`), the surtax by
:math:`(w_i + k_i^+)/(W_y + K_y)`. A capital loss is each lot's alone, offset at 25%
(:math:`0.25\,k_i < 0`). A lot unsold on the last bar is valued as if sold on it: a layer of tax
on top of that year's sales, :math:`T(W + W_u, K + K_u) - T(W, K)`, shared the same way.

**Two stocks** (the ESPP's and the RSU's may differ, ES4): each lot is split on its own stock's
bars (``split``); the splits are joined and taxed together (``tax_lots``), so both plans' work
income in a year shares its brackets. The unsold layer goes on the latest year any unsold lot is
valued in.

**Against the index:** each lot's ``invested`` shekels go into the index on its acquisition
bar and are sold with the lot, 25% on the gain (``index_net``): an ESPP lot's spent, an RSU
lot's net if sold at the vest, its plan's lots taxed alone (ADR 0114).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, fields, replace

import numpy as np
import numpy.typing as npt

from app.indicators.espp_price import add_months, rsu_reference
from app.models import equity as eq
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray
from app.models.equity import GrantIn, Leftover, PeriodStart, Sale, Track
from app.planner.capital_gains import taxable
from app.planner.equity_rules import CAPITAL_RATE, HOLDING_MONTHS, RULES
from app.planner.income_tax import DEFAULT_POINTS, Tax, assumed_index, tax_year, year_tax

BoolArray = npt.NDArray[np.bool_]
SALES: tuple[Sale, ...] = ("quick", "capital", "hold", "keep")
#: The section 423 limit, dollars a calendar year at the offering start's price.
LIMIT_USD = 25_000.0
#: A whole number of shares a hair below an integer (float division) still counts as it.
_WHOLE = 1e-9
#: The rules the lots apply (``equity_rules``).
RULE_IDS = ("split_work", "split_capital", "surtax", "espp_work", "holding_period",
            "early_sale", "tax_event", "capital_loss", "ni_health", "track_3i",
            "foreign_share", "us_423", "rsu_work")  # fmt: skip


def years(time: IntArray) -> IntArray:
    """Each UTC epoch second's calendar year."""
    t = np.asarray(time, dtype=np.int64)
    return t.astype("datetime64[s]").astype("datetime64[Y]").astype(np.int64) + 1970


def _last_on_or_before(time: IntArray, at: IntArray) -> IntArray:
    return np.searchsorted(time, at, side="right") - 1


@dataclass(frozen=True, slots=True)
class Salary:
    """The gross monthly salary of ``year`` and its yearly growth (a fraction); ``index`` gives a
    year's 1 January CPI for the tax tables after the known years (ES1's assumed one by default,
    a world's own in ES5)."""

    monthly: float
    growth: float
    year: int
    points: float = DEFAULT_POINTS
    index: Callable[[int], float] = assumed_index

    def month(self, y: int | IntArray) -> FloatArray:
        return self.monthly * (1.0 + self.growth) ** (np.asarray(y, dtype=np.float64) - self.year)


@dataclass(frozen=True, slots=True)
class Lots:
    """One entry a lot: the acquisition bar, the shares, the price paid and the 102 reference
    value a share (the stock's currency), the time the split starts (the 24 months' end; the
    acquisition without a trustee), its track, the shekels paid, the offering's start or the
    grant (UTC epoch seconds), and the shekels the index comparison puts in on the acquisition
    day (an ESPP lot's spent; an RSU lot's net if sold at the vest)."""

    kind: IntArray
    bar: IntArray
    shares: FloatArray
    paid: FloatArray
    reference: FloatArray
    capital_from: IntArray
    track_3i: BoolArray
    spent: FloatArray
    start: IntArray
    invested: FloatArray

    def __len__(self) -> int:
        return len(self.bar)

    def take(self, which: BoolArray) -> Lots:
        return Lots(*(getattr(self, f.name)[which] for f in fields(Lots)))


ESPP, RSU = 0, 1


@dataclass(frozen=True, slots=True)
class EsppPlan:
    """The ESPP's terms (fractions; ``start`` the first offering's, UTC epoch seconds)."""

    start: int
    contribution: float = eq.CONTRIBUTION_PCT / 100
    discount: float = eq.DISCOUNT_PCT / 100
    lookback_months: int = eq.OFFERING_MONTHS
    limit: bool = eq.LIMIT
    leftover: Leftover = eq.LEFTOVER
    track: Track = eq.TRACK
    period_start: PeriodStart = eq.PERIOD_START


@dataclass(frozen=True, slots=True)
class Offering:
    start_bar: int
    bar: int
    #: The month's contributions put aside in it and the cash carried in, shekels.
    contributed: float
    carried_in: float
    price: float
    shares: float
    #: Refunded on the purchase day (the limit, the leftover; the last carry), shekels.
    refunded: float
    #: The limit cut the purchase.
    limited: bool
    #: The offering's start date (UTC epoch seconds), whatever bar it falls on.
    start: int


@dataclass(frozen=True, slots=True)
class EsppResult:
    lots: Lots
    offerings: tuple[Offering, ...]
    #: Every month's contribution: its time (the month's end) and shekels.
    paid_time: IntArray
    paid: FloatArray
    #: Offerings that started before the first bar (no price to buy at).
    skipped: int


def _purchase(plan: EsppPlan, cash: float, price: float, room: float) -> tuple[float, float]:
    """The shares ``cash`` buys at ``price`` within ``room`` (the limit's money), and the money
    the limit leaves inside it."""
    within = min(cash, room)
    n = within / price if price > 0 else 0.0
    return (n if plan.leftover == "fraction" else float(np.floor(n + _WHOLE))), within


def _espp_arrays(
    time: IntArray, source: FloatArray, rate: FloatArray, plan: EsppPlan,
    offerings: list[Offering],
) -> Lots:  # fmt: skip
    bars = np.array([o.bar for o in offerings], dtype=np.int64)
    shares = np.array([o.shares for o in offerings], dtype=np.float64)
    price = np.array([o.price for o in offerings], dtype=np.float64)
    bought = time[bars]
    starts = np.array([o.start for o in offerings], dtype=np.int64)
    if plan.track == "3i":
        capital_from = bought
    elif plan.period_start == "offering":
        capital_from = add_months(starts, HOLDING_MONTHS)
    else:
        capital_from = add_months(bought, HOLDING_MONTHS)
    return Lots(
        kind=np.full(len(bars), ESPP, dtype=np.int64),
        bar=bars,
        shares=shares,
        paid=price,
        reference=source[bars].astype(np.float64),
        capital_from=np.asarray(capital_from, dtype=np.int64),
        track_3i=np.full(len(bars), plan.track == "3i"),
        spent=shares * price * rate[bars],
        start=starts,
        invested=shares * price * rate[bars],
    )


def espp_lots(
    time: IntArray, source: FloatArray, rate: FloatArray, plan: EsppPlan, salary: Salary,
    *, dollars: bool,
) -> EsppResult:  # fmt: skip
    """The offerings of ``plan`` over the daily bars ``time``/``source`` (the module docstring);
    ``rate`` is each bar's shekels per unit of the stock's currency, ``dollars`` whether the
    \\$25,000 limit applies."""
    lb = plan.lookback_months
    limited = plan.limit and dollars
    used: dict[int, float] = {}
    offerings: list[Offering] = []
    paid_time: list[int] = []
    paid: list[float] = []
    carry = 0.0
    skipped = 0
    first = np.array([plan.start], dtype=np.int64)
    k = 0
    while len(time) and (buy_at := int(add_months(first, (k + 1) * lb)[0])) <= time[-1]:
        months, amounts = _contributions(plan, salary, k)
        k += 1
        i0, i1 = _last_on_or_before(time, np.array([months[0], buy_at])).tolist()
        if i0 < 0:
            skipped += 1
            continue
        paid_time.extend(add_months(months, 1).tolist())
        paid.extend(amounts.tolist())
        x, s0 = float(rate[i1]), float(source[i0])
        price = (1.0 - plan.discount) * min(s0, float(source[i1]))
        cash = (float(amounts.sum()) + carry) / x
        y = int(years(time[i1 : i1 + 1])[0])
        room = max(LIMIT_USD - used.get(y, 0.0), 0.0) / s0 * price if limited else cash
        n, within = _purchase(plan, cash, price, room)
        if limited:
            used[y] = used.get(y, 0.0) + n * s0
        left = 0.0 if plan.leftover == "fraction" else (within - n * price) * x
        refunded = (cash - within) * x + (left if plan.leftover == "refund" else 0.0)
        offering = Offering(
            i0, i1, float(amounts.sum()), carry, price, n, refunded, within < cash,
            int(months[0]),
        )  # fmt: skip
        offerings.append(offering)
        carry = left if plan.leftover == "carry" else 0.0
    if offerings and carry > 0.0:
        offerings[-1] = replace(offerings[-1], refunded=offerings[-1].refunded + carry)
    return EsppResult(
        _espp_arrays(time, source, rate, plan, offerings), tuple(offerings),
        np.array(paid_time, dtype=np.int64), np.array(paid, dtype=np.float64), skipped,
    )  # fmt: skip


def _contributions(plan: EsppPlan, salary: Salary, k: int) -> tuple[IntArray, FloatArray]:
    """Offering ``k``'s months and each month's contribution, shekels."""
    first = np.array([plan.start], dtype=np.int64)
    lb = plan.lookback_months
    months = np.array([add_months(first, k * lb + j)[0] for j in range(lb)], dtype=np.int64)
    return months, plan.contribution * salary.month(years(months))


def put_aside(plan: EsppPlan, salary: Salary, k: int, end: int) -> float:
    """The contributions paid into offering ``k`` before ``end`` (one still running, which
    ``espp_lots`` leaves out), shekels."""
    months, amounts = _contributions(plan, salary, k)
    return float(amounts[add_months(months, 1) < end].sum())


@dataclass(frozen=True, slots=True)
class RsuPlan:
    """The RSU's terms: ``grants`` grants a year apart from ``start`` (UTC epoch seconds), each
    ``grant`` shares or a value in the stock's currency (turned into shares at its grant value),
    vesting in equal tranches every ``vest_every`` months over ``vest_years`` years, the
    tranches before the ``cliff_months`` cliff vesting on it."""

    start: int
    grant: float = eq.GRANT
    grant_in: GrantIn = eq.GRANT_IN
    grants: int = eq.GRANTS
    vest_years: int = eq.VEST_YEARS
    cliff_months: int = eq.CLIFF_MONTHS
    vest_every: int = eq.VEST_EVERY


@dataclass(frozen=True, slots=True)
class RsuResult:
    lots: Lots
    #: Granted shares that vest after the last bar.
    unvested: float
    #: Grants with fewer than 30 earlier days (no grant value).
    skipped: int


def vest_dates(grant: IntArray, plan: RsuPlan) -> tuple[IntArray, IntArray]:
    r"""The days (UTC epoch seconds) the equal tranches of a ``grant`` made then vest on, and how
    many each day has: tranche :math:`j` of :math:`J = 12Y/f` (:math:`f` months apart) on
    :math:`\max(g + f(j+1), g + \text{cliff})`."""
    cliff = int(add_months(grant, plan.cliff_months)[0])
    vests = [max(int(add_months(grant, plan.vest_every * (j + 1))[0]), cliff)
             for j in range(12 * plan.vest_years // plan.vest_every)]  # fmt: skip
    dates, tranches = np.unique(vests, return_counts=True)
    return dates.astype(np.int64), tranches.astype(np.int64)


def rsu_lots(time: IntArray, source: FloatArray, plan: RsuPlan) -> RsuResult:
    r"""The vests of ``plan`` over the daily bars ``time``/``source``: grant :math:`g` on
    ``start`` plus :math:`12g` months, made while it is on or before the last bar; its value
    :math:`A_g` the mean of the 30 trading days before its day (``rsu_reference``), its shares
    :math:`n_g` (or the value over :math:`A_g`, fractions kept). Tranche :math:`j` of
    :math:`J = 12Y/f` (:math:`f` months apart) vests :math:`n_g/J` shares on
    :math:`\max(g + f(j+1), g + \text{cliff})` months from the grant, on the first bar on or after
    that date; tranches on one date are one lot, the lots in vest order (then grant). Each lot's
    24 months run from its grant (102, the deposit with the trustee); it pays nothing, and its 102
    reference value is :math:`A_g`."""
    day = time // SECONDS_PER_DAY
    first = np.array([plan.start], dtype=np.int64)
    rows: list[tuple[int, float, float, int]] = []  # bar, shares, A, grant
    unvested = 0.0
    skipped = 0
    for g in range(plan.grants):
        grant = add_months(first, 12 * g)
        if not len(time) or grant[0] > time[-1]:
            break
        a = float(rsu_reference(grant // SECONDS_PER_DAY, day, source)[0])
        if np.isnan(a):
            skipped += 1
            continue
        shares = plan.grant if plan.grant_in == "shares" else plan.grant / a
        dates, tranches = vest_dates(grant, plan)
        bars = np.searchsorted(time, dates, side="left")
        count = int(tranches.sum())
        for b, n in zip(bars.tolist(), tranches.tolist(), strict=True):
            if b >= len(time):
                unvested += shares * n / count
            else:
                rows.append((b, shares * n / count, a, int(grant[0])))
    rows.sort(key=lambda r: (r[0], r[3]))  # by vest, then grant: the RSU table reads in time order
    bar = np.array([r[0] for r in rows], dtype=np.int64)
    grant_time = np.array([r[3] for r in rows], dtype=np.int64)
    zeros = np.zeros(len(rows))
    lots = Lots(
        kind=np.full(len(rows), RSU, dtype=np.int64),
        bar=bar,
        shares=np.array([r[1] for r in rows], dtype=np.float64),
        paid=zeros,
        reference=np.array([r[2] for r in rows], dtype=np.float64),
        capital_from=add_months(grant_time, HOLDING_MONTHS).astype(np.int64),
        track_3i=np.zeros(len(rows), dtype=bool),
        spent=zeros,
        start=grant_time,
        invested=zeros,
    )
    return RsuResult(lots, unvested, skipped)


def sale_bars(time: IntArray, lots: Lots, sale: Sale, hold_years: int) -> IntArray:
    """Each lot's sale bar by ``sale`` (the first bar on or after its date), -1 when that is
    after the last bar or the lot is kept."""
    if sale == "keep" or len(lots) == 0:
        return np.full(len(lots), -1, dtype=np.int64)
    acquired = time[lots.bar]
    target = {
        "quick": acquired,
        "capital": np.maximum(acquired, lots.capital_from),
        "hold": add_months(acquired, 12 * hold_years),
    }[sale]
    j = np.searchsorted(time, target, side="left")
    return np.where(j < len(time), j, -1).astype(np.int64)


@dataclass(frozen=True, slots=True)
class Split:
    """Each lot at its sale bar (the last bar when unsold) on its own stock's bars, in shekels:
    the per-stock half of ``settle``. Lots of different stocks are taxed together by joining
    their splits (``join``) before ``tax_lots``."""

    sold: BoolArray
    bar: IntArray
    #: The sale bar's time (the last bar's when unsold).
    time: IntArray
    price: FloatArray
    rate: FloatArray
    proceeds: FloatArray
    #: The work-income part at the sale (0 without a trustee).
    work: FloatArray
    #: No trustee: the discount, salary on the purchase day at its rate (0 otherwise).
    discount: FloatArray
    capital: FloatArray
    track_3i: BoolArray
    buy_year: IntArray

    @property
    def sale_year(self) -> IntArray:
        return years(self.time)


def join(*parts: Split) -> Split:
    """The lots of every part, in order, as one."""
    return Split(*(np.concatenate([getattr(p, f.name) for p in parts]) for f in fields(Split)))


def linked_parts(
    sold_at: FloatArray, cost: FloatArray, benefit: FloatArray, rise: FloatArray, after: BoolArray
) -> tuple[FloatArray, FloatArray]:
    """The work and capital parts of a share sold at ``sold_at``, its ``cost`` and ``benefit``
    (shekels of the day they were set) linked to the CPI's ``rise`` since (the module docstring);
    ``after``: the 24 months are over."""
    real = taxable(sold_at, cost, cost * rise)
    gain = np.maximum(real, 0.0)
    w = np.where(after, np.minimum(benefit * rise, gain), gain)
    return w, real - w


def split(
    time: IntArray, source: FloatArray, rate: FloatArray, lots: Lots, sale: IntArray,
    cpi: FloatArray | None = None,
) -> Split:  # fmt: skip
    """Split every lot sold on ``sale`` (-1: unsold, valued on the last bar) into its work and
    capital parts (the module docstring): in the stock's currency, or linked to ``cpi``, the
    index on each bar."""
    sold = sale >= 0
    bar = np.where(sold, sale, len(time) - 1).astype(np.int64)
    price, x = source[bar].astype(np.float64), rate[bar].astype(np.float64)
    gain = price - lots.paid
    after = time[bar] >= lots.capital_from
    cap = np.maximum(lots.reference - lots.paid, 0.0)
    w = np.where(after, np.minimum(cap, np.maximum(gain, 0.0)), np.maximum(gain, 0.0))
    w = np.where(lots.track_3i, 0.0, w)
    k = np.where(lots.track_3i, price - lots.reference, gain - w)
    work, capital = w * lots.shares * x, k * lots.shares * x
    if cpi is not None:
        base = np.where(lots.kind == RSU, _last_on_or_before(time, lots.start), lots.bar)
        w, k = linked_parts(
            price * x, lots.paid * rate[base], cap * rate[base], cpi[bar] / cpi[base], after
        )
        work = np.where(lots.track_3i, work, w * lots.shares)
        capital = np.where(lots.track_3i, capital, k * lots.shares)
    # No trustee: the discount is salary on the purchase day, at that day's rate.
    discount = np.where(
        lots.track_3i, (lots.reference - lots.paid) * lots.shares * rate[lots.bar], 0.0
    )
    return Split(
        sold=sold, bar=bar, time=time[bar], price=price, rate=x,
        proceeds=price * lots.shares * x, work=work, discount=discount,
        capital=capital, track_3i=lots.track_3i,
        buy_year=years(time[lots.bar]),
    )  # fmt: skip


@dataclass(frozen=True, slots=True)
class TaxYearRow:
    year: int
    salary: float
    work: float
    capital: float
    losses: float
    income: float
    surtax: float
    insurance: float
    capital_tax: float

    @property
    def total(self) -> float:
        return self.income + self.surtax + self.insurance + self.capital_tax


@dataclass(frozen=True, slots=True)
class Settled:
    """Each lot split (``Split``) and taxed, in shekels, and the years."""

    split: Split
    #: The work-income part at the sale; without a trustee the discount, taxed at the purchase.
    work: FloatArray
    income: FloatArray
    surtax: FloatArray
    insurance: FloatArray
    capital_tax: FloatArray
    years: tuple[TaxYearRow, ...]
    #: The unsold lots' layer: what selling them on the last bar would add to its year.
    unsold_tax: Tax = field(default_factory=lambda: Tax(0.0, 0.0, 0.0, 0.0))

    @property
    def sold(self) -> BoolArray:
        return self.split.sold

    @property
    def bar(self) -> IntArray:
        return self.split.bar

    @property
    def price(self) -> FloatArray:
        return self.split.price

    @property
    def rate(self) -> FloatArray:
        return self.split.rate

    @property
    def proceeds(self) -> FloatArray:
        return self.split.proceeds

    @property
    def capital(self) -> FloatArray:
        return self.split.capital

    @property
    def tax(self) -> FloatArray:
        return self.income + self.surtax + self.insurance + self.capital_tax

    @property
    def net(self) -> FloatArray:
        return self.proceeds - self.tax


def _added(salary: Salary, y: int, base: tuple[float, float], more: tuple[float, float]) -> Tax:
    t = tax_year(y, salary.index)
    pay = 12.0 * float(salary.month(y))

    def tax(work: float, capital: float) -> Tax:
        return year_tax(
            pay, t, one_time=work, capital=capital, points=salary.points, by_month=False
        )

    before, after = tax(*base), tax(base[0] + more[0], base[1] + more[1])
    return Tax(
        after.income - before.income,
        after.capital - before.capital,
        after.surtax - before.surtax,
        after.insurance - before.insurance,
    )


def _share(part: FloatArray, total: float, amount: float) -> FloatArray:
    return part / total * amount if total > 0.0 else np.zeros_like(part)


@dataclass(frozen=True, slots=True)
class _Taxes:
    """Each lot's share of every year's tax, added a year (or a layer) at a time."""

    income: FloatArray
    surtax: FloatArray
    insurance: FloatArray
    capital: FloatArray

    def add(
        self, salary: Salary, y: int, base: tuple[float, float], w: FloatArray, k: FloatArray,
        insurance: bool,
    ) -> Tax:  # fmt: skip
        """Tax ``w`` and ``k`` (the lots' work and capital gains) on top of ``base`` in year
        ``y``, share it by the module docstring's rule, and return it."""
        wy, ky = float(w.sum()), float(k.sum())
        t = _added(salary, y, base, (wy, ky))
        t = replace(t, insurance=t.insurance if insurance else 0.0)
        self.income[:] += _share(w, wy, t.income)
        self.insurance[:] += _share(w, wy, t.insurance)
        self.surtax[:] += _share(w + k, wy + ky, t.surtax)
        self.capital[:] += _share(k, ky, t.capital)
        return t


def tax_lots(s: Split, salary: Salary, *, insurance: bool = True) -> Settled:
    """Tax the split lots a year at a time over all of them (the module docstring); the unsold
    ones as a layer on the year of the latest bar they are valued on."""
    sold, work, capital, discount = s.sold, s.work, s.capital, s.discount
    sale_year, buy_year = s.sale_year, s.buy_year
    gains = np.maximum(capital, 0.0)
    taxes = _Taxes(*(np.zeros(len(sold)) for _ in range(4)))

    def realized(y: int) -> tuple[FloatArray, FloatArray]:
        """Year ``y``'s work (sold lots' at the sale, a no-trustee discount at the purchase) and
        gains."""
        in_sale = sold & (sale_year == y)
        w_part = np.where(in_sale, work, 0.0) + np.where(
            s.track_3i & (buy_year == y), discount, 0.0
        )
        return w_part, np.where(in_sale, gains, 0.0)

    rows: list[TaxYearRow] = []
    for y in sorted({*sale_year[sold].tolist(), *buy_year[s.track_3i].tolist()}):
        w_part, k_part = realized(y)
        t = taxes.add(salary, y, (0.0, 0.0), w_part, k_part, insurance)
        rows.append(
            TaxYearRow(
                year=y, salary=12.0 * float(salary.month(y)), work=float(w_part.sum()),
                capital=float(k_part.sum()),
                losses=float(capital[sold & (sale_year == y) & (capital < 0.0)].sum()),
                income=t.income, surtax=t.surtax, insurance=t.insurance, capital_tax=t.capital,
            )
        )  # fmt: skip
    unsold_tax = Tax(0.0, 0.0, 0.0, 0.0)
    if (~sold).any():
        y = int(sale_year[~sold].max())
        w_base, k_base = realized(y)
        unsold_tax = taxes.add(
            salary, y, (float(w_base.sum()), float(k_base.sum())),
            np.where(sold, 0.0, work), np.where(sold, 0.0, gains), insurance,
        )  # fmt: skip
    return Settled(
        split=s, work=np.where(s.track_3i, discount, work), income=taxes.income,
        surtax=taxes.surtax, insurance=taxes.insurance,
        capital_tax=taxes.capital + np.where(capital < 0.0, CAPITAL_RATE * capital, 0.0),
        years=tuple(rows), unsold_tax=unsold_tax,
    )  # fmt: skip


def settle(
    time: IntArray, source: FloatArray, rate: FloatArray, lots: Lots, sale: IntArray,
    salary: Salary, *, insurance: bool = True, cpi: FloatArray | None = None,
) -> Settled:  # fmt: skip
    """Split and tax every lot of one stock sold on ``sale`` (-1: unsold, valued on the last
    bar), a year at a time over all of them (the module docstring)."""
    return tax_lots(split(time, source, rate, lots, sale, cpi), salary, insurance=insurance)


def at_vest(
    time: IntArray, source: FloatArray, rate: FloatArray, lots: Lots, salary: Salary, *,
    insurance: bool = True, cpi: FloatArray | None = None,
) -> Lots:  # fmt: skip
    """RSU ``lots`` whose ``invested`` is each one's net if sold on its vest, these lots taxed
    alone (ADR 0114): what goes into the index. A year's tax reads every lot of ``lots`` that
    vests in it, so the curve calls it on the bars up to each point (no later vest)."""
    quick = sale_bars(time, lots, "quick", 1)
    net = settle(time, source, rate, lots, quick, salary, insurance=insurance, cpi=cpi).net
    return replace(lots, invested=net)


def index_net(
    time: IntArray, index_close: FloatArray, index_rate: FloatArray, lots: Lots, bar: IntArray
) -> tuple[FloatArray, FloatArray]:
    """The same shekels as each lot's (``lots.invested``) in the index on its acquisition bar, sold
    on ``bar`` (``index_close``/``index_rate`` aligned to ``time``): each one's proceeds and net
    after 25% on its gain in the index's currency at the sale day's rate (a loss offset)."""
    cost = index_close[lots.bar] * index_rate[lots.bar]
    buy = index_close[lots.bar]
    # No index bar (or rate) on the purchase day: nothing bought (np.where would still divide).
    units = np.divide(lots.invested, cost, out=np.zeros(len(lots)), where=cost > 0)
    sell = index_close[bar]
    proceeds = units * sell * index_rate[bar]
    tax = CAPITAL_RATE * units * (sell - buy) * index_rate[bar]
    return proceeds, proceeds - tax


def verified() -> bool:
    return all(r.verified for r in RULES if r.id in RULE_IDS)


@dataclass(frozen=True, slots=True)
class Holding:
    """One stock's lots on its daily bars: their sale bars (-1 unsold), its shekel rate, and the
    index's close and rate on the same bars."""

    time: IntArray
    source: FloatArray
    rate: FloatArray
    lots: Lots
    sale: IntArray
    index_close: FloatArray
    index_rate: FloatArray
    #: RSU lots: ``invested`` is recomputed by ``at_vest`` on the bars up to each point.
    vest_net: bool = False
    #: The CPI on each bar, for lots linked to it; None: in the stock's currency.
    cpi: FloatArray | None = None


@dataclass(frozen=True, slots=True)
class Curve:
    """At each month's last bar (of every holding's bars together): the shekels put in so far,
    and what the plans and the same money in the index would leave if everything were sold on
    it (net, plus the cash not yet spent)."""

    time: IntArray
    contributed: FloatArray
    plan: FloatArray
    index: FloatArray


def curve(
    holdings: list[Holding], salary: Salary, paid_time: IntArray, paid: FloatArray, *,
    insurance: bool = True,
) -> Curve:  # fmt: skip
    """``split`` on each holding's bars up to each month's last time, the later sales not yet
    made, and ``tax_lots`` over all of them together (at least one holding with bars)."""
    time = np.unique(np.concatenate([h.time for h in holdings]))
    acquired = [int(h.time[h.lots.bar].min()) for h in holdings if len(h.lots)]
    first = min(acquired + paid_time.tolist()) if acquired else int(time[0])
    month = time.astype("datetime64[s]").astype("datetime64[M]")
    ends = time[np.append(month[1:] != month[:-1], True)]
    ends = ends[ends >= first]
    put = np.zeros(len(ends))
    plan = np.zeros(len(ends))
    index = np.zeros(len(ends))
    for i in range(len(ends)):
        t = int(ends[i])
        put[i] = float(paid[paid_time <= t].sum())
        parts: list[Split] = []
        spent = in_index = 0.0
        for h in holdings:
            b = int(np.searchsorted(h.time, t, side="right")) - 1
            held = h.lots.bar <= b
            if b < 0 or not held.any():
                continue
            sub = h.lots.take(held)
            upto = slice(0, b + 1)
            cpi = None if h.cpi is None else h.cpi[upto]
            if h.vest_net:
                sub = at_vest(h.time[upto], h.source[upto], h.rate[upto], sub, salary,
                              insurance=insurance, cpi=cpi)  # fmt: skip
            cut = np.where((h.sale[held] >= 0) & (h.sale[held] <= b), h.sale[held], -1)
            sp = split(h.time[upto], h.source[upto], h.rate[upto], sub, cut, cpi)
            parts.append(sp)
            spent += float(sub.spent.sum())
            idx = index_net(h.time[upto], h.index_close[upto], h.index_rate[upto], sub, sp.bar)
            in_index += float(idx[1].sum())
        cash = put[i] - spent
        net = float(tax_lots(join(*parts), salary, insurance=insurance).net.sum()) if parts else 0.0
        plan[i] = cash + net
        index[i] = cash + in_index
    return Curve(ends.astype(np.int64), put, plan, index)
