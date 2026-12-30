"""``/api/ledger`` - the real portfolio's value and returns (XY13, ADR 0191): the daily value of an
account or of every real one, the time- and money-weighted returns by period against a benchmark,
what the prices and the dollar's move made, a fund's basket and the prices the user types for a
symbol with no bars (``app.ledger.performance``).

Personal, as the ledger (CLAUDE.md §10): Claude reads them only with XY16's switch on.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from http import HTTPStatus
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_bar_service, get_macro_service, get_universe
from app.api.ledger import (
    LedgerNotFoundError,
    LedgerRefusedError,
    Store,
    file_bytes,
    symbol_info,
)
from app.data.bar_service import BarService
from app.data.synthetic import is_placeholder
from app.data.universe import Universe
from app.errors import DataUnavailableError
from app.ledger import falls, price_file
from app.ledger import performance as perf
from app.ledger.book import TRADES, Currency, LedgerError, Txn
from app.ledger.csv_import import MAX_ROWS
from app.macro.service import MacroService
from app.models.bars import ts_to_date
from app.models.symbols import SymbolInfo
from app.models.synthetic import is_pair
from app.planner.data import FxSeries, official_usd_ils, rate_on
from app.planner.deposits import EPOCH, day_number
from app.storage.ledger import AccountRow, BasketRow, LedgerStore

router = APIRouter(prefix="/ledger", tags=["ledger"])

#: The accounts a basket may describe: the funds of balances and a Model portfolio (answer 4).
BASKET_KINDS = frozenset(
    {"study_fund", "provident_fund", "investment_provident_fund", "pension", "model"}
)
DEFAULT_BENCHMARK = "^SP500TR"
#: Weights that sum to 100 within this are taken as 100.
WEIGHT_TOLERANCE = 0.01
SECONDS_PER_DAY = 86_400


class LedgerBasketMember(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    weight: float = Field(gt=0, le=100, description="Percent of the basket")


class LedgerBasket(BaseModel):
    """What a fund's value follows between its balances (all in percent)."""

    model_config = ConfigDict(extra="forbid")

    members: list[LedgerBasketMember] = Field(min_length=1, max_length=20)
    cash: float = Field(default=0.0, ge=0, le=100, description="Percent in cash (no return)")
    fee_balance: float = Field(
        default=0.0, ge=0, le=5, description="The management fee, percent of the balance a year"
    )
    fee_deposit: float = Field(
        default=0.0, ge=0, le=10, description="The fee, percent of each deposit"
    )
    hedged: float = Field(
        default=0.0, ge=0, le=100, description="Percent of a foreign member's currency hedged"
    )


class LedgerPrice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: date
    price: float = Field(gt=0, description="In the holding's currency")


class LedgerPeriod(BaseModel):
    name: str
    start: date
    end: date
    twr: float = Field(description="Time-weighted, cumulative (a fraction)")
    twr_yearly: float | None = Field(description="Yearly; None: a period of a year or less")
    mwr: float | None = Field(description="Money-weighted (xirr), yearly; None: no root")
    benchmark: float | None = Field(description="The benchmark's cumulative return")
    benchmark_yearly: float | None
    profit: float = Field(description="In the view's currency")
    prices: float | None = Field(description="What the prices made, in shekels (ILS view only)")
    dollar: float | None = Field(description="What the dollar's move made, in shekels")


class LedgerFall(BaseModel):
    start: date = Field(description="The last day at the peak")
    trough: date
    recovery: date | None = Field(description="The first day back at the peak; None: not yet")
    depth: float = Field(description="Below 0, of the time-weighted growth")
    days_down: int = Field(description="Calendar days, as the two below")
    days_to_recover: int | None
    days: int = Field(description="To the recovery, or to the last day")
    benchmark: float | None = Field(description="Its return from `start` to `trough`")


class LedgerAnchor(BaseModel):
    account_id: int
    day: date
    balance: float
    estimate: float = Field(description="The value just before the balance")
    currency: Currency
    gap: float | None = Field(description="balance / estimate - 1")
    anchored: bool = Field(description="True: the balance replaced the value; False: a check")


class LedgerPerformance(BaseModel):
    currency: Literal["ILS", "USD"]
    benchmark: str | None = Field(description="The benchmark's display name; None: none")
    days: list[date] = Field(description="Every calendar day since the start")
    value: list[float]
    invested: list[float] = Field(description="The flows so far (deposits less withdrawals)")
    growth: list[float] = Field(description="1 grown by the time-weighted return")
    benchmark_growth: list[float | None] = Field(description="1 at the start; None: no bar yet")
    periods: list[LedgerPeriod]
    falls: list[LedgerFall] = Field(description="The five deepest from a peak, deepest first")
    below_peak: float = Field(description="Today against the peak: 0 or below")
    anchors: list[LedgerAnchor]
    warnings: list[str]


# Baskets


def _basket(row: BasketRow) -> LedgerBasket:
    return LedgerBasket(
        members=[LedgerBasketMember(symbol=s, weight=w) for s, w in row.members],
        cash=row.cash,
        fee_balance=row.fee_balance,
        fee_deposit=row.fee_deposit,
        hedged=row.hedged,
    )


@router.get("/baskets", response_model=dict[int, LedgerBasket])
def list_baskets(store: Store) -> dict[int, LedgerBasket]:
    """Each account's basket, by account id."""
    return {a: _basket(row) for a, row in store.baskets().items()}


@router.put("/baskets/{account_id}", status_code=HTTPStatus.NO_CONTENT)
def save_basket(
    account_id: int,
    body: LedgerBasket,
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
) -> Response:
    """A 422 for an account that is not a fund or a Model, weights that do not sum to 100, or a
    symbol outside the universe (no bars)."""
    account = next((a for a in store.accounts() if a.id == account_id), None)
    if account is None:
        raise LedgerNotFoundError(f"No account {account_id}")
    if account.kind not in BASKET_KINDS:
        raise LedgerRefusedError("A basket is for a fund's account or a Model portfolio")
    total = sum(m.weight for m in body.members) + body.cash
    if abs(total - 100) > WEIGHT_TOLERANCE:
        raise LedgerRefusedError(f"The weights and the cash add up to {total:g}%, not 100%")
    members = [(m.symbol.strip().upper(), m.weight) for m in body.members]
    if len({s for s, _ in members}) != len(members):
        raise LedgerRefusedError("A symbol is in the basket twice")
    resolved = {s: universe.resolve(s) for s, _ in members}
    unknown = [s for s, info in resolved.items() if info is None]
    if unknown:  # a basket moves by bars: only the universe's symbols have them
        raise LedgerRefusedError(f"{', '.join(unknown)}: not a symbol with bars in ChartLab")
    pairs = [s for s, info in resolved.items() if info is not None and is_pair(info)]
    if pairs:  # a ratio or a spread can cross 0: it cannot be held (the Planner's rule)
        raise LedgerRefusedError(f"{', '.join(pairs)}: a pair cannot be held in a basket")
    row = BasketRow(account_id, members, body.cash, body.fee_balance, body.fee_deposit, body.hedged)
    store.save_basket(row)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/baskets/{account_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_basket(account_id: int, store: Store) -> Response:
    if not store.delete_basket(account_id):
        raise LedgerNotFoundError(f"No basket for account {account_id}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


# The user's own prices


Symbol = Annotated[str, Path(min_length=1, max_length=32)]


@router.get("/prices", response_model=dict[str, list[LedgerPrice]])
def list_prices(store: Store) -> dict[str, list[LedgerPrice]]:
    """The prices typed for each symbol with no bars, oldest first."""
    return {s: [LedgerPrice(day=d, price=p) for d, p in rows] for s, rows in store.prices().items()}


@router.put("/prices/{symbol:path}", status_code=HTTPStatus.NO_CONTENT)
def set_price(symbol: Symbol, body: LedgerPrice, store: Store) -> Response:
    """A day's price of a symbol (replacing that day's); used only while it has no bars."""
    store.set_price(symbol.strip().upper(), body.day, body.price)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/prices/{symbol:path}", status_code=HTTPStatus.NO_CONTENT)
def delete_price(symbol: Symbol, day: Annotated[date, Query()], store: Store) -> Response:
    if not store.delete_price(symbol.strip().upper(), day):
        raise LedgerNotFoundError(f"No price of {symbol} on {day}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


# A file of prices (DH3)


class PriceFileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(description="The file's bytes, base64", max_length=3_000_000)
    day_column: str | None = Field(default=None, description="None: guessed")
    price_column: str | None = Field(default=None, description="None: guessed")
    day_first: bool = Field(default=True, description="False: month first (mm/dd/yyyy)")
    agorot: bool | None = Field(
        default=None, description="A shekel holding's file is in agorot; None: not said yet"
    )


class PriceFileRow(BaseModel):
    line: int = Field(description="The row's line in the file")
    day: date | None
    price: float | None = Field(description="In the holding's currency; None: skipped")
    before: float | None = Field(description="The price the ledger has of that day")
    error: str | None = Field(description="Why the row is skipped")


class PriceFilePreview(BaseModel):
    headers: list[str]
    day_column: str | None
    price_column: str | None
    problem: str | None = Field(description="Why no row can be read")
    times: float | None = Field(
        description="How many times the prices or the trades already known the file's are, when"
        " that looks like another unit"
    )
    rows: list[PriceFileRow]


class LedgerPriceDay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    day: date
    price: float | None = Field(gt=0, description="None: no price of that day any more")


class LedgerPriceDays(BaseModel):
    model_config = ConfigDict(extra="forbid")

    days: list[LedgerPriceDay] = Field(min_length=1, max_length=MAX_ROWS)


@router.post("/price-file/{symbol:path}", response_model=PriceFilePreview)
def preview_prices(symbol: Symbol, body: PriceFileIn, store: Store) -> PriceFilePreview:
    """The prices a file holds for one symbol, beside those the ledger has. Nothing is written."""
    key = symbol.strip().upper()
    typed = store.prices().get(key, [])
    trades = [t for t in store.transactions() if t.symbol == key and t.kind in TRADES and t.price]
    try:
        found = price_file.read(file_bytes(body.content))
        guessed = price_file.guess(found)
    except LedgerError as exc:
        raise LedgerRefusedError(exc.detail) from exc
    day, price = body.day_column or guessed[0], body.price_column or guessed[1]
    rows: list[price_file.PriceRow] = []
    problem = None
    if day is None or price is None:
        problem = "Pick the column of the date and the column of the price"
    else:
        try:
            rows = price_file.parse(
                found,
                day,
                price,
                day_first=body.day_first,
                agorot=body.agorot is True,
                today=israel_today(),
            )
        except LedgerError as exc:
            problem = exc.detail
    before = dict(typed)
    known = typed or [(t.day, t.price) for t in trades if t.price is not None]
    return PriceFilePreview(
        headers=found.headers,
        day_column=day,
        price_column=price,
        problem=problem,
        times=price_file.far(rows, known),
        rows=[
            PriceFileRow(
                line=r.line,
                day=r.day,
                price=r.price,
                before=None if r.day is None else before.get(r.day),
                error=r.error,
            )
            for r in rows
        ],
    )


@router.put("/price-days/{symbol:path}", status_code=HTTPStatus.NO_CONTENT)
def set_price_days(symbol: Symbol, body: LedgerPriceDays, store: Store) -> Response:
    """Many days' prices of a symbol at once, each replacing that day's: a file's, or what was
    there before it (its undo)."""
    store.set_prices(symbol.strip().upper(), {d.day: d.price for d in body.days})
    return Response(status_code=HTTPStatus.NO_CONTENT)


# Value and returns


def from_bars(service: BarService, info: SymbolInfo) -> perf.Prices | None:
    try:
        cached = service.daily(info)
    except DataUnavailableError:
        return None
    frame = cached.frame
    if len(frame) == 0 or is_placeholder(cached.warnings):
        return None
    days = (frame.time // SECONDS_PER_DAY + EPOCH.toordinal()).astype(np.int64)
    currency: Currency = "ILS" if info.currency == "ILS" else "USD"
    read = ts_to_date(int(cached.fetched_at))
    return perf.Prices(
        *(days, frame.close, frame.adj_close, currency),
        read=read,
        source=cached.source,
        symbol=info.symbol,
    )


def _prices_of(
    service: BarService, universe: Universe, store: LedgerStore, txns: Sequence[Txn]
) -> Callable[[str], perf.Prices | None]:
    """A symbol's bars when the universe has it, else the prices the user typed (once each)."""
    typed = store.prices()
    # A typed price is in its holding's currency: its trades', across the whole ledger.
    currencies: dict[str, Currency] = {
        t.symbol: t.currency for t in txns if t.symbol is not None and t.kind in TRADES
    }
    # Each account records its own row of a split: the symbol's are the account's with the most.
    splits: dict[str, dict[int, list[Txn]]] = defaultdict(lambda: defaultdict(list))
    for t in txns:
        if t.kind == "split" and t.symbol is not None:
            splits[t.symbol][t.account_id].append(t)
    seen: dict[str, perf.Prices | None] = {}

    def price_of(symbol: str) -> perf.Prices | None:
        if symbol not in seen:
            info = universe.resolve(symbol)
            found = None if info is None else from_bars(service, info)
            rows = typed.get(symbol)
            if found is None and rows:
                mine = max([[], *splits[symbol].values()], key=len)
                found = perf.typed_prices(rows, mine, currencies.get(symbol, "ILS"))
            seen[symbol] = found
        return seen[symbol]

    return price_of


def engine_accounts(store: LedgerStore, rows: Sequence[AccountRow]) -> dict[int, perf.Account]:
    """Every account of ``rows`` as the engine takes it, with its basket."""
    baskets = store.baskets()
    return {
        a.id: perf.Account(
            a.id, a.kind, a.currency, None if a.id not in baskets else _engine(baskets[a.id])
        )
        for a in rows
    }


@dataclass(frozen=True, slots=True)
class Market:
    """The days' dollar rates (carried), each symbol's prices, the Bank of Israel's series (None
    without it) and what is missing."""

    x: np.ndarray
    price_of: Callable[[str], perf.Prices | None]
    fx: FxSeries | None
    warnings: list[str]
    #: Whether any day has the Bank of Israel's rate (False: every rate is 1).
    known: bool = True

    def rate(self, d: date) -> float | None:
        """The Bank of Israel's rate of ``d`` (the last published on or before it)."""
        return rate_on(self.fx, day_number(d))

    def dollar(self) -> perf.Prices | None:
        """The Bank of Israel's rate as prices in shekels."""
        if self.fx is None or not len(self.fx.days):
            return None
        days = (self.fx.days + EPOCH.toordinal()).astype(np.int64)
        return perf.Prices(days, self.fx.values, self.fx.values, "ILS")


def market(
    store: LedgerStore,
    universe: Universe,
    service: BarService,
    macro: MacroService,
    days: Sequence[date],
) -> Market:
    warnings: list[str] = []
    fx: FxSeries | None = None
    try:
        fx = official_usd_ils(macro)
        # Every day's at once: one at a time they were half of a screen's kept answer (DH2).
        each = fx.on(np.array([day_number(d) for d in days])).tolist()
        rated = {d: r for d, r in zip(days, each, strict=True) if math.isfinite(r)}
        x, known = perf.rates(days, rated.get)
    except DataUnavailableError as exc:
        x, known = np.ones(len(days)), False
        warnings.append(f"No Bank of Israel dollar rate ({exc.detail})")
    if not known and not warnings:
        warnings.append("No Bank of Israel dollar rate for these days")
    price_of = _prices_of(service, universe, store, store.transactions())
    return Market(x, price_of, fx, warnings, known)


def israel_today() -> date:
    """The date in Israel, whose tax year it is: UTC's is a day behind for its first hours."""
    return datetime.now(ZoneInfo("Asia/Jerusalem")).date()


def days_of(txns: Sequence[Txn], today: date | None = None) -> list[date]:
    """Every day from the one before the first of ``txns`` (none: today), whose dollar the first
    one's is counted from (ADR 0274), to ``today`` (None: Israel's), or to one typed ahead."""
    days = [today or israel_today(), *(t.day for t in txns)]
    return perf.calendar(min(days[1:], default=days[0]) - timedelta(days=1), max(days))


def need_dollar(m: Market, txns: Sequence[Txn], parts: perf.Values | None, view: perf.View) -> None:
    """Refused with no Bank of Israel rate at all, unless everything is in shekels: a dollar at one
    shekel would be nonsense (ADR 0274). ``parts``: what ``txns`` are worth on the days counted;
    None: any dollar in them is one."""
    if m.known:
        return
    other = (
        (p := m.price_of(t.symbol)) is not None and p.currency != t.currency
        for t in txns
        if t.symbol is not None
    )
    dollars = (
        any("USD" in (t.currency, t.to_currency) for t in txns)
        if parts is None
        else parts.usd.any() or parts.flow_usd.any()
    )
    if view == "USD" or dollars or any(other):
        raise LedgerRefusedError("No Bank of Israel dollar rate: the value in shekels needs it")


def _gap(a: perf.Anchor) -> float | None:
    return None if abs(a.estimate) <= perf.EMPTY else a.balance / a.estimate - 1.0


def _floats(values: np.ndarray) -> list[float | None]:
    return [None if not np.isfinite(v) else float(v) for v in values]


@router.get("/performance", response_model=LedgerPerformance)
def performance(
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    account_id: Annotated[int | None, Query(description="None: every real account")] = None,
    currency: Annotated[Literal["ILS", "USD"], Query()] = "ILS",
    benchmark: Annotated[str, Query(max_length=32, description="'': none")] = DEFAULT_BENCHMARK,
) -> LedgerPerformance:
    """The daily value since the first transaction of the account (or of every real one; a Model
    portfolio is never in that total), its returns by period against ``benchmark``, the gap at
    each balance, and the warnings (a holding at cost or at a carried price, a basket member with
    no bar, no dollar rate)."""
    items = engine_accounts(store, store.accounts())
    if account_id is not None and account_id not in items:
        raise LedgerNotFoundError(f"No account {account_id}")
    chosen = perf.accounts_of(items, account_id)
    ids = {a.id for a in chosen}
    txns = [t for t in store.transactions() if t.account_id in ids]
    empty = LedgerPerformance(
        currency=currency,
        benchmark=None,
        days=[],
        value=[],
        invested=[],
        growth=[],
        benchmark_growth=[],
        periods=[],
        falls=[],
        below_peak=0.0,
        anchors=[],
        warnings=[],
    )
    if not txns:
        return empty
    days = days_of(txns)
    m = market(store, universe, service, macro, days)
    x, price_of, warnings = m.x, m.price_of, list(m.warnings)
    parts = perf.together((perf.values(a, txns, days, price_of, x) for a in chosen), len(days))
    need_dollar(m, txns, parts, currency)
    value, flow = perf.in_view(parts, x, currency)
    first = perf.first_index(value, flow)
    if first is None:
        return empty
    bench_name, bench = None, None
    info = symbol_info(universe, benchmark) if benchmark else None
    bench_prices = None if info is None else from_bars(service, info)  # any symbol (answer 8)
    if benchmark and bench_prices is None:
        warnings.append(f"No bars of the benchmark {benchmark}")
    elif info is not None and bench_prices is not None:
        bench_name = info.display or info.symbol
        bench = perf.benchmark_growth(bench_prices, days, x, currency)
    growth = np.cumprod(1.0 + perf.daily_returns(value, flow))
    # 1 on the benchmark's first close since the start (a benchmark listed later starts there).
    known = np.array([]) if bench is None else np.flatnonzero(np.isfinite(bench[first:]))
    base = bench[first + int(known[0])] if bench is not None and len(known) else np.nan
    # Up to today, as Day by day: a transaction may be typed ahead.
    end = max(first, bisect_right(days, israel_today()))
    fallen, below = falls.falls(
        days[first:end],
        growth[first:end],
        None if bench is None else bench[first:end],
        math.nan if bench is None or first == 0 else float(bench[first - 1]),
    )
    return LedgerPerformance(
        currency=currency,
        benchmark=bench_name,
        days=days[first:],
        value=value[first:].tolist(),
        invested=np.cumsum(flow)[first:].tolist(),
        growth=growth[first:].tolist(),
        benchmark_growth=[]
        if bench is None
        else _floats(bench[first:] / base if np.isfinite(base) else bench[first:] * np.nan),
        periods=[
            LedgerPeriod(**asdict(p))
            for p in perf.periods(days, parts, x, currency, bench, israel_today())
        ],
        falls=[LedgerFall(**asdict(f)) for f in fallen],
        below_peak=below,
        anchors=[LedgerAnchor(**asdict(a), gap=_gap(a)) for a in parts.anchors],
        warnings=[*warnings, *dict.fromkeys(parts.warnings)],
    )


def _engine(row: BasketRow) -> perf.Basket:
    """A stored basket (percent) as the engine's (fractions)."""
    return perf.Basket(
        members=tuple((s, w / 100) for s, w in row.members),
        cash=row.cash / 100,
        fee_balance=row.fee_balance / 100,
        fee_deposit=row.fee_deposit / 100,
        hedged=row.hedged / 100,
    )
