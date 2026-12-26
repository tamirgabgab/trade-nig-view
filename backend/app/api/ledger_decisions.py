"""``/api/ledger/decisions`` - did the decisions add value (RM7, ADR 0234): what made the period's
profit, the same money in an index and in the portfolio left untouched, both after tax, and how
much of the gap can be told from luck (``app.ledger.decisions``).

Computed and returned, nothing more: no Claude tool reads this, and nothing here advises or writes
a trade (CLAUDE.md §10).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, replace
from datetime import date
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store, symbol_info
from app.api.ledger_allocation import (
    Bars,
    Macro,
    Settings,
    Symbols,
    account_terms,
    israel_today,
    not_modelled,
)
from app.api.ledger_performance import (
    Market,
    days_of,
    engine_accounts,
    from_bars,
    market,
    need_dollar,
)
from app.api.ledger_sale import Desk, no_cost
from app.data.issuers import Issuer, issuer_of
from app.ledger import decisions as dec
from app.ledger import performance as perf
from app.ledger import tax
from app.ledger.book import Txn
from app.ledger.bought_back import Row
from app.models.symbols import SymbolInfo

router = APIRouter(prefix="/ledger", tags=["ledger"])

DEFAULT_INDEX = "SPY"
PERIODS = {"all": "Since start", "ytd": "Year to date", "year": "1 year"}


class LedgerContribution(BaseModel):
    kind: Literal["holding", "fund", "cash", "costs"] = Field(
        description="cash: the dollar's move on it, what conversions cost and interest; costs: "
        "the accounts' fees and taxes"
    )
    name: str = Field(description="A holding's symbol")
    account_id: int | None = Field(description="A fund's account")
    value: float = Field(description="At the end")
    total: float = Field(description="They add up to the profit")
    price: float | None = Field(description="Of it, the price's move; shekels only")
    dollar: float | None = Field(description="Of it, the dollar's move; shekels only")
    dividends: float = Field(description="Of it, dividends after their tax")
    fees: float = Field(description="Of it, the commissions, below 0")


class LedgerWay(BaseModel):
    """From the money put in to the value, by cause, in the view's currency (WV5): ``start`` and
    the steps up to ``tax`` add up to ``value``."""

    start: float = Field(description="The value before the period")
    put_in: float = Field(description="Deposits less withdrawals")
    prices: float = Field(description="In dollars, with the exchange rate's move")
    dollar: float | None = Field(description="The dollar's move; shekels only")
    dividends: float = Field(description="Before their tax")
    interest: float = Field(description="Before its tax")
    fees: float = Field(
        description="Commissions, the conversions' loss against the official rate, account fees"
    )
    tax: float = Field(description="Paid: withheld from dividends and interest, and the tax rows")
    value: float
    sale_tax: float | None = Field(
        default=None,
        description="Of selling everything today, below 0 (0: none, or the losses save some); "
        "null: an account alone, or no dollar rate",
    )
    sale_fees: float | None = Field(default=None, description="That sale's commissions, below 0")


class LedgerSame(BaseModel):
    """The same money elsewhere, in the view's currency."""

    mine: float
    theirs: float
    ahead: float
    per_one: float | None = Field(description="Held for each one of it there")
    yearly: float | None = Field(description="Direct alpha; null: a year or less, or no root")
    ran_out: date | None = Field(
        description="More had been taken out (withdrawals, fees) than there was"
    )


class LedgerAfterTax(BaseModel):
    """Both sides sold today with no commission, less the tax of every sale up to it."""

    mine: float
    theirs: float
    ahead: float
    my_tax: float = Field(description="Estimated, every year's; what the ledger paid is added back")
    their_tax: float


class LedgerEvidence(BaseModel):
    """A yearly gap of time-weighted returns; null numbers: under 12 full months."""

    months: int
    gap: float | None
    low: float | None = Field(description="Of the 95% interval")
    high: float | None
    tracking: float | None = Field(description="The gap's yearly standard deviation")
    years: float | None = Field(description="At which the gap would be twice its error")
    told: bool = Field(description="The interval leaves 0 out")


class LedgerDecisionYear(BaseModel):
    year: int
    mine: float = Field(description="Time-weighted")
    index: float | None = Field(description="Its own, its dividends taxed as the accounts' are")
    ahead_index: float | None
    ahead_untouched: float | None = Field(description="Null: nothing held when it began")


class LedgerDecisions(BaseModel):
    index: str | None = Field(default=None, description="The index's display name; null: no prices")
    has_funds: bool = Field(description="An account valued by its balances is among them")
    profit: float = 0.0
    contributions: list[LedgerContribution] = []
    way: LedgerWay | None = Field(default=None, description="Null: nothing yet")
    days: list[date] = Field(default=[], description="The period's")
    ahead_index: list[float] = Field(default=[], description="Each day; empty: not known")
    ahead_untouched: list[float] = []
    to_index: LedgerSame | None = None
    to_untouched: LedgerSame | None = Field(
        default=None,
        description="The accounts of securities alone; null: nothing held before the period",
    )
    after_tax: LedgerAfterTax | None = Field(
        default=None, description="Every real account since the start only"
    )
    evidence_index: LedgerEvidence | None = Field(default=None, description="Over the period")
    evidence_untouched: LedgerEvidence = Field(description="Over the months of all the years")
    years: list[LedgerDecisionYear] = []
    not_modelled: list[str] = Field(default=[], description="Of the tax")
    warnings: list[str] = []


def _same(s: dec.Same | None) -> LedgerSame | None:
    return s and LedgerSame(
        mine=s.mine,
        theirs=s.theirs,
        ahead=s.ahead,
        per_one=s.per_one,
        yearly=s.yearly,
        ran_out=s.ran_out,
    )


def _evidence(e: dec.Evidence) -> LedgerEvidence:
    return LedgerEvidence(**asdict(e), told=e.told)


def _grown(returns: np.ndarray) -> float:
    return float(np.nanprod(1.0 + returns)) - 1.0


@dataclass(frozen=True)
class _Index:
    info: SymbolInfo
    prices: perf.Prices
    #: Of its dividends, for the money of the taxed accounts.
    tax: float

    @property
    def name(self) -> str:
        return self.info.display or self.info.symbol


@dataclass(frozen=True)
class _Side:
    """Accounts together, in the view's currency."""

    values: perf.Values
    value: np.ndarray
    flow: np.ndarray

    def pool(self, growth: np.ndarray, a: int) -> dec.Pool:
        return dec.Pool(float(self.value[a - 1]) if a > 0 else 0.0, self.flow, growth)


class _Compared:
    """The accounts ``chosen`` day by day, beside the same money elsewhere."""

    def __init__(
        self,
        chosen: Sequence[perf.Account],
        txns: Sequence[Txn],
        m: Market,
        currency: perf.View,
        balances: frozenset[int],
        taxes: dict[int, float | None],
        index: _Index | None,
    ) -> None:
        self.chosen, self.txns, self.m = chosen, txns, m
        self.currency: perf.View = currency
        self.balances, self.taxes, self.index = balances, taxes, index
        self.days = days_of(txns)
        self.parts = {a.id: perf.values(a, txns, self.days, m.price_of, m.x) for a in chosen}
        self.whole = self.side(self.parts)
        need_dollar(m, txns, self.whole.values, currency)
        self.traded = self.side(i for i in self.parts if i not in balances)
        self.taxed = self.side(i for i in self.parts if taxes[i] is not None)
        self.untaxed = self.side(i for i in self.parts if taxes[i] is None)
        self.pools: list[tuple[_Side, np.ndarray]] = []
        if index is not None:
            for s, tax_on in ((self.taxed, index.tax), (self.untaxed, 0.0)):
                net = dec.after_dividend_tax(index.prices, tax_on)
                self.pools.append((s, perf.benchmark_growth(net, self.days, m.x, currency)))

    def side(self, ids: Iterable[int]) -> _Side:
        v = perf.together((self.parts[i] for i in ids), len(self.days))
        return _Side(v, *perf.in_view(v, self.m.x, self.currency))

    def to_index(self, a: int, end: int) -> dec.Same | None:
        if not self.pools:
            return None
        pools = [s.pool(growth, a) for s, growth in self.pools]
        return dec.same_money(self.days, float(self.whole.value[end]), pools, a, end)

    def index_return(self, a: int, end: int) -> float:
        """The index's own return, as the taxed accounts' money had it when there are any; the
        first money ever put in buys it at that day's close (``days`` start the day before)."""
        growth = self.pools[0 if self.taxed.flow.any() else 1][1]
        return float(growth[end] / growth[max(a - 1, 1)]) - 1.0

    def to_untouched(self, a: int, end: int) -> dec.Same | None:
        """The accounts of securities alone: the funds are the same on both sides."""
        pool = dec.untouched(
            [c for c in self.chosen if c.id not in self.balances],
            self.txns,
            self.parts,
            self.days,
            self.m.price_of,
            self.m.x,
            self.currency,
            a,
            end,
            {i: rate or 0.0 for i, rate in self.taxes.items()},
        )
        if pool is None:
            return None
        return dec.same_money(self.days, float(self.traded.value[end]), [pool], a, end)

    def years(self, first: int) -> tuple[list[LedgerDecisionYear], dec.Evidence]:
        """Every calendar year from the index ``first``, and the evidence of the months of all of
        them against the portfolio each year left untouched."""
        days, last = self.days, len(self.days) - 1
        mine = dec.invested_returns(self.whole.value, self.whole.flow)
        traded = dec.invested_returns(self.traded.value, self.traded.flow)
        months: list[tuple[float, float]] = []
        out: list[LedgerDecisionYear] = []
        for year in range(days[first].year, days[last].year + 1):
            a = max(first, (date(year, 1, 1) - days[0]).days)
            end = min(last, (date(year, 12, 31) - days[0]).days)
            i, u = self.to_index(a, end), self.to_untouched(a, end)
            if u is not None:
                months += dec.monthly(days, a, traded[a : end + 1], u.returns)
            out.append(
                LedgerDecisionYear(
                    year=year,
                    mine=_grown(mine[a : end + 1]),
                    index=None if i is None else self.index_return(a, end),
                    ahead_index=None if i is None else i.ahead,
                    ahead_untouched=None if u is None else u.ahead,
                )
            )
        return out, dec.evidence(months)

    def notes(self, index: str, *, compared: bool) -> list[str]:
        """What the index could not do."""
        if self.index is None:
            return [f"No bars of the index {index}"]
        name, prices = self.index.name, self.index.prices
        if not compared:
            since = date.fromordinal(int(prices.days[0]))
            return [f"{name}: no price before {since}, so it has no line"]
        if self.index.tax > 0 and not dec.dividend_yields(prices).any():
            return [f"{name}: its bars tell no dividend apart, so none is taxed"]
        return []


@router.get("/decisions", response_model=LedgerDecisions)
def decisions(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    account_id: Annotated[int | None, Query(description="None: every real account")] = None,
    currency: Annotated[Literal["ILS", "USD"], Query()] = "ILS",
    index: Annotated[str, Query(min_length=1, max_length=32)] = DEFAULT_INDEX,
    dividend_tax: Annotated[
        bool, Query(description="The index's dividends pay Settings > Planner's rate")
    ] = True,
    funds: Annotated[
        bool, Query(description="With the accounts valued by their balances (every account)")
    ] = True,
    period: Annotated[Literal["all", "ytd", "year"], Query()] = "all",
    start: Annotated[date | None, Query(description="In place of the period")] = None,
) -> LedgerDecisions:
    """The period's profit by what made it, and the same money elsewhere: in the index (the taxed
    accounts' with its dividends taxed), and in the portfolio as it was the day before the period;
    then every calendar year."""
    rows = store.accounts()  # once: an account deleted meanwhile is in all of it, or in none
    items = engine_accounts(store, rows)
    if account_id is not None and account_id not in items:
        raise LedgerNotFoundError(f"No account {account_id}")
    chosen = perf.accounts_of(items, account_id)
    ids = {a.id for a in chosen}
    # A row typed ahead has not been decided yet.
    txns = [t for t in store.transactions() if t.account_id in ids and t.day <= israel_today()]
    balances = frozenset(
        a.id for a in chosen if perf.by_balances(a, [t for t in txns if t.account_id == a.id])
    )
    if account_id is None and not funds:
        chosen = [a for a in chosen if a.id not in balances]
        txns = [t for t in txns if t.account_id not in balances]
    out = LedgerDecisions(has_funds=bool(balances), evidence_untouched=_evidence(dec.evidence([])))
    if not txns:
        return out
    m = market(store, universe, service, macro, days_of(txns))
    rate = settings.planner.dividend_tax_pct / 100
    terms = account_terms(store, rows)
    info = symbol_info(universe, index.strip().upper())
    prices = None if info is None else from_bars(service, info)
    c = _Compared(
        chosen,
        txns,
        m,
        currency,
        balances,
        {i: None if i in balances or terms[i].exempt else rate for i in ids},
        None
        if info is None or prices is None
        else _Index(info, prices, rate if dividend_tax else 0.0),
    )
    days, whole, last = c.days, c.whole, len(c.days) - 1
    first = perf.first_index(whole.value, whole.flow)
    if first is None:
        return out
    a = perf.starts(days, first).get(PERIODS[period], first)
    if start is not None:
        if start > days[last]:
            raise LedgerRefusedError(f"The period starts after the last day, {days[last]}")
        a = max(first, (start - days[0]).days)
    i, u = c.to_index(a, last), c.to_untouched(a, last)
    # Every real account's, as the rest of the page: with no row typed ahead.
    desk = (
        Desk(store, universe, service, macro, settings, israel_today())
        if account_id is None
        else None
    )
    out.way, notes = _way(c, a, desk)
    out.warnings = [
        *m.warnings,
        *dict.fromkeys(whole.values.warnings),
        *c.notes(index, compared=i is not None),
        *notes,
    ]
    out.days = days[a:]
    out.profit = perf.period("", days, whole.values, m.x, currency, None, a).profit
    out.contributions = [
        LedgerContribution(**asdict(line))
        for line in dec.contributions(c.parts, balances, txns, days, m.x, currency, a)
    ]
    out.years, evidence = c.years(first)
    out.evidence_untouched = _evidence(evidence)
    out.to_index, out.to_untouched = _same(i), _same(u)
    if u is not None:
        out.ahead_untouched = (c.traded.value[a:] - u.path).tolist()
    out.index = None if c.index is None else c.index.name
    if c.index is None or i is None:
        return out
    out.ahead_index = (whole.value[a:] - i.path).tolist()
    mine = dec.invested_returns(whole.value, whole.flow)[a:]
    out.evidence_index = _evidence(dec.evidence(dec.monthly(days, a, mine, i.returns)))
    if desk is not None and a == first:
        issuer = issuer_of(c.index.info, universe.resolve)
        out.after_tax, notes = _after_tax(desk, c, c.index, issuer)
        out.warnings += [n for n in notes if n not in out.warnings]
        out.not_modelled = not_modelled(desk.base)
    return out


def _way(c: _Compared, a: int, desk: Desk | None) -> tuple[LedgerWay, list[str]]:
    """The way to the value from the index ``a``, and past it to what selling everything today
    would leave: ``/if-sold``'s own tax and commissions."""
    way = LedgerWay(
        **asdict(dec.way(c.whole.values, c.balances, c.txns, c.days, c.m.x, c.currency, a))
    )
    # A portfolio in shekels alone needs no rate.
    if desk is None or desk.lacks_dollars():
        return way, []
    sales, owed = desk.sell_all()
    view = 1.0 if c.currency == "ILS" else 1.0 / float(c.m.x[-1])
    way.sale_tax = -max(owed, 0.0) * view
    way.sale_fees = -sum(sale.fee_ils for _, sale in sales.values()) * view
    return way, desk.sale_notes(sales)


def _after_tax(
    desk: Desk, c: _Compared, index: _Index, issuer: Issuer
) -> tuple[LedgerAfterTax | None, list[str]]:
    """Every real account since the start and the same money in the index, both sold today."""
    m, days = c.m, c.days
    if not m.known:
        return None, ["After tax: not computed without the dollar's rate"]
    base, day, ix = desk.base, desk.day, desk.indexes
    pieces: list[Row] = []
    partly: set[str] = set()
    for key, seller in desk.sellers.items():
        price, held = desk.lines[key].price, seller.held
        if price is None:
            continue
        cut = tax.sold_pieces(held, held.units, held.units * price, 0.0, day, ix)
        if not seller.terms.exempt and any(v is None for _, v in cut):
            partly.add(key[1])
        # An exempt account's pay nothing, but they are sold too: they replace no loss.
        pieces += [desk.ground.row(p, v, exempt=seller.terms.exempt) for p, v in cut]
    # What an account valued by its balances received is not in ``my_tax``, as the tax rows it has
    # are not in ``paid``: its balances are after them.
    mine_only = replace(
        base,
        dividends=[d for d in base.dividends if c.taxes[d.account_id] is not None],
        interest=[i for i in base.interest if c.taxes[i.account_id] is not None],
    )
    my_tax = dec.owed(mine_only, day, desk.ground.counted(pieces).sold)
    paid = sum(
        (t.amount or 0.0) * (1.0 if t.currency == "ILS" else ix.rate(t.day) or 0.0)
        for t in c.txns
        if t.kind == "tax" and c.taxes[t.account_id] is not None
    )
    # Its dividends pay their tax whatever the switch says: this is after tax.
    flow, free = (perf.in_view(s.values, m.x, "ILS")[1] for s in (c.taxed, c.untaxed))
    rows = dec.purchases(flow, index.prices, days, m.x, index.info.symbol, base.dividend_rate)
    gross = perf.benchmark_growth(index.prices, days, m.x, "ILS")
    kept = dec.same_money(days, 0.0, [dec.Pool(0.0, free, gross)], 0, len(days) - 1)
    if rows is None or kept is None:
        return None, [f"After tax: not computed, as withdrawals took more than {index.name} had"]
    price = float(index.prices.close[-1])
    worth, their_tax = dec.index_sold(rows, price, issuer, base, ix, day)
    held_ils = float(perf.in_view(c.whole.values, m.x, "ILS")[0][-1])
    mine = held_ils + paid - my_tax
    theirs = worth + kept.theirs - their_tax
    view = 1.0 if c.currency == "ILS" else 1.0 / float(m.x[-1])
    got = LedgerAfterTax(
        mine=mine * view,
        theirs=theirs * view,
        ahead=(mine - theirs) * view,
        my_tax=my_tax * view,
        their_tax=their_tax * view,
    )
    return got, [*desk.no_index, *no_cost(partly)]
