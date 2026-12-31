"""``/api/ledger/repay-mortgage``: ``/planner/mortgage`` with the money taken out of a real holding
(MG2, ADR 0301): the units that leave the repayment and its fee after the sale's fee and tax,
against the same units kept.

Computed and returned, nothing more: nothing is sold, written or sent (CLAUDE.md §10). Personal, as
the ledger, and in no Claude tool.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_planner_settings
from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols
from app.api.ledger_sale import Desk, taxed_whole
from app.api.mortgage import MortgageOut, MortgageRequest, Needs, Sides, answer, refusal
from app.api.planner import filled
from app.display import fmt
from app.ledger.book import Currency
from app.ledger.sale import Sale, Seller
from app.ledger.tax import shekels
from app.models.settings import Planner
from app.planner.market import PlanError
from app.planner.prepay import After, Lots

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
    sales: dict[After, tuple[Sale, HoldingSaleOut]] = {}

    def from_holding(needs: Needs) -> Sides:
        cash: dict[After, float] = {}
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
            cash[after] = owed.net - need + max(-owed.tax, 0.0)
        kept = max((sale for sale, _ in sales.values()), key=lambda sale: sale.units)
        repaid: dict[After, Sequence[Lots]] = {
            after: [_lots(seller, kept, sale), Lots.new(cash[after])]
            for after, (sale, _) in sales.items()
        }
        return Sides([_lots(seller, kept)], repaid)

    try:
        out = answer(filled(body, planner), macro, from_holding)
    except PlanError as exc:
        raise refusal(exc) from exc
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
