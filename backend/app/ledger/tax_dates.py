r"""The days a sale has to be made by to be in a tax year (TX1, ADR 0310). Dates only: no amount
depends on anything here, and the ledger goes on counting a sale in its trade's year.

No official text was found on whether the trade's day or the settlement's decides a sale's year, so
there are two last days, and the bank's answer (Settings > Tax) picks one:

* by the **trade**, the last day the venue is open in the year;
* by the **settlement**, and until the bank answered: the last day :math:`d` of the year whose
  sale settles inside it too, :math:`d + n` business days with :math:`n` of :func:`settle_days`.

**Business days** are the exchange's own sessions, holidays out (New York, Tel Aviv, London, by
:func:`app.data.trading_calendar.year_end_sessions`). For the rest of Europe they are the weekdays:
its holidays are not checked. Tel Aviv's clearing house is said to work on Sundays too; counting its
sessions alone never gives a later day than that. A coin (of the universe, or Yahoo's ``-USD``)
trades every day and its sale is done at once. An Israeli mutual fund is redeemed by its own terms. It is typed by its number or by a name of
the user's, so any security in shekels whose exchange is not known is taken for one: the bank is to
be asked, and where one day is needed Tel Aviv's is taken.

**The days it takes.** New York: three before 2017-09-05, two before 2024-05-28, one since (the
SEC's releases on each). London, the EU and Switzerland: two before 2027-10-11, one since (the
FCA's "About T+1 settlement", read 2026-12-30). Tel Aviv: one. Older, and known from search
summaries alone (the notices of FINRA and of the LCH could not be opened): New York's five before
1995-06-07, and London's and Europe's three before 2014-10-06. Germany had two before that already,
so a sale there of those years may be named as late when it was not.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache
from typing import Literal

from app.data.trading_calendar import year_end_sessions
from app.ledger.book import Currency
from app.models.symbols import SymbolInfo

Venue = Literal["new_york", "tel_aviv", "london", "europe", "crypto", "fund"]
#: How the bank counts a sale of the year's last days, as the user was told by it.
BankYear = Literal["unknown", "trade", "settlement"]

#: The days a sale takes to settle, from each trade day on, newest first.
_CYCLES: dict[Venue, tuple[tuple[date, int], ...]] = {
    "new_york": (
        (date(2024, 5, 28), 1),
        (date(2017, 9, 5), 2),
        (date(1995, 6, 7), 3),
        (date.min, 5),
    ),
    "london": ((date(2027, 10, 11), 1), (date(2014, 10, 6), 2), (date.min, 3)),
    "tel_aviv": ((date.min, 1),),
    "crypto": ((date.min, 0),),
}
_CYCLES["europe"], _CYCLES["fund"] = _CYCLES["london"], _CYCLES["tel_aviv"]
_CALENDARS: dict[Venue, Literal["XNYS", "XTAE", "XLON"]] = {
    "new_york": "XNYS",
    "tel_aviv": "XTAE",
    "fund": "XTAE",
    "london": "XLON",
}
#: Yahoo's suffixes of the other exchanges of Europe.
_EUROPE = frozenset(["IR", "DE", "PA", "AS", "BR", "LS", "MI", "MC", "VI", "HE", "ST", "CO", "SW"])
#: The first day that is not a weekday (``date.weekday``).
_SATURDAY = 5


def venue_of(symbol: str, info: SymbolInfo | None, currency: Currency) -> Venue:
    """Where a holding of ``symbol``, kept in ``currency``, is sold; ``info`` what the app knows of
    it (``symbol_info``)."""
    suffix = symbol.upper().rpartition(".")[2] if "." in symbol else ""
    exchange = "" if info is None else info.exchange
    if (info is not None and info.type == "crypto") or symbol.upper().endswith("-USD"):
        return "crypto"  # the second: Yahoo's coins outside the universe
    if suffix == "TA" or exchange == "TASE":
        return "tel_aviv"
    if suffix == "L":
        return "london"
    if suffix in _EUROPE:
        return "europe"
    return "fund" if currency == "ILS" and not exchange else "new_york"


def settle_days(venue: Venue, day: date) -> int:
    """The business days a sale made on ``day`` takes to settle."""
    return next(n for since, n in _CYCLES[venue] if day >= since)


@cache
def open_days(venue: Venue, year: int) -> tuple[date, ...]:
    """The days ``venue`` is open in December of ``year`` and the January after it."""
    calendar = _CALENDARS.get(venue)
    if calendar is not None:
        return year_end_sessions(calendar, year)
    days = (date(year, 12, 1) + timedelta(days=n) for n in range(62))
    return tuple(d for d in days if venue == "crypto" or d.weekday() < _SATURDAY)


def settles(venue: Venue, day: date) -> date:
    """The day a sale made on ``day``, in December, settles."""
    n = settle_days(venue, day)
    return [d for d in open_days(venue, day.year) if d > day][n - 1] if n else day


def turns_year(venue: Venue, day: date) -> bool:
    """Whether a sale made on ``day`` settles only in the next year."""
    return day.month == 12 and settles(venue, day).year > day.year  # noqa: PLR2004 - December


@dataclass(frozen=True, slots=True)
class LastDays:
    """The last days of a year a venue can be sold on."""

    #: The last one it is open.
    trade: date
    #: The last one whose sale settles inside the year too.
    safe: date

    def by(self, bank: BankYear) -> date:
        """The last day whose sale is in the year, by the bank's answer."""
        return self.trade if bank == "trade" else self.safe


@cache
def last_days(venue: Venue, year: int) -> LastDays:
    days = [d for d in open_days(venue, year) if d.year == year]
    return LastDays(days[-1], next(d for d in reversed(days) if not turns_year(venue, d)))
