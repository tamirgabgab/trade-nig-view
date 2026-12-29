"""``/api/ledger/net-worth`` (DH4, ADR 0294): the accounts, an apartment of the Planner, the assets
and the loans typed here, what each is worth by day, and what all of it leaves
(``app.ledger.worth``).

Typed by the user. Personal: no Claude tool reads any of it, XY16's switch on or off.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from http import HTTPStatus
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.home import HomeRequest, HomeResponse, run_home_plan
from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store
from app.api.ledger_performance import (
    days_of,
    engine_accounts,
    israel_today,
    market,
    need_dollar,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.errors import DataUnavailableError
from app.ledger import performance as perf
from app.ledger import worth
from app.ledger.book import Currency
from app.macro.service import MacroService
from app.models.bars import FloatArray
from app.models.settings import Planner
from app.planner.deposits import add_months
from app.planner.market import PlanError
from app.planner.mortgage import RateKind, Repayment, Track
from app.storage.ledger import LedgerStore

router = APIRouter(prefix="/ledger", tags=["ledger"])

#: No value or loan is older.
FIRST = date(1970, 1, 1)
MAX_STEPS = 500


class LedgerDayAmount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: date = Field(ge=FIRST)
    amount: float = Field(ge=0, le=1e12)


Amounts = Annotated[list[LedgerDayAmount], Field(max_length=MAX_STEPS)]


class LedgerAssetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    kind: worth.AssetKind
    currency: Currency = "ILS"
    pace_pct: float = Field(
        default=0.0, gt=-100, le=100, description="Its yearly change between two typed values"
    )
    values: Amounts = Field(min_length=1, description="In its currency; 0: sold that day")


class LedgerAsset(LedgerAssetIn):
    id: int
    now: float | None = Field(description="In shekels; null: no dollar rate, and not counted")
    now_own: float = Field(description="In its currency")


class LedgerLoanIn(BaseModel):
    """In shekels."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    day: date = Field(ge=FIRST, description="The day it was taken")
    amount: float = Field(gt=0, le=1e12)
    months: int = Field(ge=1, le=480)
    rate_kind: RateKind = RateKind.FIXED
    rate_pct: float = Field(
        ge=-5, le=30, description="Yearly: the rate, the first period's, or the spread on prime"
    )
    linked: bool = Field(default=False, description="The balance follows the CPI")
    reset_years: int = Field(default=5, ge=1, le=10, description="Of a variable rate")
    repayment: Literal["spitzer", "equal_principal", "balloon"] = "spitzer"
    balances: Amounts = Field(
        default_factory=list[LedgerDayAmount], description="The bank's; 0: repaid"
    )


class LedgerLoan(LedgerLoanIn):
    id: int
    now: float | None = Field(description="The balance; null: it cannot be computed")
    payment: float | None = Field(description="The next one; null: none is left")
    rate_now_pct: float | None
    ends: date


class LedgerMortgageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    apartment: str = Field(min_length=1, max_length=200, description="As in Net worth's choice")
    day: date = Field(ge=FIRST, description="The mortgage's first, as Net worth gave it")
    amount: float = Field(gt=0, le=1e12, description="What was borrowed, as Net worth gave it")
    balances: Amounts


class LedgerNetWorthIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    apartment: str = Field(default="", max_length=200, description="Net worth's choice; '': none")
    home: HomeRequest | None = Field(default=None, description="The Planner's request of it")


class LedgerApartment(BaseModel):
    """Today."""

    bought: date
    loan: float = Field(description="What was borrowed")
    tracks: int = Field(description="Of its mortgage")
    value: float
    balance: float
    computed: float = Field(description="The balance without the bank's")
    after_sale: float = Field(description="If sold: less the balance, the tax and the costs")


Group = Literal["portfolio", "apartment", "mortgage", "loans"] | worth.AssetKind
#: What is owned, then what is owed.
GROUPS: tuple[Group, ...] = ("portfolio", "apartment", *worth.ASSET_KINDS, "mortgage", "loans")


class LedgerWorthPart(BaseModel):
    group: Group
    values: list[float] = Field(description="In shekels, by day; what is owed is below 0")


class LedgerNetWorth(BaseModel):
    days: list[date] = Field(description="Since the accounts' first, or the first of the rest")
    parts: list[LedgerWorthPart] = Field(description="Those with a value on some day")
    apartment: LedgerApartment | None
    mortgage: list[LedgerDayAmount] = Field(description="The bank's balances of its mortgage")
    assets: list[LedgerAsset]
    loans: list[LedgerLoan]
    warnings: list[str]


def _steps(rows: Sequence[LedgerDayAmount], since: date | None = None) -> tuple[worth.Step, ...]:
    """The rows by their days, or a refusal."""
    out = sorted((r.day, r.amount) for r in rows)
    if len({d for d, _ in out}) < len(out):
        raise LedgerRefusedError("Two amounts on one day: keep one")
    if out and out[-1][0] > israel_today():
        raise LedgerRefusedError("A day that has not come yet")
    if out and since is not None and out[0][0] < since:
        raise LedgerRefusedError("A balance from before the loan was taken")
    return tuple(out)


def _amounts(steps: Sequence[worth.Step]) -> list[LedgerDayAmount]:
    return [LedgerDayAmount(day=d, amount=a) for d, a in steps]


def _named(name: str) -> str:
    if not name.strip():
        raise LedgerRefusedError("Name it")
    return name.strip()


def _asset(body: LedgerAssetIn, asset_id: int = 0) -> worth.Asset:
    values = _steps(body.values)
    pace = body.pace_pct / 100
    return worth.Asset(asset_id, _named(body.name), body.kind, body.currency, pace, values)


def _loan(body: LedgerLoanIn, macro: MacroService, loan_id: int = 0) -> worth.Loan:
    if body.day > israel_today():
        raise LedgerRefusedError("A day that has not come yet")
    track = Track(
        amount=body.amount,
        months=body.months,
        kind=body.rate_kind,
        rate=body.rate_pct / 100,
        linked=body.linked,
        reset_months=body.reset_years * 12,
        repayment=Repayment(body.repayment),
    )
    balances = _steps(body.balances, body.day)
    try:
        worth.schedule(body.day, track, macro)
    except PlanError as exc:
        raise LedgerRefusedError(str(exc)) from exc
    except DataUnavailableError:
        pass  # the reading says so, and it is computed once there is a rate
    return worth.Loan(loan_id, _named(body.name), body.day, track, balances)


Macro = Annotated[MacroService, Depends(get_macro_service)]


def _saved(done: bool) -> Response:
    if not done:
        raise LedgerNotFoundError("It is not there any more")
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.post("/assets", status_code=HTTPStatus.NO_CONTENT)
def add_asset(body: LedgerAssetIn, store: Store) -> Response:
    return _saved(store.save_worth(_asset(body)))


@router.put("/assets/{asset_id}", status_code=HTTPStatus.NO_CONTENT)
def save_asset(asset_id: int, body: LedgerAssetIn, store: Store) -> Response:
    return _saved(asset_id > 0 and store.save_worth(_asset(body, asset_id)))


@router.delete("/assets/{asset_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_asset(asset_id: int, store: Store) -> Response:
    return _saved(store.delete_worth("ledger_assets", asset_id))


@router.post("/loans", status_code=HTTPStatus.NO_CONTENT)
def add_loan(body: LedgerLoanIn, store: Store, macro: Macro) -> Response:
    return _saved(store.save_worth(_loan(body, macro)))


@router.put("/loans/{loan_id}", status_code=HTTPStatus.NO_CONTENT)
def save_loan(loan_id: int, body: LedgerLoanIn, store: Store, macro: Macro) -> Response:
    return _saved(loan_id > 0 and store.save_worth(_loan(body, macro, loan_id)))


@router.delete("/loans/{loan_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_loan(loan_id: int, store: Store) -> Response:
    return _saved(store.delete_worth("ledger_loans", loan_id))


@router.put("/mortgage", status_code=HTTPStatus.NO_CONTENT)
def save_mortgage(body: LedgerMortgageIn, store: Store) -> Response:
    """The bank's balances of the mortgage of an apartment of the Planner (none: its own)."""
    balances = _steps(body.balances, body.day)
    store.save_mortgage_balances(body.apartment, (body.day, body.amount), balances)
    return Response(status_code=HTTPStatus.NO_CONTENT)


def _mortgage(home: HomeResponse) -> worth.Step:
    """What tells its mortgage from another's: the first day and what was borrowed."""
    return home.path[0].date, round(home.path[0].balance, 2)


def _apartment(
    home: HomeResponse, fee: float, typed: Sequence[worth.Step], days: Sequence[date]
) -> tuple[FloatArray, FloatArray, LedgerApartment | None]:
    """An apartment's value and its mortgage's balance by day (none before its purchase, held at
    its last month after its end), and the last day's."""
    bought, loan = _mortgage(home)
    schedule = [(p.date, p.balance) for p in home.path]
    value = worth.on_days([(p.date, p.value) for p in home.path], days)
    owed = worth.on_days(worth.repaid(schedule, typed), days)
    last = next((p for p in reversed(home.path) if p.date <= days[-1]), None)
    if last is None:
        return value, owed, None
    balance = float(owed[-1])
    # The Planner's sale repays the computed balance, with a fee for doing it early.
    after = last.net_worth - (balance - last.balance) * (1 + fee)
    return (
        value,
        owed,
        LedgerApartment(
            bought=bought,
            loan=loan,
            tracks=len(home.tracks),
            value=last.value,
            balance=balance,
            computed=last.balance,
            after_sale=after,
        ),
    )


def _loans(
    store: LedgerStore, macro: MacroService, days: Sequence[date]
) -> tuple[list[LedgerLoan], FloatArray, list[str]]:
    """Each loan on the last of ``days``, what they all owe by day, and why one cannot be
    computed."""
    out: list[LedgerLoan] = []
    owed = np.zeros(len(days))
    warnings: list[str] = []
    for loan in store.loans():
        t = loan.track
        now = payment = rate = None
        try:
            schedule, table = worth.schedule(loan.day, t, macro)
        except (PlanError, DataUnavailableError) as exc:
            warnings.append(f"The loan {loan.name} is not counted: {exc}")
        else:
            mine = worth.on_days(worth.repaid(schedule, loan.balances), days)
            owed += mine
            now = float(mine[-1])
            paid = sum(d <= days[-1] for d, _ in schedule) - 1
            computed = schedule[max(paid, 0)][1]
            if paid < t.months and computed > 0 and now > 0:
                payment = float(table.payment[max(paid, 0)]) * now / computed
                rate = float(table.rate[max(paid, 0)]) * 100
        out.append(
            LedgerLoan(
                id=loan.id,
                name=loan.name,
                day=loan.day,
                amount=t.amount,
                months=t.months,
                rate_kind=t.kind,
                rate_pct=round(t.rate * 100, 6),
                linked=t.linked,
                reset_years=t.reset_months // 12,
                repayment=t.repayment.value,  # pyright: ignore[reportArgumentType] - as saved
                balances=_amounts(loan.balances),
                now=now,
                payment=payment,
                rate_now_pct=rate,
                ends=add_months(loan.day, t.months),
            )
        )
    return out, owed, warnings


@router.post("/net-worth", response_model=LedgerNetWorth)
def net_worth(
    body: LedgerNetWorthIn,
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Macro,
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> LedgerNetWorth:
    """What each part of the net worth is by day, in shekels. Nothing is written."""
    accounts = perf.accounts_of(engine_accounts(store, store.accounts()), None)
    ids = {a.id for a in accounts}
    txns = [t for t in store.transactions() if t.account_id in ids]
    assets = store.assets()
    home = None if body.home is None else run_home_plan(body.home, macro, planner)
    starts = [
        *(a.values[0][0] for a in assets),
        *(n.day for n in store.loans()),
        *([] if home is None else [home.path[0].date]),
    ]
    today = israel_today()
    days = days_of(txns) if txns else perf.calendar(min([today, *starts]), today)
    m = market(store, universe, service, macro, days)
    parts = perf.together(
        (perf.values(a, txns, days, m.price_of, m.x) for a in accounts), len(days)
    )
    need_dollar(m, txns, parts, "ILS")
    value, flow = perf.in_view(parts, m.x, "ILS")
    first = perf.first_index(value, flow)
    if first is None:  # no account of value: from the first of the rest
        first = max((min([today, *starts]) - days[0]).days, 0)
    by_group: dict[Group, FloatArray] = {"portfolio": value}
    # A transaction may be typed ahead: the rest stays there as it is today.
    seen = [min(d, today) for d in days]
    warnings = list(m.warnings)
    apartment, typed = None, ()
    if home is not None and body.home is not None:
        saved = store.mortgage_balances(body.apartment)
        typed = saved.get(_mortgage(home), ())
        if saved and not typed:
            warnings.append(
                "The bank's balances typed for this choice are of another mortgage (another day or "
                "amount), and are not used"
            )
        fee = body.home.sale.early_repayment_pct / 100
        flat, owed, apartment = _apartment(home, fee, typed, seen)
        by_group |= {"apartment": flat, "mortgage": -owed}
    rows: list[LedgerAsset] = []
    for a in assets:
        own = worth.on_days(a.values, seen, a.pace)
        ils = own * m.x if a.currency == "USD" else own
        counted = m.known or a.currency == "ILS"
        if counted:
            by_group[a.kind] = by_group.get(a.kind, np.zeros(len(days))) + ils
        else:
            warnings.append(f"{a.name} is not counted: no Bank of Israel dollar rate")
        rows.append(
            LedgerAsset(
                id=a.id,
                name=a.name,
                kind=a.kind,
                currency=a.currency,
                pace_pct=round(a.pace * 100, 6),
                values=_amounts(a.values),
                now=float(ils[-1]) if counted else None,
                now_own=float(own[-1]),
            )
        )
    loans, owed, uncounted = _loans(store, macro, seen)
    by_group["loans"] = -owed
    return LedgerNetWorth(
        days=days[first:],
        parts=[
            LedgerWorthPart(group=g, values=v[first:].tolist())
            for g in GROUPS
            if (v := by_group.get(g)) is not None and v[first:].any()
        ],
        apartment=apartment,
        mortgage=_amounts(typed),
        assets=rows,
        loans=loans,
        warnings=[*warnings, *uncounted],
    )
