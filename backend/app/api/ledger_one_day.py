"""``GET /api/ledger/day`` - one day of the real portfolio (WV6, ADR 0270): what it made, by its
causes, and the rows of the ledger on it. The value, the flows and the day's return are
``/ledger/performance``'s own, so the day says what its square in Day by day says.

Personal, as the ledger (CLAUDE.md §10): no Claude tool reads it.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.ledger import (
    LedgerNotFoundError,
    LedgerRefusedError,
    LedgerTransaction,
    Store,
    _out,  # pyright: ignore[reportPrivateUsage]
)
from app.api.ledger_allocation import Bars, Macro, Symbols, israel_today
from app.api.ledger_performance import days_of, engine_accounts, market
from app.explain import Fact, less, made, total
from app.ledger import decisions as dec
from app.ledger import performance as perf

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerCause(BaseModel):
    kind: Literal["holding", "fund", "cash", "costs", "dollar"] = Field(
        description="cash: what conversions cost and interest; costs: the accounts' fees and "
        "taxes; dollar: its move on everything held in dollars (shekels only)"
    )
    name: str = Field(description="A holding's symbol")
    account_id: int | None = Field(description="A fund's account")
    amount: float = Field(description="In the view's currency; they add up to the day's `made`")
    share: float | None = Field(description="Of the day's return: they add up to `ret`")
    move: float | None = Field(
        description="The holding's own close against the one before it, a fraction, in its "
        "currency; null: no bar of the day"
    )


class LedgerDay(BaseModel):
    day: date
    currency: Literal["ILS", "USD"]
    since: date | None = Field(description="The first row's day; null: no row")
    value: float | None = Field(description="At the day's end; null: nothing was held yet")
    put_in: float = Field(default=0.0, description="Deposits less withdrawals")
    made: float = Field(default=0.0, description="The value's change less what was put in")
    ret: float | None = Field(default=None, description="Time-weighted, a fraction")
    made_of: Fact | None = Field(default=None, description="Where ``made`` comes from")
    ret_of: Fact | None = Field(default=None, description="Where ``ret`` comes from")
    balance: bool = Field(
        default=False, description="A fund's balance typed on it: it can hold months of gain"
    )
    causes: list[LedgerCause] = Field(default=[], description="The largest first")
    transactions: list[LedgerTransaction]
    warnings: list[str] = []


def _move(prices: perf.Prices | None, day: date) -> float | None:
    """The close of ``day`` against the one before it, never a carried one."""
    if prices is None or prices.typed:
        return None
    at = prices.at(day.toordinal())
    if at < 1 or int(prices.days[at]) != day.toordinal() or prices.close[at - 1] <= 0:
        return None
    return float(prices.close[at] / prices.close[at - 1]) - 1.0


def _explained(out: LedgerDay, before: float) -> tuple[Fact, Fact | None]:
    """Where the day's result and its return come from (WV9), of the same numbers they are made of;
    no return: there was nothing to be a percent of."""

    def money(label: str, value: float, source: str, day: date, mark: str | None = None) -> Fact:
        return Fact(
            label=label,
            value=value,
            kind="money",
            currency=out.currency,
            source=source,
            day=day,
            mark=mark,
        )

    closes = "Your ledger, at the last closes by that day"
    typed = "A balance was typed in on this day" if out.balance else None
    now = money("Worth at its end", out.value or 0.0, closes, out.day, typed)
    was = money("Worth the day before", before, closes, out.day - timedelta(days=1))
    moved = money(
        "Money in" if out.put_in > 0 else "Money out",
        out.put_in,
        "Your ledger, at that day's rate",
        out.day,
    )
    result = less("What the day made", now, [was, moved])
    if out.ret is None:
        return result, None
    base = [f for f in (was, moved) if f.value > 0]
    parts = [result, total("What it is a percent of", base)]
    return result, made("The day's return", "percent", parts, kind="percent", currency=None)


@router.get("/day", response_model=LedgerDay)
def one_day(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    day: date,
    account_id: Annotated[int | None, Query(description="None: every real account")] = None,
    currency: Annotated[Literal["ILS", "USD"], Query()] = "ILS",
) -> LedgerDay:
    """What ``day`` made and what moved it, of an account or of every real one."""
    if day > israel_today():
        raise LedgerRefusedError(f"{day} has not come yet")
    items = engine_accounts(store, store.accounts())
    if account_id is not None and account_id not in items:
        raise LedgerNotFoundError(f"No account {account_id}")
    chosen = perf.accounts_of(items, account_id)
    ids = {a.id for a in chosen}
    txns = [t for t in store.transactions() if t.account_id in ids]  # as Performance reads them
    out = LedgerDay(
        day=day,
        currency=currency,
        since=min((t.day for t in txns), default=None),
        value=None,
        transactions=[_out(t, universe) for t in txns if t.day == day],
    )
    days = days_of(txns) if txns else []
    if not days or day < days[0]:
        return out
    if day > days[-1]:  # after midnight in Israel UTC is still on the day before
        days = perf.calendar(days[0], day)
    m = market(store, universe, service, macro, days)
    at = (day - days[0]).days
    days, x = days[: at + 1], m.x[: at + 1]  # nothing after the day is counted
    parts = {a.id: perf.values(a, txns, days, m.price_of, x) for a in chosen}
    whole = perf.together(parts.values(), len(days))
    value, flow = perf.in_view(whole, x, currency)
    if perf.first_index(value, flow) is None:
        return out
    before = float(value[at - 1]) if at > 0 else 0.0
    out.value, out.put_in = float(value[at]), float(flow[at])
    out.made = out.value - before - out.put_in
    base = before + max(out.put_in, 0.0)
    if base > perf.EMPTY:
        out.ret = out.made / base
    out.balance = any(a.anchored and a.day == day for a in whole.anchors)
    out.made_of, out.ret_of = _explained(out, before)
    balances = frozenset(
        a.id for a in chosen if perf.by_balances(a, [t for t in txns if t.account_id == a.id])
    )
    lines = dec.contributions(parts, balances, txns, days, x, currency, at)
    out.causes = [
        LedgerCause(
            kind=c.kind,
            name=c.name,
            account_id=c.account_id,
            amount=c.amount,
            share=c.amount / base if base > perf.EMPTY else None,
            move=_move(m.price_of(c.name), day) if c.kind == "holding" else None,
        )
        for c in dec.causes(lines)
    ]
    out.warnings = [*m.warnings, *dict.fromkeys(whole.warnings)]
    return out
