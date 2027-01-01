"""``/api/ledger/sale`` and ``/api/ledger/if-sold`` (RM1, ADR 0218): a sale of a real holding tried
out, and the portfolio if it were all sold today (``app.ledger.sale``, ``app.ledger.tax``). The
``Desk`` they stand on serves the year-end list too (``ledger_year_end``).

Computed and returned, nothing more: no endpoint here writes a trade, and nothing is sent anywhere
(CLAUDE.md §10). Personal, as the ledger: Claude tries a sale only with XY16's switch on.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import asdict, replace
from datetime import date
from typing import Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.api.ledger import LedgerNotFoundError, LedgerRefusedError, Store, symbol_info
from app.api.ledger_allocation import (
    Bars,
    Macro,
    Settings,
    Symbols,
    Today,
    indexes,
    not_modelled,
    risk_note,
    taxed,
)
from app.ledger import allocation as alloc
from app.ledger import book, tax
from app.ledger import bought_back as bb
from app.ledger.book import Currency
from app.ledger.sale import Sale, Seller, units_for
from app.ledger.tax_dates import BankYear, Venue, last_days, venue_of

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerSaleIn(BaseModel):
    """A holding, and the units to sell or the shekels wanted after the fee and the tax."""

    model_config = ConfigDict(extra="forbid")

    account_id: int = Field(ge=1)
    symbol: str = Field(min_length=1, max_length=40)
    units: float | None = Field(default=None, gt=0, le=1e12, description="The units to sell")
    net: float | None = Field(
        default=None, gt=0, le=1e12, description="Or the shekels wanted after the fee and the tax"
    )
    price: float | None = Field(
        default=None, gt=0, le=1e12, description="In its currency; null: the last close"
    )

    @model_validator(mode="after")
    def one_of_them(self) -> Self:
        if (self.units is None) == (self.net is None):
            raise ValueError("Give the units or the net amount, one of them")
        return self


class LedgerSaleLot(BaseModel):
    buy_day: date
    units: float
    proceeds: float = Field(description="Its share of the sale less the fee, in its currency")
    cost: float
    taxable: float | None = Field(description="In shekels; null: no shekel cost, not in the tax")


class LedgerSaleTax(BaseModel):
    """The sale in one tax year."""

    year: int
    tax: float = Field(
        description="The year's tax with the sale less the year's without it, in shekels; below "
        "0: what its loss saves"
    )
    gains: float = Field(description="Of it, the gains' tax")
    dividends: float = Field(description="Of it, dividend tax a loss no longer returns")
    surtax: float | None = Field(description="Of it, the surtax; null: no yearly income typed")
    carried_out: float = Field(description="The loss the year then hands on")
    net: float = Field(description="What stays in shekels (a saving is not in it)")
    at_risk: float = Field(
        description="Of the sale's loss, what was bought again near it (`bought_back`), in shekels"
    )
    tax_without: float = Field(description="`tax` if no loss at risk counted")


class LedgerSaleOther(BaseModel):
    """The same net amount from one holding."""

    account_id: int
    symbol: str
    units: float
    fee_ils: float
    tax: float
    net: float
    short: float = Field(description="Shekels missing after selling all of it (0: enough)")


class LedgerSale(BaseModel):
    account_id: int
    symbol: str
    currency: Currency
    held: float
    units: float
    price: float
    price_day: date | None = Field(description="The close's day; null: the price was given")
    gross: float
    fee: float
    gross_ils: float
    fee_ils: float
    exempt: bool = Field(description="The account pays no capital-gains tax")
    short: float = Field(description="Shekels missing after selling all of it (0: enough)")
    lots: list[LedgerSaleLot]
    now: LedgerSaleTax | None = Field(
        description="null: a lot has no shekel cost, so neither the tax nor what stays is known"
    )
    january: LedgerSaleTax | None = Field(
        description="The same sale and price in the next tax year"
    )
    others: list[LedgerSaleOther] = Field(
        description="With a net amount: every holding for the same amount, in the ledger's order"
    )
    bought_back: bb.Rule = Field(
        description="A loss whose symbol was bought again near the sale is counted, counted and "
        "marked, or not counted (Settings > Tax)"
    )
    bought_back_days: int
    late: bool = Field(
        description="By the bank's answer in Settings > Tax, or while it is not known, a sale "
        "today may be in the next year's report"
    )
    not_modelled: list[str]
    warnings: list[str]


class LedgerIfSoldLine(BaseModel):
    account_id: int
    symbol: str
    value: float
    gain: float | None = Field(description="Over its shekel cost; null: a lot has none")
    fee: float
    tax: float | None = Field(
        description="Of selling this holding alone; below 0: what its loss saves; null: a lot has "
        "no shekel cost, not known"
    )


class LedgerIfSold(BaseModel):
    """The real portfolio if it were all sold today, in shekels."""

    value: float
    fees: float
    tax: float = Field(
        description="Of selling everything together, on top of the year's sales; below 0: saved"
    )
    after_tax: float = Field(description="The value less the fees and the tax")
    holdings: list[LedgerIfSoldLine] = Field(
        description="Each alone: they do not add up to the tax, losses are set against gains"
    )
    whole: list[str] = Field(description="Counted at their whole value: funds, no known price")
    not_modelled: list[str]
    warnings: list[str]


class Desk:
    """The portfolio today with what a sale of any of its holdings needs (``day``: ``Today``'s;
    ``today``: one already read, for the same ledger by other settings)."""

    def __init__(
        self,
        store: Store,
        universe: Symbols,
        service: Bars,
        macro: Macro,
        settings: Settings,
        day: date | None = None,
        *,
        today: Today | None = None,
    ) -> None:
        self.today = today or Today(store, universe, service, macro, day)
        ix, self.no_index = indexes(macro, self.today.market, settings.portfolio.tax_base)
        self.indexes = ix
        self.ground = taxed(self.today, store, settings, ix)
        self.base = self.ground.base
        self.day = self.today.day
        #: What this year is counted with for the surtax, of Settings > Tax.
        self.income = tax.income_of(self.base.incomes, self.day.year)
        self.bank: BankYear = settings.portfolio.bank_year
        lots = book.run(self.today.txns, self.today.market.rate).holdings
        self.terms = self.today.terms
        #: The holdings of the accounts that trade, in the ledger's order.
        self.lines: dict[tuple[int, str], alloc.Position] = {}
        self.sellers: dict[tuple[int, str], Seller] = {}
        lines = {(p.account_id, p.symbol): p for p in self.today.lines}
        for key, held in sorted(lots.items()):
            if held.units > 0 and key in lines:
                whole = self.today.classify(key[1])[0] != "crypto"
                self.lines[key] = lines[key]
                self.sellers[key] = Seller(
                    held, self.terms[key[0]], ix, self.day, self.today.rate, whole
                )

    def withholds(self) -> dict[int, bool]:
        """Each taxed account, and whether Israel's tax is withheld in it."""
        return {a: held for a, held in self.today.withholds.items() if not self.terms[a].exempt}

    def venue(self, symbol: str, currency: Currency) -> Venue:
        """Where ``symbol``, kept in ``currency``, is sold."""
        return venue_of(symbol, symbol_info(self.today.universe, symbol), currency)

    def last_day(self, key: tuple[int, str]) -> date:
        """The last day whose sale of ``key`` is in this year, by the bank's answer."""
        venue = self.venue(key[1], self.sellers[key].currency)
        return last_days(venue, self.day.year).by(self.bank)

    def counted(self, sales: Iterable[tuple[Seller, Sale]], day: date) -> bb.Counted:
        """The sales' pieces for the tax of ``day``'s year, all sold on it: none of an exempt
        account's."""
        return self.ground.counted(
            [
                self.ground.row(
                    p if p.day == day else replace(p, day=day), v, exempt=seller.terms.exempt
                )
                for seller, sale in sales
                for p, v in sale.pieces
            ]
        )

    def taxes(self, seller: Seller, sale: Sale, day: date) -> LedgerSaleTax:
        counted = self.counted([(seller, sale)], day)
        got = self.base.added(day.year, counted.sold)
        return LedgerSaleTax(
            **asdict(got),
            net=sale.net(got.tax),
            at_risk=counted.at_risk,
            tax_without=self.base.added(day.year, counted.without).tax
            if counted.risks
            else got.tax,
        )

    def sell_all(self) -> tuple[dict[tuple[int, str], tuple[Seller, Sale]], float]:
        """Every holding with a price sold whole today, and the tax of selling them all together,
        on top of the year's sales (below 0: saved)."""
        sales = {
            key: (seller, seller.sell(seller.held.units, price))
            for key, seller in self.sellers.items()
            if (price := self.lines[key].price) is not None
        }
        sold = self.counted(sales.values(), self.day).sold
        return sales, self.base.added(self.day.year, sold).tax

    def sale_notes(self, sales: Mapping[tuple[int, str], tuple[Seller, Sale]]) -> list[str]:
        """What to know of the tax of ``sell_all``."""
        partly = {key[1] for key, sold in sales.items() if not taxed_whole(*sold)}
        risky = [
            key[1]
            for key, sold in sales.items()
            if taxed_whole(*sold) and self.counted([sold], self.day).at_risk > 0
        ]
        return [*self.no_index, *no_cost(partly), *risk_note(risky, self.ground.backs.rule)]

    def lacks_dollars(self) -> bool:
        """Whether a dollar of the portfolio has no rate."""
        in_dollars = any(p.currency == "USD" for p in self.today.lines)
        return (in_dollars and not self.today.market.known) or any(
            self.dollars_unknown(k) for k in self.sellers
        )

    def need_dollars(self) -> None:
        if self.lacks_dollars():
            raise LedgerRefusedError("No Bank of Israel dollar rate: dollars need it to be sold")

    def dollars_unknown(self, key: tuple[int, str], *, typed: bool = False) -> bool:
        """Whether the holding needs the Bank of Israel's rate and there is none: a dollar at one
        shekel would be nonsense. A holding in shekels needs it too when its bars are in dollars,
        unless its price was typed."""
        if self.today.market.known:
            return False
        bars = None if typed else self.today.market.price_of(key[1])
        return self.sellers[key].currency == "USD" or (bars is not None and bars.currency == "USD")

    def price_of(
        self, key: tuple[int, str], sold: tuple[int, str], typed: float | None
    ) -> float | None:
        """The price in ``key``'s currency: the last close, or for the symbol sold the typed one,
        which is in ``sold``'s currency (another account may hold the symbol in the other)."""
        if key[1] != sold[1] or typed is None:
            return self.lines[key].price
        x = {"USD": self.today.rate, "ILS": 1.0}
        return typed * x[self.sellers[sold].currency] / x[self.sellers[key].currency]

    def reach(self, seller: Seller, price: float, wanted: float) -> tuple[float, float]:
        """The units whose net is ``wanted``, and the shekels missing when all are not enough."""

        def net(units: float) -> float:
            return self.taxes(seller, seller.sell(units, price), self.day).net

        held = seller.held.units
        units = units_for(wanted, held, seller.step, net)
        return (held, wanted - net(held)) if units is None else (units, 0.0)


def taxed_whole(seller: Seller, sale: Sale) -> bool:
    """Whether the sale's tax counts every lot (a lot with no shekel cost is left out of it)."""
    return seller.terms.exempt or not sale.unknown


def no_cost(symbols: set[str]) -> list[str]:
    note = "a lot has no shekel cost: its tax is not known, and not counted"
    return [f"{s}: {note}" for s in sorted(symbols)]


def _others(
    desk: Desk, sold: tuple[int, str], wanted: float, typed: float | None
) -> tuple[list[LedgerSaleOther], list[str]]:
    """What ``wanted`` shekels take from every holding, and a line for the ones it cannot say."""
    others: list[LedgerSaleOther] = []
    no_price: list[str] = []
    no_cost: list[str] = []
    risky: list[str] = []
    for key, seller in desk.sellers.items():
        # With its account: the same symbol of another account may be in the list.
        holding = f"{key[1]} ({desk.today.names[key[0]]})"
        price = desk.price_of(key, sold, typed)
        if price is None:
            no_price.append(holding)
            continue
        if desk.dollars_unknown(key, typed=typed is not None and key[1] == sold[1]):
            continue
        units, short = desk.reach(seller, price, wanted)
        sale = seller.sell(units, price)
        if not taxed_whole(seller, sale):
            no_cost.append(holding)
            continue
        owed = desk.taxes(seller, sale, desk.day)
        if owed.at_risk > 0 and key != sold:  # the sale's own is in its table
            risky.append(holding)
        others.append(
            LedgerSaleOther(
                account_id=key[0],
                symbol=key[1],
                units=units,
                fee_ils=sale.fee_ils,
                tax=owed.tax,
                net=owed.net,
                short=short,
            )
        )
    left_out = [
        f"{why}, not in the list: {', '.join(symbols)}"
        for why, symbols in (("No price", no_price), ("A lot has no shekel cost", no_cost))
        if symbols
    ]
    return others, left_out + risk_note(risky, desk.ground.backs.rule)


@router.post("/sale", response_model=LedgerSale)
def try_sale(
    body: LedgerSaleIn,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
) -> LedgerSale:
    """A sale tried out: its lots, its fee, its tax now and in January, and what stays; with a
    net amount, the units it takes, from every holding. Nothing is written."""
    desk = Desk(store, universe, service, macro, settings)
    symbol = body.symbol.strip().upper()
    key = (body.account_id, symbol)
    seller = desk.sellers.get(key)
    if seller is None:
        raise LedgerNotFoundError(f"No {symbol} held in account {body.account_id}")

    typed = body.price is not None
    price = desk.price_of(key, key, body.price)
    if price is None:
        raise LedgerRefusedError(f"No price of {symbol}: type one")
    if desk.dollars_unknown(key, typed=typed):
        raise LedgerRefusedError("No Bank of Israel dollar rate: a sale in dollars needs it")
    held = seller.held.units
    short = 0.0
    if body.net is not None:
        units, short = desk.reach(seller, price, body.net)
    else:
        units = body.units or 0.0
        if units > held * (1 + book.UNITS_RTOL):
            raise LedgerRefusedError(f"Only {held:g} units of {symbol} are held")
    sale = seller.sell(units, price)
    known = taxed_whole(seller, sale)
    if body.net is not None and not known:
        raise LedgerRefusedError(
            f"{symbol}: a lot has no shekel cost, so the units for an amount are not known: "
            "type the units"
        )
    others, left_out = ([], []) if body.net is None else _others(desk, key, body.net, body.price)
    # The rates and the index, and the closes this answer stands on: no other holding's.
    closes = {symbol, *(o.symbol for o in others)}
    if typed:
        closes.remove(symbol)
    about = tuple(f"{s}: " for s in closes)
    warnings = [*desk.today.market.warnings, *desk.no_index]
    warnings += [w for w in desk.today.warnings if w.startswith(about)]
    warnings += left_out
    if not known:
        warnings += no_cost({symbol})
    prices = None if typed else desk.today.market.price_of(symbol)
    return LedgerSale(
        account_id=body.account_id,
        symbol=symbol,
        currency=seller.currency,
        held=held,
        units=units,
        price=price,
        price_day=None
        if prices is None or not len(prices.days)
        else date.fromordinal(int(prices.days[prices.at(desk.day.toordinal())])),
        gross=sale.gross,
        fee=sale.fee,
        gross_ils=sale.gross_ils,
        fee_ils=sale.fee_ils,
        exempt=seller.terms.exempt,
        short=short,
        lots=[
            LedgerSaleLot(
                buy_day=p.buy_day, units=p.units, proceeds=p.proceeds, cost=p.cost, taxable=v
            )
            for p, v in sale.pieces
        ],
        now=desk.taxes(seller, sale, desk.day) if known else None,
        january=desk.taxes(seller, sale, date(desk.day.year + 1, 1, 1)) if known else None,
        others=others,
        bought_back=desk.ground.backs.rule,
        bought_back_days=desk.ground.backs.days,
        late=desk.day > desk.last_day(key),
        not_modelled=not_modelled(desk.base),
        warnings=warnings,
    )


@router.get("/if-sold", response_model=LedgerIfSold)
def if_sold(
    store: Store, universe: Symbols, service: Bars, macro: Macro, settings: Settings
) -> LedgerIfSold:
    """Every holding sold today at its last close: the tax waiting in the portfolio, and its value
    after it. A fund and a holding with no price stay at their whole value, and are listed."""
    desk = Desk(store, universe, service, macro, settings)
    lines: list[LedgerIfSoldLine] = []
    desk.need_dollars()
    everything, together = desk.sell_all()
    for key, (seller, sale) in everything.items():
        line = desk.lines[key]
        cost = seller.held.cost_ils
        lines.append(
            LedgerIfSoldLine(
                account_id=key[0],
                symbol=key[1],
                value=line.value,
                gain=None if cost is None else line.value - cost,
                fee=sale.fee_ils,
                tax=desk.taxes(seller, sale, desk.day).tax if taxed_whole(seller, sale) else None,
            )
        )
    value = sum(p.value for p in desk.today.lines)
    fees = sum(x.fee for x in lines)
    whole = [f"{s} (no price)" for (_, s), p in desk.lines.items() if p.price is None]
    funds = {
        p.account_id
        for p in desk.today.lines
        if not p.tradable and (p.account_id, p.symbol) not in desk.lines
    }
    whole += sorted(desk.today.names[a] for a in funds)
    return LedgerIfSold(
        value=value,
        fees=fees,
        tax=together,
        after_tax=value - fees - max(together, 0.0),
        holdings=lines,
        whole=whole,
        not_modelled=not_modelled(desk.base),
        warnings=[*desk.today.warnings, *desk.sale_notes(everything)],
    )
