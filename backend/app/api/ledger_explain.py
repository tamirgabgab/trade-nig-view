"""``GET /api/ledger/explain`` - where a number of the real portfolio comes from (WV8, ADR 0273):
the overview's and the holdings' numbers and the tax if all were sold today, each taken apart step
by step down to the transactions, the closes and the Bank of Israel's rates.

It reads what the numbers were computed from (``ledger_overview.Face``, ``ledger_sale.Desk``) and
their own functions' parts (``performance.unit_price``, a lot's row, a fund's ``Path``, the tax
year), so there is one computation. Each step is computed from the parts it shows
(:mod:`app.explain`), and the whole is held against the number on screen: one that does not make it
is refused, never shown.

Personal, as the ledger (CLAUDE.md §10): no Claude tool reads it.
"""

from __future__ import annotations

import math
from calendar import month_name
from collections.abc import Sequence
from datetime import date
from http import HTTPStatus
from itertools import groupby
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.ledger import LedgerNotFoundError, Store
from app.api.ledger_allocation import Bars, Macro, Settings, Symbols, israel_today
from app.api.ledger_explain_tax import TaxExplainer
from app.api.ledger_overview import Face
from app.api.ledger_sale import Desk
from app.errors import ChartLabError
from app.explain import Fact, FactLink, Said, less, made, total
from app.ledger import book
from app.ledger import day as last
from app.ledger import performance as perf
from app.ledger.book import Currency, Holding, Txn

router = APIRouter(prefix="/ledger", tags=["ledger"])

Number = Literal[
    "value",
    "day",
    "day_pct",
    "profit",
    "twr_pct",
    "gain",
    "gain_pct",
    "price",
    "weight_pct",
    "units",
    "average_cost",
    "cost",
    "cost_ils",
    "tax",
    "fees",
    "after_tax",
    "year_tax",
    "year_own",
    "year_gains",
    "year_losses",
    "year_dividends",
]
#: The ledger's words for its rows, as the screen has them.
KINDS: dict[str, str] = {
    "opening_lot": "Opening lot",
    "buy": "Buy",
    "sell": "Sell",
    "dividend": "Dividend",
    "interest": "Interest",
    "deposit": "Deposit",
    "withdrawal": "Withdrawal",
    "fee": "Fee",
    "tax": "Tax paid",
    "split": "Split",
    "fx": "Conversion",
    "balance": "Balance",
}
LEDGER = "Your ledger"
BANK = "Bank of Israel"


class ExplanationMismatchError(ChartLabError):
    status = HTTPStatus.INTERNAL_SERVER_ERROR
    code = "explanation_mismatch"


def on_day(day: date) -> FactLink:
    """The page of ``day``; a row typed ahead has none yet, and is seen among the holdings."""
    if day > israel_today():
        return FactLink(to="portfolio", id="holdings")
    return FactLink(to="day", id=day.isoformat())


def row(t: Txn, value: float, currency: Currency, label: str | None = None) -> Fact:
    """A transaction, as the money or the units it moved."""
    name = KINDS[t.kind] if t.symbol is None else f"{KINDS[t.kind]} {t.symbol}"
    return Fact(
        label=label or name,
        value=value,
        kind="money",
        currency=currency,
        source=LEDGER,
        day=t.day,
        link=on_day(t.day),
    )


class Explainer:
    """The facts of ``face``'s numbers."""

    def __init__(self, face: Face) -> None:
        self.face = face
        self.txns = book.ordered(face.txns)
        self.dollars = face.market.dollar()

    # Sources

    def rate(self, day: date) -> Fact:
        """The shekels per dollar the ledger counts ``day`` with."""
        value = float(self.face.x[(day - self.face.days[0]).days])
        said, mark = day, None
        if self.dollars is not None:
            at = self.dollars.at(day.toordinal())
            said = date.fromordinal(int(self.dollars.days[max(at, 0)]))
            if at < 0:
                mark = "The first rate known: there is none before it"
            elif (day - said).days > perf.STALE_DAYS:
                mark = "Old: no newer rate was read"
        return Fact(
            label="Dollar rate",
            value=value,
            kind="rate",
            currency="ILS",
            source=BANK,
            day=said,
            mark=mark,
        )

    def in_shekels(self, fact: Fact, day: date, label: str | None = None) -> Fact:
        """``fact`` at ``day``'s rate when it is in dollars; a product gets one more part."""
        label = label or fact.label
        if fact.currency == "ILS":
            return fact.model_copy(update={"label": label})
        whole = fact.how == "product"
        parts = [*(fact.parts if whole else [fact]), self.rate(day)]
        mark = fact.mark if whole else None
        return made(label, "product", parts, kind="money", currency="ILS", mark=mark)

    def price(self, h: Holding, day: date) -> Fact | None:
        """What a unit of ``h`` is worth on ``day``, in the holding's currency."""
        prices = self.face.market.price_of(h.symbol)
        rate = float(self.face.x[(day - self.face.days[0]).days])
        unit = perf.unit_price(prices, day, self.splits(h), h.currency, rate)
        if prices is None or unit is None:
            return None
        old = (day - unit.day).days > perf.STALE_DAYS
        if prices.typed:
            close = Fact(
                label="Price you typed",
                value=unit.close,
                kind="price",
                currency=prices.currency,
                source="Your prices",
                day=unit.day,
                mark=f"Typed by hand{', and not updated since' if old else ''}",
                link=FactLink(to="portfolio", id="holdings"),
            )
        else:
            close = Fact(
                label="Close",
                value=unit.close,
                kind="price",
                currency=prices.currency,
                provider=prices.source,
                day=unit.day,
                mark="Old: there is no newer close" if old else None,
                link=FactLink(to="chart", id=prices.symbol),
            )
        said: Said = {"kind": "price", "currency": h.currency}
        if unit.factor != 1.0:
            split = Fact(
                label="Splits since that close",
                value=unit.factor,
                kind="factor",
                source=LEDGER,
            )
            close = made("Price", "product", [close, split])
        if unit.rate is None:
            return close
        how = "quotient" if unit.over else "product"
        return made("Price", how, [close, self.rate(day)], **said)

    def splits(self, h: Holding) -> list[Txn]:
        return [
            t
            for t in self.txns
            if t.kind == "split" and (t.account_id, t.symbol) == (h.account_id, h.symbol)
        ]

    # A holding

    def held(self, key: tuple[int, str], day: date) -> Holding | None:
        """The holding at the end of ``day``."""
        if day >= self.face.days[-1]:
            return self.face.held.get(key)
        mine = [t for t in self.txns if t.account_id == key[0] and t.day <= day]
        return book.run(mine, self.face.market.rate).holdings.get(key)

    def units(self, h: Holding, day: date) -> Fact:
        """The units held at the end of ``day``: what was bought less what was sold since none
        was held, each in the units of after its splits."""
        rows: list[tuple[Txn, float, list[Txn]]] = []
        held = 0.0
        for t in self.txns:
            if (t.account_id, t.symbol) != (h.account_id, h.symbol) or t.day > day:
                continue
            if t.kind == "split":
                held *= t.ratio or 1.0
                rows = [(own, n, [*splits, t]) for own, n, splits in rows]
            elif t.kind in book.TRADES:
                n = -(t.units or 0.0) if t.kind == "sell" else t.units or 0.0
                held += n
                rows.append((t, n, []))
                if held <= book.UNITS_RTOL * abs(n):
                    rows, held = [], 0.0
        facts: list[Fact] = []
        for t, n, splits in rows:
            said: Said = {"kind": "quantity", "currency": None}
            own = row(t, n, h.currency, KINDS[t.kind]).model_copy(update=dict(said))
            ratios = [
                row(s, s.ratio or 1.0, h.currency, KINDS[s.kind]).model_copy(
                    update={"kind": "factor", "currency": None}
                )
                for s in splits
            ]
            facts.append(made(own.label, "product", [own, *ratios]) if ratios else own)
        return total("Units", facts)

    def cost(self, h: Holding, *, shekels: bool) -> Fact:
        """What the units held cost with their commissions, first in, first out."""
        lots: list[Fact] = []
        for lot in h.lots:
            t = lot.bought
            assert t is not None  # noqa: S101 - every lot of the book has its row
            paid = row(t, t.amount or 0.0, h.currency)
            if t.fee:
                fee = row(t, t.fee, h.currency, "Its commission")
                paid = made(paid.label, "sum", [paid.model_copy(update={"label": "Paid"}), fee])
            parts = [paid]
            whole = (t.amount or 0.0) + t.fee
            if whole > 0.0 and not math.isclose(lot.cost, whole, rel_tol=1e-12):
                parts.append(
                    Fact(
                        label="Of it still held",
                        value=lot.cost / whole,
                        kind="share",
                        source=f"{LEDGER}: the later sales took the first units bought",
                    )
                )
            if shekels and h.currency == "USD":
                parts.append(self.rate(t.day))
            said: Said = {"currency": "ILS" if shekels else h.currency, "day": t.day}
            lots.append(paid if len(parts) == 1 else made(paid.label, "product", parts, **said))
        return total("Cost", lots)

    def worth(self, key: tuple[int, str], day: date, label: str = "Value") -> Fact:
        """The holding's value at the end of ``day``, in shekels."""
        h = self.held(key, day)
        if h is None:
            return nothing(label, "none held")
        price = self.price(h, day)
        if price is None:
            cost = self.cost(h, shekels=False)
            cost = cost.model_copy(update={"mark": "No price: counted at its cost"})
            return self.in_shekels(cost, day, label)
        said: Said = {"kind": "money", "currency": h.currency}
        own = made(label, "product", [self.units(h, day), price], **said)
        return self.in_shekels(own, day)

    def holding_gain(self, key: tuple[int, str], label: str = "Gain") -> Fact:
        h = self.face.held[key]
        return less(label, self.worth(key, self.face.days[-1]), [self.cost(h, shekels=True)])

    def holding_day(self, m: last.Move, label: str = "Day's change") -> Fact:
        """The last session's change of a holding: its value at the two closes, and what was put
        in between them."""
        key, days = (m.account_id, m.symbol or ""), self.face.days
        if m.end < 0:
            return nothing(label, "not held yet at the last close")
        after = days[m.start] if m.start >= 0 else None
        now = self.worth(key, days[m.end], "Value at the last close")
        facts: list[Fact] = []
        if after is not None:
            before = self.worth(key, after, "Value at the close before it")
            facts.append(before.model_copy(update={"day": after}))
        put = [
            self.in_shekels(row(t, amount, c), t.day)
            for t in self.txns
            if (t.account_id, t.symbol) == key
            and (after is None or t.day > after)
            and t.day <= days[m.end]
            for c, amount in perf.put_into_holding(t)
        ]
        if put:
            facts.append(total("Put into it since", put))
        return less(label, now.model_copy(update={"day": days[m.end]}), facts)

    # An account's rest: its cash, or a fund

    def rest(self, account: perf.Account, i: int) -> tuple[float, float]:
        """Its shekels and dollars besides the holdings, at the end of day ``i``."""
        if i < 0:
            return 0.0, 0.0
        v = self.face.values[account.id]
        ils, usd = (
            float(whole[i]) - sum(float(part[i]) for part in parts)
            for whole, parts in (
                (v.ils, [h.ils for h in v.holdings.values()]),
                (v.usd, [h.usd for h in v.holdings.values()]),
            )
        )
        return ils, usd

    def cash(self, account: perf.Account) -> list[Fact]:
        """Its cash of today by currency, in shekels: every row that moved it."""
        out: list[Fact] = []
        mine = [t for t in self.txns if t.account_id == account.id]
        lacked = self.face.values[account.id].put_in
        currencies: tuple[Currency, ...] = ("ILS", "USD")
        for c in currencies:
            rows = [row(t, n, c) for t in mine for own, n in book.cash_moves(t) if own == c]
            if lacked.get(c, 0.0) > perf.EMPTY:
                rows.append(
                    Fact(
                        label="Put in, and not typed",
                        value=lacked[c],
                        kind="money",
                        currency=c,
                        source=LEDGER,
                        mark="The trades took more cash than the ledger has: counted as put in",
                    )
                )
            if rows:
                name = "Cash in shekels" if c == "ILS" else "Cash in dollars"
                cash = total(name, rows)
                if abs(cash.value) > perf.EMPTY:
                    out.append(self.in_shekels(cash, self.face.days[-1]))
        return out

    def fund(self, account: perf.Account) -> Fact:
        """What a fund is worth today: its last balance, the rows since and its basket's work."""
        path = self.face.values[account.id].path
        assert path is not None  # noqa: S101 - a fund is valued by its balances
        parts: list[Fact] = []
        if path.balance is not None:
            t, value = path.balance
            parts.append(row(t, value, account.currency, "Last balance you typed"))
        kept = {"deposit"} if account.basket and account.basket.fee_deposit > 0 else ()
        parts += [
            row(t, n, account.currency, "Deposit, less its fee" if t.kind in kept else None)
            for t, n in path.rows
        ]
        if account.basket is not None:
            of = [f"{s} {w:.0%}" for s, w in account.basket.members]
            missing = [w for w in self.face.values[account.id].warnings if w]
            parts.append(
                Fact(
                    label="What its basket made since, less its yearly fee",
                    value=path.grown,
                    kind="money",
                    currency=account.currency,
                    source=f"Computed day by day from the closes of {', '.join(of) or 'cash'}",
                    mark="; ".join(missing) or None,
                    link=FactLink(to="portfolio", id="performance"),
                )
            )
        name = self.face.names[account.id]
        return self.in_shekels(total(name, parts), self.face.days[-1])

    def account(self, a: perf.Account) -> Fact:
        name = self.face.names[a.id]
        if self.face.fund(a):
            return self.fund(a)
        lines = [
            self.worth(k, self.face.days[-1], k[1]) for k in sorted(self.face.held) if k[0] == a.id
        ]
        return total(name, [*lines, *self.cash(a)] or [nothing(name)])

    def rest_day(self, account: perf.Account, m: last.Move, label: str) -> Fact:
        """The last session's change of an account's cash, or of a fund."""
        days, x = self.face.days, self.face.x
        v = self.face.values[account.id]

        def at(i: int, label: str) -> Fact:
            ils, usd = self.rest(account, i)
            return Fact(
                label=label,
                value=ils + usd * float(x[max(i, 0)]),
                kind="money",
                currency="ILS",
                source=f"{LEDGER}, at that day's rate",
                day=days[max(i, 0)],
                link=on_day(days[max(i, 0)]),
            )

        own = list(v.holdings.values())
        came: list[Fact] = []
        for i in range(m.start + 1, m.end + 1):
            ils = float(v.flow_ils[i]) - sum(float(h.flow_ils[i]) for h in own)
            usd = float(v.flow_usd[i]) - sum(float(h.flow_usd[i]) for h in own)
            moved = ils + usd * float(x[i])
            if moved != 0.0:
                came.append(self.moved(i, moved))
        others = [at(m.start, "Before the session")]
        if came:
            others.append(total("Moved in since, less out", came))
        if m.corrected:
            others.append(
                Fact(
                    label="Corrected by the balance you typed",
                    value=m.corrected,
                    kind="money",
                    currency="ILS",
                    source=LEDGER,
                    day=days[m.end],
                    link=on_day(days[m.end]),
                )
            )
        now = at(m.end, "At its end")
        return made(label, "difference", [now, *others])

    def moved(self, i: int, value: float) -> Fact:
        """The money that came in or went out on the day ``i``."""
        day = self.face.days[i]
        return Fact(
            label="Money in" if value > 0 else "Money out",
            value=value,
            kind="money",
            currency="ILS",
            source=f"{LEDGER}, at that day's rate",
            day=day,
            link=on_day(day),
        )

    # The headline

    def name(self, account_id: int, symbol: str, chosen: Sequence[perf.Account]) -> str:
        """A line's name: with its account's, when there are several."""
        return symbol if len(chosen) == 1 else f"{symbol}, {self.face.names[account_id]}"

    def headline(self, number: Number, account_id: int | None) -> Fact | None:  # noqa: PLR0911 - one number a case
        face = self.face
        chosen = face.chosen(account_id)
        head = face.headline(account_id)
        match number:
            case "value":
                accounts = [f for a in chosen if (f := self.account(a)).value != 0.0]
                return total("Value", accounts or [nothing("Value")])
            case "day":
                return self.day(chosen, head.still)
            case "day_pct":
                if head.day.base <= perf.EMPTY:
                    return None
                return made(
                    "Day's change, percent",
                    "percent",
                    [self.day(chosen, head.still), self.base(chosen)],
                    kind="percent",
                    currency=None,
                )
            case "profit" if head.start is not None:
                value = self.headline("value", account_id)
                flows = self.flows(chosen)
                return less("Gain since the start", value or nothing("Value"), [flows])
            case "twr_pct" if head.start is not None:
                return self.returns(chosen, head.start)
            case "gain":
                return self.gain(chosen, head.no_gain)
            case "gain_pct" if head.gain_pct is not None:
                cost = total(
                    "Cost",
                    [
                        self.cost(face.held[k], shekels=True).model_copy(
                            update={"label": self.name(*k, chosen)}
                        )
                        for k in self.gained(chosen)
                    ],
                )
                parts = [self.gain(chosen, head.no_gain), cost]
                said: Said = {"kind": "percent", "currency": None}
                return made("Gain on what is held, percent", "percent", parts, **said)
            case _:
                return None

    def day(self, chosen: Sequence[perf.Account], still: Sequence[str]) -> Fact:
        rows: list[Fact] = []
        for a in chosen:
            for m in self.face.moves[a.id]:
                if m.prices + m.dollar == 0.0:
                    continue
                if m.symbol is not None:
                    rows.append(self.holding_day(m, self.name(a.id, m.symbol, chosen)))
                    continue
                name = self.face.names[a.id] if self.face.fund(a) else "Cash"
                label = name if self.face.fund(a) else self.name(a.id, name, chosen)
                rows.append(self.rest_day(a, m, label))
        notes = [f"{s}: no session to count" for s in still]
        return total("Day's change", rows or [nothing("Day's change")], notes=notes)

    def base(self, chosen: Sequence[perf.Account]) -> Fact:
        """What the day's change is a percent of."""
        rests = [(a, self.face.moves[a.id][-1]) for a in chosen]
        before = [
            Fact(
                label=self.face.names[a.id],
                value=m.before,
                kind="money",
                currency="ILS",
                source=f"{LEDGER} at that day's closes",
                day=self.face.days[m.start],
                link=on_day(self.face.days[m.start]),
            )
            for a, m in rests
            if m.start >= 0 and m.before != 0.0
        ]
        parts = [total("Value before the session", before)] if before else []
        came = sum(m.flow for _, m in rests)
        if came > 0.0:
            parts.append(self.moved(max(m.end for _, m in rests), came))
        return total("What it is a percent of", parts)

    def together(self, chosen: Sequence[perf.Account]) -> tuple[perf.FloatArray, perf.FloatArray]:
        """Their value and flows by day, in shekels, as Performance has them."""
        parts = perf.together((self.face.values[a.id] for a in chosen), len(self.face.days))
        return perf.in_view(parts, self.face.x, "ILS")

    def flows(self, chosen: Sequence[perf.Account]) -> Fact:
        _, flow = self.together(chosen)
        rows = [self.moved(i, float(f)) for i, f in enumerate(flow) if f != 0.0]
        return total("Put in, less taken out", rows or [nothing("Put in")])

    def returns(self, chosen: Sequence[perf.Account], start: date) -> Fact:
        """The time-weighted return: the days' compounded, by month and by year."""
        value, flow = self.together(chosen)
        each = perf.daily_returns(value, flow)
        days = [
            Fact(
                label="Day's return",
                value=100.0 * float(r),
                kind="percent",
                source=LEDGER,
                day=d,
                link=on_day(d),
            )
            for d, r in zip(self.face.days, each, strict=True)
            if d >= start and r != 0.0
        ]
        years = [
            chained(
                str(year),
                [
                    chained(f"{month_name[month]} {year}", list(of))
                    for month, of in groupby(mine, key=lambda f: day_of(f).month)
                ],
            )
            for year, mine in groupby(days, key=lambda f: day_of(f).year)
        ]
        label = "Time-weighted return since the start"
        if not years:
            return Fact(label=label, value=0.0, kind="percent", source=f"{LEDGER}: no change yet")
        return chained(label, years)

    def gained(self, chosen: Sequence[perf.Account]) -> list[tuple[int, str]]:
        ids = {a.id for a in chosen}
        return [
            (r.account_id, r.symbol)
            for r in self.face.rows
            if r.account_id in ids and r.gain is not None
        ]

    def gain(self, chosen: Sequence[perf.Account], left_out: Sequence[str]) -> Fact:
        rows = [self.holding_gain(k, self.name(*k, chosen)) for k in self.gained(chosen)]
        label = "Gain on what is held"
        notes = [f"{s}: no price, or no cost in shekels" for s in left_out]
        return total(label, rows or [nothing(label)], notes=notes)

    # One holding's numbers

    def holding(self, number: Number, key: tuple[int, str]) -> Fact | None:  # noqa: PLR0911 - one number a case
        face, h = self.face, self.face.held[key]
        own = next((r for r in face.rows if (r.account_id, r.symbol) == key), None)
        today = face.days[-1]
        match number:
            case "units":
                return self.units(h, today).model_copy(update={"label": f"Units of {h.symbol}"})
            case "cost" | "cost_ils" if number == "cost" or h.cost_ils is not None:
                cost = self.cost(h, shekels=number == "cost_ils")
                return cost.model_copy(update={"label": f"Cost of {h.symbol}"})
            case "average_cost":
                parts = [self.cost(h, shekels=False), self.units(h, today)]
                return made(f"Average cost of {h.symbol}", "quotient", parts)
            case _ if own is None:  # worth nothing: the overview has no row of it
                return None
            case "value":
                return self.worth(key, today, f"Value of {h.symbol}")
            case "price":
                price = self.price(h, today)
                return price and price.model_copy(update={"label": f"Price of {h.symbol}"})
            case "gain" if own.gain is not None:
                return self.holding_gain(key, f"Gain on {h.symbol}")
            case "gain_pct" if own.gain_pct is not None:
                parts = [self.holding_gain(key), self.cost(h, shekels=True)]
                said: Said = {"kind": "percent", "currency": None}
                return made(f"Gain on {h.symbol}, percent", "percent", parts, **said)
            case "weight_pct" if own.weight_pct is not None:
                whole = self.headline("value", None)
                parts = [self.worth(key, today), whole or nothing("Value")]
                parts[1] = parts[1].model_copy(update={"label": "All the real accounts"})
                said: Said = {"kind": "percent", "currency": None}
                return made(f"Weight of {h.symbol}", "percent", parts, **said)
            case "day" | "day_pct" if own.day is not None:
                return self.holding_change(key, own.day.base, percent=number == "day_pct")
            case _:
                return None

    def holding_change(self, key: tuple[int, str], base: float, *, percent: bool) -> Fact | None:
        """Its day's change, in shekels or in percent."""
        m = next(m for m in self.face.moves[key[0]] if m.symbol == key[1])
        change = self.holding_day(m, f"Day's change of {key[1]}")
        if not percent:
            return change
        if base <= perf.EMPTY:
            return None
        of: Said = {"kind": "percent", "currency": None}
        return made(f"{change.label}, percent", "percent", [change, self.holding_base(m)], **of)

    def holding_base(self, m: last.Move) -> Fact:
        """What a holding's change of the day is a percent of."""
        change = self.holding_day(m)
        before = change.parts[1:]
        parts = [p for p in before if p.label == "Value at the close before it"]
        if m.flow > 0.0:
            parts += [p for p in before if p.label == "Put into it since"]
        return total("What it is a percent of", parts)


def day_of(f: Fact) -> date:
    assert f.day is not None  # noqa: S101 - a day's return has its day
    return f.day


def chained(label: str, parts: list[Fact]) -> Fact:
    return made(label, "chain", parts, kind="percent")


def nothing(label: str, why: str = "nothing") -> Fact:
    return Fact(label=label, value=0.0, kind="money", currency="ILS", source=f"{LEDGER}: {why}")


#: The numbers of the tax if all were sold today.
SOLD = ("tax", "fees", "after_tax")
#: The tax page's, of its ``year``.
YEAR = ("year_tax", "year_own", "year_gains", "year_losses", "year_dividends")


@router.get("/explain", response_model=Fact, response_model_exclude_defaults=True)
def explain(
    store: Store,
    universe: Symbols,
    service: Bars,
    macro: Macro,
    settings: Settings,
    number: Annotated[Number, Query(description="Of `/overview`, `/if-sold` or `/tax-year`")],
    account_id: Annotated[int | None, Query(description="None: every real account")] = None,
    symbol: Annotated[str | None, Query(max_length=32, description="One holding's")] = None,
    year: Annotated[int | None, Query(ge=1948, le=2100, description="Of `/tax-year`")] = None,
) -> Fact:
    """Where ``number`` comes from, step by step (module docstring); a 404 when the page has no
    such number, or shows none."""
    key = None if account_id is None or symbol is None else (account_id, symbol)
    missing = LedgerNotFoundError("The portfolio has no such number now")
    if (symbol is not None and key is None) or (number in YEAR) != (year is not None):
        raise missing
    desk = Desk(store, universe, service, macro, settings) if number in (*SOLD, *YEAR) else None
    model = any(a.id == account_id and a.kind == "model" for a in store.accounts())
    face = Face(store, universe, service, macro, model=model)
    if (account_id is not None and account_id not in face.accounts) or (
        key is not None and key not in face.held
    ):
        raise missing
    explainer = Explainer(face)
    if desk is not None and year is not None:
        got = TaxExplainer(explainer, desk).of_year(number, year, account_id)
    elif desk is not None:
        got = TaxExplainer(explainer, desk).explain(number, key)
    elif key is not None:
        got = (explainer.holding(number, key), shown_holding(face, number, key))
    else:
        got = (explainer.headline(number, account_id), shown_headline(face, number, account_id))
    fact, shown = got
    if fact is None or shown is None:
        raise missing
    if not math.isclose(fact.value, shown, rel_tol=1e-9, abs_tol=1e-6):
        raise ExplanationMismatchError(
            f"The explanation of {fact.label} does not make the number on screen: not shown"
        )
    return fact


def shown_holding(face: Face, number: Number, key: tuple[int, str]) -> float | None:
    """A holding's number as `/overview` and `/holdings` give it."""
    own = next((r for r in face.rows if (r.account_id, r.symbol) == key), None)
    h, day = face.held[key], own and own.day
    match number:
        case "day":
            return day and day.amount
        case "day_pct":
            return 100.0 * day.amount / day.base if day and day.base else None
        case "units" | "cost" | "cost_ils":
            return getattr(h, number)
        case "average_cost":
            return h.cost / h.units
        case _:
            return getattr(own, number, None)


def shown_headline(face: Face, number: Number, account_id: int | None) -> float | None:
    """A headline's number as `/overview` gives it."""
    head = face.headline(account_id)
    match number:
        case "day":
            return head.day.amount
        case "day_pct":
            return 100.0 * head.day.amount / head.day.base if head.day.base else None
        case _:
            return getattr(head, number, None)
