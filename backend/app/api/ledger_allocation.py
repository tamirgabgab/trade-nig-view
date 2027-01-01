"""``/api/ledger`` - the real portfolio's allocation, targets and rebalancing plan (XY14), and its
income and tax by year (XY15), ADR 0194 (``app.ledger.allocation``, ``income`` and ``tax``).

The plan is computed and returned, nothing more: no endpoint here writes a trade, and nothing is
sent anywhere (CLAUDE.md §10). Personal, as the ledger: Claude reads them only with XY16's
switch on.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta
from http import HTTPStatus
from typing import Annotated, Literal, cast
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.calendar import get_calendar_refresher, get_calendar_store
from app.api.deps import get_bar_service, get_macro_service, get_universe
from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store, symbol_info
from app.api.ledger_performance import (
    Market,
    days_of,
    engine_accounts,
    israel_today,
    market,
    need_dollar,
)
from app.data.bar_service import BarService
from app.data.calendar_events import CalendarEvent, CalendarRefresher, CalendarStore
from app.data.issuers import Issuer
from app.data.providers.alpaca import serves
from app.data.universe import Universe
from app.display import plural
from app.errors import DataUnavailableError
from app.ledger import allocation as alloc
from app.ledger import book, income, tax
from app.ledger import bought_back as bb
from app.ledger import performance as perf
from app.ledger import securities as secs
from app.ledger.allocation import Dimension, Mode
from app.ledger.book import Currency
from app.macro.service import MacroService
from app.models.planner import IssuerIn, LossSettings
from app.models.settings import AppSettings
from app.models.synthetic import is_pair
from app.planner.capital_gains import CREDIT_YEARS
from app.settings_live import LiveSettings
from app.storage.ledger import AccountRow, LedgerStore, TermsRow

router = APIRouter(prefix="/ledger", tags=["ledger"])

#: The kinds exempt from capital-gains tax unless the account's flag says otherwise (answer 10).
EXEMPT_KINDS = frozenset({"study_fund", "provident_fund", "investment_provident_fund", "pension"})
#: Target weights that sum to 100 within this are taken as 100.
WEIGHT_TOLERANCE = 0.01
#: The groups the allocation by day shows by themselves (the user's choice, DH5).
SHOWN_GROUPS = 8
EXPECTED_DAYS = 365
#: A dividend is paid within these days of its ex date.
PAID_WITHIN = 120


def get_app_settings(request: Request) -> AppSettings:
    return cast("LiveSettings", request.app.state.live).get()


Settings = Annotated[AppSettings, Depends(get_app_settings)]
Bars = Annotated[BarService, Depends(get_bar_service)]
Macro = Annotated[MacroService, Depends(get_macro_service)]
Symbols = Annotated[Universe, Depends(get_universe)]


# Models


class LedgerTermsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fee_min: float = Field(default=0.0, ge=0, description="The smallest fee, in the account's")
    fee_pct: float = Field(default=0.0, ge=0, le=100, description="Percent of the trade")
    tax_exempt: bool | None = Field(default=None, description="None: by the account's kind")
    tax_withheld: bool | None = Field(
        default=None, description="Its broker withholds Israel's tax; None: by its currency"
    )
    us_broker: bool = Field(default=False, description="A US broker holds it (RM4)")


class LedgerTerms(LedgerTermsIn):
    exempt: bool = Field(description="Exempt from capital-gains tax, by the flag or the kind")
    withholds: bool = Field(
        description="Israel's tax is withheld at a sale, by the flag or the currency (shekels)"
    )


class LedgerGroup(BaseModel):
    name: str
    value: float = Field(description="Shekels")
    weight: float = Field(description="A fraction of the total")
    target: float | None = Field(description="A fraction; null without targets")
    drift: float | None = Field(description="The weight less the target (a fraction)")
    drift_value: float | None = Field(description="Shekels above (+) or below (-) the target")


class LedgerAllocation(BaseModel):
    as_of: date | None
    total: float = Field(description="Shekels, every real account (a Model portfolio is out)")
    dimensions: dict[Dimension, list[LedgerGroup]]
    targets: dict[Dimension, dict[str, float]] = Field(description="Percent, per dimension")
    active: Dimension | None
    tradable: list[int] = Field(description="The accounts that trade (new money may go there)")
    warnings: list[str]


class LedgerTargetsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    weights: dict[str, float] = Field(description="Percent per group, summing to 100")
    active: bool = True


class LedgerPlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: Dimension
    mode: Mode = "new_money"
    new_money: float = Field(default=0.0, ge=0, le=1e10, description="Shekels")
    account_id: int | None = Field(default=None, description="Where the new money goes")


class LedgerPlanTrade(BaseModel):
    account_id: int
    symbol: str
    side: Literal["buy", "sell"]
    units: float
    price: float
    currency: Currency
    group: str
    gross: float
    fee: float
    gross_ils: float
    fee_ils: float
    taxable: float | None = Field(description="A sale's taxable shekels; null: not known")
    tax: float = Field(
        description="What a sale adds to the year's tax after the sales before it, in shekels; "
        "below 0: what its loss saves"
    )
    reason: str


class LedgerConversion(BaseModel):
    account_id: int
    sell: Currency
    buy: Currency
    amount: float
    received: float


class LedgerAccountTax(BaseModel):
    account_id: int
    tax: float


class LedgerUnfilled(BaseModel):
    group: str
    missing: float = Field(description="Shekels below the target that nothing can buy")


class LedgerPlan(BaseModel):
    trades: list[LedgerPlanTrade]
    conversions: list[LedgerConversion]
    dropped: list[LedgerPlanTrade]
    tax_by_account: list[LedgerAccountTax]
    fees: float
    tax: float = Field(
        description="What the plan's sales add to the year's tax, the year's earlier sales and "
        "the carried loss included; below 0: what they save"
    )
    cost: float = Field(description="The fees and the tax (0 for a saving), in shekels")
    unfilled: list[LedgerUnfilled]
    before: list[LedgerGroup]
    after: list[LedgerGroup]
    warnings: list[str]


class LedgerGroupDays(BaseModel):
    name: str
    values: list[float] = Field(description="In shekels, by day")


class LedgerAllocationDays(BaseModel):
    days: list[date] = Field(description="Since the first with a value")
    groups: list[LedgerGroupDays] = Field(
        description="The largest, by their weight over all the days and on the last"
    )
    rest: LedgerGroupDays | None = Field(description="All the others together")


class LedgerMonth(BaseModel):
    month: str
    gross: float = Field(description="Dividends")
    withheld: float
    net: float
    interest: float = Field(description="Interest on cash, after the tax withheld from it")
    interest_withheld: float


class LedgerExpected(BaseModel):
    day: date
    pay_date: date | None
    symbol: str
    per_share: float
    units: float
    amount: float
    currency: Currency
    amount_ils: float


class LedgerTaxYear(BaseModel):
    year: int
    gains: float
    losses: float
    net: float
    carried_in: float
    dividends: float
    withheld: float
    against_dividends: float
    refund: float
    taxable: float
    tax: float
    carried_out: float
    tax_paid: float
    unknown: int
    interest: float = Field(description="Interest on cash, before tax")
    owed: float = Field(
        description="Israel's tax on dividends from abroad and on interest in the accounts with no "
        "Israeli tax withheld, after the losses set against the dividends"
    )
    surtax: float | None = Field(
        description="What the portfolio adds to it; null: not counted for the year"
    )
    at_risk: float = Field(
        description="Of the losses, what was bought again near the sale (`bought_back`): counted "
        "and marked, or not counted, by Settings > Tax"
    )
    more_without: float = Field(
        description="The tax the year would owe more if no loss at risk counted"
    )
    foreign_left: float = Field(
        description="Tax withheld abroad on the year's dividends that no Israeli tax is left to "
        "credit it against, after the losses: no other year here uses it"
    )
    foreign_left_until: int = Field(description="The last tax year `foreign_left` is credited in")
    advance_paid: float = Field(
        description="What the user marked as paid with the year's half-year reports (RM3)"
    )
    left_to_pay: float = Field(
        description="The year's tax, with `owed` and the surtax, less the dividend tax returned, "
        "`tax_paid` and `advance_paid`; below 0: a refund"
    )


class LedgerStartAsset(BaseModel):
    symbol: str
    weight: float = Field(description="Percent of the mix (the holdings' values)")
    currency: Currency


class LedgerStart(BaseModel):
    """Where a Planner plan starts from the real portfolio (XY16)."""

    accounts: list[int]
    value: float = Field(description="Today's value of the accounts picked, shekels, cash in")
    cost_share_pct: float | None = Field(
        description="The cost of the lots (and the cash) over the value, percent; None: none"
    )
    assets: list[LedgerStartAsset]
    left_out: list[str] = Field(description="Holdings with no bars: in the value, not the mix")
    warnings: list[str]


class LedgerCarriedLossIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: float = Field(gt=0, le=1e10, description="Shekels, a loss from before the ledger")
    year: int = Field(ge=1994, le=2100, description="The tax year it enters")


class LedgerSecurity(IssuerIn):
    symbol: str
    name: str | None
    checked: bool = Field(description="False: the app's suggestion, not confirmed")


class LedgerIncome(BaseModel):
    months: list[LedgerMonth]
    expected: list[LedgerExpected]
    not_covered: list[str] = Field(description="Held symbols the calendar has no dividends of")
    years: list[LedgerTaxYear]
    carried_loss: LedgerCarriedLossIn | None
    tax_base: Literal["law", "nominal"]
    losses: LossSettings = Field(description="What the years did with their losses (Settings)")
    bought_back: bb.Rule = Field(description="What they did with a loss at risk")
    bought_back_days: int = Field(description="Bought again within these days of its sale")
    securities: list[LedgerSecurity] = Field(
        description="What each security ever traded is to the tax, by symbol"
    )
    not_modelled: list[str]
    warnings: list[str]


# The shared state of today


def _trades(account: perf.Account, txns: list[book.Txn]) -> bool:
    """An account new money may go to: not valued by its balances, and a brokerage, cash or
    investment provident fund account (self-directed), or a fund that has traded (a pension fund
    with only its deposits typed buys nothing)."""
    mine = [t for t in txns if t.account_id == account.id]
    own = account.kind in {"brokerage", "cash", "investment_provident_fund"}
    return not perf.by_balances(account, mine) and (own or any(t.kind in book.TRADES for t in mine))


def israel_day(moment: float) -> date:
    """The date in Israel at ``moment`` (UTC s)."""
    return datetime.fromtimestamp(moment, ZoneInfo("Asia/Jerusalem")).date()


def _before(later: Sequence[book.Txn], price_of: alloc.PriceOf) -> alloc.PriceOf:
    """``price_of`` in the units an account held before its ``later`` splits: the prices are
    adjusted for the ones up to the day they were read."""

    def scaled(symbol: str) -> perf.Prices | None:
        prices = price_of(symbol)
        if prices is None or prices.typed:  # typed ones are a unit's of any day by themselves
            return prices
        read = prices.read or date.max
        factor = math.prod(t.ratio or 1.0 for t in later if t.symbol == symbol and t.day <= read)
        return replace(prices, close=prices.close * factor)

    return scaled


class Today:
    """The real accounts' positions on the last day, and what they were built from; ``day``: as
    the ledger and the closes of that day have them (the guard's, RM4)."""

    def __init__(
        self,
        store: LedgerStore,
        universe: Universe,
        service: BarService,
        macro: MacroService,
        day: date | None = None,
    ) -> None:
        # Read once: an account deleted while a request runs is in all of these, or in none.
        rows = store.accounts()
        self.accounts = engine_accounts(store, rows)
        self.names = {a.id: a.name for a in rows}
        self.terms = account_terms(store, rows)
        self.withholds = withholding(store, rows)
        real = {a.id for a in self.accounts.values() if not a.model}
        self.txns = [t for t in store.transactions() if t.account_id in real]
        self.universe = universe
        #: The day a sale tried out is made on, and whose tax year it is in.
        self.day = israel_today() if day is None else day
        later: list[book.Txn] = []
        if day is not None:
            later = [t for t in self.txns if t.kind == "split" and t.day > day]
            self.txns = [t for t in self.txns if t.day <= day]
        self.days = days_of(self.txns, self.day)
        self.market: Market = market(store, universe, service, macro, self.days)
        chosen = perf.accounts_of(self.accounts, None)
        self.lines: list[alloc.Position] = []
        self.warnings = list(self.market.warnings)
        for a in chosen:
            split = [t for t in later if t.account_id == a.id]
            price_of = _before(split, self.market.price_of)
            lines, warnings = alloc.positions(
                [a], self.names, self.txns, self.days, price_of, self.market.x, self.classify
            )
            self.lines += lines
            self.warnings += [w for w in warnings if w not in self.warnings]
        self.tradable = sorted(a.id for a in chosen if _trades(a, self.txns))

    def need_dollar(self) -> None:
        need_dollar(self.market, self.txns, None, "ILS")

    def classify(self, symbol: str) -> tuple[str | None, str | None]:
        info = symbol_info(self.universe, symbol)
        return (None, None) if info is None else (info.type, info.sector)

    @property
    def rate(self) -> float:
        return float(self.market.x[-1])

    def quote(self, symbol: str) -> tuple[float, Currency] | None:
        info = self.universe.resolve(symbol)
        if info is not None and is_pair(info):  # a ratio or a spread cannot be held
            return None
        prices = self.market.price_of(symbol)
        if prices is None or not len(prices.close):
            return None
        return float(prices.close[-1]), prices.currency


def _group(g: alloc.Group) -> LedgerGroup:
    return LedgerGroup(**asdict(g))


def account_terms(store: LedgerStore, rows: Sequence[AccountRow]) -> dict[int, alloc.Terms]:
    saved, withholds = store.terms(), withholding(store, rows)
    out: dict[int, alloc.Terms] = {}
    for a in rows:
        t = saved.get(a.id, TermsRow())
        exempt = a.kind in EXEMPT_KINDS if t.tax_exempt is None else t.tax_exempt
        out[a.id] = alloc.Terms(a.currency, t.fee_min, t.fee_pct / 100, exempt, withholds[a.id])
    return out


def withholding(store: LedgerStore, rows: Sequence[AccountRow]) -> dict[int, bool]:
    """Whether Israel's tax is withheld at a sale in each account: as the user set it, or a shekel
    account's (an Israeli bank or broker) and not a dollar one's."""
    saved = store.terms()
    out: dict[int, bool] = {}
    for a in rows:
        flag = saved.get(a.id, TermsRow()).tax_withheld
        out[a.id] = a.currency == "ILS" if flag is None else flag
    return out


def not_modelled(base: tax.Taxed, year: int | None = None) -> list[str]:
    """What the estimate of ``year`` (None: today's) leaves out, as the screens list it."""
    counted = base.incomes if year is None else tax.income_of(base.incomes, year)
    return [*([] if counted else [tax.NO_SURTAX]), *tax.NOT_MODELLED]


def indexes(macro: MacroService, m: Market, base: tax.TaxBase) -> tuple[tax.Indexes, list[str]]:
    try:
        cpi = macro.get("cpi").data
    except DataUnavailableError as exc:
        return tax.Indexes(m.rate, None, base), [f"No CPI ({exc.detail}): shekel gains nominal"]
    return tax.Indexes(m.rate, cpi, base), []


def risk_note(symbols: Iterable[str], rule: bb.Rule) -> list[str]:
    """Names the ``symbols`` whose sale's loss was bought again near it, where a table has no
    column for it."""
    names = ", ".join(sorted(set(symbols)))
    done = "at risk: the assessing officer may refuse it" if rule == "mark" else "not counted"
    return [f"{names}: bought again near today, so its loss is {done} (Settings > Tax)"] * bool(
        names
    )


def bought_back(settings: AppSettings) -> bb.Rule:
    """What Settings > Tax does with a loss bought back: picked, or as its loss rules have it."""
    return settings.portfolio.bought_back or bb.rule_of(settings.planner.losses.rules())


@dataclass(frozen=True)
class Ground:
    """What the real accounts sold, by the rules and the rates of Settings > Tax: every tax of a
    sale stands on it."""

    base: tax.Taxed
    #: Every security's issuer.
    known: dict[str, secs.Security]
    #: Every piece sold, the exempt accounts' too, and what a loss bought back is to the tax.
    rows: list[bb.Row]
    backs: bb.BuyBacks
    recorded: bb.Counted

    def row(self, piece: book.Piece, taxable: float | None, *, exempt: bool = False) -> bb.Row:
        return bb.Row(piece, taxable, self.known[piece.symbol].issuer.abroad, exempt)

    def counted(self, rows: Sequence[bb.Row]) -> bb.Counted:
        """``rows`` sold as well, all of them at once."""
        return self.backs.counted(rows, self.rows)


def taxed(today: Today, store: LedgerStore, settings: AppSettings, ix: tax.Indexes) -> Ground:
    """The ground of ``today``, with no income typed in Settings > Tax for a later year: that one
    is Now, or wait's alone."""
    terms, s, own = today.terms, settings.planner, settings.portfolio
    known = secs.securities(today.txns, store.issuers(), today.universe.resolve)
    mine = [t for t in today.txns if not terms[t.account_id].exempt]
    dividend_rate = s.dividend_tax_pct / 100
    asked = {"USD": own.interest_usd_tax_pct / 100, "ILS": own.interest_ils_tax_pct / 100}
    dividends: list[tax.Dividend] = []
    interest: list[tax.Interest] = []
    paid: list[tuple[date, float]] = []
    for t in mine:
        x = 1.0 if t.currency == "ILS" else today.market.rate(t.day)
        if x is None:
            continue
        gross, withheld_here = t.amount or 0.0, today.withholds[t.account_id]
        if t.kind == "dividend":
            symbol = t.symbol or ""  # a dividend always has its symbol
            issuer = known[symbol].issuer
            # From abroad with nothing withheld here, in shekels too: what was withheld is the
            # other country's. Else in shekels, or of an Israeli company, it is Israel's.
            owed = issuer.abroad and not withheld_here
            held = "USD" if owed else t.currency
            here, there = tax.dividend_rates(held, gross, t.tax, dividend_rate, issuer)
            row = (t.day, gross * x, t.tax * x, here, issuer, t.account_id, symbol, owed, there)
            dividends.append(tax.Dividend(*row))
        elif t.kind == "interest":
            rate = 0.0 if withheld_here else max(0.0, asked[t.currency] - t.tax / gross)
            interest.append(
                tax.Interest(t.day, gross * x, t.tax * x, rate, t.account_id, t.currency)
            )
        elif t.kind == "tax":
            paid.append((t.day, gross * x))
    rows = [
        bb.Row(p, tax.taxable_ils(p, ix), known[p.symbol].issuer.abroad, terms[p.account_id].exempt)
        for p in book.run(today.txns, today.market.rate).sold
    ]
    backs = bb.BuyBacks(today.txns, bought_back(settings), own.bought_back_days)
    recorded = backs.counted(rows)
    return Ground(
        tax.Taxed(
            pieces=recorded.sold,
            dividends=dividends,
            paid=paid,
            carried=store.carried_loss(),
            gains_rate=s.gains_tax_pct / 100,
            dividend_rate=dividend_rate,
            rules=s.losses.rules(),
            incomes=[tax.Income(x, y) for y, x in own.incomes_ils.items() if y <= today.day.year],
            interest=interest,
        ),
        known,
        rows,
        backs,
        recorded,
    )


def tax_years(
    store: LedgerStore, ground: Ground, years: Sequence[tax.TaxYear]
) -> list[LedgerTaxYear]:
    """``years`` as the screens have them."""
    # The same years with no loss at risk counted, for what each would then owe.
    last = max((y.year for y in years), default=0)
    without = {
        w.year: w.due for w in replace(ground.base, pieces=ground.recorded.without).years(last)
    }
    risks: dict[int, float] = defaultdict(float)
    for _, day, loss in ground.recorded.risks:
        risks[day.year] += loss
    advanced: dict[int, float] = defaultdict(float)
    for (year, _), amount in store.advances().items():
        advanced[year] += amount or 0.0
    return [
        LedgerTaxYear(
            **asdict(y),
            at_risk=risks[y.year],
            more_without=without.get(y.year, y.due) - y.due,
            foreign_left_until=y.year + CREDIT_YEARS,
            advance_paid=advanced[y.year],
            left_to_pay=y.due - y.tax_paid - advanced[y.year],
        )
        for y in years
    ]


# Account terms


@router.get("/terms", response_model=dict[int, LedgerTerms])
def list_terms(store: Store) -> dict[int, LedgerTerms]:
    """Each account's fee, tax exemption (the kind's when the flag is null) and withholding."""
    saved, rows = store.terms(), store.accounts()
    withheld = withholding(store, rows)
    return {
        a: LedgerTerms(**asdict(saved.get(a, TermsRow())), exempt=t.exempt, withholds=withheld[a])
        for a, t in account_terms(store, rows).items()
    }


@router.put("/accounts/{account_id}/terms", status_code=HTTPStatus.NO_CONTENT)
def save_terms(account_id: int, body: LedgerTermsIn, store: Store) -> Response:
    if account_id not in {a.id for a in store.accounts()}:
        raise LedgerNotFoundError(f"No account {account_id}")
    store.save_terms(account_id, TermsRow(**body.model_dump()))
    return Response(status_code=HTTPStatus.NO_CONTENT)


# Allocation and targets (XY14)


@router.get("/allocation", response_model=LedgerAllocation)
def allocation(store: Store, universe: Symbols, service: Bars, macro: Macro) -> LedgerAllocation:
    """Today's allocation in every dimension, against each dimension's targets."""
    today = Today(store, universe, service, macro)
    today.need_dollar()
    saved = store.targets()
    targets = {d: {k: v / 100 for k, v in t.weights.items()} for d, t in saved.items()}
    return LedgerAllocation(
        as_of=today.days[-1] if today.txns else None,
        total=sum(p.value for p in today.lines),
        dimensions={
            d: [_group(g) for g in alloc.table(today.lines, d, targets.get(d))]
            for d in alloc.DIMENSIONS
        },
        targets={d: t.weights for d, t in saved.items() if d in alloc.DIMENSIONS},
        active=next((cast("Dimension", d) for d, t in saved.items() if t.active), None),
        tradable=today.tradable,
        warnings=today.warnings,
    )


@router.get("/allocation/days", response_model=LedgerAllocationDays)
def allocation_by_day(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    dimension: Annotated[Dimension, Query()] = "holding",
) -> LedgerAllocationDays:
    """Each group's value by day in one dimension: the last day's is the allocation's."""
    today = Today(store, universe, service, macro)
    m = today.market
    chosen = perf.accounts_of(today.accounts, None)
    names, txns, days = today.names, today.txns, today.days
    values = (perf.values(a, txns, days, m.price_of, m.x) for a in chosen)
    need_dollar(m, txns, perf.together(values, len(days)), "ILS")
    groups = alloc.by_day(chosen, names, txns, days, m.price_of, m.x, today.classify, dimension)
    total = np.sum(list(groups.values()), axis=0) if groups else np.zeros(len(days))
    held = np.flatnonzero(np.abs(total) > perf.EMPTY)
    if not len(held):
        return LedgerAllocationDays(days=[], groups=[], rest=None)
    first = int(held[0])
    since = {name: v[first:] for name, v in groups.items()}
    ranked = alloc.largest(since)
    # A rest of one group is that group.
    shown = ranked if len(ranked) <= SHOWN_GROUPS + 1 else ranked[:SHOWN_GROUPS]
    others = [since[name] for name in ranked[len(shown) :]]
    return LedgerAllocationDays(
        days=days[first:],
        groups=[LedgerGroupDays(name=n, values=since[n].tolist()) for n in shown],
        rest=None
        if not others
        else LedgerGroupDays(name=f"{len(others)} others", values=np.sum(others, axis=0).tolist()),
    )


@router.put("/targets/{dimension}", status_code=HTTPStatus.NO_CONTENT)
def save_targets(dimension: Dimension, body: LedgerTargetsIn, store: Store) -> Response:
    """A dimension's target weights (percent); refused unless they sum to 100."""
    weights = {k.strip(): v for k, v in body.weights.items() if k.strip()}
    if not weights or any(not 0 <= v <= 100 for v in weights.values()):  # noqa: PLR2004
        raise LedgerRefusedError("Each target is a percent from 0 to 100, at least one given")
    total = sum(weights.values())
    if abs(total - 100) > WEIGHT_TOLERANCE:
        raise LedgerRefusedError(f"The targets add up to {total:g}%, not 100%")
    store.save_targets(dimension, weights, body.active)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/targets/{dimension}", status_code=HTTPStatus.NO_CONTENT)
def delete_targets(dimension: Annotated[Dimension, Path()], store: Store) -> Response:
    if not store.delete_targets(dimension):
        raise LedgerNotFoundError(f"No targets by {dimension}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


def _trade(t: alloc.Trade) -> LedgerPlanTrade:
    return LedgerPlanTrade(**asdict(t))


@router.post("/plan", response_model=LedgerPlan)
def rebalancing_plan(
    body: LedgerPlanIn,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
) -> LedgerPlan:
    """The rebalancing plan to a dimension's saved targets: a list to read, nothing is sent."""
    saved = store.targets().get(body.dimension)
    if saved is None:
        raise LedgerRefusedError(f"No targets by {body.dimension}: set them first")
    today = Today(store, universe, service, macro)
    if body.new_money > 0 and body.account_id not in today.tradable:
        raise LedgerRefusedError("New money goes to an account that trades: pick one")
    s = settings.portfolio
    ix, warnings = indexes(macro, today.market, s.tax_base)
    ground = taxed(today, store, settings, ix)
    day = today.day
    risky: set[str] = set()

    def added(pieces: Sequence[alloc.SoldPiece]) -> float:
        counted = ground.counted([ground.row(p, v) for p, v in pieces])
        risky.clear()  # each call has all the sales so far: the last one has the plan's
        risky.update(symbol for symbol, _, _ in counted.risks)
        return ground.base.added(day.year, counted.sold).tax

    rules = alloc.Rules(
        s.min_trade_ils,
        s.max_fee_pct / 100,
        ix,
        added,
        settings.planner.losses.set_off,
    )
    lots = book.run(today.txns, today.market.rate).holdings
    got = alloc.plan(
        today.lines,
        body.dimension,
        {k: v / 100 for k, v in saved.weights.items()},
        body.mode,
        body.new_money,
        body.account_id,
        today.terms,
        lots,
        rules,
        today.rate,
        day,
        today.names,
        today.classify,
        today.quote,
    )
    dollars = any(p.currency == "USD" for p in today.lines) or any(
        t.currency == "USD" for t in got.trades
    )
    if dollars and not today.market.known:  # a dollar at one shekel would plan nonsense
        raise LedgerRefusedError("No Bank of Israel dollar rate: a plan with dollars needs it")
    return LedgerPlan(
        trades=[_trade(t) for t in got.trades],
        conversions=[LedgerConversion(**asdict(c)) for c in got.conversions],
        dropped=[_trade(t) for t in got.dropped],
        tax_by_account=[
            LedgerAccountTax(account_id=a, tax=v) for a, v in sorted(got.tax_by_account.items())
        ],
        fees=got.fees,
        tax=got.tax,
        cost=got.fees + max(got.tax, 0.0),
        unfilled=[LedgerUnfilled(group=g, missing=v) for g, v in got.unfilled],
        before=[_group(g) for g in got.before],
        after=[_group(g) for g in got.after],
        # today's are the allocation's
        warnings=[*warnings, *got.warnings, *risk_note(risky, ground.backs.rule)],
    )


# Risk (XY15)


# Income and tax by year (XY15)


@router.get("/income", response_model=LedgerIncome)
def portfolio_income(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    calendar: Annotated[CalendarStore, Depends(get_calendar_store)],
    refresher: Annotated[CalendarRefresher | None, Depends(get_calendar_refresher)],
    fetch: Annotated[
        bool, Query(description="Ask the calendar to fetch the held symbols (false: read only)")
    ] = True,
) -> LedgerIncome:
    """Dividends received by month, the ones the calendar expects, and the tax years
    (estimated: a summary to read, not a filing)."""
    today = Today(store, universe, service, macro)
    today.need_dollar()
    ix, warnings = indexes(macro, today.market, settings.portfolio.tax_base)
    # A dividend typed ahead was not received yet.
    came = [t for t in today.txns if t.day <= today.day]
    months, missing = income.received(came, today.market.rate)
    if ahead := sum(t.kind in ("dividend", "interest") for t in today.txns if t.day > today.day):
        warnings.append(
            f"{plural(ahead, 'payment')} of dividends or interest typed ahead of today: counted in "
            "the tax by year, not in what was received"
        )
    if missing:
        warnings.append(f"{missing} dollar dividends or interest with no rate are left out")
    ground = taxed(today, store, settings, ix)
    base = ground.base
    expected, not_covered = _expected(today, calendar, refresher if fetch else None)
    return LedgerIncome(
        months=[LedgerMonth(**asdict(x)) for x in months],
        expected=[LedgerExpected(**asdict(e)) for e in expected],
        not_covered=not_covered,
        years=tax_years(store, ground, base.years(today.days[-1].year)),
        carried_loss=None
        if base.carried is None
        else LedgerCarriedLossIn(amount=base.carried[0], year=base.carried[1]),
        tax_base=settings.portfolio.tax_base,
        losses=settings.planner.losses,
        bought_back=bought_back(settings),
        bought_back_days=settings.portfolio.bought_back_days,
        securities=[
            LedgerSecurity(
                symbol=x.symbol,
                name=x.name,
                kind=x.issuer.kind,
                country=x.issuer.country,
                checked=x.checked,
            )
            for x in ground.known.values()
        ],
        not_modelled=not_modelled(base),
        warnings=[*today.warnings, *warnings],
    )


def _expected(
    today: Today, calendar: CalendarStore, refresher: CalendarRefresher | None
) -> tuple[list[income.Expected], list[str]]:
    """The announced dividends of the symbols held directly that were not paid yet, and the symbols
    held today the calendar does not cover."""
    units: dict[str, float] = defaultdict(float)
    for p in today.lines:
        if p.symbol is not None and p.units > 0:  # a holding with no price today too
            units[p.symbol] += p.units
    traded = {t.symbol for t in today.txns if t.symbol is not None and t.kind in book.TRADES}
    infos = {s: i for s in traded if (i := symbol_info(today.universe, s)) is not None}
    known = sorted(s for s, i in infos.items() if serves(i))
    covered = [s for s in known if s in units]
    if refresher is not None:
        refresher.ask([infos[s] for s in covered])
    now = today.day

    found = [
        e
        for e in calendar.events(
            now - timedelta(days=PAID_WITHIN),
            now + timedelta(days=EXPECTED_DAYS),
            known,
            ["dividend"],
        )
        if e.symbol is not None and e.amount is not None
    ]
    # Once the ex date has passed: each account's units before it, until a dividend is typed there.
    left: list[tuple[CalendarEvent, dict[int, float]]] = []
    for e in found:
        if e.day < now:
            mine = [t for t in today.txns if t.symbol == e.symbol and t.day < e.day]
            held = book.run(mine, today.market.rate).holdings
            left.append((e, {a: h.units for (a, _), h in held.items() if h.units > 0}))
    for t in sorted(today.txns, key=lambda t: t.day):
        if t.kind != "dividend" or t.day > now:
            continue
        could = [
            (e, on)
            for e, on in left
            if e.symbol == t.symbol and e.day <= t.day
            if t.account_id in on
        ]
        if could:  # the one paid nearest to its day, and no other
            _, on = min(could, key=lambda x: abs((x[0].pay_date or x[0].day) - t.day))
            del on[t.account_id]
    announced = [
        income.Announced(e.symbol, e.day, e.pay_date, e.amount, units.get(e.symbol, 0.0))
        for e in found
        if e.day >= now and e.symbol is not None and e.amount is not None
    ] + [
        income.Announced(e.symbol, e.day, e.pay_date, e.amount, sum(on.values()))
        for e, on in left
        if e.pay_date is not None and e.pay_date >= now
        if e.symbol is not None and e.amount is not None
    ]
    currency: dict[str, Currency] = {
        s: ("ILS" if i.currency == "ILS" else "USD") for s, i in infos.items()
    }
    expected = income.expected(announced, currency, today.rate)
    return expected, sorted(s for s in units if s not in known)


@router.get("/start", response_model=LedgerStart)
def plan_start(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    accounts: Annotated[
        list[int] | None, Query(description="The accounts picked; none: every account that trades")
    ] = None,
) -> LedgerStart:
    """A Planner plan's start from the real portfolio (XY16, answers 5 to 7): today's value of the
    accounts picked (cash in), the mix by the holdings' values (a holding with no bars stays in
    the value, out of the mix), and the cost share: the lots' shekel cost and the cash over the
    value, so the plan taxes the real gain. A fund has no lots: its value counts as its cost."""
    today = Today(store, universe, service, macro)
    today.need_dollar()
    picked = sorted(set(accounts) if accounts else today.tradable)
    lines = [p for p in today.lines if p.account_id in picked]
    lots = book.run(today.txns, today.market.rate).holdings
    weights: dict[str, float] = defaultdict(float)
    currencies: dict[str, Currency] = {}
    left_out: list[str] = []
    warnings = list(today.warnings)
    cost: float | None = 0.0
    fund = "A fund's cost is not in the ledger: its value counts as cost"
    for p in lines:
        if p.symbol is not None and universe.resolve(p.symbol) is None:
            left_out.append(p.symbol)
        elif p.symbol is not None:
            weights[p.symbol] += p.value
            currencies[p.symbol] = p.currency
        held = None if p.symbol is None else lots.get((p.account_id, p.symbol))
        if p.cash and p.tradable:  # an account of securities' own cash
            cost = None if cost is None else cost + p.value
        elif held is not None:
            cost = None if cost is None or held.cost_ils is None else cost + held.cost_ils
        else:  # a fund, by its balances or its basket: no lots
            cost = None if cost is None else cost + p.value
            if fund not in warnings:
                warnings.append(fund)
    value = sum(p.value for p in lines)
    mixed = sum(weights.values())
    return LedgerStart(
        accounts=picked,
        value=value,
        cost_share_pct=None if cost is None or value <= 0 else min(100.0, 100 * cost / value),
        assets=[
            LedgerStartAsset(symbol=s, weight=100 * w / mixed, currency=currencies[s])
            for s, w in sorted(weights.items(), key=lambda kv: -kv[1])
            if mixed > 0
        ],
        left_out=sorted(set(left_out)),
        warnings=warnings,
    )


@router.get("/securities", response_model=dict[str, IssuerIn])
def confirmed_securities(store: Store, universe: Symbols) -> dict[str, IssuerIn]:
    """The symbols whose kind and country the user confirmed or set (no unit, no amount), under
    each name a plan may type them by: the Planner's page sends the ones a plan holds with it, so
    no Planner endpoint reads the ledger."""
    saved = {s: IssuerIn(kind=i.kind, country=i.country) for s, i in store.issuers().items()}
    known = {s: universe.resolve(s) for s in saved}
    names = {n: saved[s] for s, i in known.items() if i is not None for n in (i.symbol, i.display)}
    return names | saved


@router.put("/securities", status_code=HTTPStatus.NO_CONTENT)
def save_securities(body: dict[str, IssuerIn], store: Store) -> None:
    """What the user says each symbol is to the tax; the symbols not sent stay as they are."""
    store.save_issuers({s: Issuer(x.kind, x.country) for s, x in body.items()})


@router.put("/carried-loss", status_code=HTTPStatus.NO_CONTENT)
def save_carried_loss(body: LedgerCarriedLossIn, store: Store) -> Response:
    store.set_carried_loss(body.amount, body.year)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/carried-loss", status_code=HTTPStatus.NO_CONTENT)
def delete_carried_loss(store: Store) -> Response:
    if not store.delete_carried_loss():
        raise LedgerNotFoundError("No carried loss")
    return Response(status_code=HTTPStatus.NO_CONTENT)
