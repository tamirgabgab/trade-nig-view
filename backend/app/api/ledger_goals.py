"""``/api/ledger/goals`` (RM10, ADR 0244): an amount by a day, the accounts that serve it, its odds
from the past of what they hold today, the monthly deposit it needs, and what is left on the way
(``app.ledger.goals``).

Typed by the user. Personal: no Claude tool reads any of it, XY16's switch on or off, and nothing
here trades or advises (CLAUDE.md §10).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date, timedelta
from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols, Today, israel_today
from app.api.ledger_employer import (
    Shares,
    link_notes,
    link_of,
    shares,
    sold_today,
    terms_of,
    unknown_references,
)
from app.api.ledger_sale import Desk, no_cost
from app.api.ledger_stress import portfolio_of, saved_stand_ins
from app.ledger import employer as emp
from app.ledger import goals as engine
from app.ledger import performance as perf
from app.ledger import stress, tax
from app.ledger.allocation import Position
from app.models.settings import Equity
from app.planner.inflation import historical_cpi
from app.storage.ledger import LedgerStore

router = APIRouter(prefix="/ledger", tags=["ledger"])

YEARS_AHEAD = 60
#: The work income a rate is read at when nothing would be work income today, in shekels.
SOME = 1000.0
YEAR = timedelta(365)
FRIDAY = 4
FLOWS = {"deposit": 1.0, "withdrawal": -1.0}


class LedgerGoalIn(BaseModel):
    """``amount`` after tax. ``linked``: in today's shekels, and the deposit rises with prices."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    day: date
    amount: float = Field(gt=0, le=1e12)
    linked: bool = True
    deposit: float = Field(default=0.0, ge=0, le=1e9, description="A month, to all its accounts")
    accounts: list[int] = Field(max_length=100)
    employer: bool = Field(default=False, description="The employer's vested shares serve it too")


class LedgerGoalOdds(BaseModel):
    reached: float = Field(description="The share of the worlds that reach the amount")
    low: float = Field(description="What is left on the day, after tax: a tenth end below it")
    median: float
    high: float = Field(description="A tenth end above it")
    deposit: float | None = Field(
        description="The monthly deposit that is enough in the wanted share of the worlds; null: "
        "no month is left"
    )


class LedgerGoalOutlook(BaseModel):
    months: int = Field(description="Whole months from today")
    first: date = Field(description="The first month of the past")
    past: int = Field(description="Its months")
    real: float = Field(description="Its yearly growth above prices")
    cautious_real: float
    history: LedgerGoalOdds
    cautious: LedgerGoalOdds


class LedgerGoal(LedgerGoalIn):
    id: int
    value: float = Field(description="What serves it today, before tax")
    outlook: LedgerGoalOutlook | None
    reason: str | None = Field(description="Why there is no outlook")
    warnings: list[str]


class LedgerGoalPath(BaseModel):
    """What is left after tax if all is sold on each day, in the amount's own shekels."""

    days: list[date] = Field(description="From today to the goal's")
    low: list[float] = Field(description="A tenth of the worlds are below it")
    median: list[float]
    high: list[float] = Field(description="A tenth are above it")


class LedgerGoalAccount(BaseModel):
    id: int
    name: str
    value: float
    monthly: float = Field(description="Its deposits less its withdrawals, a month of the last 12")


class LedgerGoals(BaseModel):
    goals: list[LedgerGoal]
    accounts: list[LedgerGoalAccount] = Field(description="The ones a goal can stand on")
    employer: float = Field(description="The employer's vested shares, in shekels before tax")
    income_known: bool = Field(description="A yearly income is typed, for the surtax")
    warnings: list[str]


@dataclass(frozen=True, slots=True)
class _Account:
    """An account's pot (its share of a deposit is the goal's to set) and what to say of it."""

    pot: engine.Pot
    warnings: list[str]


class _Past:
    """What every goal is computed from; an account's pot is made once."""

    def __init__(self, desk: Desk, store: LedgerStore) -> None:
        self.desk = desk
        self.today = desk.today
        self.saved = saved_stand_ins(store)
        self.known: dict[int, _Account] = {}
        nothing = self.portfolio([])
        self.grid = nothing.grid
        self.first, dollar = engine.by_month(self.grid, nothing.dollar)
        # The weekday after the last close: its month is not over (the app was offline).
        last = date.fromordinal(int(self.grid[-1]))
        self.end = min(self.today.day, last + timedelta(3 if last.weekday() == FRIDAY else 1))
        # With no rate nothing here is in dollars (`Desk.need_dollars`).
        self.dollar = dollar if self.today.market.known else np.ones(len(dollar))
        spy = engine.by_month(self.grid, nothing.spy)[1] if nothing.spy is not None else None
        self.index = np.full(len(dollar), np.nan) if spy is None else spy * self.dollar
        series = desk.indexes.cpi
        self.cpi = (
            None
            if series is None
            else engine.cpi_growth(historical_cpi(series), self.first, len(dollar))
        )

    def portfolio(self, lines: Sequence[Position]) -> stress.Portfolio:
        return portfolio_of(lines, self.today, self.saved)

    def account(self, account_id: int) -> _Account:
        if account_id not in self.known:
            self.known[account_id] = self._account(account_id)
        return self.known[account_id]

    def _account(self, account_id: int) -> _Account:
        lines = [p for p in self.today.lines if p.account_id == account_id]
        name = self.today.names[account_id]
        account = self.today.accounts[account_id]
        # An account with a trade is its holdings: nothing takes its basket's fees from them.
        own = [t for t in self.today.txns if t.account_id == account_id]
        basket = account.basket if perf.by_balances(account, own) else None
        p = self.portfolio(lines)
        growth = engine.mix_growth(p, 0.0 if basket is None else basket.fee_balance)[1]
        value = sum(x.value for x in lines)
        cost = indexed = dollars = 0.0
        unknown: set[str] = set()
        by_balances = False
        for x in lines:
            key = (account_id, x.symbol or "")
            seller = self.desk.sellers.get(key)
            if seller is None or x.price is None:  # cash, a fund, no price: no gain yet
                by_balances |= seller is None and not x.cash
                cost, indexed = cost + x.value, indexed + x.value
                dollars += x.value * (x.currency == "USD")
                continue
            for piece, _ in seller.sell(seller.held.units, x.price).pieces:
                got, paid, by = tax.shekels(piece, self.desk.indexes)
                if paid is None:
                    unknown.add(x.symbol or "")
                    paid = by = got or 0.0
                cost, indexed = cost + paid, indexed + by
                dollars += paid * (piece.currency == "USD")
        warnings = [f"{n}: {why}, so it stays at its value" for n, _, why in p.excluded]
        if value <= 0:
            warnings.append(f"{name} holds nothing: what is added to it earns nothing")
        exempt = self.desk.terms[account_id].exempt
        if by_balances and not exempt:
            warnings.append(
                f"{name} is kept by its balances: the gain in it so far is not known, and no tax "
                "is counted on it"
            )
        return _Account(
            engine.Pot(
                max(value, 0.0),
                max(cost, 0.0),
                max(indexed, 0.0),
                growth,
                min(max(dollars / cost, 0.0), 1.0) if cost > 0 else 0.0,
                exempt,
                1.0 if basket is None else 1.0 - basket.fee_deposit,
            ),
            warnings if exempt else [*warnings, *no_cost(unknown)],
        )

    def stocks(self, got: Shares, equity: Equity) -> list[engine.Stock] | str:
        """The employer's shares held today, or why one cannot be followed."""
        terms = terms_of(equity)
        rate = self.work_rate(sold_today(self.desk, got, equity)[0], equity)
        out: list[engine.Stock] = []
        p = self.portfolio(got.vested_lines)
        if p.excluded:
            name, _, why = p.excluded[0]
            return f"The employer's {name} cannot be followed. {why}"
        for c in p.columns:
            prices = self.today.market.price_of(c.name)
            assert prices is not None  # noqa: S101 - it was valued
            lots: list[tuple[float, float, float, int, float, float]] = []
            for a in got.awards:
                if a.symbol != c.name:
                    continue
                known = emp.reference(a, prices)
                in_3i = a.kind == "espp" and terms.track == "3i"
                paid = a.price if known is None or not in_3i else known
                after = emp.capital_from(a, terms).toordinal()
                link = None if in_3i else link_of(self.desk, a, prices.currency, equity)
                then, rise = (np.nan, 1.0) if link is None else (link.rate, link.rise)
                lots += [
                    (n, paid, np.inf if known is None else known, after, then, rise)
                    for _, n in emp.held(a, self.today.day)
                ]
            close = float(prices.close[-1])
            out.append(
                engine.Stock(
                    np.array([x[0] for x in lots]),
                    np.array([x[1] for x in lots]),
                    np.array([x[2] for x in lots]),
                    np.array([x[3] for x in lots]),
                    close,
                    got.price[c.name] / close,
                    engine.by_month(self.grid, c.growth)[1],
                    prices.currency == "USD",
                    rate,
                    None
                    if equity.linkage == "currency"
                    else (np.array([x[4] for x in lots]), np.array([x[5] for x in lots])),
                )
            )
        return out

    def work_rate(self, work: float, equity: Equity) -> float:
        """What a shekel of the employer's work income would pay this year."""
        income = self.desk.base.income
        work = max(work, SOME)
        year = self.today.day.year
        points, insurance = equity.points, equity.insurance
        amount = None if income is None else income.amount
        return emp.tax(work, 0.0, amount, year, points=points, insurance=insurance) / work

    def draw(self, goal: engine.Goal, got: Shares | str, settings: Settings) -> engine.Drawn | str:
        """The goal's worlds, or why it has none (``got``: the employer's shares, or why they
        cannot be valued)."""
        if goal.employer and isinstance(got, str):
            return got
        stocks = (
            [] if isinstance(got, str) or not goal.employer else self.stocks(got, settings.equity)
        )
        if isinstance(stocks, str):
            return stocks
        if self.cpi is None:
            return "No CPI, and a goal is measured against prices"
        known = [self.account(a).pot for a in goal.accounts]
        total = sum(p.value for p in known)
        pots = [replace(p, share=p.value / total if total > 0 else 1 / len(known)) for p in known]
        series = [self.dollar, self.cpi, *(p.growth for p in pots), *(s.growth for s in stocks)]
        if stocks:
            series.append(self.index)
        rows = engine.whole(self.first, self.end, series)
        rules = settings.portfolio
        income = self.desk.base.income
        return engine.draw(
            goal,
            self.today.day,
            [replace(p, growth=p.growth[rows]) for p in pots],
            [replace(s, growth=s.growth[rows]) for s in stocks],
            self.index[rows],
            engine.Months(self.first + rows.start, self.dollar[rows], self.cpi[rows]),
            engine.Taxes(
                self.desk.base.gains_rate,
                self.desk.base.rules.set_off,
                None if income is None else income.amount,
                self.today.day.year,
                rules.tax_base == "law",
            ),
            cautious=rules.goal_real_pct / 100,
        )


def _shares(store: LedgerStore, today: Today) -> Shares | str:
    """The employer's shares, or why they cannot be valued: a goal without them is still shown."""
    try:
        return shares(store, today)
    except LedgerRefusedError as refused:
        return str(refused)


def _monthly(desk: Desk) -> dict[int, float]:
    """The deposits less the withdrawals of each account, a month of the last 12, in shekels."""
    today = desk.today
    out = dict.fromkeys(today.accounts, 0.0)
    for t in today.txns:
        if t.kind in FLOWS and today.day - YEAR < t.day <= today.day:
            x = 1.0 if t.currency == "ILS" else today.market.rate(t.day) or today.rate
            out[t.account_id] += FLOWS[t.kind] * (t.amount or 0.0) * x / 12
    return {a: max(v, 0.0) for a, v in out.items()}


def _saved(store: LedgerStore, today: Today) -> list[engine.Goal]:
    """The goals, on the accounts ``today`` has: one may be added or deleted between the reads."""
    return [
        replace(g, accounts=tuple(a for a in g.accounts if a in today.accounts))
        for g in store.goals()
    ]


@router.get("/goals", response_model=LedgerGoals)
def goals(
    store: Store, universe: Symbols, service: Bars, macro: Macro, settings: Settings
) -> LedgerGoals:
    """Every goal with its odds by history and with a lower mean, or why it has none."""
    desk = Desk(store, universe, service, macro, settings)
    desk.need_dollars()
    today = desk.today
    got = _shares(store, today)
    past = _Past(desk, store)
    saved = _saved(store, today)
    employer = 0.0 if isinstance(got, str) else sum(p.value for p in got.vested_lines)
    values = dict.fromkeys(today.accounts, 0.0)
    for p in today.lines:
        values[p.account_id] += p.value
    out: list[LedgerGoal] = []
    for g in saved:
        worlds = past.draw(g, got, settings)
        wanted = settings.portfolio.goal_odds_pct / 100
        found = worlds if isinstance(worlds, str) else engine.outlook(worlds, wanted)
        out.append(
            LedgerGoal(
                **asdict(g),
                value=sum(values[a] for a in g.accounts) + employer * g.employer,
                outlook=None if isinstance(found, str) else LedgerGoalOutlook(**asdict(found)),
                reason=found if isinstance(found, str) else None,
                warnings=[w for a in g.accounts for w in past.account(a).warnings],
            )
        )
    twice = [a for a, n in Counter(a for g in saved for a in g.accounts).items() if n > 1]
    shared = [today.names[a] for a in twice]
    if sum(g.employer for g in saved) > 1:
        shared.append("The employer's shares")
    counted = any(g.employer for g in saved)
    said: list[str] = []
    if not isinstance(got, str):
        said = [
            *got.warnings,
            *unknown_references(today, got),
            *link_notes(desk, got, settings.equity),
        ]
    monthly = _monthly(desk)
    return LedgerGoals(
        goals=out,
        accounts=[
            LedgerGoalAccount(id=a, name=today.names[a], value=values[a], monthly=monthly[a])
            for a, x in today.accounts.items()
            if not x.model
        ],
        employer=employer,
        income_known=desk.base.income is not None,
        warnings=[
            *(f"{name}: in more than one goal, and counted whole in each" for name in shared),
            *dict.fromkeys(
                [
                    *(said if counted else []),
                    *today.warnings,
                ]
            ),
            *desk.no_index,
        ],
    )


@router.get("/goals/{goal_id}/path", response_model=LedgerGoalPath)
def goal_path(
    goal_id: int,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    cautious: Annotated[bool, Query(description="With the lower mean")] = False,
) -> LedgerGoalPath:
    """What a goal's accounts leave after tax on the way to its day (RM11): the odds' worlds."""
    desk = Desk(store, universe, service, macro, settings)
    desk.need_dollars()
    goal = next((g for g in _saved(store, desk.today) if g.id == goal_id), None)
    if goal is None:
        raise LedgerNotFoundError(f"No goal {goal_id}")
    worlds = _Past(desk, store).draw(goal, _shares(store, desk.today), settings)
    if isinstance(worlds, str):
        raise LedgerRefusedError(worlds)
    return LedgerGoalPath(**asdict(engine.path(worlds, cautious=cautious)))


def _goal(body: LedgerGoalIn, store: LedgerStore, goal_id: int = 0) -> engine.Goal:
    """The goal as it is saved, or a refusal."""
    real = {a.id for a in store.accounts() if a.kind != "model"}
    accounts = tuple(dict.fromkeys(body.accounts))
    if not real.issuperset(accounts):
        raise LedgerRefusedError("A goal stands on real accounts of the ledger")
    if not accounts and not body.employer:
        raise LedgerRefusedError("Choose an account, or the employer's shares")
    if not accounts and body.deposit > 0:
        raise LedgerRefusedError("A deposit goes into an account: choose one, or type 0")
    if engine.months_until(israel_today(), body.day) > 12 * YEARS_AHEAD:
        raise LedgerRefusedError(f"A goal is at most {YEARS_AHEAD} years ahead")
    name = body.name.strip()
    if not name:
        raise LedgerRefusedError("Name the goal")
    return engine.Goal(
        id=goal_id, **body.model_dump(exclude={"name", "accounts"}), name=name, accounts=accounts
    )


@router.post("/goals", status_code=HTTPStatus.NO_CONTENT)
def add_goal(body: LedgerGoalIn, store: Store) -> Response:
    store.add_goal(_goal(body, store))
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.put("/goals/{goal_id}", status_code=HTTPStatus.NO_CONTENT)
def save_goal(goal_id: int, body: LedgerGoalIn, store: Store) -> Response:
    if not store.save_goal(_goal(body, store, goal_id)):
        raise LedgerNotFoundError(f"No goal {goal_id}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/goals/{goal_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_goal(goal_id: int, store: Store) -> Response:
    if not store.delete_goal(goal_id):
        raise LedgerNotFoundError(f"No goal {goal_id}")
    return Response(status_code=HTTPStatus.NO_CONTENT)
