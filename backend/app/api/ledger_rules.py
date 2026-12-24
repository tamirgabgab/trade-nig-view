"""``/api/ledger/theses``, ``/reviews``, ``/rules``, ``/answers`` and ``/trades`` (RM9, ADR 0242):
why each symbol was bought and what would make the user sell it, the user's own rules with the
trades that kept and broke them (``app.ledger.rules``), and what the user said of a trade.

Personal, and apart from the transactions, which Claude may read (XY16): no Claude tool reads or
writes any of these, no Telegram message names one, and nothing here advises or trades (CLAUDE.md
§10). The days a thesis and a rule are from are the server's, never typed.
"""

from __future__ import annotations

import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, replace
from datetime import date
from http import HTTPStatus
from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.ledger import (
    LedgerNotFoundError,
    LedgerRefusedError,
    LedgerTransaction,
    LedgerTransactionIn,
    Store,
    save,
    symbol_info,
    typed,
)
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols, israel_day, israel_today
from app.api.ledger_decisions import DEFAULT_INDEX
from app.api.ledger_performance import Market, engine_accounts, market
from app.ledger import after_sale as aft
from app.ledger import book
from app.ledger import performance as perf
from app.ledger import rules as own
from app.ledger.book import Txn
from app.ledger.rules import RuleName, Side
from app.models.settings import AppSettings
from app.planner.deposits import add_months
from app.storage.ledger import LedgerStore, Words

router = APIRouter(prefix="/ledger", tags=["ledger"])

Symbol = Annotated[str, Path(min_length=1, max_length=40)]


def _real(store: LedgerStore, end: date) -> list[Txn]:
    """The real accounts' transactions to ``end`` (one typed ahead has not happened yet): a Model
    portfolio has no thesis and keeps no rule."""
    models = {a.id for a in store.accounts() if a.kind == "model"}
    return [t for t in store.transactions() if t.account_id not in models and t.day <= end]


# Theses


class LedgerThesisIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    why: str = Field(min_length=1, max_length=500, description="Why it was bought")
    sell_when: str = Field(default="", max_length=500, description="What would make the user sell")
    review: date | None = Field(
        default=None, description="When to look at it again; null: Settings > Portfolio's months on"
    )


class LedgerThesis(BaseModel):
    """One version of a symbol's thesis; it holds until the next."""

    written: date
    why: str
    sell_when: str
    review: date


class LedgerSymbolThesis(BaseModel):
    symbol: str
    held: bool = Field(description="In a real account today")
    bought: date | None = Field(description="The first buy (or opening lot) of it")
    versions: list[LedgerThesis] = Field(description="The newest first; empty: none written")


class LedgerTheses(BaseModel):
    symbols: list[LedgerSymbolThesis] = Field(
        description="Every symbol held, and every other one with a thesis"
    )
    next_review: date = Field(description="A review's day when none is picked")


class LedgerReview(BaseModel):
    symbol: str
    review: date


def _next_review(settings: AppSettings) -> date:
    return add_months(israel_today(), settings.portfolio.thesis_months)


def _review(body: LedgerThesisIn, settings: AppSettings) -> date:
    review = body.review or _next_review(settings)
    if review < israel_today():
        raise LedgerRefusedError(f"The review's day, {review}, has passed")
    return review


@router.get("/theses", response_model=LedgerTheses)
def theses(store: Store, settings: Settings) -> LedgerTheses:
    written, txns = store.theses(), _real(store, israel_today())
    held = {h.symbol for h in book.run(txns, lambda _: None).holdings.values() if h.lots}
    bought: dict[str, date] = {}
    for t in reversed(book.ordered(txns)):
        if t.symbol is not None and t.kind in ("buy", "opening_lot"):
            bought[t.symbol] = t.day
    return LedgerTheses(
        symbols=[
            LedgerSymbolThesis(
                symbol=s,
                held=s in held,
                bought=bought.get(s),
                versions=[
                    LedgerThesis(
                        written=israel_day(v.written),
                        why=v.why,
                        sell_when=v.sell_when,
                        review=v.review,
                    )
                    for v in reversed(written.get(s, []))
                ],
            )
            for s in sorted(held | written.keys())
        ],
        next_review=_next_review(settings),
    )


# A symbol may have a slash (BRK/B).
@router.post("/theses/{symbol:path}", status_code=HTTPStatus.NO_CONTENT)
def write_thesis(symbol: Symbol, body: LedgerThesisIn, store: Store, settings: Settings) -> None:
    """A new version of the symbol's thesis: written, edited, or the same text for another year."""
    review = _review(body, settings)
    store.add_thesis(symbol.strip().upper(), body.why, body.sell_when, review)


@router.delete("/theses/{symbol:path}", status_code=HTTPStatus.NO_CONTENT)
def delete_thesis(symbol: Symbol, store: Store) -> Response:
    """Every version of it (the page asks first)."""
    if not store.delete_thesis(symbol.strip().upper()):
        raise LedgerNotFoundError(f"No thesis of {symbol}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.get("/reviews", response_model=list[LedgerReview])
def reviews(store: Store, settings: Settings) -> list[LedgerReview]:
    """The held symbols whose thesis is due a look, the oldest first (Today's line)."""
    due = [
        LedgerReview(symbol=s.symbol, review=s.versions[0].review)
        for s in theses(store, settings).symbols
        if s.held and s.versions and s.versions[0].review <= israel_today()
    ]
    return sorted(due, key=lambda r: r.review)


# Rules


class LedgerRuleCost(BaseModel):
    """What the trades made against the index, in the view's currency: a buy's symbol less the
    index, a sale's index less the symbol; null: too few on a side."""

    months: int
    kept: int
    broke: int
    kept_mean: float | None
    broke_mean: float | None
    gap: float | None = Field(description="The broken's mean less the kept's")
    low: float | None = Field(description="Of the 95% interval")
    high: float | None
    told: bool = Field(description="The interval leaves 0 out")


class LedgerRuleTrades(BaseModel):
    kept: int = 0
    broke: int = 0
    unread: int = Field(default=0, description="Trades whose number could not be read")
    over: float | None = Field(
        default=None, description="The commission rule's: paid above the limit, in the view"
    )
    costs: list[LedgerRuleCost] = []


class LedgerRule(BaseModel):
    rule: RuleName
    value: float | None = Field(description="Its limit; null: off")
    changed: date | None = Field(description="The day it was switched, or its limit changed")
    first: float = Field(description="The limit offered when it is switched on")
    least: float
    most: float
    since: LedgerRuleTrades = Field(description="The trades of the days it was on, by its limit")
    before: LedgerRuleTrades = Field(description="The other trades, by today's limit")


class LedgerBroken(BaseModel):
    rule: RuleName
    number: float
    limit: float
    since: bool = Field(description="The rule was on that day; false: judged by today's")


class LedgerBreach(BaseModel):
    """A trade that broke a rule."""

    account_id: int
    day: date
    symbol: str
    side: Side
    broken: list[LedgerBroken]
    reason: str


class LedgerRules(BaseModel):
    index: str | None = Field(description="Its display name; null: no prices")
    rules: list[LedgerRule]
    breaches: list[LedgerBreach] = Field(default=[], description="The newest first")
    min_trades: int = Field(default=aft.MIN_SALES, description="On each side, for a cost")
    warnings: list[str] = []


class LedgerRuleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float | None = Field(description="Its limit from today on; null: off")


def _history(store: LedgerStore) -> dict[RuleName, list[own.Version]]:
    saved = store.rules()
    return {r: [own.Version(israel_day(w), v) for w, v in saved.get(r, [])] for r in own.NAMES}


def _facts(
    store: LedgerStore, txns: Sequence[Txn], days: Sequence[date], m: Market, written: Iterable[str]
) -> own.Facts:
    """``written``: symbols whose thesis is typed with the trade, as of today."""
    accounts = perf.accounts_of(engine_accounts(store, store.accounts()), None)
    parts = [perf.values(a, txns, days, m.price_of, m.x) for a in accounts]
    total = perf.together(parts, len(days))
    whole = perf.in_view(total, m.x, "ILS")[0]
    first = {s: israel_day(v[0].written) for s, v in store.theses().items()}
    worlds: dict[perf.View, aft.World] = {
        c: aft.World(days, m.x, m.price_of, c) for c in ("ILS", "USD")
    }

    def share(symbol: str, day: date) -> float | None:
        i = (day - days[0]).days
        if symbol not in total.holdings or whole[i] <= perf.EMPTY:
            return None
        return float(100.0 * perf.in_view(total.holdings[symbol], m.x, "ILS")[0][i] / whole[i])

    def world(symbol: str) -> aft.World:
        prices = m.price_of(symbol)
        return worlds["USD" if prices is None else prices.currency]

    return own.Facts(world, share, {s: israel_today() for s in written} | first)


def _days(txns: Sequence[Txn], end: date) -> list[date]:
    return perf.calendar(min(t.day for t in txns), end)


def _side(
    rule: RuleName,
    judged: Sequence[own.Judged],
    gaps: Mapping[tuple[own.Key, int], float],
    world: aft.World | None,
) -> LedgerRuleTrades:
    """The trades of ``rule`` on one side of its day."""
    out = LedgerRuleTrades(
        kept=sum(j.broke is False for j in judged),
        broke=sum(j.broke is True for j in judged),
        unread=sum(j.broke is None for j in judged),
    )
    if rule == "fee":
        out.over = sum(
            (j.trade.fee - j.limit / 100 * j.trade.amount)
            * world.cash(j.trade.currency, j.trade.day)
            for j in judged
            if j.broke and world is not None
        )
        return out  # a commission is no reason for what the price did later
    for months in aft.HORIZONS:
        kept, broke = (
            [
                (j.trade.day, gaps[j.trade.key, months])
                for j in judged
                if j.broke is side and (j.trade.key, months) in gaps
            ]
            for side in (False, True)
        )
        c = own.cost_of(kept, broke, months)
        out.costs.append(LedgerRuleCost(months=months, told=c.told, **asdict(c)))
    return out


@router.get("/rules", response_model=LedgerRules)
def portfolio_rules(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    currency: Annotated[Literal["ILS", "USD"], Query()] = "ILS",
    index: Annotated[str, Query(min_length=1, max_length=32)] = DEFAULT_INDEX,
) -> LedgerRules:
    """Every rule with the trades of every real account that kept and broke it, and what breaking it
    cost. A rule that is off has its limit and nothing more."""
    today = israel_today()
    history, txns = _history(store), _real(store, today)
    info = symbol_info(universe, index.strip().upper())
    judged: list[own.Judged] = []
    gaps: dict[tuple[own.Key, int], float] = {}
    warnings: list[str] = []
    world: aft.World | None = None
    if any(v and v[-1].limit is not None for v in history.values()) and txns:
        days = _days(txns, today)
        m = market(store, universe, service, macro, days)
        if info is not None and m.price_of(info.symbol) is None:
            info = None
        warnings += m.warnings
        if info is None:
            warnings.append(f"No bars of the index {index}")
        judged = own.judge(own.numbers(txns, _facts(store, txns, days, m, ())), history)
        world = aft.World(days, m.x, m.price_of, currency)
        for t in {j.trade.key: j.trade for j in judged}.values():
            for months in aft.HORIZONS:
                other = None if info is None else info.symbol
                gap = own.paid(t, months, other, world)
                if gap is not None:
                    gaps[t.key, months] = gap
        if world.missing:
            names = ", ".join(sorted(world.missing))
            warnings.append(f"No close near a day of a comparison: {names}")
    rules: list[LedgerRule] = []
    for name, rule in own.RULES.items():
        mine = [j for j in judged if j.rule == name]
        versions = history[name]
        rules.append(
            LedgerRule(
                rule=name,
                value=versions[-1].limit if versions else None,
                changed=versions[-1].day if versions else None,
                first=rule.first,
                least=rule.least,
                most=rule.most,
                since=_side(name, [j for j in mine if j.since], gaps, world),
                before=_side(name, [j for j in mine if not j.since], gaps, world),
            )
        )
    said = store.answers()
    found: dict[own.Key, LedgerBreach] = {}
    for j in judged:
        if j.broke:
            t = j.trade
            reason = said.get(t.key, ("", None))[0]
            row = LedgerBreach(
                account_id=t.account_id,
                day=t.day,
                symbol=t.symbol,
                side=t.side,
                broken=[],
                reason=reason,
            )
            found.setdefault(t.key, row).broken.append(_broken(j))
    return LedgerRules(
        index=None if info is None else info.display or info.symbol,
        rules=rules,
        breaches=list(reversed(found.values())),
        warnings=warnings,
    )


def _broken(j: own.Judged) -> LedgerBroken:
    return LedgerBroken(rule=j.rule, number=j.number or 0.0, limit=j.limit, since=j.since)


@router.put("/rules/{rule}", status_code=HTTPStatus.NO_CONTENT)
def save_rule(rule: RuleName, body: LedgerRuleIn, store: Store) -> None:
    """The rule from today on; the trades before today stay judged as they were."""
    r = own.RULES[rule]
    if body.value is not None and not r.least <= body.value <= r.most:
        raise LedgerRefusedError(f"A limit from {r.least:g} to {r.most:g}")
    store.save_rule(rule, body.value)


class LedgerCheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction: LedgerTransactionIn
    thesis: bool = Field(default=False, description="One is written with it, today")
    instead: int = Field(default=0, description="The saved transaction it changes; 0: a new one")


@router.post("/rules/check", response_model=list[LedgerBroken])
def check_rules(
    body: LedgerCheckIn, store: Store, universe: Symbols, service: Bars, macro: Macro
) -> list[LedgerBroken]:
    """The rules a buy or a sale not saved yet would break, with the rows of its trade that are;
    only rules that were on that day. Nothing is written."""
    # A new one is the last of its day, as it will be once saved: its number in the month is by the
    # order.
    txn = typed(body.transaction, store, body.instead)
    txn = replace(txn, id=body.instead or sys.maxsize)
    accounts = {a.id: a.kind for a in store.accounts()}
    history = _history(store)
    if (
        txn.kind not in ("buy", "sell")
        or accounts.get(txn.account_id) in (None, "model")  # None: deleted since
        or all(own.in_force(v, txn.day) is None for v in history.values())
    ):
        return []
    end = max(israel_today(), txn.day)
    txns = [*(t for t in _real(store, end) if t.id != body.instead), txn]
    days = _days(txns, end)
    m = market(store, universe, service, macro, days)
    facts = _facts(store, txns, days, m, [txn.symbol or ""] if body.thesis else ())
    key = (txn.account_id, txn.day, txn.symbol, txn.kind)
    mine = [(t, got) for t, got in own.numbers(txns, facts) if t.key == key]
    return [_broken(j) for j in own.judge(mine, history) if j.broke and j.since]


# What the user said of a trade


class LedgerAnswerIn(BaseModel):
    """What is sent is saved; the other stays."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    account_id: int
    day: date
    symbol: str = Field(min_length=1, max_length=40)
    side: Side
    reason: str = Field(default="", max_length=300, description="Why it broke a rule")
    as_written: bool | None = Field(
        default=None, description="Sold for the reason the thesis has; null: not answered"
    )


class LedgerSaid(BaseModel):
    account_id: int
    day: date
    symbol: str
    side: Side
    reason: str
    as_written: bool | None


@router.get("/answers", response_model=list[LedgerSaid])
def list_answers(store: Store) -> list[LedgerSaid]:
    """What was said of each trade: the form that changes one starts from it (UI2)."""
    return [
        LedgerSaid(account_id=a, day=d, symbol=s, side=k, reason=reason, as_written=as_written)
        for (a, d, s, k), (reason, as_written) in store.answers().items()
    ]


@router.put("/answers", status_code=HTTPStatus.NO_CONTENT)
def save_answer(body: LedgerAnswerIn, store: Store) -> None:
    key = (body.account_id, body.day, body.symbol.upper(), body.side)
    if all(t.key != key for t in own.trades(store.transactions())):
        raise LedgerNotFoundError(f"No {body.side} of {body.symbol} on {body.day}")
    store.save_answer(key, body.model_dump(include={"reason", "as_written"}, exclude_unset=True))


class LedgerTradeIn(BaseModel):
    """A buy or a sale typed with what the user has to say of it, saved together."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    transaction: LedgerTransactionIn
    thesis: LedgerThesisIn | None = None
    reason: str = Field(default="", max_length=300)
    as_written: bool | None = None


@router.post("/trades", response_model=LedgerTransaction, status_code=HTTPStatus.CREATED)
def add_trade(
    body: LedgerTradeIn, store: Store, universe: Symbols, settings: Settings
) -> LedgerTransaction:
    """The transaction as ``POST /ledger/transactions`` saves it, with the words: all or none."""
    t = typed(body.transaction, store)
    if t.kind not in ("buy", "sell") or t.symbol is None:
        raise LedgerRefusedError("Only a buy or a sale has a thesis or a reason")
    one = body.thesis
    thesis = None if one is None else (one.why, one.sell_when, _review(one, settings))
    said: dict[str, str | bool | None] = {}
    if body.reason:
        said["reason"] = body.reason
    if body.as_written is not None:
        said["as_written"] = body.as_written
    key = (t.account_id, t.day, t.symbol, t.kind)
    return save(t, store, universe, Words(key, thesis, said))
