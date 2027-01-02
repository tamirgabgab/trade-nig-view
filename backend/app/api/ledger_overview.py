"""``GET /api/ledger/overview`` - the real portfolio's face (QW4, ADR 0253): the value today, the
last session's change, the gain since the start (Performance's) and the gain on what is held, of
every real account together and of each one; and each holding's price, change, value, weight and
gain.

Personal, as the ledger (CLAUDE.md §10): no Claude tool reads it.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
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
    warnings: list[str] = Field(
        description="What these numbers stand on: a price carried, a holding at its cost (DP1)"
    )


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


class Face:
    """The accounts today and what their numbers were computed from: the overview's, and those
    ``/explain`` takes apart (WV8)."""

    def __init__(
        self,
        store: Store,
        universe: Universe,
        service: BarService,
        macro: MacroService,
        *,
        model: bool = False,
    ) -> None:
        """The real accounts, or the Models."""
        items = store.accounts()
        accounts = {k: a for k, a in engine_accounts(store, items).items() if a.model == model}
        self.names = {a.id: a.name for a in items}
        every = store.transactions()
        self.txns = [t for t in every if t.account_id in accounts]
        # A Model's row typed ahead does not take the real accounts' days with it (ADR 0274).
        self.days = days = days_of(every if model else self.txns)
        self.market = m = market(store, universe, service, macro, days)
        self.x = m.x
        self.values = {
            a.id: perf.values(a, self.txns, days, m.price_of, m.x) for a in accounts.values()
        }
        held = book.run(self.txns, m.rate).holdings
        if not m.known:  # a dollar at one shekel would be nonsense
            abroad = {a for a, v in self.values.items() if v.usd.any() or v.flow_usd.any()} | {
                a
                for (a, s), h in held.items()
                if (p := m.price_of(s)) is not None and p.currency != h.currency
            }
            if abroad and not model:
                raise LedgerRefusedError(
                    "No Bank of Israel dollar rate: the value in shekels needs it"
                )
            # A Model's dollars are in no total: it alone is left out.
            accounts = {k: a for k, a in accounts.items() if k not in abroad}
            held = {k: h for k, h in held.items() if k[0] in accounts}
        self.accounts, self.held = accounts, held
        dollar = m.dollar()
        traded = {s for _, s in held} | {
            s for a in accounts.values() if a.basket is not None for s, _ in a.basket.members
        }
        by = last.newest((m.price_of(s) for s in traded), days[-1])
        self.moves = {
            a.id: last.moves(a, self.values[a.id], days, m.price_of, m.x, dollar, by)
            for a in accounts.values()
        }
        #: Every real account together.
        self.whole = sum(o.value for a in self.chosen(None) for o in self.moves[a.id])
        self.rows = [r for key, h in sorted(held.items()) if (r := self._row(key, h)) is not None]

    def chosen(self, account_id: int | None) -> list[perf.Account]:
        return perf.accounts_of(self.accounts, account_id)

    def fund(self, a: perf.Account) -> bool:
        return perf.by_balances(a, [t for t in self.txns if t.account_id == a.id])

    def _row(self, key: tuple[int, str], h: book.Holding) -> LedgerHoldingNow | None:
        account_id, symbol = key
        own = next((o for o in self.moves[account_id] if o.symbol == symbol), None)
        if own is None:
            return None
        v, cost = self.values[account_id].holdings[symbol], h.cost_ils
        prices = self.market.price_of(symbol)
        priced = prices is not None and prices.at(self.days[-1].toordinal()) >= 0
        gain = own.value - cost if priced and cost is not None else None
        return LedgerHoldingNow(
            account_id=account_id,
            symbol=symbol,
            price=float((v.ils if h.currency == "ILS" else v.usd)[-1]) / h.units
            if priced
            else None,
            currency=h.currency,
            value=own.value,
            weight_pct=None
            if self.accounts[account_id].model or self.whole <= perf.EMPTY
            else 100.0 * own.value / self.whole,
            day=None if own.day is None else _change([own], [own]),
            gain=gain,
            gain_pct=100.0 * gain / cost if gain is not None and cost else None,
        )

    def headline(self, account_id: int | None) -> LedgerHeadline:
        chosen = self.chosen(account_id)
        mine = [o for a in chosen for o in self.moves[a.id]]
        parts = perf.together((self.values[a.id] for a in chosen), len(self.days))
        first = perf.first_index(*perf.in_view(parts, self.x, "ILS"))
        since = (
            None if first is None else perf.period("", self.days, parts, self.x, "ILS", None, first)
        )
        lines = [r for r in self.rows if r.account_id in {a.id for a in chosen}]
        cost = sum(r.value - r.gain for r in lines if r.gain is not None)
        gain = sum(r.gain for r in lines if r.gain is not None)
        closes = [o.day for o in mine if o.day is not None]
        funds = [
            self.names[a.id]
            for a in chosen
            if a.basket is None and self.fund(a) and self.moves[a.id][-1].value > perf.EMPTY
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
            warnings=list(
                dict.fromkeys(
                    [
                        *self.market.warnings,
                        *(w for a in chosen for w in self.values[a.id].warnings),
                    ]
                )
            ),
        )


@router.get("/overview", response_model=LedgerOverview)
def overview(
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
) -> LedgerOverview:
    """The page's headline and Holdings' numbers of today, at the last closes."""
    face = Face(store, universe, service, macro)
    faces = [face, Face(store, universe, service, macro, model=True)]
    return LedgerOverview(
        total=face.headline(None),
        accounts={a: f.headline(a) for f in faces for a in f.accounts},
        holdings=[r for f in faces for r in f.rows],
    )
