"""``/api/ledger/costs`` - what the real portfolio costs a year (RM8, ADR 0238): commissions,
conversions, the accounts' fees and the funds', with the tax beside them (``app.ledger.costs``), and
each fund's yearly fee as the user confirmed it.

Computed and returned, nothing more: no Claude tool reads this (CLAUDE.md §10).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.ledger import Store
from app.api.ledger_allocation import (
    Bars,
    Macro,
    Settings,
    Symbols,
    Today,
    indexes,
    israel_today,
    taxed,
)
from app.api.ledger_performance import BASKET_KINDS
from app.data.fund_fees import suggested
from app.ledger import costs
from app.ledger import performance as perf

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerCostYear(BaseModel):
    """In shekels."""

    year: int
    start: date = Field(description="Its first day with anything held")
    end: date
    commissions: float
    conversions: float | None = Field(
        description="Their commissions, and against the Bank of Israel's rate (below 0: better "
        "than it); null: no rate is known"
    )
    account_fees: float
    fund_fees: float = Field(description="Inside the prices of the funds held directly")
    management: float = Field(description="Of the accounts valued by their balances")
    total: float
    share_pct: float | None = Field(description="Of the mean daily value; not carried to a year")
    income_tax: float = Field(
        description="On the dividends and the interest, no part of the total: withheld from them, "
        "and what Israel is still owed"
    )
    sales_tax: float = Field(
        description="The year's tax as Tax by year estimates it, without that, less the dividend "
        "tax it returns"
    )


class LedgerFund(BaseModel):
    symbol: str
    name: str | None
    fee_pct: float | None = Field(description="Percent a year; null: not known")
    checked: bool = Field(description="The user confirmed or typed it")
    suggested_pct: float | None
    source: str | None = Field(description="The page the suggestion is from")
    as_of: date | None = Field(description="The day the suggestion was gathered")
    yearly: float | None = Field(description="Shekels a year on what is held today")


class LedgerCosts(BaseModel):
    years: list[LedgerCostYear] = Field(default=[], description="The newest first")
    funds: list[LedgerFund] = Field(default=[], description="Every fund ever held")
    no_fee: list[str] = Field(
        default=[], description="The funds' accounts valued by their balances with no fee typed"
    )
    warnings: list[str] = []


@router.get("/costs", response_model=LedgerCosts)
def portfolio_costs(
    store: Store, universe: Symbols, service: Bars, macro: Macro, settings: Settings
) -> LedgerCosts:
    """Every real account's costs by calendar year, up to today."""
    today = Today(store, universe, service, macro, israel_today())
    if not today.txns:
        return LedgerCosts()
    m, days, txns = today.market, today.days, today.txns
    accounts = perf.accounts_of(today.accounts, None)
    parts = {a.id: perf.values(a, txns, days, m.price_of, m.x) for a in accounts}
    ix, _ = indexes(macro, m, settings.portfolio.tax_base)
    ground = taxed(today, store, settings, ix)
    listed, saved = suggested(), store.fund_fees()
    held = perf.together(parts.values(), len(days)).holdings
    funds: list[LedgerFund] = []
    for s, x in ground.known.items():
        if x.issuer.kind != "fund" and s not in listed:
            continue
        hint = listed.get(s)
        fee = saved.get(s, None if hint is None else hint.pct)
        # Never held: only its dividends are in the ledger.
        now = float(perf.in_view(held[s], m.x, "ILS")[0][-1]) if s in held else 0.0
        funds.append(
            LedgerFund(
                symbol=s,
                name=x.name,
                fee_pct=fee,
                checked=s in saved,
                suggested_pct=None if hint is None else hint.pct,
                source=None if hint is None else hint.source,
                as_of=None if hint is None else hint.as_of,
                yearly=None if fee is None else now * fee / 100,
            )
        )
    by_year = {y.year: y for y in ground.base.years(days[-1].year)}
    sales = {n: y.due - y.owed for n, y in by_year.items()}
    earned = defaultdict[int, float](float, {n: y.owed for n, y in by_year.items()})
    for t in txns:
        if t.kind in ("dividend", "interest"):  # with no rate: said by the tab
            earned[t.day.year] += t.tax * (1.0 if t.currency == "ILS" else m.rate(t.day) or 0.0)
    fees = {f.symbol: f.fee_pct / 100 for f in funds if f.fee_pct is not None}
    years = costs.by_year(days, m.x, accounts, parts, txns, fees)
    warnings = list(today.warnings)
    if not m.known and any(t.kind == "fx" for t in txns):
        warnings.append("Conversions are left out: there is no rate to set them against")
    out: list[LedgerCostYear] = []
    for y in reversed(years):
        if not m.known:
            y.conversions = 0.0
        out.append(
            LedgerCostYear(
                year=y.start.year,
                start=y.start,
                end=y.end,
                commissions=y.commissions,
                conversions=y.conversions if m.known else None,
                account_fees=y.account_fees,
                fund_fees=y.fund_fees,
                management=y.management,
                total=y.total,
                share_pct=None if y.share is None else 100 * y.share,
                income_tax=earned[y.start.year],
                sales_tax=sales.get(y.start.year, 0.0),
            )
        )
    return LedgerCosts(
        years=out,
        funds=funds,
        no_fee=[
            today.names[a.id]
            for a in accounts
            if a.kind in BASKET_KINDS
            and perf.by_balances(a, [t for t in txns if t.account_id == a.id])
            and (a.basket is None or a.basket.fee_balance == a.basket.fee_deposit == 0)
        ],
        warnings=warnings,
    )


#: A fee above this is a slip of the point (25 for 0.25).
FeePct = Annotated[float, Field(ge=0, le=10)]
FundSymbol = Annotated[str, Field(min_length=1, max_length=40)]


@router.put("/fund-fees", status_code=HTTPStatus.NO_CONTENT)
def save_fund_fees(body: dict[FundSymbol, FeePct | None], store: Store) -> None:
    """Each fund's yearly fee in percent; null: back to the suggestion. The others stay."""
    store.save_fund_fees(body)
