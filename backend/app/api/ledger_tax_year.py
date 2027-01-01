"""``GET /api/ledger/tax-year`` (TX2, ADR 0310): one tax year on a page, who takes its tax, what it
has room for, and the last day to sell in it by exchange (``app.ledger.tax_year``,
``app.ledger.tax_dates``). What could still lower it is the year-end list's (``ledger_year_end``).

Computed and returned: nothing is written or sent, and no sale is recommended. Personal, as the
ledger: no Claude tool reads it (CLAUDE.md §10).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
from datetime import date
from typing import Annotated, get_args

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.ledger import LedgerRefusedError, Store
from app.api.ledger_allocation import (
    Bars,
    LedgerTaxYear,
    Macro,
    Settings,
    Symbols,
    not_modelled,
    tax_years,
)
from app.api.ledger_sale import Desk
from app.ledger.tax import income_of
from app.ledger.tax_dates import BankYear, Venue, last_days, settles, turns_year
from app.ledger.tax_year import free_gain, split, surtax_room
from app.storage.ledger import TermsRow

router = APIRouter(prefix="/ledger", tags=["ledger"])

VENUES: tuple[Venue, ...] = get_args(Venue)


class LedgerTaxBank(BaseModel):
    """An account with Israel's tax withheld, its year closed by itself; shekels."""

    account_id: int
    name: str
    assumed: bool = Field(description="By its currency: not set in Fees & tax")
    tax: float = Field(
        description="About what it should have withheld on the year's sales, less the dividend tax "
        "its losses return"
    )
    recorded: float = Field(description="The year's tax rows of the account in the ledger")


class LedgerTaxOwn(BaseModel):
    """The accounts with no tax withheld, together; shekels."""

    accounts: list[str] = Field(description="Those with a sale, income or tax in the year")
    assumed: list[str] = Field(description="Of them, by their currency: not set in Fees & tax")
    tax: float = Field(
        description="With the loss carried into the year, and the whole portfolio's surtax"
    )
    recorded: float = Field(description="Their tax rows in the ledger")
    advances: float = Field(description="Marked as paid with the half-year reports")
    left: float = Field(description="`tax` less the two; below 0: paid too much")


class LedgerSurtaxRoom(BaseModel):
    threshold: float
    income: float = Field(description="The year's income of Settings > Tax")
    capital: float = Field(description="The portfolio's income of the year that the surtax counts")
    left: float = Field(description="Below 0: what is above the threshold")


class LedgerYearIncome(BaseModel):
    amount: float
    since: int = Field(description="The year it was typed for: this one, or the last before it")


class LedgerVenueDays(BaseModel):
    trade: date = Field(description="The last day it is open in the year")
    trade_settles: date
    safe: date = Field(description="The last one whose sale settles inside the year too")
    safe_settles: date


class LedgerVenue(BaseModel):
    venue: Venue
    symbols: list[str] = Field(description="What the taxed accounts hold there")
    days: LedgerVenueDays | None = Field(description="null: ask the bank")


class LedgerTurnedSale(BaseModel):
    """A sale of the year that settled only in the next one, or may have."""

    account: str
    symbol: str
    day: date
    settles: date | None = Field(description="null: a `fund`'s, by its own terms")


class LedgerYearPage(BaseModel):
    as_of: date
    year: int
    years: list[int] = Field(description="The ones to choose from, newest first")
    of: LedgerTaxYear = Field(description="The year as `/income` has it")
    due: float = Field(
        description="The year's tax: of its gains, with `owed` and the surtax, less the dividend "
        "tax returned. It is `banks`', `own`'s and `between` together"
    )
    banks: list[LedgerTaxBank]
    own: LedgerTaxOwn
    between: float = Field(
        description="What closing the accounts together changes, which only a yearly return does: "
        "the year's tax less `banks`' and `own`'s"
    )
    unused_own: float = Field(description="Of the year's own losses, what nothing used")
    unused_carried: float = Field(description="Of the loss carried into it, what nothing used")
    free_gain: float | None = Field(
        description="A gain in Israel that would still add no tax; null: none adds any, or the "
        "year is over"
    )
    free_gain_abroad: float | None = Field(description="The same, a gain from abroad")
    surtax_room: LedgerSurtaxRoom | None = Field(
        description="null: no income for the year in Settings > Tax, or the year is over"
    )
    income: LedgerYearIncome | None = Field(
        description="What the surtax counts the year with; null: none is typed up to it"
    )
    bank_year: BankYear = Field(description="What the bank counts a sale by (Settings > Tax)")
    venues: list[LedgerVenue] = Field(description="Empty: the year is over")
    turned: list[LedgerTurnedSale] = Field(
        description="Empty too when the bank counts by the trade's day"
    )
    not_modelled: list[str]
    warnings: list[str]


def _venues(desk: Desk) -> list[LedgerVenue]:
    """Where the holdings of the taxed accounts are sold, with the year's last days there; the rest
    of Europe only when something is held there."""
    held: dict[Venue, set[str]] = defaultdict(set)
    for (account_id, symbol), seller in desk.sellers.items():
        if not desk.terms[account_id].exempt:
            held[desk.venue(symbol, seller.currency)].add(symbol)
    out: list[LedgerVenue] = []
    for venue in VENUES:
        symbols = sorted(held.get(venue, ()))
        if venue == "europe" and not symbols:
            continue
        last = last_days(venue, desk.day.year)
        days = LedgerVenueDays(
            trade=last.trade,
            trade_settles=settles(venue, last.trade),
            safe=last.safe,
            safe_settles=settles(venue, last.safe),
        )
        out.append(
            LedgerVenue(venue=venue, symbols=symbols, days=None if venue == "fund" else days)
        )
    return out


def _turned(desk: Desk, year: int) -> list[LedgerTurnedSale]:
    """The sales that settled only in the next year, and every ``fund``'s of December: the days it
    takes are its own."""
    pieces = [row.piece for row in desk.ground.recorded.of if row.piece.day.year == year]
    sales = {(p.day, p.symbol, p.account_id): p for p in pieces}  # one of a sale's lots
    return [
        LedgerTurnedSale(
            account=desk.today.names[p.account_id],
            symbol=p.symbol,
            day=p.day,
            settles=None if venue == "fund" else settles(venue, p.day),
        )
        for _, p in sorted(sales.items())
        if p.day.month == 12  # noqa: PLR2004 - December
        and ((venue := desk.venue(p.symbol, p.currency)) == "fund" or turns_year(venue, p.day))
    ]


@router.get("/tax-year", response_model=LedgerYearPage)
def tax_year_page(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    year: Annotated[int | None, Query(ge=1948, le=2100, description="null: this year")] = None,
) -> LedgerYearPage:
    """One tax year: what was realized and what it owes, who takes it, what it has room for and its
    last days (estimated: a page to read, not a filing). A year that is over has no room or days."""
    desk = Desk(store, universe, service, macro, settings)
    desk.today.need_dollar()
    now = desk.day.year
    year = now if year is None else year
    if year > now:
        raise LedgerRefusedError(f"The tax year {year} has not started")
    base, pieces = desk.base, desk.ground.recorded.of
    closed = {y.year: y for y in base.years(now)}
    y = closed.get(year) or base.year(year)
    (of,) = tax_years(store, desk.ground, [y])

    withholds = desk.withholds()
    parts = split(base, [row.piece.account_id for row in pieces], withholds, y)
    sold = {row.piece.account_id for row in pieces if row.piece.day.year == year}
    recorded: dict[int, float] = defaultdict(float)
    for t in desk.today.txns:
        x = 1.0 if t.currency == "ILS" else desk.today.market.rate(t.day)
        if t.kind == "tax" and t.day.year == year and t.account_id in withholds and x is not None:
            recorded[t.account_id] += (t.amount or 0.0) * x
    seen = {
        *sold,
        *recorded,
        *(r.account_id for r in (*base.dividends, *base.interest) if r.day.year == year),
    }
    names, terms = desk.today.names, store.terms()
    assumed = {a for a in withholds if terms.get(a, TermsRow()).tax_withheld is None}
    mine = [a for a in withholds if not withholds[a] and a in seen]
    paid = sum(recorded[a] for a in mine)
    income = income_of(base.incomes, year)
    room = surtax_room(income, y) if year == now else None
    return LedgerYearPage(
        as_of=desk.day,
        year=year,
        years=sorted({now, *(k for k in closed if k <= now)}, reverse=True),
        of=of,
        due=y.due,
        banks=[
            LedgerTaxBank(
                account_id=a, name=names[a], assumed=a in assumed, tax=tax, recorded=recorded[a]
            )
            for a, tax in parts.banks.items()
            if a in sold or a in recorded
        ],
        own=LedgerTaxOwn(
            accounts=[names[a] for a in mine],
            assumed=[names[a] for a in mine if a in assumed],
            tax=parts.own,
            recorded=paid,
            advances=of.advance_paid,
            left=parts.own - paid - of.advance_paid,
        ),
        between=parts.between,
        unused_own=max(y.left - y.carried_in, 0.0),
        unused_carried=min(y.left, y.carried_in),
        free_gain=free_gain(base, y, abroad=False) if year == now else None,
        free_gain_abroad=free_gain(base, y, abroad=True) if year == now else None,
        surtax_room=None if room is None else LedgerSurtaxRoom(**asdict(room)),
        income=None if income is None else LedgerYearIncome(**asdict(income)),
        bank_year=desk.bank,
        venues=_venues(desk) if year == now else [],
        turned=[] if desk.bank == "trade" else _turned(desk, year),
        not_modelled=not_modelled(base, year),
        warnings=[*desk.today.warnings, *desk.no_index],
    )
