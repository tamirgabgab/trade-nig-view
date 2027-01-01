"""``POST /api/ledger/wait`` (TX3, ADR 0311): each holding sold today beside the same sale on a
later day that changes its tax (``app.ledger.wait``), and how far the price may move meanwhile.

Computed and returned: nothing is written or sent, and no sale is recommended. Personal, as the
ledger: no Claude tool reads it (CLAUDE.md §10).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from math import copysign
from typing import Literal, Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols
from app.api.ledger_papers import half_results
from app.api.ledger_sale import Desk, no_cost, taxed_whole
from app.api.ledger_year_end import LedgerHoldingKey
from app.errors import DataUnavailableError
from app.ledger import advance as adv
from app.ledger import book, wait
from app.ledger.book import Currency
from app.ledger.bought_back import AGORA
from app.ledger.sale import Sale, Seller
from app.ledger.tax import Income, Taxed
from app.models.settings import PortfolioSettings
from app.planner.refinance_history import boi_rate

router = APIRouter(prefix="/ledger", tags=["ledger"])

Turn = Literal["year", "half", "bought_back"]


class LedgerWaitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    holding: LedgerHoldingKey | None = Field(
        default=None, description="This one alone, with its days that change little too"
    )
    units: float | None = Field(
        default=None, gt=0, le=1e12, description="Of `holding`; null: all of it"
    )

    @model_validator(mode="after")
    def of_a_holding(self) -> Self:
        if self.units is not None and self.holding is None:
            raise ValueError("Units of no holding")
        return self


class LedgerWaitSide(BaseModel):
    """The sale on one day, at today's price and dollar; shekels."""

    year: int = Field(description="The tax year it is in")
    gross: float
    fee: float
    tax: float = Field(description="What it adds to its year's tax; below 0: saved")
    stays: float = Field(description="`gross` less the fee and the tax, a saving in it")
    unused: float = Field(description="What it adds to the loss its year does not use")
    advance: float | None = Field(
        description="What it adds to its half-year's advance (below 0: takes off), by the law as "
        "the tax papers count it; null: the tax is withheld with the sale"
    )
    advance_due: date | None


class LedgerWaitPast(BaseModel):
    share: float = Field(description="Of the periods, a fraction")
    periods: int = Field(description="One from each daily close: they overlap")
    since: date


class LedgerWaitDay(BaseModel):
    """A later day, against a sale today; shekels."""

    turn: Turn
    day: date = Field(description="The first day of the change")
    days: int = Field(description="From today")
    last: date | None = Field(
        description="The last day to sell before it, the year's by the bank's answer; null: ask it"
    )
    later: LedgerWaitSide
    worth: float = Field(
        description="What stays more than of a sale today, an unused loss worth nothing. Of "
        "`bought_back`, if today's loss at risk is refused"
    )
    worth_used: float = Field(
        description="The same, with gains next year just enough to use every loss"
    )
    even: float | None = Field(
        description="The price, in the holding's currency, that makes `worth` 0; 0: any price "
        "leaves waiting ahead; null: none does"
    )
    even_used: float | None = Field(description="The price that makes `worth_used` 0")
    past: LedgerWaitPast | None = Field(
        description="How often its closes moved to `even` or beyond in as many days; null: no "
        "move, or not enough of a past"
    )
    put_off: float | None = Field(
        description="The interest, until the later day, of the advance both sales have; not in "
        "`worth`. null: the tax is withheld with the sale, or no rate is known"
    )


class LedgerWaitLine(BaseModel):
    account_id: int
    symbol: str
    currency: Currency
    held: float
    units: float
    price: float
    now: LedgerWaitSide
    at_risk: float = Field(description="Of today's loss, what was bought again near today")
    now_refused: float = Field(description="What stays today if that loss is refused")
    late: bool = Field(
        description="By the bank's answer, or while it is not known, a sale today may be in the "
        "next year's report"
    )
    days: list[LedgerWaitDay]


class LedgerWait(BaseModel):
    lines: list[LedgerWaitLine] = Field(
        description="Those a day changes by `least` or more, the most first"
    )
    least: float = Field(description="Settings > Tax's smallest saving listed")
    max_days: int = Field(description="The longest wait shown (Settings > Tax)")
    advances: bool = Field(description="A holding is in an account with no tax withheld")
    rate_pct: float | None = Field(
        description="The yearly rate of an advance put off: typed, or the Bank of Israel's last; "
        "null: neither"
    )
    inflation_pct: float
    next_income: float | None = Field(
        description="Next year's income, when another than this year's was typed and counts"
    )
    warnings: list[str]


class _Waits:
    """Today's desk, and what Settings > Tax says of a later day. ``law``: the same desk by the
    law, which an advance is always counted by."""

    def __init__(self, desk: Desk, law: Desk, own: PortfolioSettings, rate: float | None) -> None:
        self.desk, self.law, self.own, self.rate = desk, law, own, rate
        self.withholds = desk.withholds()
        base, year = desk.base, desk.day.year
        self.next_base = base
        #: Next year's own, when it is typed and this year's is counted: both sides or neither.
        self.next_income = own.incomes_ils.get(year + 1) if base.incomes else None
        if self.next_income is not None:
            following = Income(self.next_income, year + 1)
            self.next_base = replace(base, incomes=[*base.incomes, following])
        #: Next year's income and nothing else: what a gain pays there, a loss carried on saves.
        self.after = replace(
            self.next_base, pieces=[], dividends=[], interest=[], paid=(), carried=None
        )

    def base(self, year: int) -> Taxed:
        return self.desk.base if year == self.desk.day.year else self.next_base

    def sale(self, seller: Seller, units: float, price: float, day: date) -> Sale:
        """On ``day``, at today's index and the inflation typed since."""
        ahead = (1 + self.own.wait_inflation_pct / 100) ** ((day - self.desk.day).days / 365)
        return replace(seller, indexes=replace(seller.indexes, ahead=ahead)).sell(units, price)

    def side(
        self, seller: Seller, units: float, price: float, day: date, *, refused: bool = False
    ) -> wait.Side:
        """The sale on ``day``; ``refused``: with no loss at risk counted."""
        sale = self.sale(seller, units, price, day)
        counted = self.desk.counted([(seller, sale)], day)
        got = self.base(day.year).added(day.year, counted.without if refused else counted.sold)
        return wait.Side(sale.gross_ils, sale.fee_ils, got.tax, got.left)

    def saves(self, loss: float) -> float:
        """What gains next year just enough to use ``loss`` would have paid, the surtax in it;
        below 0 with it: what a loss less does not save."""
        rules, year = self.after.rules, self.desk.day.year + 1
        if not (rules.set_off and rules.carry):
            return 0.0
        return copysign(self.after.added(year, [(date(year, 12, 31), abs(loss), False)]).tax, loss)

    def even(
        self,
        seller: Seller,
        units: float,
        price: float,
        day: date,
        first: wait.Side,
        *,
        refused: bool,
        gains: bool,
    ) -> float | None:
        """The price on ``day`` that leaves what ``first`` does; with ``gains``, later ones use
        what either leaves unused."""

        def stays(q: float) -> float:
            side = self.side(seller, units, q, day, refused=refused)
            return side.stays + (self.saves(side.unused - first.unused) if gains else 0.0)

        return wait.even_price(stays, first.stays, price)

    def at_risk(self, seller: Seller, units: float, price: float, day: date) -> float:
        return self.desk.counted([(seller, seller.sell(units, price))], day).at_risk

    def advance(
        self, key: tuple[int, str], units: float, price: float, day: date, *, refused: bool = False
    ) -> float:
        """What the sale on ``day`` adds to its half-year's advance, or takes off it."""
        law, half = self.law, adv.half_of(day)
        seller = law.sellers[key]
        counted = law.counted([(seller, self.sale(seller, units, price, day))], day)
        sold = counted.without if refused else counted.sold
        carried = law.base.year(half.year).carried_in
        nets = [
            adv.advances(
                half_results(law.ground, self.withholds, half.year, more),
                carried,
                self.own.advance_losses,
                law.base.rules,
            )[half.half - 1].net
            for more in ((), zip(counted.of, sold, strict=True))
        ]
        return (nets[1] - nets[0]) * law.base.gains_rate

    def turns(
        self, key: tuple[int, str], units: float, price: float
    ) -> Iterator[tuple[Turn, date, date | None]]:
        """The next day of each kind, with the last day before it."""
        desk, seller = self.desk, self.desk.sellers[key]
        today, year = desk.day, desk.day.year
        if self.at_risk(seller, units, price, today) >= AGORA:
            # The days after its last buy, one typed ahead too: within them some of it is at risk.
            last_buy = max(
                t.day
                for t in desk.today.txns
                if t.symbol == key[1] and t.kind in {"buy", "opening_lot"}
            )
            for n in range(1, (last_buy - today).days + desk.ground.backs.days + 2):
                day = today + timedelta(days=n)
                if self.at_risk(seller, units, price, day) < AGORA:
                    yield "bought_back", day, day - timedelta(days=1)
                    break
        if not self.withholds[key[0]] and today < date(year, 7, 1):
            yield "half", date(year, 7, 1), date(year, 6, 30)
        last = None if desk.venue(key[1], seller.currency) == "fund" else desk.last_day(key)
        yield "year", date(year + 1, 1, 1), last

    def line(
        self, key: tuple[int, str], units: float, price: float, least: float
    ) -> LedgerWaitLine:
        """``key`` sold today, and on each of its days that changes ``least`` or more."""
        desk, seller = self.desk, self.desk.sellers[key]
        today = desk.day
        now = self.side(seller, units, price, today)
        refused = self.side(seller, units, price, today, refused=True)
        pays = not self.withholds[key[0]]
        due = adv.half_of(today).due

        def advance(day: date, *, refused: bool = False) -> float | None:
            return self.advance(key, units, price, day, refused=refused) if pays else None

        def shown(side: wait.Side, day: date, advance: float | None) -> LedgerWaitSide:
            return LedgerWaitSide(
                year=day.year,
                gross=side.gross,
                fee=side.fee,
                tax=side.tax,
                stays=side.stays,
                unused=side.unused,
                advance=advance,
                advance_due=adv.half_of(day).due if pays else None,
            )

        days: list[LedgerWaitDay] = []
        for turn, day, last in self.turns(key, units, price):
            if (day - today).days - 1 > self.own.max_wait_days:
                continue
            risky = turn == "bought_back"
            first = refused if risky else now
            later = self.side(seller, units, price, day, refused=risky)
            worth = later.stays - first.stays
            used = worth + self.saves(later.unused - first.unused)
            a, b = advance(today, refused=risky), advance(day, refused=risky)
            put_off, moved = None, abs((b or 0.0) - (a or 0.0))
            if a is not None and b is not None and self.rate is not None:
                put_off = wait.put_off(a, b, self.rate, (adv.half_of(day).due - due).days)
            if max(abs(worth), abs(used), abs(put_off or 0.0), moved) < max(least, AGORA):
                continue

            even = even_used = price
            if abs(worth) >= AGORA:
                even = self.even(seller, units, price, day, first, refused=risky, gains=False)
            if abs(used - worth) < AGORA:
                even_used = even
            elif abs(used) >= AGORA:
                even_used = self.even(seller, units, price, day, first, refused=risky, gains=True)
            days.append(
                LedgerWaitDay(
                    turn=turn,
                    day=day,
                    days=(day - today).days,
                    last=last,
                    later=shown(later, day, b),
                    worth=worth,
                    worth_used=used,
                    even=even,
                    even_used=even_used,
                    past=self.past(key[1], seller.currency, even, price, (day - today).days),
                    put_off=put_off,
                )
            )
        return LedgerWaitLine(
            account_id=key[0],
            symbol=key[1],
            currency=seller.currency,
            held=seller.held.units,
            units=units,
            price=price,
            now=shown(now, today, advance(today)),
            at_risk=self.at_risk(seller, units, price, today),
            now_refused=refused.stays,
            late=today > desk.last_day(key),
            days=days,
        )

    def past(
        self, symbol: str, currency: Currency, even: float | None, price: float, days: int
    ) -> LedgerWaitPast | None:
        """By its bars, when they are in the holding's currency: prices typed are not a past."""
        prices = self.desk.today.market.price_of(symbol)
        if prices is None or prices.typed or prices.currency != currency:
            return None
        if even is None or even in (0.0, price):
            return None
        got = wait.past(prices.days, prices.close, even / price, days)
        return got and LedgerWaitPast(
            share=got.share, periods=got.periods, since=date.fromordinal(got.since)
        )


@router.post("/wait", response_model=LedgerWait)
def now_or_wait(
    body: LedgerWaitIn,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
) -> LedgerWait:
    """Each holding sold today, beside the same sale on the next days that change its tax. Nothing
    is written."""
    desk = Desk(store, universe, service, macro, settings)
    desk.need_dollars()
    own = settings.portfolio
    warnings = [*desk.today.warnings, *desk.no_index]
    withholds = desk.withholds()
    advances = any(not (s.terms.exempt or withholds[a]) for (a, _), s in desk.sellers.items())
    rate = own.wait_rate_pct
    if rate is None and advances:
        try:
            rate = boi_rate(desk.day, macro) * 100
        except DataUnavailableError as exc:
            warnings.append(f"No Bank of Israel rate ({exc.detail}): type one for an advance")
    law = desk
    if advances and own.tax_base != "law":
        by_law = own.model_copy(update={"tax_base": "law"})
        by_law = settings.model_copy(update={"portfolio": by_law})
        law = Desk(store, universe, service, macro, by_law, today=desk.today)
    waits = _Waits(desk, law, own, None if rate is None else rate / 100)
    keys, least = list(desk.sellers), own.min_saving_ils
    if body.holding is not None:
        key = (body.holding.account_id, body.holding.symbol.strip().upper())
        if key not in desk.sellers:
            raise LedgerNotFoundError(f"No {key[1]} held in account {key[0]}")
        keys, least = [key], 0.0
    lines: list[LedgerWaitLine] = []
    no_price: list[str] = []
    unknown: set[str] = set()
    for key in keys:
        seller, price = desk.sellers[key], desk.lines[key].price
        units = body.units or seller.held.units
        if units > seller.held.units * (1 + book.UNITS_RTOL):
            raise LedgerRefusedError(f"Only {seller.held.units:g} units of {key[1]} are held")
        if seller.terms.exempt:
            continue
        if price is None:
            no_price.append(f"{key[1]} ({desk.today.names[key[0]]})")
            continue
        if not taxed_whole(seller, seller.sell(units, price)):
            unknown.add(key[1])
            continue
        line = waits.line(key, units, price, least)
        if line.days or body.holding is not None:
            lines.append(line)
    if no_price:
        warnings.append(f"No price, not in the list: {', '.join(no_price)}")
    return LedgerWait(
        lines=sorted(
            lines,
            key=lambda x: (
                -max(
                    (max(abs(d.worth), abs(d.worth_used), abs(d.put_off or 0.0)) for d in x.days),
                    default=0.0,
                )
            ),
        ),
        least=own.min_saving_ils,
        max_days=own.max_wait_days,
        advances=advances,
        rate_pct=rate,
        inflation_pct=own.wait_inflation_pct,
        next_income=waits.next_income,
        warnings=[*warnings, *no_cost(unknown)],
    )
