"""``GET /api/ledger/overview`` - the real portfolio's face (QW4, ADR 0252): the value today, the
last session's change, the gain since the start (Performance's) and the gain on what is held, of
every real account together and of each one; and each holding's price, change, value, weight and
gain.

Personal, as the ledger (CLAUDE.md §10): no Claude tool reads it.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_universe
from app.api.ledger import LedgerRefusedError, Store
from app.api.ledger_performance import days_of, engine_accounts, market
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.ledger import book
from app.ledger import day as last
from app.ledger import performance as perf
from app.ledger.book import Currency
from app.macro.service import MacroService

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerDayChange(BaseModel):
    """The last session's change, in shekels."""

    amount: float
    base: float = Field(description="What was there before, and came in; 0: nothing")
    prices: float = Field(description="What the prices made")
    dollar: float = Field(description="What the dollar's move made")


class LedgerHeadline(BaseModel):
    """In shekels; the percents are percent."""

    value: float
    day: LedgerDayChange
    closes_from: date | None = Field(description="The oldest last close counted; null: none")
    closes_to: date | None = Field(description="And the newest")
    still: list[str] = Field(
        description="Held with no session to count, or a fund with no basket: not in `day`"
    )
    start: date | None = Field(description="The first day with money in; null: none yet")
    profit: float = Field(description="Since the start, as Performance has it")
    twr_pct: float | None = Field(description="Its time-weighted return")
    gain: float = Field(description="On what is held: the value less the cost")
    gain_pct: float | None = Field(description="Percent of the cost")
    no_gain: list[str] = Field(description="Held with no price or no shekel cost: not in `gain`")


class LedgerHoldingNow(BaseModel):
    account_id: int
    symbol: str
    price: float | None = Field(description="The last close, in its currency; null: at its cost")
    currency: Currency
    value: float = Field(description="In shekels")
    weight_pct: float | None = Field(
        description="Of every real account together, cash and funds included; null: a Model's"
    )
    day: LedgerDayChange | None = Field(description="Null: no session to count")
    gain: float | None = Field(description="In shekels; null: no price, or no shekel cost")
    gain_pct: float | None


class LedgerOverview(BaseModel):
    total: LedgerHeadline = Field(description="Every real account (a Model is never in it)")
    accounts: dict[int, LedgerHeadline] = Field(
        description="But a Model portfolio's in dollars while no dollar rate is known"
    )
    holdings: list[LedgerHoldingNow]


def _change(moves: Sequence[last.Move], of: Sequence[last.Move]) -> LedgerDayChange:
    """What ``moves`` made together, and what ``of`` had."""
    prices, dollar = sum(m.prices for m in moves), sum(m.dollar for m in moves)
    return LedgerDayChange(
        amount=prices + dollar,
        base=last.base(sum(m.before for m in of), sum(m.flow for m in of)),
        prices=prices,
        dollar=dollar,
    )


@router.get("/overview", response_model=LedgerOverview)
def overview(
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
) -> LedgerOverview:
    """The page's headline and Holdings' numbers of today, at the last closes."""
    items = store.accounts()
    accounts = engine_accounts(store, items)
    names = {a.id: a.name for a in items}
    txns = [t for t in store.transactions() if t.account_id in accounts]
    days = days_of(txns) if txns else [datetime.now(UTC).date()]
    m = market(store, universe, service, macro, days)
    x = m.x
    values = {a.id: perf.values(a, txns, days, m.price_of, x) for a in accounts.values()}
    held = book.run(txns, m.rate).holdings
    if not m.known:  # a dollar at one shekel would be nonsense
        abroad = {a for a, v in values.items() if v.usd.any() or v.flow_usd.any()} | {
            a
            for (a, s), h in held.items()
            if (p := m.price_of(s)) is not None and p.currency != h.currency
        }
        if any(not accounts[a].model for a in abroad):
            raise LedgerRefusedError("No Bank of Israel dollar rate: the value in shekels needs it")
        # A Model's dollars are in no total: it alone is left out.
        accounts = {k: a for k, a in accounts.items() if k not in abroad}
        held = {k: h for k, h in held.items() if k[0] in accounts}
    dollar = m.dollar()
    traded = {s for _, s in held} | {
        s for a in accounts.values() if a.basket is not None for s, _ in a.basket.members
    }
    by = last.newest((m.price_of(s) for s in traded), days[-1])
    moves = {
        a.id: last.moves(a, values[a.id], days, m.price_of, x, dollar, by)
        for a in accounts.values()
    }
    whole = sum(o.value for a in perf.accounts_of(accounts, None) for o in moves[a.id])
    rows: list[LedgerHoldingNow] = []
    for (account_id, symbol), h in sorted(held.items()):
        own = next((o for o in moves[account_id] if o.symbol == symbol), None)
        if own is None:
            continue
        v, prices, cost = values[account_id].holdings[symbol], m.price_of(symbol), h.cost_ils
        priced = prices is not None and prices.at(days[-1].toordinal()) >= 0
        gain = own.value - cost if priced and cost is not None else None
        rows.append(
            LedgerHoldingNow(
                account_id=account_id,
                symbol=symbol,
                price=float((v.ils if h.currency == "ILS" else v.usd)[-1]) / h.units
                if priced
                else None,
                currency=h.currency,
                value=own.value,
                weight_pct=None
                if accounts[account_id].model or whole <= perf.EMPTY
                else 100.0 * own.value / whole,
                day=None if own.day is None else _change([own], [own]),
                gain=gain,
                gain_pct=100.0 * gain / cost if gain is not None and cost else None,
            )
        )

    def headline(account_id: int | None) -> LedgerHeadline:
        chosen = perf.accounts_of(accounts, account_id)
        mine = [o for a in chosen for o in moves[a.id]]
        parts = perf.together((values[a.id] for a in chosen), len(days))
        first = perf.first_index(*perf.in_view(parts, x, "ILS"))
        since = None if first is None else perf.period("", days, parts, x, "ILS", None, first)
        lines = [r for r in rows if r.account_id in {a.id for a in chosen}]
        cost = sum(r.value - r.gain for r in lines if r.gain is not None)
        gain = sum(r.gain for r in lines if r.gain is not None)
        closes = [o.day for o in mine if o.day is not None]
        funds = [
            names[a.id]
            for a in chosen
            if a.basket is None
            and perf.by_balances(a, [t for t in txns if t.account_id == a.id])
            and moves[a.id][-1].value > perf.EMPTY
        ]
        return LedgerHeadline(
            value=sum(o.value for o in mine),
            day=_change(mine, [o for o in mine if o.symbol is None]),
            closes_from=min(closes, default=None),
            closes_to=max(closes, default=None),
            still=[r.symbol for r in lines if r.day is None] + funds,
            start=None if since is None else since.start,
            profit=0.0 if since is None else since.profit,
            twr_pct=None if since is None else 100.0 * since.twr,
            gain=gain,
            gain_pct=100.0 * gain / cost if cost > perf.EMPTY else None,
            no_gain=[r.symbol for r in lines if r.gain is None],
        )

    return LedgerOverview(
        total=headline(None),
        accounts={a: headline(a) for a in accounts},
        holdings=rows,
    )
