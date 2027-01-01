"""The tax if the portfolio were sold today, taken apart (WV8, ADR 0273): this year's tax with the
sales less this year's without them, each by the year's gains, the losses set against them and the
rates of Settings > Tax, down to each lot's sale. ``ledger_explain`` serves it."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Unpack

from app.api.ledger_sale import Desk
from app.explain import Fact, FactLink, Said, less, made, ruled, total
from app.ledger import bought_back as bb
from app.ledger import tax
from app.ledger.sale import Sale, Seller
from app.ledger.tax_year import only, own_side

if TYPE_CHECKING:
    from app.api.ledger_explain import Explainer

BY_LAW = "The rules of Settings > Tax"
SETTINGS = FactLink(to="settings", id="tax")
LAW: Said = {"currency": "ILS", "source": BY_LAW, "link": SETTINGS}

Sold = tuple[Seller, Sale]


def shekels(label: str, value: float, **said: Unpack[Said]) -> Fact:
    said |= {"kind": "money", "currency": "ILS"}
    return Fact(label=label, value=value, **said)


class TaxExplainer:
    """The facts of ``desk``'s sales, with ``explainer``'s prices and rates."""

    def __init__(self, explainer: Explainer, desk: Desk) -> None:
        desk.need_dollars()
        self.of = explainer
        self.desk = desk
        self.sales, self.together = desk.sell_all()
        #: The sale each piece sold today is of (``Desk.counted`` keeps today's pieces as they are).
        self.today = {id(p): sold for sold in self.sales.values() for p, _ in sold[1].pieces}

    def explain(self, number: str, key: tuple[int, str] | None) -> tuple[Fact | None, float | None]:
        """``number`` taken apart, and as the screen has it."""
        desk = self.desk
        value = sum(p.value for p in desk.today.lines)
        fees = sum(sale.fee_ils for _, sale in self.sales.values())
        if key is not None:
            sold = self.sales.get(key)
            if number != "tax" or sold is None or sold[1].unknown:
                return None, None
            alone = f"Tax if {key[1]} alone were sold today"
            return self.added(alone, [sold]), desk.taxes(*sold, desk.day).tax
        if number == "tax":
            return self.whole(), self.together
        if number == "fees":
            return self.fees(), fees
        left = self.of.headline("value", None)
        owed = self.whole()
        if self.together < 0:
            owed = shekels("Tax", 0.0, source="What the losses would save is not counted")
        after = value - fees - max(self.together, 0.0)
        return left and less("If all were sold today", left, [self.fees(), owed]), after

    def whole(self) -> Fact:
        fact = self.added("Tax if all were sold today", list(self.sales.values()))
        return fact.model_copy(update={"notes": self.desk.sale_notes(self.sales)})

    def of_year(
        self, number: str, year: int, account_id: int | None
    ) -> tuple[Fact | None, float | None]:
        """A number of the tax page's ``year`` (TX2), taken apart, and as the screen has it:
        ``year_tax`` of the whole year, or of an account whose bank closes it alone; ``year_own``
        of the accounts with no tax withheld."""
        desk, recorded = self.desk, self.desk.ground.recorded
        y = desk.base.year(year)
        if account_id is not None or number == "year_own":
            return self.part_of_year(number, y, account_id)
        match number:
            case "year_gains" | "year_losses":
                gains, losses = self.pieces(year, [recorded])
                rows, shown = (gains, y.gains) if number == "year_gains" else (losses, -y.losses)
                label = "Gains" if number == "year_gains" else "Losses"
                return (total(label, rows) if rows else None), shown
            case "year_dividends":
                paid = [
                    shekels(
                        f"Dividend {d.symbol}",
                        d.gross,
                        source="Your ledger, at the rate of its day",
                        day=d.day,
                        link=FactLink(to="day", id=d.day.isoformat()),
                    )
                    for d in self.desk.base.dividends
                    if d.day.year == year
                ]
                return (total("Dividends, before tax", paid) if paid else None), y.dividends
            case _:
                return self.year(f"The tax of {year}", year, [recorded]), y.due

    def part_of_year(
        self, number: str, y: tax.TaxYear, account_id: int | None
    ) -> tuple[Fact | None, float | None]:
        desk, recorded, year = self.desk, self.desk.ground.recorded, y.year
        withholds = desk.withholds()
        accounts = [row.piece.account_id for row in recorded.of]
        if account_id is None:
            own = own_side(desk.base, accounts, withholds, y)
            rows = self.mine(recorded, lambda a: a in withholds and not withholds[a])
            label = f"The tax of {year} in the accounts with none withheld"
            if not y.surtax:
                return self.year(label, year, [rows], own), own.year(year).due
            theirs = self.year("Without the surtax", year, [rows], own)
            return total(label, [theirs, self.surtax(y)]), own.year(year).due + y.surtax
        if number != "year_tax" or not withholds.get(account_id):
            return None, None
        bank = only(desk.base, accounts, year, lambda a: a == account_id)
        rows = self.mine(recorded, lambda a: a == account_id)
        label = f"The tax of {year} in {desk.today.names[account_id]} alone"
        return self.year(label, year, [rows], bank), bank.year(year).due

    # Fees

    def fees(self) -> Fact:
        rows = [self.fee(k[1], *sold) for k, sold in self.sales.items() if sold[1].fee > 0]
        nothing = shekels("Fees", 0.0, source="No fee is set for the accounts")
        return total("Fees of the sales", rows or [nothing])

    def fee(self, label: str, seller: Seller, sale: Sale) -> Fact:
        terms, c = seller.terms, seller.currency
        where, link = "Its account's Fees & tax", FactLink(to="portfolio", id="holdings")
        floor = Fact(
            label="The least it may be",
            value=terms.fee_floor(c, seller.rate),
            kind="money",
            currency=c,
            source=where,
            link=link,
        )
        share = Fact(
            label="Its share of the sale",
            value=terms.fee_pct,
            kind="share",
            source=where,
            link=link,
        )
        gross = made("Sold for", "product", self.gross(seller, sale), kind="money", currency=c)
        by_share = made("By its share", "product", [gross, share])
        rule = "The larger of the two"
        fee = ruled("Its fee", sale.fee, rule, [by_share, floor], currency=c)
        return self.of.in_shekels(fee, self.of.face.days[-1], label)

    def gross(self, seller: Seller, sale: Sale) -> list[Fact]:
        day = self.of.face.days[-1]
        price = self.of.price(seller.held, day)
        assert price is not None  # noqa: S101 - only a holding with a price is sold
        return [self.of.units(seller.held, day), price]

    # The year's tax

    def added(self, label: str, sales: Sequence[Sold]) -> Fact:
        """What ``sales`` add to this year's tax."""
        desk, year = self.desk, self.desk.day.year
        recorded = desk.ground.recorded
        sold = desk.counted(sales, desk.day)
        before = self.year("This year's tax without it", year, [recorded])
        after = self.year("This year's tax with it", year, [recorded, sold])
        return made(label, "difference", [after, before])

    @staticmethod
    def mine(counted: bb.Counted, mine: Callable[[int], bool]) -> bb.Counted:
        """``counted`` with the pieces of the accounts ``mine`` picks."""
        kept = [
            (row, sold)
            for row, sold in zip(counted.of, counted.sold, strict=True)
            if mine(row.piece.account_id)
        ]
        return replace(counted, of=[row for row, _ in kept], sold=[sold for _, sold in kept])

    def year(
        self, label: str, year: int, counted: Sequence[bb.Counted], base: tax.Taxed | None = None
    ) -> Fact:
        """A tax year: the tax of its gains, what its dividends and interest still owe or get
        back, and the surtax; ``base``: of some accounts only."""
        base = base or self.desk.base
        y = base.year(year, counted[1].sold if len(counted) > 1 else ())
        rate = Fact(
            label="Capital-gains tax",
            value=base.gains_rate,
            kind="share",
            source=BY_LAW,
            link=SETTINGS,
        )
        parts = [made("Tax of the gains", "product", [self.taxable(y, year, counted), rate])]
        if y.owed:
            rule = "Israel's part of what was received with no tax withheld here"
            parts.append(ruled("Owed on dividends and interest", y.owed, rule, [], **LAW))
        if y.refund:
            rule = "The dividends' Israeli tax that losses set against them return, below 0"
            parts.append(ruled("Returned on dividends", -y.refund, rule, [], **LAW))
        if y.surtax:
            parts.append(self.surtax(y))
        return total(label, parts)

    def surtax(self, y: tax.TaxYear) -> Fact:
        income = tax.income_of(self.desk.base.incomes, y.year) or tax.Income(0.0, y.year)
        inputs = [
            shekels("The year's gains, dividends and interest", y.capital, source=BY_LAW),
            shekels(
                f"Your income besides the portfolio, typed for {income.since}",
                income.amount,
                source="Settings > Tax",
                link=SETTINGS,
            ),
        ]
        rule = (
            "3% of what the two together pass the yearly threshold by, and 2% more of the "
            "first alone above it"
        )
        return ruled("Surtax", y.surtax or 0.0, rule, inputs, **LAW)

    def taxable(self, y: tax.TaxYear, year: int, counted: Sequence[bb.Counted]) -> Fact:
        """The year's gains less the losses set against them."""
        gains, losses = self.pieces(year, counted)
        made_gains = total("Gains", gains) if gains else shekels("Gains", 0.0, source="None sold")
        lost = bool(losses or y.carried_in)
        if not lost or math.isclose(made_gains.value, y.taxable, rel_tol=1e-12):
            return made_gains.model_copy(update={"label": "Taxable gains"})
        if y.carried_in:
            losses.append(
                shekels(
                    "Loss carried from earlier years",
                    y.carried_in,
                    source="Your ledger's earlier years, and the loss you typed",
                    link=FactLink(to="portfolio", id="income"),
                )
            )
        used = less(
            "Losses set against them",
            total("Losses", losses),
            [
                shekels("Set against dividends", y.against_dividends, source=BY_LAW, link=SETTINGS),
                shekels("Not used this year", y.left, source=BY_LAW, link=SETTINGS),
            ],
        )
        return less("Taxable gains", made_gains, [used])

    # A piece sold

    def pieces(self, year: int, counted: Sequence[bb.Counted]) -> tuple[list[Fact], list[Fact]]:
        """The gains and the losses of ``year``'s pieces, each above 0."""
        pieces = [
            (row, sold[1] or 0.0)
            for c in counted
            for row, sold in zip(c.of, c.sold, strict=True)
            if sold[0].year == year and sold[1]
        ]
        gains = [self.piece(row, v, abs) for row, v in pieces if v > 0]
        return gains, [self.piece(row, v, abs) for row, v in pieces if v < 0]

    def piece(self, row: bb.Row, counted: float, size: Callable[[float], float]) -> Fact:
        """A piece's gain or loss, above 0 either way (``size``): what it was sold for less what it
        cost, and what the index makes of it."""
        p, ix = row.piece, self.desk.indexes
        proceeds, cost, indexed = tax.shekels(p, ix)
        whole = row.taxable or 0.0
        sold = self.proceeds(row)
        paid = shekels(
            "Cost with its commission",
            cost or 0.0,
            source="Your ledger, at the rate of its day",
            day=p.buy_day,
            link=FactLink(to="day", id=p.buy_day.isoformat()),
        )
        first, second = (sold, paid) if whole >= 0 else (paid, sold)
        index = size((proceeds or 0.0) - (cost or 0.0)) - size(whole)
        rule = (
            "What the index added to the cost since the buy, up to the whole gain: not taxed"
            if whole >= 0
            else "What the index took off the cost since the buy: that part of the loss is none"
        )
        moved = ruled(
            "The index's part",
            index,
            f"{rule}. The index is the dollar for a dollar security, else the CPI",
            [shekels("Cost by the index", indexed, source=BY_LAW, link=SETTINGS), paid],
            **LAW,
        )
        others = [second, *([moved] if abs(index) > 1e-9 * abs(second.value) else [])]
        label = f"{p.symbol}, a lot bought"
        gain = less(label, first, others, day=p.buy_day)
        if math.isclose(counted, whole, rel_tol=1e-12):
            return gain
        part = Fact(
            label="Of it counted",
            value=counted / whole,
            kind="share",
            source=f"{BY_LAW}: the rest was bought again near the sale",
            link=SETTINGS,
        )
        return made(label, "product", [gain, part], day=p.buy_day)

    def proceeds(self, row: bb.Row) -> Fact:
        """What a piece was sold for, less its share of the commission, in shekels."""
        p = row.piece
        sold = self.today.get(id(p))
        if sold is None:
            net = Fact(
                label="Sold for, less the commission",
                value=p.proceeds,
                kind="money",
                currency=p.currency,
                source="Your ledger",
                day=p.day,
                link=FactLink(to="day", id=p.day.isoformat()),
            )
            return self.of.in_shekels(net, p.day)
        seller, sale = sold
        price = self.gross(seller, sale)[1]
        units = Fact(
            label="Units of this lot",
            value=p.units,
            kind="quantity",
            source="Your ledger, first in, first out",
            day=p.buy_day,
            link=FactLink(to="day", id=p.buy_day.isoformat()),
        )
        fee = Fact(
            label="Its share of the sale's fee",
            value=sale.fee * p.units / sale.units,
            kind="money",
            currency=p.currency,
            source="Its account's Fees & tax",
        )
        gross = made("Sold for", "product", [units, price], kind="money", currency=p.currency)
        return self.of.in_shekels(less("Sold for, less the fee", gross, [fee]), p.day)
