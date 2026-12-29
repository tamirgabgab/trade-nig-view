"""``/api/ledger`` - the real portfolio's ledger (XY12, ADR 0190): accounts, transactions, holdings
at their first-in-first-out cost, CSV imports with a preview and an undo, saved column mappings,
and splits proposed from Yahoo's corporate actions for the user to confirm.

A ledger the user types or imports from a file (CLAUDE.md §10): no broker, no credential, no
account or order endpoint anywhere. It is personal: Claude's tools (the chat's catalogue, the MCP
server) read it only with XY16's switch on, no skill reads it, and the chat's screen context names
only the view.
"""

from __future__ import annotations

import base64
import binascii
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, replace
from datetime import date, timedelta
from http import HTTPStatus
from typing import Annotated, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_bar_service, get_macro_service, get_universe
from app.data.bar_service import BarService
from app.data.trading_calendar import open_days
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError
from app.ledger import book
from app.ledger.book import Currency, Kind, LedgerError, OversoldError, Rate, Txn
from app.ledger.csv_import import ColumnMapping, ParsedRow, known, parse, table
from app.ledger.employer import Award, split_text, splits_since
from app.ledger.guard import first_trades, missing_splits
from app.macro.service import MacroService
from app.models.symbols import SymbolInfo
from app.planner.data import AssetRequest, asset_info, official_usd_ils, rate_on
from app.planner.deposits import day_number
from app.planner.market import PlanError
from app.storage.ledger import Answer, DuplicateNameError, LedgerStore, TradeKey, Words

router = APIRouter(prefix="/ledger", tags=["ledger"])

AccountKind = Literal[
    "brokerage",
    "study_fund",
    "provident_fund",
    "investment_provident_fund",
    "pension",
    "cash",
    "model",
]


class LedgerRefusedError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "ledger_refused"


class LedgerConflictError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "ledger_conflict"


class LedgerNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "ledger_not_found"


def get_ledger(request: Request) -> LedgerStore:
    return cast("LedgerStore", request.app.state.ledger)


Store = Annotated[LedgerStore, Depends(get_ledger)]


class LedgerAccountIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=60)
    currency: Currency = Field(description="For display: each transaction has its own")
    kind: AccountKind


class LedgerAccount(LedgerAccountIn):
    id: int


class LedgerTransactionIn(BaseModel):
    """A transaction typed in the form. A trade takes ``units`` and ``price`` or ``amount`` (its
    gross total, which wins when both are given)."""

    model_config = ConfigDict(extra="forbid")

    account_id: int
    day: date = Field(description="The trade day (the rate's day)")
    kind: Kind
    currency: Currency
    symbol: str | None = Field(default=None, max_length=32)
    units: float | None = Field(default=None, description="A trade's units")
    price: float | None = Field(default=None, description="A trade's price per unit")
    amount: float | None = Field(
        default=None,
        description="A trade's gross total, a dividend's gross, a balance, or the cash moved "
        "(a tax below 0 is a refund)",
    )
    fee: float = Field(default=0.0, description="A trade's or a conversion's commission")
    tax: float = Field(default=0.0, description="A dividend's tax withheld")
    ratio: float | None = Field(default=None, description="A split's new units per old unit")
    to_currency: Currency | None = Field(default=None, description="A conversion's other currency")
    to_amount: float | None = Field(default=None, description="A conversion's amount received")
    value_date: date | None = Field(default=None, description="Kept; not computed with")
    note: str = Field(default="", max_length=500)


class LedgerTransaction(BaseModel):
    id: int
    account_id: int
    day: date
    kind: Kind
    currency: Currency
    symbol: str | None
    units: float | None
    price: float | None = Field(description="A trade's gross over its units")
    amount: float | None
    fee: float
    tax: float
    ratio: float | None
    to_currency: Currency | None
    to_amount: float | None
    value_date: date | None
    note: str
    import_id: int | None
    as_imported: LedgerTransactionIn | None = Field(
        description="What its file gave, for a row of an import changed since (UI2)"
    )
    warning: str | None = Field(description="A trade on a day its exchange was closed")


class LedgerAddIn(LedgerTransactionIn):
    """A new transaction, or a deleted one put back as it was (Undo): then a row of an import is
    in it again, while the import is there."""

    import_id: int | None = None
    as_imported: LedgerTransactionIn | None = None


class LedgerSaid(BaseModel):
    """What was said of a trade (RM9); an empty reason and no answer: nothing."""

    account_id: int
    day: date
    symbol: str
    side: Literal["buy", "sell"]
    reason: str = Field(max_length=300)
    as_written: bool | None


class LedgerChangeIn(BaseModel):
    """A transaction as it should be, and what the user says of its trade now: what is left out
    stays as it was said."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    transaction: LedgerTransactionIn
    reason: str = Field(default="", max_length=300, description="Why it broke a rule (RM9)")
    as_written: bool | None = Field(default=None, description="A sale's: for the thesis's reason")
    restore: list[LedgerSaid] = Field(
        default=[],
        description="An Undo's: the `said` that the change it undoes answered. Only what is "
        "of the trade it was or the one it is counts.",
    )


class LedgerChanged(BaseModel):
    transaction: LedgerTransaction
    said: list[LedgerSaid] = Field(
        description="What was said until now of the trade it was and of the one it is"
    )


class LedgerLot(BaseModel):
    day: date
    units: float
    cost: float
    cost_ils: float | None


class LedgerHolding(BaseModel):
    account_id: int
    symbol: str
    name: str | None = Field(description="The universe's name; None: not a known symbol")
    has_bars: bool = Field(description="False: no bars (outside the universe)")
    chart_symbol: str = Field(description="As the chart names it; the typed one with no bars")
    model: bool = Field(description="In a Model portfolio: nothing real to sell")
    currency: Currency
    units: float
    cost: float = Field(description="First in, first out, commissions included")
    average_cost: float
    cost_ils: float | None = Field(
        description="Each lot at its buy day's rate; None: a rate missing"
    )
    average_cost_ils: float | None
    lots: list[LedgerLot] = Field(description="Oldest first")


class LedgerCash(BaseModel):
    account_id: int
    currency: Currency
    amount: float


class LedgerBalance(BaseModel):
    account_id: int
    day: date
    amount: float
    currency: Currency


class LedgerMark(BaseModel):
    day: date
    side: Literal["buy", "sell"]
    units: float
    price: float = Field(description="In the chart's currency and split terms")


class LedgerChartAccount(BaseModel):
    account_id: int
    name: str
    trades: list[LedgerMark]
    average_cost: float | None = Field(
        description="The first-in-first-out cost of a unit held today, in the chart's terms; "
        "None when none is held or its currency cannot be put in the chart's"
    )


class LedgerChart(BaseModel):
    symbol: str
    currency: Currency
    accounts: list[LedgerChartAccount]


class LedgerHoldings(BaseModel):
    holdings: list[LedgerHolding]
    cash: list[LedgerCash]
    balances: list[LedgerBalance] = Field(description="Each account's newest manual balance")
    warnings: list[str]


class LedgerImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: int
    file_name: str = Field(min_length=1, max_length=200)
    content: str = Field(description="The file's bytes, base64", max_length=3_000_000)
    mapping: ColumnMapping
    keep: list[int] = Field(
        default=[], description="Lines the ledger has already, to save once more (UI2)"
    )


class LedgerPreviewRow(BaseModel):
    line: int = Field(description="The row's line in the file")
    cells: list[str]
    transaction: LedgerTransaction | None
    error: str | None = Field(description="Why the row is skipped")
    known: bool = Field(
        description="The ledger has this transaction already: saved only with its line in `keep`"
    )


class LedgerPreview(BaseModel):
    encoding: str
    delimiter: str
    headers: list[str]
    problem: str | None = Field(description="Why the mapping does not fit the file yet")
    rows: list[LedgerPreviewRow]
    valid: int


class LedgerImported(BaseModel):
    import_id: int
    saved: int
    skipped: int


class LedgerImport(BaseModel):
    id: int
    account_id: int
    created: float = Field(description="UTC epoch seconds")
    file_name: str
    rows: int


class LedgerSplit(BaseModel):
    account_id: int
    symbol: str
    day: date = Field(description="The ex date")
    ratio: float = Field(description="New units per old unit")
    currency: Currency = Field(description="The holding's: the split is entered in it")


class LedgerSplits(BaseModel):
    proposals: list[LedgerSplit]
    employer: list[str] = Field(description="The splits the employer's shares may not count (RM10)")
    warnings: list[str] = Field(description="The symbols Yahoo did not give")


def _no_rate(_: date) -> float | None:
    return None


def _check(txns: list[Txn]) -> None:
    """The ledger can hold ``txns`` (rates do not change that)."""
    book.run(txns, _no_rate)


def symbol_info(universe: Universe, symbol: str) -> SymbolInfo | None:
    """The universe's symbol, or one ChartLab can read (a Tel Aviv suffix, a US ticker)."""
    known = universe.resolve(symbol)
    if known is not None:
        return known
    try:
        return asset_info(universe, AssetRequest(symbol, currency="USD"))
    except PlanError:
        return None


def _warning(t: Txn, universe: Universe) -> str | None:
    """A buy or a sell on a day its exchange was closed (kept: the user's answer 7)."""
    if t.kind not in ("buy", "sell") or t.symbol is None:
        return None
    info = symbol_info(universe, t.symbol)
    if info is not None and info.exchange == "":  # outside the universe and not Tel Aviv's
        info = info.model_copy(update={"exchange": "NYSE"})
    days = None if info is None else open_days(info)
    if days is None or len(days) == 0:
        return None
    n = day_number(t.day)
    if days[0] <= n <= days[-1] and not (days == n).any():
        return f"{t.symbol}'s exchange was closed on {t.day}"
    return None


def _out(t: Txn, universe: Universe) -> LedgerTransaction:
    row = asdict(t)
    if t.as_imported is not None:
        row["as_imported"] = LedgerTransactionIn.model_validate(t.as_imported, from_attributes=True)
    return LedgerTransaction(**row, price=t.price, warning=_warning(t, universe))


def _account(store: LedgerStore, account_id: int) -> None:
    if all(a.id != account_id for a in store.accounts()):
        raise LedgerNotFoundError(f"No account {account_id}")


def _refused(exc: LedgerError) -> LedgerRefusedError:
    return LedgerRefusedError(exc.detail)


def _depends(action: str) -> Callable[[list[Txn]], None]:
    """A check that refuses (409) a removal that leaves a later transaction impossible."""

    def check(txns: list[Txn]) -> None:
        try:
            _check(txns)
        except LedgerError as exc:
            raise LedgerConflictError(
                f"{action} would break transaction {exc.txn_id}: {exc.detail}. Delete it first."
            ) from exc

    return check


def _rates(macro: MacroService) -> tuple[Rate, list[str]]:
    try:
        fx = official_usd_ils(macro)
    except DataUnavailableError as exc:
        return _no_rate, [
            f"No Bank of Israel dollar rate, no shekel cost of a dollar lot: {exc.detail}"
        ]
    return (lambda d: rate_on(fx, day_number(d))), []


def _to(amount: float, frm: Currency, to: Currency, rate: float | None) -> float | None:
    if frm == to:
        return amount
    if rate is None:
        return None
    return amount * rate if to == "ILS" else amount / rate


def _dividend_factor(service: BarService, info: SymbolInfo) -> Callable[[date], float] | None:
    """A day's ``adj_close / close`` (the last bar on or before it), by which the chart's
    dividend-adjusted bars sit below the prices paid; None without daily bars."""
    try:
        frame = service.daily(info).frame
    except DataUnavailableError:
        return None
    if len(frame) == 0:
        return None
    days = frame.time // 86_400
    ratio = frame.adj_close / frame.close

    def on(day: date) -> float:
        i = int(np.searchsorted(days, day_number(day), side="right")) - 1
        return float(ratio[max(i, 0)])

    return on


@router.get("/chart", response_model=LedgerChart)
def chart_trades(
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    service: Annotated[BarService, Depends(get_bar_service)],
    symbol: Annotated[str, Query(min_length=1, max_length=40)],
    adjusted: Annotated[bool, Query(description="The chart's bars are dividend-adjusted")] = True,
) -> LedgerChart:
    """The real accounts' buys and sells of ``symbol`` and the average cost held today (XY16), in
    the chart's currency (the Bank of Israel's rate of the trade's day) and split terms: bars are
    split-adjusted, so a price before the account's later splits :math:`r_j` is
    :math:`p / \\prod r_j`; on dividend-adjusted bars also times the day's ``adj_close / close``.
    A Model portfolio is out; the screen's read only (CLAUDE.md §10)."""
    info = symbol_info(universe, symbol)
    name = symbol.strip().upper() if info is None else info.symbol

    def resolved(typed: str) -> str:  # a symbol typed by its display name is the same one
        known = universe.resolve(typed)
        return typed.upper() if known is None else known.symbol

    # One spelling, so the book makes one holding of the account's lots.
    mine = [
        replace(t, symbol=name)
        for t in book.ordered(store.transactions())
        if t.symbol and resolved(t.symbol) == name
    ]
    currency: Currency = (
        ("ILS" if info.currency == "ILS" else "USD")
        if info is not None
        else (mine[0].currency if mine else "USD")
    )
    rate, _ = _rates(macro)
    today = date.today()
    now = rate(today)
    factor = _dividend_factor(service, info) if adjusted and info is not None else None
    out: list[LedgerChartAccount] = []
    for a in store.accounts():
        own = [t for t in mine if t.account_id == a.id]
        if a.kind == "model" or not own:
            continue
        splits = [t for t in own if t.kind == "split"]
        trades: list[LedgerMark] = []
        for t in own:
            if t.kind not in ("buy", "sell") or not t.units or t.amount is None:
                continue
            # A split typed ahead is not in the bars yet.
            later = math.prod(s.ratio or 1.0 for s in splits if t.day < s.day <= today)
            later /= 1.0 if factor is None else factor(t.day)
            price = _to(t.amount / t.units / later, t.currency, currency, rate(t.day))
            if price is not None:
                trades.append(LedgerMark(day=t.day, side=t.kind, units=t.units, price=price))
        held = next(iter(book.run(own, rate).holdings.values()), None)
        average: float | None = None
        if held is not None and held.units > 0:
            if held.currency == currency:
                average = held.cost / held.units
            elif currency == "ILS" and held.cost_ils is not None:
                average = held.cost_ils / held.units
            else:
                average = _to(held.cost / held.units, held.currency, currency, now)
        out.append(LedgerChartAccount(account_id=a.id, name=a.name, trades=trades,
                                      average_cost=average))  # fmt: skip
    return LedgerChart(symbol=name, currency=currency, accounts=out)


# Accounts


@router.get("/accounts", response_model=list[LedgerAccount])
def list_accounts(store: Store) -> list[LedgerAccount]:
    return [LedgerAccount(**asdict(a)) for a in store.accounts()]


@router.post("/accounts", response_model=LedgerAccount, status_code=HTTPStatus.CREATED)
def add_account(body: LedgerAccountIn, store: Store) -> LedgerAccount:
    try:
        row = store.add_account(body.name.strip(), body.currency, body.kind)
    except DuplicateNameError as exc:
        raise LedgerConflictError(f"An account named {body.name} exists") from exc
    return LedgerAccount(id=row.id, name=row.name, currency=body.currency, kind=body.kind)


@router.delete("/accounts/{account_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_account(account_id: int, store: Store) -> Response:
    """The account with every transaction and import of it, and the targets by account when they
    name it (the page asks first)."""
    if not store.delete_account(account_id):
        raise LedgerNotFoundError(f"No account {account_id}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


# Transactions


@router.get("/transactions", response_model=list[LedgerTransaction])
def list_transactions(
    store: Store, universe: Annotated[Universe, Depends(get_universe)]
) -> list[LedgerTransaction]:
    """Every transaction, newest first."""
    txns = book.ordered(store.transactions())
    return [_out(t, universe) for t in reversed(txns)]


def said_of(words: Mapping[TradeKey, Answer]) -> list[LedgerSaid]:
    return [
        LedgerSaid(account_id=a, day=d, symbol=s, side=k, reason=reason, as_written=as_written)
        for (a, d, s, k), (reason, as_written) in words.items()
    ]


def _normal(body: LedgerTransactionIn, store: LedgerStore, txn_id: int) -> Txn:
    _account(store, body.account_id)
    try:
        fields = body.model_dump(include=set(LedgerTransactionIn.model_fields) - {"price"})
        return book.normalize(Txn(id=txn_id, **fields), body.price)
    except LedgerError as exc:
        raise _refused(exc) from exc


def typed(body: LedgerTransactionIn, store: LedgerStore, instead: int = 0) -> Txn:
    """The form's transaction as the ledger keeps it, in the place of the one of the id
    ``instead`` when it changes one; a 422 names what the ledger cannot hold."""
    txn = _normal(body, store, instead)
    try:
        _check([*(t for t in store.transactions() if t.id != instead), txn])
    except LedgerError as exc:
        raise _refused(exc) from exc
    return txn


def save(
    txn: Txn, store: LedgerStore, universe: Universe, words: Words | None = None
) -> LedgerTransaction:
    """``txn`` and the ``words`` said of it, both or neither."""
    try:
        ids, _ = store.add([txn], _check, words=words)
    except LedgerError as exc:
        raise _refused(exc) from exc
    return _out(replace(txn, id=ids[0]), universe)


@router.post("/transactions", response_model=LedgerTransaction, status_code=HTTPStatus.CREATED)
def add_transaction(
    body: LedgerAddIn, store: Store, universe: Annotated[Universe, Depends(get_universe)]
) -> LedgerTransaction:
    """A 422 names what the ledger cannot hold (a sell of more than held, a missing field)."""
    txn = typed(body, store)
    if any(i.id == body.import_id for i in store.imports()):
        gave = body.as_imported
        txn = replace(
            txn,
            import_id=body.import_id,
            as_imported=None if gave is None else _normal(gave, store, 0),
        )
    return save(txn, store, universe)


@router.put("/transactions/{txn_id}", response_model=LedgerChanged)
def change_transaction(
    txn_id: int,
    body: LedgerChangeIn,
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
) -> LedgerChanged:
    """Change a transaction in its place (UI2): it stays in its import, and what was said of its
    trade goes with it. A 422 names what the ledger cannot hold of it, a 409 the later one that
    would be left impossible."""
    txn = _normal(body.transaction, store, txn_id)

    def check(txns: list[Txn]) -> None:
        try:
            _check(txns)
        except LedgerError as exc:
            if exc.txn_id in (None, txn_id):
                raise _refused(exc) from exc
            raise LedgerConflictError(
                f"With this change the ledger cannot hold another transaction: {exc.detail}."
                " Change that one first."
            ) from exc

    said = body.model_dump(include={"reason", "as_written"}, exclude_unset=True)
    restore: dict[TradeKey, Answer] = {
        (x.account_id, x.day, x.symbol, x.side): (x.reason, x.as_written) for x in body.restore
    }
    done = store.change(txn, check, said, restore)
    if done is None:
        raise LedgerNotFoundError(f"No transaction {txn_id}")
    return LedgerChanged(transaction=_out(done[0], universe), said=said_of(done[1]))


@router.delete("/transactions/{txn_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_transaction(txn_id: int, store: Store) -> Response:
    """A 409 when a later sell rests on it."""
    if not store.delete(txn_id, _depends(f"Deleting transaction {txn_id}")):
        raise LedgerNotFoundError(f"No transaction {txn_id}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


# Holdings


@router.get("/holdings", response_model=LedgerHoldings)
def holdings(
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
) -> LedgerHoldings:
    rate, warnings = _rates(macro)
    played = book.run(store.transactions(), rate)
    models = {a.id for a in store.accounts() if a.kind == "model"}
    out: list[LedgerHolding] = []
    for h in played.holdings.values():
        known = universe.resolve(h.symbol)
        units, cost, cost_ils = h.units, h.cost, h.cost_ils
        out.append(
            LedgerHolding(
                account_id=h.account_id,
                symbol=h.symbol,
                name=None if known is None else known.name,
                has_bars=known is not None,
                chart_symbol=h.symbol if known is None else known.symbol,
                model=h.account_id in models,
                currency=h.currency,
                units=units,
                cost=cost,
                average_cost=cost / units,
                cost_ils=cost_ils,
                average_cost_ils=None if cost_ils is None else cost_ils / units,
                lots=[LedgerLot(**asdict(lot)) for lot in h.lots],
            )
        )
    out.sort(key=lambda h: (h.account_id, h.symbol))
    return LedgerHoldings(
        holdings=out,
        cash=[
            LedgerCash(account_id=a, currency=c, amount=v)
            for (a, c), v in sorted(played.cash.items())
        ],
        balances=[
            LedgerBalance(account_id=a, day=b.day, amount=b.amount, currency=b.currency)
            for a, b in sorted(played.balances.items())
        ],
        warnings=warnings,
    )


# Imports


def file_bytes(content: str) -> bytes:
    """An uploaded file's bytes from their base64."""
    try:
        return base64.b64decode(content, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise LedgerRefusedError("The file's content is not base64") from exc


def _settle(existing: Sequence[Txn], rows: list[ParsedRow]) -> list[ParsedRow]:
    """The rows again, each one the ledger cannot hold turned into an error: the first refused is
    dropped and the rest played again. When a saved transaction is the one refused (a row sold what
    a later saved sell needs), the row dropped is the file's latest before it that can be why."""
    errors: dict[int, str] = {}
    pending = [r.txn for r in rows if r.txn is not None]
    saved = {t.id: t for t in existing}
    for _ in range(len(pending) + 1):
        try:
            _check([*existing, *pending])
            break
        except LedgerError as exc:
            culprit, detail = exc.txn_id, exc.detail
            if culprit is not None and culprit in saved:
                detail = f"it leaves transaction {culprit} impossible: {exc.detail}"
                culprit = _culprit(saved[culprit], pending, exc)
            if culprit is None or culprit >= 0:
                raise _refused(exc) from exc
            errors[culprit] = detail
            pending = [t for t in pending if t.id != culprit]
    return [
        ParsedRow(r.line, r.cells, None, errors[r.txn.id])
        if r.txn is not None and r.txn.id in errors
        else r
        for r in rows
    ]


def _culprit(broken: Txn, pending: list[Txn], exc: LedgerError) -> int | None:
    """The id of the file's latest transaction on ``broken``'s holding played before it: a sell
    when ``broken`` lacks units (a buy only adds them), else any (a currency that differs)."""
    before = [
        t
        for t in book.ordered([*pending, broken])
        if t.account_id == broken.account_id
        and t.symbol == broken.symbol
        and (t is broken or t.kind == "sell" or not isinstance(exc, OversoldError))
    ]
    before = before[: before.index(broken)]
    return before[-1].id if before else None


def _read(
    body: LedgerImportIn, store: LedgerStore, universe: Universe
) -> tuple[LedgerPreview, list[Txn]]:
    """The preview of an import, and the transactions it would save."""
    _account(store, body.account_id)
    try:
        found = table(file_bytes(body.content), body.mapping.header_line)
    except LedgerError as exc:
        raise _refused(exc) from exc
    problem = None
    rows: list[ParsedRow] = []
    settled: dict[int, ParsedRow] = {}
    again: set[int] = set()
    try:
        rows = parse(found, body.mapping, body.account_id)
        saved = store.transactions()
        again = known(rows, saved)
        new = [r for r in rows if r.line not in again or r.line in body.keep]
        settled = {r.line: r for r in _settle(saved, new)}
    except LedgerError as exc:
        rows, problem = [], exc.detail
    valid = [r.txn for r in settled.values() if r.txn is not None]
    preview = LedgerPreview(
        encoding=found.encoding,
        delimiter=found.delimiter,
        headers=found.headers,
        problem=problem,
        rows=[
            LedgerPreviewRow(
                line=r.line,
                cells=r.cells,
                transaction=None if r.txn is None else _out(r.txn, universe),
                error=r.error,
                known=r.line in again,
            )
            for r in (settled.get(row.line, row) for row in rows)
        ],
        valid=len(valid),
    )
    return preview, valid


@router.post("/import/preview", response_model=LedgerPreview)
def preview_import(
    body: LedgerImportIn, store: Store, universe: Annotated[Universe, Depends(get_universe)]
) -> LedgerPreview:
    """What an import would save, row by row, and why each skipped row is skipped; the headers
    even before the mapping fits (``problem``). Nothing is written."""
    return _read(body, store, universe)[0]


@router.post("/import", response_model=LedgerImported, status_code=HTTPStatus.CREATED)
def commit_import(
    body: LedgerImportIn, store: Store, universe: Annotated[Universe, Depends(get_universe)]
) -> LedgerImported:
    """Save the rows the preview shows as valid, as one import (undone as one)."""
    preview, valid = _read(body, store, universe)
    if preview.problem is not None:
        raise LedgerRefusedError(preview.problem)
    if not valid:
        raise LedgerRefusedError("No row of the file can be saved")
    try:
        _, import_id = store.add(
            valid,
            _check,
            imported=(body.account_id, body.file_name, body.mapping.model_dump(mode="json")),
        )
    except LedgerError as exc:
        raise _refused(exc) from exc
    return LedgerImported(
        import_id=import_id or 0, saved=len(valid), skipped=len(preview.rows) - len(valid)
    )


@router.get("/imports", response_model=list[LedgerImport])
def list_imports(store: Store) -> list[LedgerImport]:
    """Newest first."""
    return [LedgerImport(**asdict(i)) for i in store.imports()]


@router.delete("/imports/{import_id}", status_code=HTTPStatus.NO_CONTENT)
def undo_import(import_id: int, store: Store) -> Response:
    """Delete every row of an import; a 409 when a later transaction rests on them."""
    if not store.undo_import(import_id, _depends(f"Undoing import {import_id}")):
        raise LedgerNotFoundError(f"No import {import_id}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


# Column mappings


@router.get("/mappings", response_model=dict[str, ColumnMapping])
def list_mappings(store: Store) -> dict[str, ColumnMapping]:
    """The saved column mappings by name."""
    return {n: ColumnMapping.model_validate(m) for n, m in store.mappings().items()}


@router.put("/mappings/{name:path}", status_code=HTTPStatus.NO_CONTENT)
def save_mapping(
    name: Annotated[str, Path(min_length=1, max_length=60)], body: ColumnMapping, store: Store
) -> Response:
    store.save_mapping(name, body.model_dump(mode="json"))
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/mappings/{name:path}", status_code=HTTPStatus.NO_CONTENT)
def delete_mapping(name: str, store: Store) -> Response:
    if not store.delete_mapping(name):
        raise LedgerNotFoundError(f"No mapping {name}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


# Splits


def yahoo_splits(
    universe: Universe, service: BarService, txns: Sequence[Txn], awards: Sequence[Award] = ()
) -> tuple[dict[str, list[tuple[date, float]]], list[str]]:
    """Yahoo's splits of each symbol ever held since its first trade, and of the employer's since
    they were saved; and the symbols it did not give."""
    oldest: dict[str, date] = {}
    since = [(symbol, t.day) for (_, symbol), t in first_trades(txns).items()]
    for symbol, day in [*since, *((a.symbol, a.saved) for a in awards)]:
        oldest[symbol] = min(day, oldest.get(symbol, day))
    splits: dict[str, list[tuple[date, float]]] = {}
    warnings: list[str] = []
    for symbol, first in oldest.items():
        info = symbol_info(universe, symbol)
        if info is None:
            continue
        try:
            # From a few days before, so a day with no session is not read as no answer.
            start = first - timedelta(days=10)
            events, last = service.yahoo_actions(info, start, date.today())
        except DataUnavailableError as exc:
            warnings.append(f"{symbol}: {exc.detail}")
            continue
        if last is None:  # an answer that failed says nothing of splits
            warnings.append(f"{symbol}: Yahoo gave no bars, so its splits are not known")
            continue
        splits[symbol] = [(e.ex_date, e.value) for e in events if e.kind == "split"]
    return splits, warnings


@router.get("/splits", response_model=LedgerSplits)
def split_proposals(
    store: Store,
    universe: Annotated[Universe, Depends(get_universe)],
    service: Annotated[BarService, Depends(get_bar_service)],
) -> LedgerSplits:
    """Yahoo's splits of each symbol after its first trade (also one sold since) and not yet in
    the ledger, for the user to confirm (as a ``split`` transaction), and the employer's shares'
    in words. Reads Yahoo once a symbol; nothing is written."""
    txns = store.transactions()
    awards, today = store.awards(), date.today()
    splits, warnings = yahoo_splits(universe, service, txns, awards)
    proposals = [
        LedgerSplit(
            account_id=t.account_id,
            symbol=t.symbol or "",
            day=day,
            ratio=ratio,
            currency=t.currency,
        )
        for t, day, ratio in missing_splits(txns, splits, today)
    ]
    return LedgerSplits(
        proposals=proposals,
        employer=[split_text(a, *s) for a in awards for s in splits_since(a, splits, today)],
        warnings=warnings,
    )
