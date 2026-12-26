"""``/api/ledger/employer`` and ``/awards`` (RM10, ADR 0244): the shares the employer gave or sold,
RSU grants and ESPP purchases, beside the real portfolio: what vested, what selling it today would
leave after section 102's tax, and how much of everything the employer is (``app.ledger.employer``).

Typed by the user, or filled from the Planner's Equity tab. Personal: no Claude tool reads any of
it, XY16's switch on or off, and nothing here sells or advises (CLAUDE.md §10).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import date
from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Body, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api import equity_plan as plans
from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store
from app.api.ledger_allocation import (
    Bars,
    Macro,
    Settings,
    Symbols,
    Today,
    israel_today,
)
from app.api.ledger_sale import Desk
from app.data.universe import Universe
from app.display import fmt
from app.indicators.espp_price import rsu_reference
from app.ledger import employer as emp
from app.ledger.allocation import Position, groups_of
from app.ledger.book import UNITS_RTOL
from app.ledger.guard import State
from app.ledger.performance import STALE_DAYS
from app.models import equity as eq
from app.models.bars import SECONDS_PER_DAY, date_to_ts, ts_to_date
from app.models.settings import Equity
from app.models.synthetic import is_pair
from app.planner.deposits import add_months
from app.planner.equity_lots import espp_lots
from app.storage.ledger import LedgerStore

router = APIRouter(prefix="/ledger", tags=["ledger"])


class _Award(BaseModel):
    """An RSU grant or an ESPP purchase, in units and prices as they count today (after splits)."""

    model_config = ConfigDict(extra="forbid")

    kind: emp.Kind
    symbol: str = Field(min_length=1, max_length=20)
    day: date = Field(ge=date(1990, 1, 1), description="The grant's or the purchase's")
    units: float = Field(gt=0, le=1e9)
    price: float = Field(
        default=0.0, ge=0, le=1e9, description="Paid a unit, in the share's currency (an RSU's: 0)"
    )
    vest_years: int = Field(default=eq.VEST_YEARS, ge=1, le=10, description="An RSU's, as below")
    cliff_months: int = Field(default=eq.CLIFF_MONTHS, ge=0, le=24)
    vest_every: eq.VestEvery = Field(default=eq.VEST_EVERY, description="Months between tranches")
    sold: float = Field(default=0.0, ge=0, le=1e9, description="Units sold so far, the oldest")


class LedgerAwardIn(_Award):
    saved: date | None = Field(
        default=None,
        description="The day the units and the price count as of (a split after it is warned of); "
        "null: today, and for a correction the day it had",
    )


class LedgerVest(BaseModel):
    day: date
    units: float


class LedgerAward(_Award):
    id: int
    saved: date = Field(description="The day the units and the price count as of")
    held: float = Field(description="Vested and not sold")
    unvested: float
    value: float | None = Field(description="Of `held`, in shekels; null: no price")
    unvested_value: float | None
    capital_from: date = Field(
        description="The day the 24 months end: sold before it, the whole gain is work income"
    )
    next_vest: LedgerVest | None


class LedgerExposureCell(BaseModel):
    share: float = Field(description="Of everything in the column")
    name: str | None = Field(description="The holding, in the largest one's row")


class LedgerExposureRow(BaseModel):
    kind: emp.RowKind
    name: str | None
    cells: list[LedgerExposureCell | None] = Field(
        description="The portfolio alone, with what vested, with everything; null: nothing there"
    )


class LedgerEmployer(BaseModel):
    """In shekels, by today's closes."""

    awards: list[LedgerAward]
    value: float = Field(description="Of what vested and is held, before tax")
    unvested_value: float = Field(description="Lost if the user leaves: in no total")
    work: float = Field(description="Of selling what is held today, the work income")
    capital: float = Field(description="And the capital gain")
    tax: float = Field(
        description="Section 102's, on top of the yearly income and of the whole portfolio's sale"
    )
    after_tax: float
    income_known: bool = Field(
        description="A yearly income is typed (Settings > Tax); without one the work income is "
        "taxed at the top rate"
    )
    exposure: list[LedgerExposureRow]
    warnings: list[str]


class LedgerProposedAwards(BaseModel):
    awards: list[LedgerAwardIn]
    warnings: list[str]


@dataclass(frozen=True, slots=True)
class Shares:
    """The awards valued today: each one's units, and the shares as positions."""

    awards: list[emp.Award]
    held: dict[int, float]
    unvested: dict[int, float]
    #: Each symbol's price in shekels (none: no price).
    price: dict[str, float]
    vested_lines: list[Position]
    unvested_lines: list[Position]
    warnings: list[str]


def shares(store: LedgerStore, today: Today) -> Shares:
    """What the awards are today; a symbol is one position of what is held and one of the rest."""
    awards = store.awards()
    state = store.guard_state()  # the splits as the last daily check read them (RM4)
    splits = {} if state is None else State.model_validate_json(state).splits
    warnings = [
        emp.split_text(a, *s) for a in awards for s in emp.splits_since(a, splits, today.day)
    ]
    held = {a.id: sum(n for _, n in emp.held(a, today.day)) for a in awards}
    unvested = {a.id: a.units - emp.vested(a, today.day) for a in awards}
    price: dict[str, float] = {}
    lines: tuple[list[Position], list[Position]] = ([], [])
    for symbol in dict.fromkeys(a.symbol for a in awards):
        prices = today.market.price_of(symbol)
        if prices is None or not len(prices.close):
            warnings.append(f"{symbol} has no price: the employer's shares of it are not counted")
            continue
        if prices.currency == "USD" and not today.market.known:
            raise LedgerRefusedError(f"No Bank of Israel dollar rate: {symbol} is in dollars")
        last = date.fromordinal(int(prices.days[-1]))
        if (today.day - last).days > STALE_DAYS:
            warnings.append(f"{symbol}: price carried from {last}")
        close = float(prices.close[-1])
        price[symbol] = close * (today.rate if prices.currency == "USD" else 1.0)
        for units, out in zip((held, unvested), lines, strict=True):
            n = sum(units[a.id] for a in awards if a.symbol == symbol)
            if n > 0:
                out.append(
                    Position(
                        0,
                        symbol,
                        prices.currency,
                        n * price[symbol],
                        groups_of(
                            symbol,
                            today.classify(symbol),
                            ((prices.currency, 1.0),),
                            emp.ACCOUNT,
                        ),
                        n,
                        close,
                        tradable=True,
                    )
                )
    return Shares(awards, held, unvested, price, *lines, warnings)


def unknown_references(today: Today, got: Shares) -> list[str]:
    """Names the held awards with no reference value, whose whole gain counts as work income."""
    out: list[str] = []
    for a in got.awards:
        prices = today.market.price_of(a.symbol)
        if prices is not None and got.held[a.id] > 0 and emp.reference(a, prices) is None:
            out.append(
                f"{a.symbol} {a.day.isoformat()}: no closes before it for its reference value, so "
                "its whole gain counts as work income"
            )
    return out


def terms_of(equity: Equity) -> emp.Terms:
    e = equity.espp
    return emp.Terms(e.track, e.period_start, e.offering_months)


def linked(a: emp.Award, equity: Equity) -> bool:
    """``a``'s cost is linked to the CPI; never without a trustee, as in the Planner."""
    no_trustee = a.kind == "espp" and equity.espp.track == "3i"
    return equity.linkage == "cpi" and not no_trustee


def link_of(desk: Desk, a: emp.Award, currency: str, equity: Equity) -> emp.Link | None:
    """What ``a``'s cost is linked to the CPI by; None: it stays in its share's currency."""
    ix = desk.indexes
    rate = ix.rate(a.day) if currency == "USD" else 1.0
    if not linked(a, equity) or rate is None:
        return None
    return emp.Link(rate, ix.rise(a.day, desk.day))


def link_notes(desk: Desk, got: Shares, equity: Equity) -> list[str]:
    """What is missing to link the held awards to the CPI."""
    if equity.linkage == "currency":
        return []
    return [
        *desk.no_index,
        *(
            f"{a.symbol} {a.day.isoformat()}: no dollar rate on its day, so its cost stays in "
            "dollars"
            for a in got.awards
            if (p := desk.today.market.price_of(a.symbol)) is not None
            and got.held[a.id] > 0
            and linked(a, equity)
            and link_of(desk, a, p.currency, equity) is None
        ),
    ]


def sold_today(desk: Desk, got: Shares, equity: Equity) -> tuple[float, float]:
    """The work income and the capital gain of selling all that is held today."""
    today = desk.today
    work = capital = 0.0
    for a in got.awards:
        prices = today.market.price_of(a.symbol)
        if prices is None or a.symbol not in got.price:
            continue
        rate = got.price[a.symbol] / float(prices.close[-1])
        link = link_of(desk, a, prices.currency, equity)
        w, k = emp.parts(a, today.day, prices, rate, terms_of(equity), link)
        work += w
        capital += k
    return work, capital


def _besides(desk: Desk) -> tuple[float, float]:
    """The capital income of this year if the whole portfolio were sold too, and the loss it would
    leave unused (none when the rules set no loss off)."""
    everything = [
        (seller, seller.sell(seller.held.units, line.price))
        for key, seller in desk.sellers.items()
        if (line := desk.lines[key]).price is not None
    ]
    year = desk.day.year
    rows = desk.base.years(year, desk.counted(everything, desk.day).sold)
    set_off = desk.base.rules.set_off
    return next(((y.capital, y.left * set_off) for y in rows if y.year == year), (0.0, 0.0))


def _next(a: emp.Award, today: date) -> LedgerVest | None:
    return next((LedgerVest(day=d, units=n) for d, n in emp.tranches(a) if d > today), None)


@router.get("/employer", response_model=LedgerEmployer)
def employer_shares(
    store: Store, universe: Symbols, service: Bars, macro: Macro, settings: Settings
) -> LedgerEmployer:
    """The awards today, their tax if what is held were sold, and the exposure to the employer."""
    income = settings.portfolio.yearly_income_ils
    if not store.awards():
        return LedgerEmployer(
            awards=[],
            value=0,
            unvested_value=0,
            work=0,
            capital=0,
            tax=0,
            after_tax=0,
            income_known=income > 0,
            exposure=[],
            warnings=[],
        )
    desk = Desk(store, universe, service, macro, settings)
    desk.need_dollars()
    today, equity = desk.today, settings.equity
    got = shares(store, today)
    work, capital = sold_today(desk, got, equity)
    besides, unused = _besides(desk)
    owed = emp.tax(
        work,
        capital - unused,
        income if income > 0 else None,
        today.day.year,
        besides=besides,
        points=equity.points,
        insurance=equity.insurance,
    )
    value = sum(p.value for p in got.vested_lines)
    terms = terms_of(equity)
    return LedgerEmployer(
        awards=[
            LedgerAward(
                **asdict(a),
                held=got.held[a.id],
                unvested=got.unvested[a.id],
                value=None if a.symbol not in got.price else got.held[a.id] * got.price[a.symbol],
                unvested_value=None
                if a.symbol not in got.price
                else got.unvested[a.id] * got.price[a.symbol],
                capital_from=emp.capital_from(a, terms),
                next_vest=_next(a, today.day),
            )
            for a in got.awards
        ],
        value=value,
        unvested_value=sum(p.value for p in got.unvested_lines),
        work=work,
        capital=capital,
        tax=owed,
        after_tax=value - owed,
        income_known=income > 0,
        exposure=[
            LedgerExposureRow(
                kind=r.kind,
                name=r.name,
                cells=[None if c is None else LedgerExposureCell(**asdict(c)) for c in r.cells],
            )
            for r in emp.exposure(today.lines, got.vested_lines, got.unvested_lines)
        ],
        warnings=[
            *got.warnings,
            *unknown_references(today, got),
            *link_notes(desk, got, equity),
        ],
    )


def _award(body: LedgerAwardIn, universe: Universe, award_id: int = 0) -> emp.Award:
    """The award as it is saved, or a refusal."""
    info = universe.resolve(body.symbol.strip())
    if info is None or is_pair(info):
        raise LedgerRefusedError(f"{body.symbol} is not a symbol of ChartLab: add it first")
    if info.currency not in ("USD", "ILS"):
        raise LedgerRefusedError(f"{info.symbol} is in {info.currency}: only USD and ILS are read")
    today = israel_today()
    if body.day > today:
        raise LedgerRefusedError(f"{body.day.isoformat()} has not come yet")
    price = 0.0 if body.kind == "rsu" else body.price
    if body.kind == "espp" and price <= 0:
        raise LedgerRefusedError("Type what a unit was bought for: at 0 all of it is a gain")
    award = emp.Award(
        id=award_id,
        **body.model_dump(exclude={"symbol", "price", "saved"}),
        symbol=info.symbol,
        price=price,
        saved=min(body.saved or today, today),
    )
    if award.sold > emp.vested(award, today) * (1 + UNITS_RTOL):
        raise LedgerRefusedError(
            f"{award.sold:g} units sold, but only {emp.vested(award, today):g} have vested"
        )
    return award


@router.post("/awards", status_code=HTTPStatus.NO_CONTENT)
def add_awards(
    body: Annotated[list[LedgerAwardIn], Body(min_length=1, max_length=200)],
    store: Store,
    universe: Symbols,
) -> Response:
    """Saved together, or none of them."""
    store.add_awards([_award(a, universe) for a in body])
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.put("/awards/{award_id}", status_code=HTTPStatus.NO_CONTENT)
def save_award(award_id: int, body: LedgerAwardIn, store: Store, universe: Symbols) -> Response:
    old = next((a for a in store.awards() if a.id == award_id), None)
    if old is None:
        raise LedgerNotFoundError(f"No award {award_id}")
    award = _award(body, universe, award_id)
    store.save_award(award if body.saved else replace(award, saved=old.saved))
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.delete("/awards/{award_id}", status_code=HTTPStatus.NO_CONTENT)
def delete_award(award_id: int, store: Store) -> Response:
    if not store.delete_award(award_id):
        raise LedgerNotFoundError(f"No award {award_id}")
    return Response(status_code=HTTPStatus.NO_CONTENT)


def _grants(
    u: plans.RsuPlanIn, b: plans.Stock, today: date
) -> tuple[list[LedgerAwardIn], list[str]]:
    """The plan's grants made by ``today``; a value is whole units at its reference value."""
    out: list[LedgerAwardIn] = []
    warnings: list[str] = []
    for g in range(u.grants):
        day = add_months(u.start, 12 * g)
        if day > today:
            break
        units = u.grant
        if u.grant_in == "value":
            at = np.array([date_to_ts(day) // SECONDS_PER_DAY])
            value = float(rsu_reference(at, b.time // SECONDS_PER_DAY, b.close)[0])
            units = 0.0 if np.isnan(value) else float(round(u.grant / value))
        if units <= 0:
            warnings.append(f"{day.isoformat()}: no units known for the grant's value, left out")
            continue
        out.append(
            LedgerAwardIn(
                kind="rsu",
                symbol=u.symbol.upper(),
                day=day,
                units=units,
                vest_years=u.vest_years,
                cliff_months=u.cliff_months,
                vest_every=u.vest_every,
            )
        )
    return out, warnings


@router.post("/awards/proposed", response_model=LedgerProposedAwards)
def proposed_awards(
    body: plans.EquityPlanRequest,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
) -> LedgerProposedAwards:
    """The grants and the purchases the Equity tab's form had by today, for the user to correct and
    save: nothing is written, and nothing is taken as sold."""
    body = body.with_settings(settings.equity)
    warnings: list[str] = []
    fx = plans.boi_rate(body, service, macro, universe, warnings)
    out: list[LedgerAwardIn] = []
    if body.rsu is not None:
        b = plans.load_stock(body.rsu.symbol, service, universe, fx)
        out, missing = _grants(body.rsu, b, israel_today())
        warnings += missing
    if body.espp is not None:
        b = plans.load_stock(body.espp.symbol, service, universe, fx)
        lots = espp_lots(
            b.time,
            b.close,
            b.rate,
            plans.espp_plan(body.espp),
            plans.salary_of(body),
            dollars=b.currency == "USD",
        ).lots
        out += [
            LedgerAwardIn(
                kind="espp",
                symbol=body.espp.symbol.upper(),
                day=ts_to_date(int(b.time[bar])),
                units=n,
                price=paid,
            )
            for bar, n, paid in zip(
                lots.bar.tolist(), lots.shares.tolist(), lots.paid.tolist(), strict=True
            )
            if n > 0
        ]
    there = {(a.kind, a.symbol, a.day) for a in store.awards()}
    new = [a for a in out if (a.kind, a.symbol, a.day) not in there]
    if len(new) < len(out):
        warnings.append(f"{fmt(len(out) - len(new), 'count')} already here, left out")
    return LedgerProposedAwards(awards=new, warnings=warnings)
