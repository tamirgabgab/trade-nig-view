"""``/api/ledger/repay-mortgage``: ``/planner/mortgage`` with the money taken out of a real holding
(MG2, ADR 0301): the units that leave the repayment and its fee after the sale's fee and tax,
against the same units kept. ``/api/ledger/mortgage-history``: ``/planner/mortgage/history`` with
the money put into today's securities since 2000 (MG3, ADR 0302).

Computed and returned, nothing more: nothing is sold, written or sent (CLAUDE.md §10). Personal, as
the ledger, and in no Claude tool.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_planner_settings
from app.api.jobs import JobOut, Jobs, Tick, get_planner_jobs, job_out
from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols, Today
from app.api.ledger_sale import Desk, taxed_whole
from app.api.ledger_stress import LedgerPathPart, path_part, portfolio_of, saved_stand_ins
from app.api.mortgage import MortgageOut, MortgageRequest, Needs, Sides, answer, asked, refusal
from app.api.mortgage_history import JOB, MortgageHistoryOut, MortgageSweepRequest, run_history
from app.api.planner import filled
from app.display import fmt
from app.ledger import stress, tail
from app.ledger.book import Currency
from app.ledger.sale import Sale, Seller
from app.ledger.tax import shekels
from app.models.settings import Planner
from app.planner.data import MacroMemo
from app.planner.deposits import EPOCH
from app.planner.market import AssetData, PlanError
from app.planner.notes import Assumption
from app.planner.prepay import After, Lots
from app.planner.scenario import Account

router = APIRouter(prefix="/ledger", tags=["ledger"])

DOLLAR = (
    "After the repayment the dollar moves with the consumer price index: it is what a dollar "
    "holding's cost is linked to"
)
TODAY = (
    "The holding is sold at today's price and in this tax year, also for a repayment on a later day"
)
LOSS = (
    "The sale has a loss: what it saves of this year's tax counts as money in hand, and what is "
    "carried to later years does not count"
)


RESTORED = "Today's securities by their part today, brought back to it every month, with no fee"
ADJUSTED = "Dividends are put back in, with no tax on them"
CPI_LINKED = (
    "The tax at the end takes the consumer price index off the gain, a dollar security's too"
)
CHOSEN = (
    "Today's securities were chosen knowing how they did: their past says more good of them than "
    "it said then"
)
#: The name of today's portfolio in an error.
PORTFOLIO = "Today's portfolio"


class HoldingMortgageRequest(MortgageRequest):
    account_id: int = Field(ge=1)
    symbol: str = Field(min_length=1, max_length=40)
    price: float | None = Field(
        default=None, gt=0, le=1e12, description="In its currency; null: the last close"
    )


class HoldingSaleOut(BaseModel):
    """What one way of repaying sells of the holding, in shekels but the units."""

    after: After
    units: float
    gross: float
    fee: float
    tax: float = Field(description="Added to this year's; below 0: what its loss saves")
    net: float = Field(description="What stays; whole units may leave more than is needed")


class HoldingMortgageOut(MortgageOut):
    symbol: str
    currency: Currency
    held: float
    price: float
    exempt: bool = Field(description="The account pays no capital-gains tax")
    sales: list[HoldingSaleOut] = Field(description="As ``options``")


def _lots(seller: Seller, kept: Sale, sold: Sale | None = None) -> Lots:
    """The lots of ``kept``, less those ``sold`` takes of them (first in, first out from both), on
    today's price: their value, and their cost before and after its linkage by the law."""
    x = seller.rate if seller.currency == "USD" else 1.0
    law = replace(seller.indexes, base="law")
    gone = [p.units for p, _ in sold.pieces] if sold is not None else []
    gone += [0.0] * (len(kept.pieces) - len(gone))
    rows: list[tuple[float, float, float]] = []
    for (p, _), less in zip(kept.pieces, gone, strict=True):
        _, cost, linked = shekels(p, law)
        part = 1.0 - less / p.units
        rows.append((part * p.units * kept.price * x, part * (cost or 0.0), part * linked))
    value, cost, linked = np.array(rows).T
    return Lots(value, cost, linked, exempt=seller.terms.exempt)


@router.post("/repay-mortgage")
def repay_from_holding(
    body: HoldingMortgageRequest,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> HoldingMortgageOut:
    """Repay a part of a mortgage with a sale of a holding, or keep both. Nothing is written."""
    desk = Desk(store, universe, service, macro, settings)
    symbol = body.symbol.strip().upper()
    key = (body.account_id, symbol)
    seller = desk.sellers.get(key)
    if seller is None:
        raise LedgerNotFoundError(f"No {symbol} held in account {body.account_id}")
    price = desk.price_of(key, key, body.price)
    if price is None:
        raise LedgerRefusedError(f"No price of {symbol}: type one")
    typed = body.price is not None
    if desk.dollars_unknown(key, typed=typed):
        raise LedgerRefusedError("No Bank of Israel dollar rate: a sale in dollars needs it")
    if not taxed_whole(seller, seller.sell(seller.held.units, price)):
        raise LedgerRefusedError(f"{symbol}: a lot has no shekel cost, so its tax is not known")

    def sell(needs: Needs) -> dict[After, tuple[Sale, HoldingSaleOut]]:
        """What each way sells to leave what it needs."""
        sales: dict[After, tuple[Sale, HoldingSaleOut]] = {}
        for after, need in needs.items():
            units, short = desk.reach(seller, price, need)
            if short > 0:
                missing = fmt(short, "money", currency="₪")
                raise LedgerRefusedError(
                    f"All of {symbol} is not enough: {missing} are missing after its fee and tax"
                )
            sale = seller.sell(units, price)
            owed = desk.taxes(seller, sale, desk.day)
            sales[after] = (
                sale,
                HoldingSaleOut(
                    after=after,
                    units=units,
                    gross=sale.gross_ils,
                    fee=sale.fee_ils,
                    tax=owed.tax,
                    net=owed.net,
                ),
            )
        return sales

    def from_holding(needs: Needs) -> Sides:
        sales = sell(needs)
        kept = max((sale for sale, _ in sales.values()), key=lambda sale: sale.units)
        repaid: dict[After, Sequence[Lots]] = {
            after: [
                _lots(seller, kept, sale),
                Lots.new(row.net - needs[after] + max(-row.tax, 0.0)),
            ]
            for after, (sale, row) in sales.items()
        }
        return Sides([_lots(seller, kept)], repaid)

    try:
        out = answer(filled(body, planner), macro, from_holding)
    except PlanError as exc:
        raise refusal(exc) from exc
    sales = sell({o.after: out.amount + o.fee.total for o in out.options})
    warnings = [*desk.today.market.warnings, *desk.no_index]
    if not typed:
        warnings += [w for w in desk.today.warnings if w.startswith(f"{symbol}: ")]
    if any((v or 0.0) < 0 for sale, _ in sales.values() for _, v in sale.pieces):
        warnings.append(LOSS)
    assumptions = [*out.assumptions, TODAY, *([DOLLAR] if seller.currency == "USD" else [])]
    return HoldingMortgageOut(
        **out.model_dump(exclude={"warnings", "assumptions"}),
        symbol=symbol,
        currency=seller.currency,
        held=seller.held.units,
        price=price,
        exempt=seller.terms.exempt,
        sales=[row for _, row in sales.values()],
        warnings=[*warnings, *out.warnings],
        assumptions=assumptions,
    )


class MortgageMixPart(BaseModel):
    """A security of today's portfolio in the sweep."""

    symbol: str
    weight_pct: float = Field(description="Of the securities with a path")
    parts: list[LedgerPathPart] = Field(description="Whose prices it takes, the latest first")


class PortfolioMortgageHistory(MortgageHistoryOut):
    since: date = Field(description="The first day of the portfolio's path")
    mix: list[MortgageMixPart] = Field(description="The largest first")


def _portfolio(
    today: Today, store: Store
) -> tuple[AssetData, date, list[MortgageMixPart], list[str]]:
    """Today's securities as one asset, its first day, its parts and what to say of it."""
    today.need_dollar()
    p = portfolio_of(today.lines, today, saved_stand_ins(store))
    since = stress.since(p)
    if since is None:
        raise LedgerRefusedError("No security of today's portfolio has daily prices")
    paths = tail.paths(p, today.market.price_of, today.market.dollar())
    days, level = tail.restored(p, paths.level, since)
    ones = np.ones(len(days))
    asset = AssetData(
        PORTFOLIO, 1.0, days - EPOCH.toordinal(), level, level, level, level, ones, ones
    )
    value: dict[str, float] = {}  # a symbol held through a fund's basket too is two columns
    for c in p.columns:
        if not c.cash and c.value > 0:
            value[c.name] = value.get(c.name, 0.0) + c.value
    parts = {c.name: [path_part(x) for x in c.parts] for c in p.columns}
    mix = [
        MortgageMixPart(symbol=s, weight_pct=100 * v / sum(value.values()), parts=parts[s])
        for s, v in sorted(value.items(), key=lambda x: -x[1])
    ]
    warnings = [
        CHOSEN,
        *today.warnings,
        *(f"{name}: {why}, so it is left out" for name, _, why in p.excluded),
    ]
    return asset, since, mix, warnings


@router.post("/mortgage-history/job")
def mortgage_history_job(
    body: MortgageSweepRequest,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    planner: Annotated[Planner, Depends(get_planner_settings)],
    jobs: Annotated[Jobs, Depends(get_planner_jobs)],
) -> JobOut:
    """The repayment against today's portfolio, from every start since 2000, in the background
    (``/planner/jobs``). Nothing is written."""
    asset, since, mix, notes = _portfolio(Today(store, universe, service, macro), store)
    notes += [Assumption(a) for a in (RESTORED, ADJUSTED, CPI_LINKED)]
    of, memo = filled(body, planner), MacroMemo(macro)

    def work(tick: Tick) -> PortfolioMortgageHistory:
        try:
            out = run_history(of, asked(of, memo), Account([asset]), memo, tick, notes)
        except PlanError as exc:
            raise refusal(exc) from exc
        return PortfolioMortgageHistory(**dict(out), since=since, mix=mix)

    return job_out(jobs.start(JOB, work))


@router.get("/mortgage-history/jobs/{job_id}")
def mortgage_history_result(
    job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]
) -> PortfolioMortgageHistory:
    """A background sweep's result, or its error."""
    return jobs.result(job_id, PortfolioMortgageHistory)
