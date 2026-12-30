"""``GET /api/ledger/month`` - one month of the real portfolio (DH8, ADR 0298), for the report the
Portfolio page prints: the value before it and at its end, what was put in, what it made and
returned beside a benchmark, the value of each day, each holding at its end with what it made, and
its transactions. Every number is the tabs' own function over the month's days (Performance's
``period``, Decisions' ``way`` and ``contributions``), with nothing after its last day counted; a
month not over ends today. Computed and returned: no Claude tool reads this (CLAUDE.md §10).
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import date, timedelta
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.ledger import (
    LedgerNotFoundError,
    LedgerRefusedError,
    LedgerTransaction,
    Store,
    _out,  # pyright: ignore[reportPrivateUsage]
    symbol_info,
)
from app.api.ledger_allocation import Bars, Macro, Symbols
from app.api.ledger_decisions import LedgerContribution, LedgerWay
from app.api.ledger_performance import (
    DEFAULT_BENCHMARK,
    days_of,
    engine_accounts,
    from_bars,
    israel_today,
    market,
    need_dollar,
)
from app.display import plural
from app.ledger import decisions as dec
from app.ledger import performance as perf
from app.ledger.book import ordered

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerMonthReport(BaseModel):
    currency: Literal["ILS", "USD"]
    start: date = Field(description="The month's first day, or the portfolio's in it")
    end: date = Field(description="Its last, or today")
    over: bool = Field(description="False: the month goes on, and this is up to today")
    way: LedgerWay | None = Field(description="Null: nothing was held or put in by its end")
    profit: float = 0.0
    ret: float | None = Field(default=None, description="Time-weighted, a fraction")
    benchmark: str | None = Field(default=None, description="Its display name")
    benchmark_ret: float | None = None
    days: list[date] = Field(default=[], description="The day before the start, then each day")
    value: list[float] = Field(default=[], description="At each day's end")
    put: list[float] = Field(
        default=[], description="The value before the start and what was put in by each day"
    )
    lines: list[LedgerContribution] = Field(
        default=[], description="What each holding, fund and the cash is worth at the end, and made"
    )
    transactions: list[LedgerTransaction] = Field(default=[], description="The oldest first")
    warnings: list[str] = []


@router.get("/month", response_model=LedgerMonthReport)
def month_report(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    month: Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="'YYYY-MM'")],
    account_id: Annotated[int | None, Query(description="None: every real account")] = None,
    currency: Annotated[Literal["ILS", "USD"], Query()] = "ILS",
    benchmark: Annotated[str, Query(max_length=32, description="'': none")] = DEFAULT_BENCHMARK,
) -> LedgerMonthReport:
    """The month of an account or of every real one."""
    try:
        opens = date.fromisoformat(f"{month}-01")
        last = (opens + timedelta(days=31)).replace(day=1) - timedelta(days=1)
    except (ValueError, OverflowError):  # the year 0, or past 9999
        raise LedgerRefusedError(f"{month} is no month") from None
    today = israel_today()
    if opens > today:
        raise LedgerRefusedError(f"{month} has not come yet")
    end = min(last, today)
    items = engine_accounts(store, store.accounts())
    if account_id is not None and account_id not in items:
        raise LedgerNotFoundError(f"No account {account_id}")
    chosen = perf.accounts_of(items, account_id)
    ids = {a.id for a in chosen}
    # The later ones too, as Performance: a split of after the month is in the prices before it.
    txns = [t for t in store.transactions() if t.account_id in ids]
    out = LedgerMonthReport(currency=currency, start=opens, end=end, over=last < today, way=None)
    days = days_of(txns)
    if not txns or days[1] > end:
        return out
    m = market(store, universe, service, macro, days)
    days = days[: (end - days[0]).days + 1]  # nothing after the month is counted
    x = m.x[: len(days)]
    parts = {a.id: perf.values(a, txns, days, m.price_of, x) for a in chosen}
    whole = perf.together(parts.values(), len(days))
    need_dollar(m, txns, whole, currency)
    value, flow = perf.in_view(whole, x, currency)
    first = perf.first_index(value, flow)
    if first is None:
        return out
    a = max(first, (opens - days[0]).days)
    out.start = days[a]
    out.warnings = [*m.warnings, *dict.fromkeys(whole.warnings)]
    info = symbol_info(universe, benchmark) if benchmark else None
    prices = None if info is None else from_bars(service, info)
    bench = None if prices is None else perf.benchmark_growth(prices, days, x, currency)
    if info is not None and bench is not None:
        out.benchmark = info.display or info.symbol
    elif benchmark:
        out.warnings.append(f"No bars of the benchmark {benchmark}")
    balances = frozenset(
        c.id for c in chosen if perf.by_balances(c, [t for t in txns if t.account_id == c.id])
    )
    of = perf.period("", days, whole, x, currency, bench, a)
    out.profit, out.ret, out.benchmark_ret = of.profit, of.twr, of.benchmark
    out.way = LedgerWay(**asdict(dec.way(whole, balances, txns, days, x, currency, a)))
    # ``days`` start the day before the first transaction, so there is always a day before.
    out.days, out.value = days[a - 1 :], value[a - 1 :].tolist()
    out.put = (value[a - 1] + np.cumsum(np.concatenate([[0.0], flow[a:]]))).tolist()
    out.lines = [
        LedgerContribution(**asdict(line))
        for line in dec.contributions(parts, balances, txns, days, x, currency, a)
    ]
    if not out.over and (ahead := sum(t.day > end for t in txns)):
        out.warnings.append(
            f"{plural(ahead, 'transaction')} typed ahead of today: counted in the value at the top "
            "of the page, not here"
        )
    out.transactions = [_out(t, universe) for t in ordered(txns) if opens <= t.day <= end]
    return out
