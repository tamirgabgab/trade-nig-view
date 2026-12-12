"""Sizing and the pre-trade check of a Trade plan drawing, a list and today's entries (DT4, DT5,
ADR 0126; ``app.analysis.position_size``, ``budget_split`` and ``pre_trade``).

* ``POST /api/trade-plan/size``: the drawing's size (every limit, the binding one, Kelly from the
  lower bound, the evidence ladder) at a fresh price, and its check (PASS or BLOCK).
* ``POST /api/trade-plan/check-list``: a list's budget split, each sized and checked in order as
  if each passed one had filled.
* ``GET``/``POST``/``DELETE /api/day-entries``: today's entries, a list kept in ``app.db``.

Paper only: a chosen paper account is read (its dollars, its positions), never written. Every
fresh price says where it came from and how old it is.
"""

from __future__ import annotations

import math
import uuid
from contextlib import suppress
from datetime import datetime
from functools import partial
from http import HTTPStatus
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.analysis import budget_split as bs
from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.analysis import why as wy
from app.api import size_why
from app.api.accounts import Book, account_book
from app.api.agents import AgentNotFoundError, Desk, clock, get_desk
from app.api.deps import LARGEST, get_bar_service, get_earnings, get_live_feed
from app.backtest.sizing import var99
from app.data import earnings as er
from app.data.bar_service import BarService, LiveMinutes
from app.data.day_move import FreshPrice, fresh_price
from app.display import fmt
from app.errors import ChartLabError
from app.models.layouts import DocumentName
from app.models.settings import CheckSettings, SizingSettings
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

router = APIRouter(tags=["trade-plan"])

Side = Literal["long", "short"]
#: Today's entries kept: older ones are dropped as the list is read.
KEEP_DAYS = 7


class DayEntryNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "day_entry_not_found"


def get_day_entries(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.day_entries)


class DayEntryIn(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    side: Side
    entry: float = Field(gt=0, le=LARGEST)
    stop: float = Field(gt=0, le=LARGEST)
    units: float = Field(gt=0, le=1e12)


class DayEntry(DayEntryIn):
    id: str
    time: int = Field(description="When it was added (UTC epoch s)")
    day: str = Field(description="Its trading day on the exchange's clock")


class EdgeIn(BaseModel):
    """DT1's numbers of the drawing's last History Run (its `all` and `recent` groups)."""

    target: int = Field(ge=0)
    stop: int = Field(ge=0)
    neither: int = Field(ge=0)
    low: float | None = Field(ge=0, le=1, description="The hit rate's interval, widened")
    high: float | None = Field(ge=0, le=1)
    win: float | None = Field(description="Mean net R of the target exits")
    loss: float | None = Field(description="Mean net R of the stop exits")
    recent_target: int = Field(ge=0)
    recent_stop: int = Field(ge=0)
    pbo: float | None = Field(default=None, ge=0, le=1, description="Null: not measured")


class SizeRequest(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    entry: float = Field(gt=0, le=LARGEST)
    stop: float = Field(gt=0, le=LARGEST)
    target: float = Field(gt=0, le=LARGEST)
    immediate: bool = Field(description="The entry is the last close now (no order, no replay)")
    account_id: DocumentName | None = Field(default=None, description="A paper account to read")
    edge: EdgeIn | None = Field(default=None, description="Null: no History Run (thin)")
    model: bool = Field(default=False, description="A model's ticket: no Kelly or ladder row")
    sizing: SizingSettings = Field(default_factory=SizingSettings)
    check: CheckSettings = Field(default_factory=CheckSettings)
    trade: er.TradeSpan | None = Field(
        default=None, description="The drawing's span, for the earnings warning (DT8); null: none"
    )
    odds_p: float | None = Field(
        default=None,
        ge=0,
        le=1,
        description="DT11's calibrated P(target before stop) from an Odds Run on this drawing and "
        "its last bar (DT14): under break-even it warns, never blocks; null: no warning",
    )


class LimitRow(BaseModel):
    id: ps.LimitId
    money: float | None = Field(description="A loss for the risk rows, a value for the others")
    units: float | None = Field(description="Null: off or not computed")


class CriterionOut(BaseModel):
    name: Literal["firings", "width", "agreement", "pbo"]
    value: float | None = Field(description="Null: not measured (skipped)")
    moderate: bool | None
    strong: bool | None


class LadderOut(BaseModel):
    level: ps.Level
    cap: float = Field(description="A share of the max loss a trade")
    criteria: list[CriterionOut] = Field(description="Empty: no History Run")


class ReasonOut(BaseModel):
    code: pt.Code
    block: bool
    text: str
    fix: str


class VerdictOut(BaseModel):
    passed: bool
    exit: bool = Field(description="The other side of a position held: only warned")
    reasons: list[ReasonOut]
    loss: float = Field(description="Its loss at the stop")
    day_risk: float = Field(description="Today's losses at the stops with this one")
    correlated: float = Field(description="Its loss and what correlated entries add")


class Counted(BaseModel):
    """An entry the check counted: today's list, or a paper account's position."""

    symbol: str
    side: Side
    loss: float
    today: bool
    source: Literal["list", "account"]
    no_stop: bool = Field(description="Its loss is the 1-day 99% VaR: the model has no stop")
    rho: float | None = Field(description="Its correlation to the ticket (null: not measured)")
    closed: bool = Field(
        default=False, description="Closed today: in the day's risk and trades, not the bet"
    )


class AccountOut(BaseModel):
    source: Literal["settings", "paper"]
    name: str | None
    equity: float
    cash: float


class SizeResponse(BaseModel):
    side: Side
    day: str = Field(description="Its trading day on the exchange's clock (today's entries')")
    fresh: FreshPrice
    price: float = Field(description="What it is sized at")
    resized: bool = Field(description="The fresh price moved it (the worse for the side)")
    reward_risk: float | None
    units: float
    binding: ps.LimitId | None
    rows: list[LimitRow]
    kelly: float | None = Field(description="f at the lower bound; null: no History Run")
    neither: float | None = Field(description="The firings' share hitting neither side")
    ladder: LadderOut
    refused: Literal["stop_side", "reward_risk"] | None
    account: AccountOut
    counted: list[Counted]
    check: VerdictOut
    explain: size_why.SizeExplain = Field(
        description="The why card (DT12): each limit's arithmetic, the "
        "stop where another limit binds, every rule of the check"
    )


def _side(entry: float, target: float) -> int:
    return 1 if target > entry else -1


def _account(
    desk: Desk, account_id: str | None, s: SizingSettings
) -> tuple[Book | None, AccountOut]:
    """The chosen paper account's book and dollars, else the Settings' account and cash."""
    if account_id is None:
        return None, AccountOut(source="settings", name=None, equity=s.account,
                                cash=s.cash or s.account)  # fmt: skip
    book = account_book(desk, account_id)
    if book is None:
        raise AgentNotFoundError(f"The account {account_id!r} has no run to read (or retired)")
    return book, AccountOut(source="paper", name=book.name, equity=book.equity, cash=book.cash)


def _entries(
    store: DocumentStore, book: Book | None, service: BarService, today: str, now: float
) -> tuple[list[pt.Entry], list[Counted]]:
    """Today's list and the account's positions, as the check counts them."""
    entries: list[pt.Entry] = []
    counted: list[Counted] = []
    for e in day_entries(store, now):
        if e.day != today:
            continue
        side = 1 if e.side == "long" else -1
        loss = e.units * abs(e.entry - e.stop)
        entries.append(pt.Entry(e.symbol, side, e.entry, e.stop, e.units, True, loss))
        counted.append(Counted(symbol=e.symbol, side=e.side, loss=loss, today=True,
                               source="list", no_stop=False, rho=None))  # fmt: skip
    for c in [] if book is None else book.closed:
        if pt.trading_day(service.resolve(c.symbol), c.entry_time) != today:
            continue
        side = "long" if c.side == 1 else "short"
        entries.append(
            pt.Entry(c.symbol, c.side, c.entry_price, None, 0.0, True, c.loss, closed=True)
        )
        counted.append(Counted(symbol=c.symbol, side=side, loss=c.loss, today=True,
                               source="account", no_stop=False, rho=None,
                               closed=True))  # fmt: skip
    for p in [] if book is None else book.positions:
        info = service.resolve(p.symbol)
        if p.stop is not None:
            loss = p.units * max((p.entry_price - p.stop) * p.side, 0.0)
        else:
            loss = p.units * p.price * _var99(service, info, p.side)
        on_day = pt.trading_day(info, p.entry_time) == today
        entries.append(
            pt.Entry(p.symbol, p.side, p.entry_price, p.stop, p.units, on_day, loss, held=True)
        )
        counted.append(
            Counted(
                symbol=p.symbol,
                side="long" if p.side == 1 else "short",
                loss=loss,
                today=on_day,
                source="account",
                no_stop=p.stop is None,
                rho=None,
            )
        )
    return entries, counted


def _var99(service: BarService, info: SymbolInfo, side: int) -> float:
    """A position's 1-day 99% VaR as a share of its value; 1 (all of it) without daily bars."""
    try:
        long_, short = var99(service.daily(info).frame)
        q = float((long_ if side == 1 else short)[-1])
    except (ChartLabError, ValueError, IndexError):
        return 1.0
    return q if math.isfinite(q) else 1.0


def _rho(service: BarService, a: str, b: str, days: int, now: float) -> float:
    """Two symbols' daily correlation up to now (NaN when either has no daily bars)."""
    if a == b:
        return 1.0
    try:
        fa = service.daily(service.resolve(a)).frame
        fb = service.daily(service.resolve(b)).frame
    except (ChartLabError, ValueError):
        return math.nan
    return ps.daily_rho(fa, fb, days, int(now))


def _edge(e: EdgeIn | None) -> ps.Edge | None:
    if e is None:
        return None
    return ps.Edge(e.target, e.stop, e.neither, e.low, e.high, e.win, e.loss,
                   e.recent_target, e.recent_stop, e.pbo)  # fmt: skip


def verdict_out(v: pt.Verdict) -> VerdictOut:
    return VerdictOut(
        passed=v.passed,
        exit=v.exit,
        reasons=[ReasonOut(code=r.code, block=r.block, text=r.text, fix=r.fix) for r in v.reasons],
        loss=v.loss,
        day_risk=v.day_risk,
        correlated=v.correlated,
    )


@router.post("/trade-plan/size", response_model=SizeResponse)
def post_size(
    body: SizeRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    live: Annotated[LiveMinutes | None, Depends(get_live_feed)],
    desk: Annotated[Desk, Depends(get_desk)],
    store: Annotated[DocumentStore, Depends(get_day_entries)],
    earnings: Annotated[DocumentStore, Depends(get_earnings)],
    now_: Annotated[datetime, Depends(clock)],
) -> SizeResponse:
    """The drawing's size at a fresh price and its pre-trade check (module docstring)."""
    now = now_.timestamp()
    info = service.resolve(body.symbol)
    side = _side(body.entry, body.target)
    fresh = fresh_price(service, live, info, now, body.sizing.quote_max_age_min)
    book, acct = _account(desk, body.account_id, body.sizing)
    account, cash = acct.equity, acct.cash
    today = pt.trading_day(info, now)
    entries, counted = _entries(store, book, service, today, now)
    days = body.sizing.correlation_days
    rho = [_rho(service, body.symbol, e.symbol, days, now) for e in entries]
    counted = [
        c.model_copy(update={"rho": r if math.isfinite(r) else None})
        for c, r in zip(counted, rho, strict=True)
    ]
    edge = _edge(body.edge)
    open_, open_rho = pt.open_bet(entries, rho, side)
    size_at = partial(
        ps.size,
        side=side,
        entry=body.entry,
        stop=body.stop,
        target=body.target,
        fresh=fresh.price if fresh.fresh and body.immediate else None,
        immediate=body.immediate,
        account=account,
        cash=cash,
        s=body.sizing,
        open_=open_,
        rho=open_rho,
        fractional=info.always_open,
        kelly_rows=not body.model,
    )
    sized = size_at(edge=None if body.model else edge)
    ticket = pt.Ticket(
        symbol=body.symbol,
        side=side,
        entry=sized.price,
        stop=body.stop,
        target=body.target,
        units=sized.units,
        price_age=fresh.age_s,
        kelly=None if body.model else sized.kelly,
        cap=1.0 if body.model else sized.ladder.cap,
        level=sized.ladder.level,
        rho=tuple(rho),
    )
    verdict = pt.check(ticket, entries, info, now, account, body.sizing, body.check)
    lad = sized.ladder
    checked = _with_earnings(verdict_out(verdict), earnings, info, body.trade)
    checked = with_odds(checked, body)
    card = size_why.explain(
        sized=sized,
        screen=size_at(edge=None),  # once the stop moves, the History Run no longer applies
        s=body.sizing,
        check=body.check,
        account=account,
        cash=cash,
        edge=None if body.model else edge,
        open_=open_,
        rho=open_rho,
        ticket=ticket,
        entries=entries,
        window=pt.window(info, now, body.check),
        verdict=verdict,
    )
    late = [r for r in checked.reasons if r.code == "earnings"]
    if late:
        card.rules.append(
            size_why.RuleOut.model_validate(
                wy.Rule("earnings", "warn", None, None, "==", "none", late[0].text),
                from_attributes=True,
            )
        )
    if body.odds_p is not None:
        even = break_even(body)
        under = [r for r in checked.reasons if r.code == "odds"]
        card.rules.append(
            size_why.RuleOut.model_validate(
                wy.Rule(
                    "odds",
                    "warn" if under else "pass",
                    body.odds_p,
                    even,
                    ">=",
                    "fraction",
                    under[0].text if under else "The calibrated probability reaches break-even",
                ),
                from_attributes=True,
            )
        )
    sides = None if edge is None else edge.sides + edge.neither
    return SizeResponse(
        side="long" if side == 1 else "short",
        day=today,
        fresh=fresh,
        price=sized.price,
        resized=sized.resized,
        reward_risk=sized.rr if math.isfinite(sized.rr) else None,
        units=sized.units,
        binding=sized.binding,
        rows=[LimitRow(id=r.id, money=r.money, units=r.units) for r in sized.rows],
        kelly=sized.kelly,
        neither=None if edge is None or not sides else edge.neither / sides,
        ladder=LadderOut(
            level=lad.level,
            cap=lad.cap,
            criteria=[
                CriterionOut(name=c.name, value=c.value, moderate=c.moderate, strong=c.strong)
                for c in lad.criteria
            ],
        ),
        refused=sized.refused,
        account=acct,
        counted=counted,
        check=checked,
        explain=card,
    )


def break_even(body: SizeRequest) -> float:
    """Break-even before costs on the drawing's own prices, 1 / (1 + R) (the Odds tab's number)."""
    risk = abs(body.entry - body.stop)
    reward = abs(body.target - body.entry)
    return 1 / (1 + reward / risk) if risk > 0 else 1.0


def with_odds(v: VerdictOut, body: SizeRequest) -> VerdictOut:
    """The check with DT11's probability (DT14): under break-even it is a reason that never
    blocks; at or above it (DT12's one rule, ``why.reaches``), or with none sent, nothing."""
    if body.odds_p is None:
        return v
    even = break_even(body)
    if wy.reaches(body.odds_p, even):
        return v
    reason = ReasonOut(
        code="odds",
        block=False,
        text=f"The calibrated probability {fmt(body.odds_p, 'fraction')} is under break-even "
        f"{fmt(even, 'fraction')} (before costs)",
        fix="Nothing to fix: a warning. A nearer stop or a farther target moves break-even; "
        "read the Odds tab's Why card",
    )
    return v.model_copy(update={"reasons": [*v.reasons, reason]})


EARNINGS_FIX = {
    "inside": "Exit before the report, or size for a gap past the stop",
    "unknown": "Enter the next report's date in the News tab",
}


def _with_earnings(
    v: VerdictOut, store: DocumentStore, info: SymbolInfo, span: er.TradeSpan | None
) -> VerdictOut:
    """The check with DT8's earnings warning: a reason that never blocks (inside or unknown)."""
    if span is None:
        return v
    found = er.check(store, info, span)
    if found.status not in EARNINGS_FIX:
        return v
    reason = ReasonOut(
        code="earnings", block=False, text=found.text, fix=EARNINGS_FIX[found.status]
    )
    return v.model_copy(update={"reasons": [*v.reasons, reason]})


class ListRow(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    entry: float = Field(gt=0, le=LARGEST)
    stop: float = Field(gt=0, le=LARGEST)
    target: float = Field(gt=0, le=LARGEST)
    weight: float = Field(default=1, ge=0, le=1e6)


class ListRequest(BaseModel):
    rows: Annotated[list[ListRow], Field(min_length=1, max_length=50)]
    budget: float = Field(gt=0, le=1e12, description="Split over the rows by their weights")
    account_id: DocumentName | None = None
    sizing: SizingSettings = Field(default_factory=SizingSettings)
    check: CheckSettings = Field(default_factory=CheckSettings)


class ListRowOut(BaseModel):
    symbol: str
    side: Side
    slice: float = Field(description="Its share of the budget")
    why: bs.Why | None
    fresh: FreshPrice
    units: float
    binding: ps.LimitId | Literal["slice"] | None
    check: VerdictOut


class ListResponse(BaseModel):
    room: float = Field(description="The budget less the cash buffer")
    unspent: float
    rows: list[ListRowOut]
    account: AccountOut


@router.post("/trade-plan/check-list", response_model=ListResponse)
def post_check_list(
    body: ListRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    live: Annotated[LiveMinutes | None, Depends(get_live_feed)],
    desk: Annotated[Desk, Depends(get_desk)],
    store: Annotated[DocumentStore, Depends(get_day_entries)],
    now_: Annotated[datetime, Depends(clock)],
) -> ListResponse:
    """The budget split over the rows, each sized at its slice and the limits (no History Run:
    thin), then checked in order: each passed row is taken as filled, so it counts in the next
    rows' open risk, cash, day's risk, trades and duplicates."""
    now = now_.timestamp()
    s = body.sizing
    book, acct = _account(desk, body.account_id, s)
    account = acct.equity
    minimum = ps.stricter_floor(s.min_slice_pct, s.min_slice_usd, body.budget)
    cap = ps.stricter(s.position_cap_pct, s.position_cap_usd, account)
    split = bs.split(body.budget, [r.weight for r in body.rows], s.cash_buffer_pct, cap, minimum)
    by_day: dict[str, list[pt.Entry]] = {}  # today's entries on each row's own calendar
    filled: list[pt.Entry] = []
    spent = 0.0
    out: list[ListRowOut] = []
    for row, part in zip(body.rows, split.slices, strict=True):
        info = service.resolve(row.symbol)
        today = pt.trading_day(info, now)
        if today not in by_day:
            by_day[today] = _entries(store, book, service, today, now)[0]
        held = by_day[today] + filled
        rho = [_rho(service, row.symbol, h.symbol, s.correlation_days, now) for h in held]
        side = _side(row.entry, row.target)
        fresh = fresh_price(service, live, info, now, s.quote_max_age_min)
        open_, open_rho = pt.open_bet(held, rho, side)
        sized = ps.size(side=side, entry=row.entry, stop=row.stop, target=row.target, fresh=None,
                        immediate=False, account=account, cash=max(acct.cash - spent, 0.0), s=s,
                        edge=None, open_=open_, rho=open_rho,
                        fractional=info.always_open)  # fmt: skip
        by_slice = ps.whole(part.amount / row.entry, info.always_open)
        units = min(sized.units, by_slice)
        ticket = pt.Ticket(
            row.symbol,
            side,
            row.entry,
            row.stop,
            row.target,
            units,
            fresh.age_s,
            cap=sized.ladder.cap,
            level=sized.ladder.level,
            rho=tuple(rho),
        )
        verdict = pt.check(ticket, held, info, now, account, s, body.check)
        if verdict.passed and not verdict.exit:
            filled.append(pt.Entry(row.symbol, side, row.entry, row.stop, units, True,
                                   verdict.loss))  # fmt: skip
            spent += units * row.entry
        out.append(
            ListRowOut(
                symbol=row.symbol,
                side="long" if side == 1 else "short",
                slice=part.amount,
                why=part.why,
                fresh=fresh,
                units=units,
                binding="slice" if by_slice < sized.units else sized.binding,
                check=verdict_out(verdict),
            )
        )
    return ListResponse(room=split.room, unspent=split.unspent, rows=out, account=acct)


def day_entries(store: DocumentStore, now: float) -> list[DayEntry]:
    """The list, oldest first; entries older than ``KEEP_DAYS`` are dropped as it is read."""
    out: list[DayEntry] = []
    for name, revision, _, document in store.list():
        entry = DayEntry.model_validate(document)
        if now - entry.time > KEEP_DAYS * 86_400:
            with suppress(ChartLabError):  # a request at the same moment pruned it first
                store.delete(name, revision)
        else:
            out.append(entry)
    return sorted(out, key=lambda e: e.time)


@router.get("/day-entries", response_model=list[DayEntry])
def get_day_entries_list(
    store: Annotated[DocumentStore, Depends(get_day_entries)],
    now: Annotated[datetime, Depends(clock)],
) -> list[DayEntry]:
    """Today's entries (and the last days', the screen shows today's)."""
    return day_entries(store, now.timestamp())


@router.post("/day-entries", response_model=DayEntry)
def add_day_entry(
    body: DayEntryIn,
    store: Annotated[DocumentStore, Depends(get_day_entries)],
    service: Annotated[BarService, Depends(get_bar_service)],
    now: Annotated[datetime, Depends(clock)],
) -> DayEntry:
    """Add an entry the user took (on paper): it counts in the day's risk, trades and duplicates."""
    at = now.timestamp()
    info = service.resolve(body.symbol)
    entry = DayEntry(
        **body.model_dump(),
        id=uuid.uuid4().hex[:12],
        time=int(at),
        day=pt.trading_day(info, at),
    )
    store.put(entry.id, 0, entry.model_dump())
    return entry


@router.delete("/day-entries/{entry_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_day_entry(
    entry_id: Annotated[str, Field(pattern=r"^[0-9a-f]{12}$")],
    store: Annotated[DocumentStore, Depends(get_day_entries)],
) -> None:
    found = store.get(entry_id)
    if found is None:
        raise DayEntryNotFoundError(f"No entry {entry_id!r} in today's entries")
    store.delete(entry_id, found[0])
