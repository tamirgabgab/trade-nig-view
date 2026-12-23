"""``/api/ledger/sales`` - every sale of the real portfolio against what its money bought and an
index, and whether gains were sold more readily than losses (RM8, ADR 0238;
``app.ledger.after_sale``).

Computed and returned, nothing more: no Claude tool reads this, and nothing here advises or writes
a trade (CLAUDE.md §10).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import asdict, replace
from datetime import date
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.ledger import LedgerNotFoundError, Store, symbol_info
from app.api.ledger_allocation import (
    Bars,
    Ground,
    Macro,
    Settings,
    Symbols,
    Today,
    indexes,
    israel_day,
    israel_today,
    taxed,
)
from app.api.ledger_decisions import DEFAULT_INDEX
from app.api.ledger_performance import market
from app.ledger import after_sale as aft
from app.ledger import performance as perf
from app.ledger.bought_back import Row

router = APIRouter(prefix="/ledger", tags=["ledger"])

#: A sale: its account, its day and its symbol.
Key = tuple[int, date, str]
Against = Literal["into", "index"]
LEGS: tuple[Against, ...] = get_args(Against)
#: The months after a sale, and what it is set against.
Leg = tuple[int, Against]


class LedgerInto(BaseModel):
    symbol: str
    share: float


class LedgerAfter(BaseModel):
    """What each made since the sale; null: too early, or no price near a day."""

    months: int
    sold: float | None
    into: float | None = Field(description="What its money bought, the rest in cash")
    index: float | None = Field(description="Null also when it is the index that was sold")


class LedgerPastSale(BaseModel):
    day: date
    account_id: int
    symbol: str
    amount: float = Field(description="Before its commission, in the view's currency")
    into: list[LedgerInto] = Field(description="What its money bought; the rest: cash")
    back: bool = Field(description="Most of it bought the same symbol: not in the means")
    fee: float
    tax: float | None = Field(
        description="What it added to its year's estimated tax when it was made (below 0: took "
        "off it); null: a cost is not known, or a Model portfolio, which owes none"
    )
    after: list[LedgerAfter]
    sell_when: str | None = Field(
        description="What the thesis of that day said would make the user sell; null: no thesis"
    )
    as_written: bool | None = Field(description="Sold for that reason; null: not answered")


class LedgerSalesMean(BaseModel):
    """The mean gap; null: too few sales got there."""

    months: int
    against: Against
    n: int = Field(description="The sales that got there")
    windows: int = Field(description="Of them, sales whose months do not overlap")
    mean: float | None
    low: float | None = Field(description="Of the 95% interval")
    high: float | None
    told: bool = Field(description="The interval leaves 0 out")


class LedgerHabit(BaseModel):
    """Gains and losses sold, of the ones held on the days of a sale."""

    december: bool = Field(description="With the sales of December")
    gains: int
    gains_sold: int
    losses: int
    losses_sold: int
    days: int = Field(description="The days that left a choice")
    picked: int = Field(description="The gains sold on them")
    expected: float = Field(description="The gains a random pick would have sold on them")
    chance: float = Field(description="Of a random pick as far from it")
    verdict: Literal["few", "luck", "gains", "losses"]


class LedgerSales(BaseModel):
    index: str | None = Field(default=None, description="Its display name; null: no prices")
    sales: list[LedgerPastSale] = Field(default=[], description="The newest first")
    means: list[LedgerSalesMean] = []
    min_sales: int = Field(default=aft.MIN_SALES, description="From which a mean is given")
    habits: list[LedgerHabit] = []
    warnings: list[str] = []


def _taxes(ground: Ground) -> dict[Key, float | None]:
    """What each sale added to its year's tax, on top of the sales before it: together, the year
    with its sales less the year without them. None: a cost is not known."""
    rows: dict[Key, list[Row]] = defaultdict(list)
    for r in ground.rows:
        rows[r.piece.account_id, r.piece.day, r.piece.symbol].append(r)
    out: dict[Key, float | None] = {}
    before: list[Row] = []
    for key, mine in rows.items():
        base = replace(ground.base, pieces=ground.backs.counted(before).sold)
        known = all(r.exempt or r.taxable is not None for r in mine)
        sold = ground.backs.counted(mine, before).sold
        out[key] = base.added(key[1].year, sold).tax if known else None
        before += mine
    return out


def _means(gaps: Mapping[Leg, Sequence[tuple[date, float]]]) -> list[LedgerSalesMean]:
    out: list[LedgerSalesMean] = []
    for months in aft.HORIZONS:
        for against in LEGS:
            m = aft.mean_of(gaps.get((months, against), ()), months)
            out.append(LedgerSalesMean(months=months, against=against, told=m.told, **asdict(m)))
    return out


def _habits(chosen: Sequence[aft.Choice]) -> list[LedgerHabit]:
    """Every day of a sale, then without December's, whose losses are sold for the tax."""
    out: list[LedgerHabit] = []
    for december in (True, False):
        h = aft.habit(c for c in chosen if december or c.day.month != aft.DECEMBER)
        out.append(LedgerHabit(december=december, **asdict(h)))
    return out


@router.get("/sales", response_model=LedgerSales)
def past_sales(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    account_id: Annotated[int | None, Query(description="None: every real account")] = None,
    currency: Annotated[Literal["ILS", "USD"], Query()] = "ILS",
    index: Annotated[str, Query(min_length=1, max_length=32)] = DEFAULT_INDEX,
) -> LedgerSales:
    """Every sale of the ledger, 1, 3, 6 and 12 months on, and the means over them."""
    today = Today(store, universe, service, macro, israel_today())
    if account_id is not None and account_id not in today.accounts:
        raise LedgerNotFoundError(f"No account {account_id}")
    model = account_id is not None and today.accounts[account_id].model
    every = [t for t in store.transactions() if t.day <= today.day] if model else today.txns
    txns = [t for t in every if account_id in (None, t.account_id)]
    days, m = today.days, today.market
    if model and txns:  # a Model portfolio is not in the real ledger: days of its own, and no tax
        days = perf.calendar(min(t.day for t in txns), today.day)
        m = market(store, universe, service, macro, days)
    info = symbol_info(universe, index.strip().upper())
    if info is None or m.price_of(info.symbol) is None:
        info = None
    out = LedgerSales(index=None if info is None else info.display or info.symbol)
    if info is None:
        out.warnings.append(f"No bars of the index {index}")
    world = aft.World(days, m.x, m.price_of, currency)
    sales = aft.sales(txns, world)
    if not sales:
        return out
    out.warnings += m.warnings
    by_account = {s.account_id: [t for t in txns if t.account_id == s.account_id] for s in sales}
    splits = {a: [t for t in mine if t.kind == "split"] for a, mine in by_account.items()}

    ix, _ = indexes(macro, m, settings.portfolio.tax_base)
    added = {} if model else _taxes(taxed(today, store, settings, ix))
    gaps: dict[Leg, list[tuple[date, float]]] = defaultdict(list)
    theses, said = {} if model else store.theses(), store.answers()
    for s in reversed(sales):
        # Of the index itself, holding the index is no other choice.
        other = None if info is None or info.symbol == s.symbol else info.symbol
        then = aft.after(s, world, other, splits[s.account_id])
        one = world.cash(s.currency, s.day)
        tax = added.get((s.account_id, s.day, s.symbol))
        ils = 1.0 if currency == "ILS" else world.cash("ILS", s.day)
        share: dict[str, float] = defaultdict(float)
        for i in s.into:
            share[i.symbol] += i.share
        out.sales.append(
            LedgerPastSale(
                day=s.day,
                account_id=s.account_id,
                symbol=s.symbol,
                amount=s.amount * one,
                into=[LedgerInto(symbol=k, share=v) for k, v in share.items()],
                back=s.back,
                fee=s.fee * one,
                tax=None if tax is None else tax * ils,
                after=[LedgerAfter(**asdict(a)) for a in then],
                sell_when=next(
                    (
                        v.sell_when
                        for v in reversed(theses.get(s.symbol, []))
                        if israel_day(v.written) <= s.day
                    ),
                    None,
                ),
                as_written=said.get((s.account_id, s.day, s.symbol, "sell"), ("", None))[1],
            )
        )
        for a in then:
            if s.back or a.sold is None:
                continue
            for against, made in zip(LEGS, (a.into, a.index), strict=True):
                if made is not None:
                    gaps[a.months, against].append((s.day, made - a.sold))
    out.means = _means(gaps)
    if world.missing:
        names = ", ".join(sorted(world.missing))
        out.warnings.append(f"No close near a day of a comparison: {names}")
    out.habits = _habits([c for mine in by_account.values() for c in aft.choices(mine, world)])
    return out
