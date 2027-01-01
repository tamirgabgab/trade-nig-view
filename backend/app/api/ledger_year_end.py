"""``POST /api/ledger/year-end`` (RM2, ADR 0222): the holdings at a loss, what selling each of them
takes off this year's tax, and what the ones picked take off together (``app.ledger.year_end``).

A list to read: no endpoint here writes a trade, and nothing is sent anywhere (CLAUDE.md §10).
Personal, as the ledger: Claude reads it only with XY16's switch on.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.api.ledger import Store
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols, not_modelled
from app.api.ledger_sale import Desk, taxed_whole
from app.display import fmt
from app.ledger import bought_back as bb
from app.ledger.bought_back import AGORA
from app.ledger.sale import Sale, Seller
from app.ledger.tax import Sold
from app.ledger.tax_dates import last_days
from app.ledger.year_end import Saved, days_left, losing_lots, saved

router = APIRouter(prefix="/ledger", tags=["ledger"])


class LedgerHoldingKey(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: int = Field(ge=1)
    symbol: str = Field(min_length=1, max_length=40)


class LedgerYearEndIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    left_out: list[LedgerHoldingKey] = Field(
        default_factory=list[LedgerHoldingKey],
        max_length=1000,
        description="The lines not in `together`; the others all are",
    )


class LedgerLosingLots(BaseModel):
    """The lots at a loss of a holding that also has others, sold alone."""

    units: float
    loss: float = Field(description="Shekels")
    saving: float = Field(description="Off the year's tax, before the fee")
    oldest: bool = Field(
        description="A sale of a part takes them first; false: only if you prove to the assessing "
        "officer that they are the ones sold (regulation 5 of 2002)"
    )
    at_risk: float = Field(description="Of the loss, what was bought again near today")
    saving_without: float = Field(description="`saving` if no loss at risk counted")


class LedgerYearEndLine(BaseModel):
    """All of a holding sold today at its last close, alone; shekels."""

    account_id: int
    symbol: str
    units: float
    value: float
    loss: float = Field(description="What the year's tax counts, above 0")
    fee: float
    saving: float = Field(description="Off the year's tax, before the fee")
    at_risk: float = Field(description="Of the loss, what was bought again near today")
    saving_without: float = Field(description="`saving` if no loss at risk counted")
    lots: LedgerLosingLots | None = Field(description="null: no other sale of it saves more")


class LedgerYearEndNothing(BaseModel):
    """A holding that is down, or has a lot that is, and saves nothing sold whole."""

    account_id: int
    symbol: str
    fall: float = Field(description="Its value below its shekel cost; below 0: in profit")
    reason: str
    lots: LedgerLosingLots | None


class LedgerYearEndTogether(BaseModel):
    """The lines picked, all sold today; shekels."""

    count: int
    loss: float
    fees: float
    saving: float = Field(description="Not the lines' sum: they share the year's gains")
    dividends: float = Field(
        description="Of `saving`, the dividends' tax it returns: a loss carried on is set against "
        "later gains only"
    )
    used: float = Field(description="Of the loss, what the year uses")
    left: float = Field(description="The rest: carried on, or not counted (`carries`)")
    saving_without: float = Field(description="`saving` if no loss at risk counted")


class LedgerYearEndSlow(BaseModel):
    """The listed symbols with an earlier last day than `safe_day`, and the earliest of them."""

    symbols: list[str]
    safe_day: date
    late: bool


class LedgerYearEnd(BaseModel):
    as_of: date
    year: int
    days_left: int = Field(description="Until 31 December")
    safe_day: date = Field(
        description="New York's last day whose sale is in the year by the bank's answer in "
        "Settings > Tax; not known: whose sale also settles inside the year"
    )
    late: bool = Field(description="It is past: a sale today may be in the next year's report")
    slow: LedgerYearEndSlow | None = Field(description="Those with an earlier `safe_day`")
    late_symbols: list[str] = Field(description="Of `lines`, those whose own last day is past")
    min_saving: float = Field(description="A smaller saving is not a line (Settings > Tax)")
    carries: bool = Field(description="A loss nothing used goes on to later years")
    bought_back: bb.Rule
    bought_back_days: int
    lines: list[LedgerYearEndLine] = Field(description="Each alone, the largest saving first")
    nothing: list[LedgerYearEndNothing]
    together: LedgerYearEndTogether
    not_modelled: list[str]
    warnings: list[str]


def _ils(value: float) -> str:
    return fmt(value, "money", currency="ILS")


class _Holding:
    """All of a holding sold today at its last close."""

    def __init__(self, desk: Desk, seller: Seller, price: float, min_saving: float) -> None:
        self.desk, self.seller, self.min_saving = desk, seller, min_saving
        self.sale = sale = seller.sell(seller.held.units, price)
        cost = seller.held.cost_ils
        if cost is None:  # not known: at today's rate, for whether it is down at all
            cost = seller.held.cost * (seller.rate if seller.currency == "USD" else 1.0)
        self.fall = cost - sale.gross_ils
        self.counted = desk.counted([(seller, sale)], desk.day)
        self.saved = self.does(self.counted.sold)

    def does(self, sold: list[Sold]) -> Saved:
        return saved(self.desk.base, self.desk.day.year, sold)

    def enough(self, got: Saved, sale: Sale) -> bool:
        """Whether a sale's saving makes a line: over its fee, and the smallest of Settings."""
        return got.saving > max(sale.fee_ils, AGORA) and got.saving >= self.min_saving

    def lots(self) -> LedgerLosingLots | None:
        """The lots at a loss alone, when they save more than all of it does."""
        found = None if self.seller.terms.exempt else losing_lots(self.seller, self.sale)
        if found is None:
            return None
        counted = self.desk.counted([(found.seller, found.sale)], self.desk.day)
        got = self.does(counted.sold)
        more = got.saving - found.sale.fee_ils > self.saved.saving - self.sale.fee_ils + AGORA
        if not (more and self.enough(got, found.sale)):
            return None
        return LedgerLosingLots(
            units=found.sale.units,
            loss=got.loss,
            saving=got.saving,
            oldest=found.oldest,
            at_risk=counted.at_risk,
            saving_without=self.does(counted.without).saving,
        )

    def why_nothing(self) -> str | None:  # noqa: PLR0911 - one reason a return
        """Why selling it saves nothing, in a sentence; None when it is a line."""
        desk, s, year = self.desk, self.saved, self.desk.day.year
        rules = desk.base.rules
        if self.seller.terms.exempt:
            return "Its account pays no capital-gains tax, so its loss is not set against anything"
        if not taxed_whole(self.seller, self.sale):
            return "A lot has no shekel cost, so its loss is not known"
        every = self.does(self.counted.whole)  # with a loss that is not counted, too
        if every.loss < AGORA:
            return (
                "In profit as a whole"
                if self.fall < AGORA
                else "By the law it is not a loss: only the exchange rate or the index fell"
            )
        if self.enough(s, self.sale):
            return None
        if not rules.set_off:
            return "Settings > Tax sets no loss against gains"
        if every.loss - s.loss >= AGORA and (s.loss < AGORA or self.enough(every, self.sale)):
            return (
                f"Bought again near today: {_ils(self.counted.at_risk)} of its loss is not "
                "counted (Settings > Tax)"
            )
        if s.saving < AGORA:
            if s.left > s.loss - AGORA:
                rest = "it would be carried on" if rules.carry else "it would not be carried on"
                return f"Nothing left in {year} to set its loss against: {rest}"
            return f"It takes nothing off {year}'s tax: what its loss is set against owes none"
        if s.saving <= self.sale.fee_ils:
            return f"Saves {_ils(s.saving)}, not more than its fee of {_ils(self.sale.fee_ils)}"
        return f"Saves {_ils(s.saving)}, less than {_ils(self.min_saving)} (Settings > Tax)"


@router.post("/year-end", response_model=LedgerYearEnd)
def year_end(
    body: LedgerYearEndIn,
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
) -> LedgerYearEnd:
    """What selling the holdings at a loss would take off this year's tax. Nothing is written."""
    desk = Desk(store, universe, service, macro, settings)
    desk.need_dollars()
    year, least = desk.day.year, settings.portfolio.min_saving_ils
    out = {(k.account_id, k.symbol.strip().upper()) for k in body.left_out}
    lines: list[LedgerYearEndLine] = []
    nothing: list[LedgerYearEndNothing] = []
    picked: list[tuple[Seller, Sale]] = []
    alone: list[tuple[Seller, Sale]] = []  # at a loss, and saves nothing by itself
    no_price: list[str] = []
    for (account_id, symbol), seller in desk.sellers.items():
        price = desk.lines[account_id, symbol].price
        if price is None:
            no_price.append(f"{symbol} ({desk.today.names[account_id]})")
            continue
        h = _Holding(desk, seller, price, least)
        reason, lots = h.why_nothing(), h.lots()
        if reason is not None:
            if h.saved.loss >= AGORA and taxed_whole(seller, h.sale):
                alone.append((seller, h.sale))
            if h.fall >= AGORA or lots is not None:
                nothing.append(
                    LedgerYearEndNothing(
                        account_id=account_id, symbol=symbol, fall=h.fall, reason=reason, lots=lots
                    )
                )
            continue
        if (account_id, symbol) not in out:
            picked.append((seller, h.sale))
        lines.append(
            LedgerYearEndLine(
                account_id=account_id,
                symbol=symbol,
                units=h.sale.units,
                value=h.sale.gross_ils,
                loss=h.saved.loss,
                fee=h.sale.fee_ils,
                saving=h.saved.saving,
                at_risk=h.counted.at_risk,
                saving_without=h.does(h.counted.without).saving,
                lots=lots,
            )
        )
    counted = desk.counted(picked, desk.day)
    joint = saved(desk.base, year, counted.sold)
    warnings = [*desk.today.warnings, *desk.no_index]
    # A carried loss that covers the year's gains leaves each loss alone nothing to take off, and
    # several of them the dividends.
    more = saved(desk.base, year, desk.counted([*picked, *alone], desk.day).sold)
    extra = more.saving - joint.saving
    if extra >= max(least, sum(sale.fee_ils for _, sale in alone), AGORA):
        names = ", ".join(seller.held.symbol for seller, _ in alone)
        warnings.append(
            f"Each alone saves too little for the list, but sold with the lines picked they would "
            f"take off {_ils(extra)} more: {names}"
        )
    if no_price:
        warnings.append(f"No price, not in the list: {', '.join(no_price)}")
    safe = last_days("new_york", year).by(desk.bank)
    ends = {x.symbol: desk.last_day((x.account_id, x.symbol)) for x in (*lines, *nothing)}
    slow = {symbol: end for symbol, end in ends.items() if end < safe}
    return LedgerYearEnd(
        as_of=desk.day,
        year=year,
        days_left=days_left(desk.day),
        safe_day=safe,
        late=desk.day > safe,
        slow=LedgerYearEndSlow(
            symbols=sorted(slow), safe_day=min(slow.values()), late=desk.day > min(slow.values())
        )
        if slow
        else None,
        late_symbols=sorted({x.symbol for x in lines if ends[x.symbol] < desk.day}),
        min_saving=least,
        carries=desk.base.rules.carry,
        bought_back=desk.ground.backs.rule,
        bought_back_days=desk.ground.backs.days,
        lines=sorted(lines, key=lambda x: x.fee - x.saving),
        nothing=nothing,
        together=LedgerYearEndTogether(
            count=len(picked),
            loss=joint.loss,
            fees=sum(sale.fee_ils for _, sale in picked),
            saving=joint.saving,
            dividends=joint.dividends,
            used=joint.used,
            left=joint.left,
            saving_without=saved(desk.base, year, counted.without).saving,
        ),
        not_modelled=not_modelled(desk.base),
        warnings=warnings,
    )
