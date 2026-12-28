"""``/api/planner/hindsight`` - what the best decisions would have left (MX3a, ADR 0281): the search
(``app.hindsight.route``), the account run day by day on its route (``app.hindsight.replay``),
which every number here comes from, and beside it the same deposits split evenly and in the
S&P 500. At once or in the background (``/planner/jobs``). It knows the future: nothing but its
tab reads it."""

from __future__ import annotations

import datetime as dt
import math
import time
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from typing import Annotated, Literal, Self, cast

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out, no_tick
from app.api.planner import (
    MAX_DEPOSITS,
    AssetIn,
    Currency,
    DepositIn,
    FromSettings,
    InflationIn,
    InvalidPlanError,
    MixIn,
    Percent,
    boi_rates,
    ceiling_index,
    filled,
    inflation_spec,
    load_mix,
    losses_note,
)
from app.data.bar_service import BarService
from app.data.trading_calendar import nyse_last_close
from app.data.universe import Universe
from app.display import fmt
from app.errors import DataUnavailableError, NoDataError
from app.hindsight.dates import nodes, open_days
from app.hindsight.line import Cut, drawn, stretches
from app.hindsight.replay import SAME, Action, Replay, agrees, replay
from app.hindsight.route import Route, find
from app.hindsight.search import MANY_STOCKS, calendar, check, search
from app.hindsight.spec import (
    CASH,
    CASH_RATE,
    FEES,
    Cash,
    Keep,
    Limits,
    Plan,
    Rhythm,
    Split,
    Surtax,
)
from app.hindsight.split import even_split
from app.hindsight.summary import TAXES, Summary, days_held, summarise
from app.macro.service import MacroService
from app.models.planner import LossSettings
from app.models.settings import Planner
from app.models.synthetic import LAST_DAY
from app.planner.data import (
    AssetRequest,
    FxSeries,
    LoadedAsset,
    Macro,
    cpi_path,
    first_day,
    last_day,
    load_asset,
    rate_on,
    usd_ils,
)
from app.planner.deposit_rules import Rates
from app.planner.deposits import (
    EPOCH,
    Deposit,
    Recurring,
    day_number,
    expand,
    months_between,
)
from app.planner.equity_rules import SURTAX_THRESHOLD
from app.planner.income_tax import tax_year
from app.planner.inflation import CpiPath
from app.planner.market import (
    DAYS_PER_YEAR,
    MAX_STALE_DAYS,
    AssetData,
    Fees,
    PlanError,
    TaxBase,
    Taxes,
)
from app.planner.notes import Assumption, Noted
from app.planner.vehicles import CEILING_DAY

router = APIRouter(tags=["planner"])

#: What the index beside the route is held in.
INDEX = "SPY"
#: The S&P 500 and the Nasdaq-100 together, and room for more.
MOST_STOCKS = 600
#: So many stocks are named in a warning about many of them.
NAMED = 5
#: The largest deposit a rising amount may reach.
MOST = 1e12
#: The form's inputs a plan's error is about (``PlanError.field``).
FIELDS = {"deposits": "hindsight_start", "sell": "hindsight_end"}
#: A cost that would leave nothing is no cost anyone pays.
Cost = Annotated[float, Field(ge=0, le=50)]


class EveryIn(BaseModel):
    """A deposit every interval, whose amount may change after each one."""

    start: dt.date = Field(le=LAST_DAY)
    amount: float = Field(gt=0, le=MOST)
    every: int = Field(default=1, ge=1, le=366)
    unit: Literal["days", "weeks", "months", "years"] = "months"
    count: int = Field(default=0, ge=0, le=MAX_DEPOSITS, description="0: until the plan ends")
    raise_pct: float = Field(default=0.0, ge=-99, le=100, description="Of the amount, each raise")
    raise_sum: float = Field(default=0.0, ge=-MOST, le=MOST, description="Added at each raise")
    raise_yearly: bool = Field(default=False, description="A raise a year, not one a deposit")
    indexed: bool = Field(default=False, description="Raise the amount yearly with the CPI")
    amounts: list[Annotated[float, Field(ge=0, le=MOST)]] = Field(
        default_factory=list[float],
        max_length=MAX_DEPOSITS,
        description="The amounts one by one, instead of `amount` and its raises; the last goes on",
    )

    def until(self, end: dt.date) -> Recurring:
        """The deposits until the plan's ``end``, at most ``count`` of them when one is given."""
        days = {"days": self.every, "weeks": 7 * self.every}.get(self.unit)
        months = self.every * (12 if self.unit == "years" else 1)
        if self.start > end:
            count = 0
        elif days is None:
            count = months_between(self.start, end) // months + 1
        else:
            count = (end - self.start).days // days + 1
        count = min(count, self.count or count)
        return Recurring(
            self.start, self.amount, months, count, self.indexed, every_days=days,
            growth=self.raise_pct / 100, step=self.raise_sum, yearly=self.raise_yearly,
            amounts=tuple(self.amounts),
        )  # fmt: skip


class RhythmIn(BaseModel):
    """How often one may decide; the plan's first day always counts."""

    every_months: int = Field(default=12, ge=0, le=120, description="0: the first day only")
    month: int | None = Field(
        default=1, ge=1, le=12, description="A calendar month it falls in; null: from the first day"
    )
    deposits: bool = Field(default=False, description="On every deposit's day too")

    def rhythm(self) -> Rhythm:
        return Rhythm(self.every_months, self.month, self.deposits)


class CashIn(BaseModel):
    """What the money that waits earns."""

    source: Literal["rate", "boi"] = Field(
        default="rate", description="A typed yearly rate, or the Bank of Israel's as it was"
    )
    rate_pct: float = Field(default=100 * CASH_RATE, ge=0, le=100, description="Before tax")
    spread_pct: float = Field(default=0.0, ge=0, le=100, description="Off the Bank of Israel's")
    deposit: bool = Field(
        default=False, description="A bank deposit, its interest taxed 15%; off: a fund"
    )
    managed: bool = Field(default=True, description="The management fee is taken from it too")


class CostsIn(BaseModel):
    deposit_pct: Cost = 100 * FEES.deposit
    buy_pct: Cost = 100 * FEES.buy
    sell_pct: Cost = 100 * FEES.sell
    management_pct: Cost = Field(default=0.0, description="Of the account's value, a year")
    monthly_fee: float = Field(default=0.0, ge=0, le=MOST, description="Shekels a month")
    least_commission: float = Field(
        default=0.0, ge=0, le=MOST, description="Of a purchase or a sale, in the stock's currency"
    )
    conversion_pct: Cost = Field(
        default=0.0, description="Of every sum moved between shekels and dollars"
    )

    def fees(self) -> Fees:
        return Fees(
            self.deposit_pct / 100,
            self.buy_pct / 100,
            self.sell_pct / 100,
            self.management_pct / 100,
            self.monthly_fee,
        )


class SaleTaxesIn(FromSettings):
    """The tax of each sale; null: Settings > Planner's rates and Settings > Tax's losses."""

    gains_pct: Percent | None = None
    dividend_pct: Percent | None = None
    base: TaxBase = TaxBase.NOMINAL
    losses: LossSettings | None = None
    surtax: bool = Field(default=False, description="Count the surtax (section 121B) too")
    other_income: float = Field(
        default=0.0, ge=0, le=MOST,
        description="A year's taxable income besides the plan, in 2026 shekels, for the surtax",
    )  # fmt: skip

    def with_settings(self, p: Planner) -> Self:
        return self.model_copy(
            update={
                "gains_pct": p.gains_tax_pct if self.gains_pct is None else self.gains_pct,
                "dividend_pct": p.dividend_tax_pct
                if self.dividend_pct is None
                else self.dividend_pct,
                "losses": self.losses or p.losses,
            }
        )

    def taxes(self) -> tuple[Taxes, LossSettings]:
        t = self.with_settings(Planner())  # nothing is left to fill: the route filled it
        assert t.gains_pct is not None  # noqa: S101
        assert t.dividend_pct is not None  # noqa: S101
        assert t.losses is not None  # noqa: S101
        terms = Taxes(t.gains_pct / 100, t.dividend_pct / 100, t.base, losses=t.losses.rules())
        return terms, t.losses


class ShareIn(BaseModel):
    """A stock whose share is not the one of all the others."""

    symbol: str = Field(min_length=1, max_length=20)
    least_pct: Percent | None = Field(default=None, description="Null: as the others")
    most_pct: Percent | None = Field(default=None, description="Null: as the others")
    weight_pct: Percent = Field(default=0.0, description="Its weight, when the weights are given")


class LimitsIn(BaseModel):
    """What the choice is held to (MX4). Two limits that do not go together are refused."""

    split: Split = Field(
        default="one",
        description="All the money in the best stock; each stock inside a range; weights given in "
        "`shares`; or the best fixed weights, found",
    )
    least_pct: Percent = Field(default=0.0, description="Of each stock, with a range or the best")
    most_pct: Percent = Field(default=100.0, description="Of each stock, with a range or the best")
    shares: list[ShareIn] = Field(default_factory=list[ShareIn], max_length=60)
    keep: Keep = Field(
        default="money",
        description="How the weights are kept: by each purchase alone; with new money, and nothing "
        "sold; on every switch day; or on one where a weight is off by more than `band_pct`. A "
        "range is of each purchase, or (`always`) of the whole account on every switch day",
    )
    band_pct: Percent = Field(default=5.0, description="Of the account")
    switches: int | None = Field(
        default=None, ge=0, le=1000, description="At most, each of the whole account; null: any"
    )
    stocks: int = Field(default=0, ge=0, le=60, description="Different ones at most (0: any)")
    standing: bool = Field(
        default=False,
        description="What is deposited between two buying days buys at once what the last chose",
    )
    apart_months: int = Field(
        default=0, ge=0, le=120,
        description="Trade on the best days, at least so many months apart, instead of the "
        "rhythms (0: off); with `switch` on the first day alone nothing is sold",
    )  # fmt: skip
    invested: bool = Field(default=False, description="No waiting in cash once one may buy")

    def limits(self, symbols: Sequence[str]) -> Limits:
        own = {x.symbol.strip().upper(): x for x in self.shares}
        unknown = own.keys() - {s.upper() for s in symbols}
        if unknown:
            raise PlanError(f"A weight for {min(unknown)}, which is not in the list")

        def each(name: Literal["least_pct", "most_pct"]) -> tuple[float, ...]:
            typed = [getattr(own.get(s.upper()), name, None) for s in symbols]
            return tuple((getattr(self, name) if x is None else x) / 100 for x in typed)

        least, most = tuple[float, ...](), tuple[float, ...]()
        if self.split == "fixed":
            least = tuple(own[s.upper()].weight_pct / 100 if s.upper() in own else 0.0
                          for s in symbols)  # fmt: skip
        elif self.split != "one":
            least, most = each("least_pct"), each("most_pct")
        return Limits(
            self.split, least, most, self.keep, self.band_pct / 100, self.switches, self.stocks,
            self.standing, self.apart_months, self.invested,
        )  # fmt: skip


class DepositsIn(BaseModel):
    """The money put in, and until when."""

    deposits: list[DepositIn] = Field(default_factory=list[DepositIn], max_length=MAX_DEPOSITS)
    recurring: list[EveryIn] = Field(default_factory=list[EveryIn], max_length=20)
    end: dt.date | None = Field(
        default=None, le=LAST_DAY, description="Null: the last day with prices"
    )
    inflation: InflationIn = InflationIn()

    def every(self, end: dt.date, cpi: CpiPath) -> list[Deposit]:
        """Every deposit until ``end``, in the currency typed."""
        plans = [r.until(end) for r in self.recurring]
        if len(self.deposits) + sum(p.count for p in plans) > MAX_DEPOSITS:
            most = fmt(MAX_DEPOSITS, "count")
            raise PlanError(f"At most {most} deposits: deposit less often, or for a shorter time")
        try:
            every = expand([Deposit(d.date, d.amount) for d in self.deposits], plans, cpi)
        except OverflowError:
            every = [Deposit(end, math.inf)]
        if any(d.amount > MOST for d in every):
            raise PlanError("The deposits rise too fast: a smaller raise, or fewer of them")
        return every


class HindsightRequest(MixIn, DepositsIn):
    assets: list[AssetIn] = Field(min_length=1, max_length=MOST_STOCKS)
    deposit_currency: Currency = Field(
        default="ILS", description="Of every deposit; a dollar one is worth its day's rate"
    )
    buy: RhythmIn = RhythmIn()
    switch: RhythmIn = RhythmIn()
    least_months: int = Field(default=0, ge=0, le=1200, description="A stock is held (0: no limit)")
    most_months: int = Field(default=0, ge=0, le=1200, description="A stock is held (0: no limit)")
    limits: LimitsIn = LimitsIn()
    cash: CashIn = CashIn()
    costs: CostsIn = CostsIn()
    whole_shares: bool = False
    taxes: SaleTaxesIn = SaleTaxesIn()

    @model_validator(mode="after")
    def _limits(self) -> Self:
        if 0 < self.most_months < self.least_months:
            raise ValueError("The longest holding is shorter than the shortest")
        return self


class FallOut(BaseModel):
    share: float
    peak: dt.date
    bottom: dt.date
    over: dt.date | None = Field(description="The day it was made up; null: not by the end")


class YearOut(BaseModel):
    year: int
    change: float


class HindsightSide(BaseModel):
    """The final numbers of one way to invest the deposits (``app.hindsight.summary``)."""

    deposited: float
    final: float = Field(description="Net: after every cost and tax, all of it sold")
    profit: float
    real: float = Field(description="The final sum in shekels of the first deposit's day")
    before_tax: float
    costs: float = Field(description="Every fee and commission")
    taxes: float
    yearly: float | None = Field(description="The fixed yearly return that leaves the same sum")
    yearly_real: float | None
    yearly_before_tax: float | None
    yearly_before_costs: float | None = Field(description="Before every cost and tax")
    weighted: float = Field(description="The time-weighted return a year")
    fall: FallOut | None
    best_year: YearOut | None
    worst_year: YearOut | None
    months_up: float | None
    purchases: int
    sales: int
    days_held: float | None
    in_cash: float = Field(description="The share of the time in cash, by the money")
    best_symbol: str | None = Field(description="The stock that made the most")
    best_share: float | None = Field(description="Of what all of them and the cash made")


Step = Literal[
    "price", "dollar", "dividends", "cash", "deposit_fee", "commission", "conversion",
    "management", "monthly", "dividend_tax", "gains_tax", "set_off", "surtax",
]  # fmt: skip


class HindsightStep(BaseModel):
    key: Step
    amount: float


class StockOut(BaseModel):
    """What one stock, the cash or the account itself made; the rows add up to the profit."""

    name: str
    kind: Literal["stock", "cash", "account"]
    purchases: int
    days_held: float | None
    price: float
    dollar: float
    income: float = Field(description="Dividends, or the cash's interest")
    costs: float
    taxes: float
    total: float


class InsteadOut(BaseModel):
    """What the best stock did until the next decision, before costs and tax."""

    symbol: str
    change: float
    until: dt.date


class ActionOut(BaseModel):
    """What was done on a day. ``stayed``: a decision that left waiting money in cash;
    ``kept``: one that left every stock as it was."""

    date: dt.date
    kind: Literal["deposit", "buy", "sell", "to_cash", "from_cash", "stayed", "kept"]
    symbols: list[str]
    units: float | None = None
    price: float | None = Field(default=None, description="In the stock's currency")
    rate: float | None = Field(default=None, description="Shekels to the dollar; null: none used")
    amount: float | None = Field(default=None, description="Shekels, before the costs and the tax")
    costs: float = 0.0
    tax: float = 0.0
    profit: float | None = Field(default=None, description="A sale's, net")
    until: dt.date | None = Field(default=None, description="Held, or waiting, until this day")
    cash: float = Field(description="After the day")
    net: float = Field(description="What everything would leave if sold at the day's close")
    instead: InsteadOut | None = None


class HoldingOut(BaseModel):
    name: str
    kind: Literal["stock", "cash"]
    values: list[float] = Field(description="At each day's close, before any cost of selling")


class LineOut(BaseModel):
    """The route over time, for a graph (``app.hindsight.line.drawn``): a value a day, or a long
    plan's falls, tops and the day of every row of ``actions``."""

    dates: list[dt.date]
    net: list[float] = Field(description="What everything would leave if sold at the day's close")
    put: list[float] = Field(description="Put in by the end of the day")
    level: list[float] = Field(description="The CPI over the first day's")
    holdings: list[HoldingOut] = Field(description="What was held: the most money first, cash last")
    even: list[float] = Field(description="The equal split's net")
    without: list[float] | None = Field(description="The net without the limits; null: none is on")
    index: list[float] | None = Field(description="The S&P 500's net")


class StretchOut(BaseModel):
    """The net profit of a part of the plan; the parts add up to the whole."""

    since: dt.date
    until: dt.date
    held: list[str] = Field(description="The most money for the most days first")
    start: float
    put: float
    end: float
    profit: float
    change: float | None = Field(description="Of the start and what was put in")
    real: float = Field(description="In shekels of the first deposit's day")
    real_change: float | None


class BetweenOut(BaseModel):
    """The net profit between one deposit and the next, and by calendar period."""

    deposits: list[StretchOut]
    month: list[StretchOut]
    quarter: list[StretchOut]
    year: list[StretchOut]


class WeightOut(BaseModel):
    name: str
    share: float


class HindsightResponse(Noted):
    first: dt.date
    end: dt.date
    answer: Literal["exact", "range", "found", "given"] = Field(
        description="The most there is; between the route and `bound`; the best fixed weights "
        "found, or whole shares, with no bound; or weights that were given"
    )
    exact: bool = Field(description="No plan under the same limits leaves more")
    bound: float | None = Field(
        description="No plan under the same limits leaves more than this; null: not known"
    )
    route: HindsightSide
    even: HindsightSide = Field(
        description="Every deposit split evenly between the stocks on its own day, held: it "
        "waits for no decision, so it can pass a route whose deposits do"
    )
    without: HindsightSide | None = Field(
        description="The best route with none of `limits` and no holding time, or for the best "
        "days (`apart_months`) the one every so many months from the first; null: no limit is on"
    )
    weights: list[WeightOut] | None = Field(
        description="The fixed weights, found or given: the largest first, cash last"
    )
    index: HindsightSide | None = Field(description="Every deposit in the S&P 500, held")
    index_symbol: str = INDEX
    steps: list[HindsightStep] = Field(description="From the deposits to the final sum")
    stocks: list[StockOut]
    actions: list[ActionOut]
    line: LineOut
    between: BetweenOut
    fx_source: Literal["boi", "yahoo", "official"] | None
    usd_ils_last: float | None


def _date(day: int) -> dt.date:
    return EPOCH + dt.timedelta(days=int(day))


def deposits_of(
    body: HindsightRequest, end: dt.date, cpi: CpiPath, fx: FxSeries | None
) -> list[Deposit]:
    """Every deposit before ``end``, in shekels."""
    every = body.every(end, cpi)
    if body.deposit_currency == "USD":
        assert fx is not None  # noqa: S101 - loaded when a deposit is in dollars
        # Without the dollar's effect the rate stays the first day's.
        days = [day_number(d.day if body.use_fx else every[0].day) for d in every]
        rates = fx.on(np.array(days, dtype=np.int64)).tolist()
        if not all(math.isfinite(r) for r in rates):
            raise PlanError("No exchange rate on the first deposit's day: start later", "deposits")
        every = [Deposit(d.day, d.amount * r) for d, r in zip(every, rates, strict=True)]
    return [d for d in every if d.day < end]


def side(done: Replay, cpi: CpiPath, names: Sequence[str]) -> HindsightSide:
    s: Summary = summarise(done, cpi)
    total = {name: float(x.sum()) for name, x in done.steps.items()}
    taxes = sum(total[name] for name in TAXES)
    costs = ("deposit_fee", "commission", "conversion", "management", "monthly")
    return HindsightSide(
        deposited=s.deposited, final=s.final, profit=s.profit, real=s.real,
        before_tax=s.before_tax, costs=-sum(total[c] for c in costs), taxes=0.0 - taxes,
        yearly=s.yearly, yearly_real=s.yearly_real, yearly_before_tax=s.yearly_before_tax,
        yearly_before_costs=s.yearly_before_costs, weighted=s.weighted,
        fall=None if s.fall is None else FallOut(
            share=s.fall.share, peak=s.fall.peak, bottom=s.fall.bottom, over=s.fall.over
        ),
        best_year=None if s.best_year is None else YearOut(
            year=s.best_year[0], change=s.best_year[1]
        ),
        worst_year=None if s.worst_year is None else YearOut(
            year=s.worst_year[0], change=s.worst_year[1]
        ),
        months_up=s.months_up, purchases=s.purchases, sales=s.sales, days_held=s.days_held,
        in_cash=s.in_cash,
        best_symbol=None if s.best is None else names[s.best[0]],
        best_share=None if s.best is None else s.best[1],
    )  # fmt: skip


def _stocks(done: Replay, names: Sequence[str]) -> list[StockOut]:
    """Each stock's part of the profit, then the cash's and the account's own costs."""
    s = done.steps
    out: list[StockOut] = []
    for k, name in enumerate(names):
        mine = [x for x in done.actions if x.kind == "buy" and x.asset == k]
        if not mine:
            continue
        costs = float(s["commission"][k] + s["conversion"][k] + s["management"][k])
        taxes = float(s["dividend_tax"][k] + s["gains_tax"][k])
        price, dollar, paid = (float(s[x][k]) for x in ("price", "dollar", "dividends"))
        out.append(
            StockOut(
                name=name, kind="stock", purchases=len(mine),
                days_held=days_held(mine),
                price=price, dollar=dollar, income=paid, costs=costs, taxes=taxes,
                total=price + dollar + paid + costs + taxes,
            )
        )  # fmt: skip
    out.sort(key=lambda x: -x.total)

    def rest(
        name: str, kind: Literal["cash", "account"], income: float, costs: float, taxes: float
    ) -> None:
        if income or costs or taxes:
            out.append(
                StockOut(
                    name=name, kind=kind, purchases=0, days_held=None, price=0.0, dollar=0.0,
                    income=income, costs=costs, taxes=taxes, total=income + costs + taxes,
                )
            )  # fmt: skip

    own = {k: float(x[CASH]) for k, x in s.items()}
    rest("Cash", "cash", own["cash"], own["management"], own["gains_tax"])
    rest("The account", "account", 0.0, own["deposit_fee"] + own["monthly"],
         own["set_off"] + own["surtax"])  # fmt: skip
    return out


def _worth(asset: AssetData, day: int) -> float:
    """A unit in shekels with its dividends, an assumed yield's too, on the last bar by ``day``."""
    bar = max(int(np.searchsorted(asset.days, day, "right")) - 1, 0)
    paid = (1.0 + asset.dividend_yield) ** (float(asset.days[bar]) / DAYS_PER_YEAR)
    return float(asset.close[bar] * asset.factor[bar] * asset.fx[bar] * paid)


def _instead(assets: Sequence[AssetData], day: int, until: int) -> InsteadOut | None:
    """The stock that rose the most from ``day`` to ``until``, of those that trade then."""
    found = [
        (_worth(a, until) / _worth(a, day) - 1.0, a.symbol)
        for a in assets
        if a.days[0] <= day < a.days[-1]
    ]
    if not found:
        return None
    change, symbol = max(found)
    return InsteadOut(symbol=symbol, change=change, until=_date(until))


def actions_of(done: Replay, plan: Plan, best: Route) -> list[ActionOut]:
    """The replay's actions, and a row for each decision that did nothing."""
    names = [a.symbol for a in plan.assets]
    at = nodes(plan)
    end = int(at.days[-1])
    if plan.limits.apart:  # the days are the route's own
        buys = {x.day for x in best.orders if x.asset != CASH}
        decided = sorted(buys)
    else:
        buys = set(at.days[at.buys].tolist())
        decided = sorted((buys | set(at.days[at.sells[at.free]].tolist())) - {end})
    next_buy = [*sorted(buys), end]

    def instead(day: int) -> InsteadOut | None:
        if day not in buys:
            return None
        return _instead(plan.assets, day, next_buy[next_buy.index(day) + 1])

    def row(x: Action) -> ActionOut:
        day, stock = _date(x.day), x.asset != CASH
        until = _date(x.until) if x.until >= 0 else None
        if x.kind == "deposit":
            return ActionOut(
                date=day, kind="deposit", symbols=[], amount=x.amount, costs=x.commission,
                cash=x.cash, net=x.worth,
            )  # fmt: skip
        if x.kind == "wait":
            return ActionOut(
                date=day, kind="to_cash", symbols=[], amount=x.amount, until=until, cash=x.cash,
                net=x.worth, instead=instead(x.day),
            )  # fmt: skip
        sold = x.kind == "sell"
        return ActionOut(
            date=day, kind=("sell" if stock else "from_cash") if sold else "buy",
            symbols=[names[x.asset]] if stock else [], units=x.units if stock else None,
            price=x.price if stock else None,
            rate=x.rate if stock and plan.assets[x.asset].foreign and x.rate != 1.0 else None,
            amount=x.amount, costs=x.commission + x.converted, tax=x.tax,
            profit=x.profit - x.converted if sold else None, until=until, cash=x.cash, net=x.worth,
        )  # fmt: skip

    acted = {x.day for x in done.actions if x.kind != "deposit"}
    rows = [row(x) for x in done.actions]
    for day in decided:
        if day in acted:
            continue
        d = day - int(done.days[0])
        held, cash = np.flatnonzero(done.values[:CASH, d] > 0.0), float(done.values[CASH, d])
        # Money the route left in cash past this day; not the change of whole shares.
        waits = any(x.kind == "wait" and x.day < day < x.until for x in done.actions)
        rows.append(
            ActionOut(
                date=_date(day), kind="stayed" if waits else "kept",
                symbols=[names[k] for k in held.tolist()], cash=cash, net=float(done.net[d]),
                instead=instead(day) if waits else None,
            )
        )  # fmt: skip
    return sorted(rows, key=lambda r: r.date)


def _line(
    done: Replay, even: Replay, without: Replay | None, index: Replay | None, cpi: CpiPath,
    names: Sequence[str], actions: Sequence[ActionOut],
) -> LineOut:  # fmt: skip
    at = drawn(done, {day_number(a.date) for a in actions})
    level = cpi.at(done.days[at]) / float(cpi.at(int(done.days[0])))
    money = done.values.sum(axis=1)
    holdings = [
        HoldingOut(name=names[k], kind="stock", values=done.values[k, at].tolist())
        for k in sorted(range(len(names)), key=lambda k: -money[k])
        if money[k] > 0.0
    ]
    if money[CASH] > 0.0:
        holdings.append(HoldingOut(name="Cash", kind="cash", values=done.values[CASH, at].tolist()))
    return LineOut(
        dates=[_date(d) for d in done.days[at].tolist()],
        net=done.net[at].tolist(),
        put=np.cumsum(done.deposits)[at].tolist(),
        level=level.tolist(),
        holdings=holdings,
        even=even.net[at].tolist(),
        without=None if without is None else without.net[at].tolist(),
        index=None if index is None else index.net[at].tolist(),
    )


def _between(done: Replay, cpi: CpiPath, names: Sequence[str]) -> BetweenOut:
    def rows(by: Cut) -> list[StretchOut]:
        return [
            StretchOut(
                since=_date(s.since), until=_date(s.until),
                held=["Cash" if k == CASH else names[k] for k in s.held],
                start=s.start, put=s.put, end=s.end, profit=s.profit, change=s.change,
                real=s.real, real_change=s.real_change,
            )
            for s in stretches(done, cpi, by)
        ]  # fmt: skip

    return BetweenOut(
        deposits=rows("deposits"), month=rows("month"), quarter=rows("quarter"), year=rows("year")
    )


def _notes(body: HindsightRequest, plan: Plan, losses: LossSettings, *, dollars: bool) -> list[str]:
    """What the plan assumes, and what its choices do to the answer."""
    notes = [
        "Your weights, run on the past: never a forecast or advice"
        if plan.limits.split == "fixed"
        else "Found with the prices of the whole period, which nobody knew: a ceiling on what "
        "these stocks could have left, never a forecast or advice",
        "The list is hindsight too: a stock that is known today was not always",
        "A sale and the purchase after it are on one day, at the close",
        "Each sale pays its tax on its day, and what the year's losses save comes back on the "
        f"day they are made: {losses_note(losses)}",
        "The oldest shares are sold first",
    ]
    if plan.taxes.base is TaxBase.LAW:
        notes.append(
            "By the law: a shekel asset's cost follows the CPI and a dollar asset's the exchange "
            "rate; an index rise above the gain only cancels it, and a fall is not a loss"
        )
    if body.taxes.surtax:
        notes.append(
            f"The surtax: 3% on a year's income above ₪{fmt(SURTAX_THRESHOLD, 'money')}, your "
            "other income in it, and 2% more on income from capital that passes it by itself. The "
            "rule of 2026 in every year, its sums moved by the CPI"
        )
    if body.cash.source == "boi" or body.cash.rate_pct > 0:
        notes.append(
            "Cash is in a bank deposit, whose interest is taxed 15%"
            if body.cash.deposit
            else "Cash is in a money-market fund, bought and sold with no commission and taxed as "
            "a security"
        )
    if body.deposit_currency == "USD":
        notes.append(
            "A deposit in dollars is worth its day's rate in shekels"
            if body.use_fx
            else "Without the dollar's effect, a deposit in dollars is worth the first day's rate"
        )
    if not body.use_fx and dollars:
        notes.append("Without the dollar's effect: every stock in its own currency's return")
    if plan.whole_shares:
        notes.append(
            "Whole shares are of today's size: before a split its price is per today's share. "
            "Dividends and what buys no share wait in cash for the next purchase"
        )
    return [Assumption(n) for n in [*notes, *_limits_notes(plan)]]


def _limits_notes(plan: Plan) -> list[str]:
    """What the limits that are on do."""
    x = plan.limits
    notes: list[str] = []
    if x.split == "range":
        notes.append(
            "On every switch day the whole account is brought inside the range, by selling and "
            "buying; a purchase between two of them is split inside it"
            if x.keep == "always"
            else "The range is of each purchase: what grows is not sold for it"
        )
    if x.split in ("fixed", "best"):
        notes.append(
            {
                "purchase": "Each purchase is split by the weights, and then every stock drifts",
                "money": "New money goes to what is under its weight, and nothing is sold for it",
                "always": "On a switch day what is over its weight is sold for what is under it",
                "band": "What is over its weight is sold for what is under it on a switch day "
                f"when some weight is off by more than {fmt(100 * x.band, 'percent')}",
            }[x.keep]
        )
        notes.append("A stock that does not trade yet leaves its weight to the others")
    if x.split == "best":
        notes.append(
            "The best weights are found by moving parts of them while that leaves more, in whole "
            "percents: a very good mix, not a proof that no other is better"
        )
    if x.switches is not None:
        notes.append("A switch sells the whole account, to another stock or to cash")
    if x.standing:
        notes.append("Every deposit buys on its own day what the last decision chose for it")
    if x.apart:
        notes.append(
            "A day of trade is the first trading day of a month. They are found by moving them "
            "while that leaves more; the bound lets every shekel choose its own days"
            if plan.switching
            else "A day of trade is the first trading day of a month, and nothing is sold"
        )
    if x.invested:
        notes.append("Money is in stocks from the first day one may buy, in a bad year too")
    return notes


def _about(loaded: Sequence[LoadedAsset], first: int, end: int) -> list[str]:
    """The stocks that do not trade all along the plan: a line each, or one for many of them."""
    never: dict[str, str] = {}
    late: dict[str, str] = {}
    gone: dict[str, str] = {}
    for x in loaded:
        name, since, last = x.info.symbol, first_day(x), last_day(x)
        if day_number(since) >= end or day_number(last) <= first:
            never[name] = f"{name} has no prices in these dates ({since} to {last})"
        elif day_number(since) > first:
            late[name] = f"{name} joins on {since}, its first day with prices"
        if name not in never and day_number(last) < end - MAX_STALE_DAYS:
            gone[name] = f"{name} has no prices after {last}: it is sold by then"
    out: list[str] = []
    for some, what in (
        (never, "have no prices in these dates"),
        (late, "join later, each on its first day with prices"),
        (gone, "stop trading before the end, and are sold by then"),
    ):
        whole = f"{len(some)} stocks {what}: {_named([*some])}"
        out += [whole] if len(some) > NAMED else some.values()
    return out


def _named(symbols: Sequence[str]) -> str:
    """The first few of them, and how many more."""
    more = len(symbols) - NAMED
    return ", ".join(symbols[:NAMED]) + (f" and {more} more" if more > 0 else "")


def _holed(asset: AssetData, first: int, end: int) -> bool:
    """Whether ``asset`` has more than ``MAX_STALE_DAYS`` with no bar, and bars around them, in the
    plan's days. A day is open when every stock trades on it: one such stock closes them for all."""
    begin = max(int(np.searchsorted(asset.days, first, "right")) - 1, 0)
    until = int(np.searchsorted(asset.days, end)) + 1
    return bool(np.any(np.diff(asset.days[begin:until]) > MAX_STALE_DAYS))


@contextmanager
def refusals() -> Generator[None]:
    """A plan's error as the form shows it, on the input it is about."""
    try:
        yield
    except PlanError as exc:
        field = None if exc.field is None else FIELDS.get(exc.field)
        raise InvalidPlanError(str(exc), field, exc.fix) from exc


@dataclass(frozen=True, slots=True)
class Prices:
    """The stocks of a request with all of their history, and the dollar."""

    loaded: list[LoadedAsset]
    fx: FxSeries | None
    dollars: bool
    warnings: list[str]
    #: The last day with prices.
    known: dt.date


@dataclass(frozen=True, slots=True)
class Ready:
    """A request read: its plan on the real prices, and what the answer says of them."""

    plan: Plan
    cpi: CpiPath
    first: dt.date
    fx: FxSeries | None
    losses: LossSettings
    dollars: bool
    warnings: list[str]


def _first(body: DepositsIn) -> dt.date:
    starts = [d.date for d in body.deposits] + [r.start for r in body.recurring]
    if not starts:
        raise PlanError("A plan needs at least one deposit")
    return min(starts)


def prices(
    body: HindsightRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> Prices:
    first = _first(body)
    if len({a.symbol.strip().upper() for a in body.assets}) < len(body.assets):
        raise PlanError("A stock is in the list twice")
    many, gone, unread = len(body.assets) > MANY_STOCKS, list[str](), list[str]()
    close = nyse_last_close(time.time())

    def read(request: AssetRequest, fx: FxSeries | None) -> LoadedAsset | None:
        """Of a whole index: one that cannot be read does not stop the others from being read."""
        try:
            return load_asset(service, universe, request, fx, close)
        except DataUnavailableError as exc:
            if not many:
                raise
            (gone if isinstance(exc, NoDataError) else unread).append(request.symbol)
            return None

    loaded, fx, warnings = load_mix(
        body.model_copy(update={"fx_source": body.fx_source or "boi"}),
        service, macro, universe, day_number(first), tick, read,
    )  # fmt: skip
    if many:
        # Bars that could not be brought up to the others' would read as a stock that stopped.
        lasts = [day_number(last_day(x)) for x in loaded]
        behind = max(lasts, default=0) - MAX_STALE_DAYS
        unread += [
            x.info.symbol for x, d in zip(loaded, lasts, strict=True) if x.stale and d < behind
        ]
    if unread:
        raise DataUnavailableError(
            f"{len(unread)} of the {len(body.assets)} stocks could not be read now "
            f"({_named(unread)}). What was read is kept: run again in a few minutes to go on"
        )
    if gone:
        warnings.append(f"Left out, no prices: {_named(gone)}")
    if not loaded:
        raise PlanError("No stock of the list has prices")
    dollars = fx is not None or any(x.info.currency == "USD" for x in loaded)
    if fx is None and (body.use_fx or body.deposit_currency == "USD"):
        fx = _rate(body, service, macro, universe, warnings)
    return Prices(
        loaded, fx, dollars, warnings, _date(int(open_days([x.data for x in loaded])[-1]))
    )


def ready(
    body: HindsightRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> Ready:
    return plan_on(body, prices(body, service, macro, universe, tick), macro)


def plan_on(body: HindsightRequest, got: Prices, macro: Macro) -> Ready:
    """The plan of ``body`` on prices already read."""
    first, fx, warnings = _first(body), got.fx, [*got.warnings]
    end = min(body.end or got.known, got.known)
    if body.end is not None and body.end > got.known:
        warnings.append(f"The plan ends on {got.known}, the last day with prices")
    if end <= first:
        raise PlanError("The end date must be after the first deposit", "sell")
    loaded, days = got.loaded, (day_number(first), day_number(end))
    if len(body.assets) > MANY_STOCKS:
        loaded = [x for x in loaded if not _holed(x.data, *days)]
        if holed := [x.info.symbol for x in got.loaded if _holed(x.data, *days)]:
            warnings.append(f"Left out, a week or more without prices: {_named(holed)}")
    if not loaded:
        raise PlanError("No stock of the list has prices")
    assets = [x.data for x in loaded]
    cpi = cpi_path(inflation_spec(body.inflation), *days, macro)
    taxes, losses = body.taxes.taxes()
    rate: float | Rates = body.cash.rate_pct / 100
    if body.cash.source == "boi":
        boi = boi_rates(cpi, macro)
        rate = Rates(boi.days, np.maximum(boi.values - body.cash.spread_pct / 100, 0.0))
    plan = Plan(
        assets, deposits_of(body, end, cpi, fx), end, body.buy.rhythm(), body.switch.rhythm(),
        body.costs.fees(), body.costs.least_commission, body.whole_shares,
        body.costs.conversion_pct / 100, taxes, Cash(rate, body.cash.deposit, body.cash.managed),
        body.least_months, body.most_months, body.limits.limits([a.symbol for a in assets]),
        surtax=_surtax(body, cpi, *days, macro),
    )  # fmt: skip
    check(plan)
    warnings += _about(loaded, *days)
    return Ready(plan, cpi, first, fx, losses, got.dollars, warnings)


def _surtax(
    body: HindsightRequest, cpi: CpiPath, first: int, end: int, macro: Macro
) -> Surtax | None:
    """2026's rule in every year (the user's, 2026-12-28): its threshold and the income typed, both
    of 2026, move back by the CPI; a later year has its own threshold."""
    if not body.taxes.surtax:
        return None
    index = ceiling_index(body.inflation, cpi, first, end, macro)
    years = range(_date(first).year, _date(end).year + 1)
    day = np.array([day_number(dt.date(y, 1, 1)) for y in years], dtype=np.int64)
    level = index.at(day) / index.at(np.array([day_number(CEILING_DAY)]))
    moved = dict(zip(years, level.tolist(), strict=True))
    return Surtax(
        {y: body.taxes.other_income * x for y, x in moved.items()},
        {
            y: SURTAX_THRESHOLD * x if y < CEILING_DAY.year else tax_year(y).surtax_threshold
            for y, x in moved.items()
        },
    )


def run_hindsight(
    body: HindsightRequest, service: BarService, macro: Macro, universe: Universe, tick: Tick
) -> HindsightResponse:
    """The whole run. ``tick`` hears the share done: the prices, the search, the three accounts."""
    with refusals():
        got = ready(body, service, macro, universe, lambda done: tick(0.5 * done))
        return _run(body, got, service, universe, tick)


def _run(
    body: HindsightRequest, got: Ready, service: BarService, universe: Universe, tick: Tick
) -> HindsightResponse:
    plan, cpi, fx, warnings = got.plan, got.cpi, got.fx, got.warnings
    names = [a.symbol for a in plan.assets]
    best = search(plan, cpi, lambda share: tick(0.5 + 0.2 * share))
    tick(0.7)
    done = replay(
        plan, best.orders, cpi, lambda share: tick(0.7 + 0.1 * share), targets=best.targets
    )
    if agrees(best, done, plan) is False:
        warnings.append(
            "The day-by-day account and the search disagree by more than rounding: do not rely on "
            f"this run (₪{fmt(done.final, 'money')} against ₪{fmt(best.final, 'money')})"
        )
    left_out = body.costs.monthly_fee or body.costs.least_commission or body.whole_shares
    if left_out and plan.limits.split != "fixed":  # given weights are not searched
        warnings.append(
            "The search leaves out the flat fee, the least commission and whole shares, and the "
            "account counts them: another route may leave a little more"
        )
    if (surtax := -float(done.steps["surtax"].sum())) > 0.0:
        warnings.append(
            f"The surtax took ₪{fmt(surtax, 'money')}. The search leaves it out and the account "
            "counts it: another route, that sells less in one year, may leave a little more"
        )
    even = replay(plan, even_split(plan), cpi, lambda share: tick(0.8 + 0.1 * share))
    index = index_of(plan, body, service, universe, cpi, fx, warnings)
    without = None
    if plan.limits.apart:
        without = replay(plan, calendar(plan, cpi).orders, cpi)
    elif plan.limits.any or plan.least_months or plan.most_months:
        free = replace(plan, limits=Limits(), least_months=0, most_months=0)
        without = replay(free, find(free, cpi).orders, cpi)
    actions = actions_of(done, plan, best)
    tick(1.0)
    bound = None if plan.whole_shares or best.bound is None else max(best.bound, done.final)
    exact = bound is not None and done.final >= bound * (1.0 - SAME)
    return HindsightResponse(
        first=got.first,
        end=plan.end,
        answer=_answer(plan, exact=exact, bounded=bound is not None),
        exact=exact,
        bound=bound,
        route=side(done, cpi, names),
        even=side(even, cpi, names),
        without=None if without is None else side(without, cpi, names),
        weights=_weights(best, names),
        index=None if index is None else side(index, cpi, [INDEX]),
        steps=[
            HindsightStep(key=cast("Step", k), amount=float(x.sum())) for k, x in done.steps.items()
        ],
        stocks=_stocks(done, names),
        actions=actions,
        line=_line(done, even, without, index, cpi, names, actions),
        between=_between(done, cpi, names),
        fx_source=None if fx is None else fx.source,
        usd_ils_last=rate_on(fx, day_number(plan.end)),
        warnings=[*warnings, *_notes(body, plan, got.losses, dollars=got.dollars)],
    )  # fmt: skip


def _answer(
    plan: Plan, *, exact: bool, bounded: bool
) -> Literal["exact", "range", "found", "given"]:
    if plan.limits.split == "fixed":
        return "given"
    return "exact" if exact else "range" if bounded else "found"


def _weights(best: Route, names: Sequence[str]) -> list[WeightOut] | None:
    if best.weights is None:
        return None
    stocks = zip(names, best.weights, strict=False)
    rows = sorted(stocks, key=lambda x: -x[1])
    shares = [WeightOut(name=name, share=share) for name, share in rows if share > 0.0]
    cash = best.weights[CASH]
    return [*shares, WeightOut(name="Cash", share=cash)] if cash > SAME else shares


def _rate(
    body: HindsightRequest, service: BarService, macro: Macro, universe: Universe,
    warnings: list[str],
) -> FxSeries | None:  # fmt: skip
    """The dollar for the deposits and the index, when no stock of the list needed it."""
    try:
        return usd_ils(service, macro, universe, body.fx_source or "boi")
    except DataUnavailableError as exc:
        if body.deposit_currency == "USD":
            raise
        warnings.append(f"No dollar rate, so nothing in the S&P 500 beside it: {exc.detail}")
        return None


def index_plan(
    plan: Plan, body: HindsightRequest, service: BarService, universe: Universe,
    fx: FxSeries | None, warnings: list[str],
) -> Plan | None:  # fmt: skip
    """The same deposits, costs and tax with the S&P 500 alone; None: no prices."""
    if body.use_fx and fx is None:
        return None
    try:
        spy = load_asset(service, universe, AssetRequest(INDEX), fx if body.use_fx else None)
    except (DataUnavailableError, PlanError) as exc:
        warnings.append(_no_index(exc))
        return None
    return Plan(
        [spy.data], plan.deposits, plan.end, fees=plan.fees,
        least_commission=plan.least_commission, whole_shares=plan.whole_shares,
        conversion=plan.conversion, taxes=plan.taxes, cash=plan.cash, surtax=plan.surtax,
    )  # fmt: skip


def index_of(
    plan: Plan, body: HindsightRequest, service: BarService, universe: Universe, cpi: CpiPath,
    fx: FxSeries | None, warnings: list[str],
) -> Replay | None:  # fmt: skip
    """Everything in the S&P 500, on each deposit's day; None: it could not run."""
    alone = index_plan(plan, body, service, universe, fx, warnings)
    try:
        return None if alone is None else replay(alone, even_split(alone), cpi)
    except PlanError as exc:
        warnings.append(_no_index(exc))
        return None


def _no_index(exc: DataUnavailableError | PlanError) -> str:
    detail = exc.detail if isinstance(exc, DataUnavailableError) else str(exc)
    return f"Nothing in the S&P 500 beside it: {detail}"


@router.post("/planner/hindsight", response_model=HindsightResponse)
def hindsight(
    body: HindsightRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> HindsightResponse:
    """The most the stocks could have left on these deposits, net, and the way there."""
    return run_hindsight(filled(body, planner), service, macro, universe, no_tick)


@router.post("/planner/hindsight/job", response_model=JobOut)
def hindsight_job(
    body: HindsightRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The run in the background (``/planner/jobs``)."""
    ready = filled(body, planner)
    return job_out(
        jobs.start("hindsight", lambda tick: run_hindsight(ready, service, macro, universe, tick))
    )


@router.get("/planner/hindsight/jobs/{job_id}", response_model=HindsightResponse)
def hindsight_job_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> HindsightResponse:
    """A background run's result, or its error as ``/planner/hindsight`` would give it."""
    return jobs.result(job_id, HindsightResponse)
