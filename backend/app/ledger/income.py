"""The real portfolio's dividends (XY15, ADR 0193): received by month, and expected.

**Received**: every dividend of the real accounts (a Model portfolio is out), gross, the tax
withheld and the net, in shekels at the day's Bank of Israel rate, summed by month.

**Expected** (the user's answer 16): only what the calendar knows, each announced dividend from
today on (its ex date and amount per share, ``app.data.calendar_events``) times the units held
today across the real accounts. The calendar's dividends are Alpaca's corporate actions, so a
symbol Alpaca does not cover (a Tel Aviv one) has none: it is listed as not covered, never as 0.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from app.ledger.book import Currency, Rate, Txn


@dataclass(frozen=True, slots=True)
class Month:
    month: str  # 'YYYY-MM'
    gross: float
    withheld: float
    net: float


def received(txns: Iterable[Txn], rate: Rate) -> tuple[list[Month], int]:
    """The dividends of ``txns`` by month in shekels, oldest first, and how many in dollars had
    no rate (left out)."""
    sums: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    missing = 0
    for t in txns:
        if t.kind != "dividend":
            continue
        x = 1.0 if t.currency == "ILS" else rate(t.day)
        if x is None:
            missing += 1
            continue
        row = sums[t.day.strftime("%Y-%m")]
        row[0] += (t.amount or 0.0) * x
        row[1] += t.tax * x
    months = [Month(m, g, w, g - w) for m, (g, w) in sorted(sums.items())]
    return months, missing


@dataclass(frozen=True, slots=True)
class Expected:
    """An announced dividend on the units held today (in the symbol's currency and in shekels)."""

    day: date
    pay_date: date | None
    symbol: str
    per_share: float
    units: float
    amount: float
    currency: Currency
    amount_ils: float


@dataclass(frozen=True, slots=True)
class Announced:
    """A calendar dividend: its ex date, pay date and amount per share."""

    symbol: str
    day: date
    pay_date: date | None
    per_share: float


def expected(
    announced: Sequence[Announced],
    units: Mapping[str, float],
    currency: Mapping[str, Currency],
    rate: float,
) -> list[Expected]:
    """Each announced dividend of a held symbol times its units (module docstring)."""
    out: list[Expected] = []
    for a in announced:
        held = units.get(a.symbol, 0.0)
        if held <= 0:
            continue
        c = currency.get(a.symbol, "USD")
        amount = held * a.per_share
        out.append(
            Expected(
                a.day,
                a.pay_date,
                a.symbol,
                a.per_share,
                held,
                amount,
                c,
                amount * rate if c == "USD" else amount,
            )
        )
    return sorted(out, key=lambda e: (e.day, e.symbol))
