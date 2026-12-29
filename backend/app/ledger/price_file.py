"""Reading a file of one symbol's prices, for a holding with no bars (DH3, ADR 0293).

Two columns are read, a day and a price; the file itself is ``csv_import``'s (its encodings,
delimiters, numbers and dates). A file of an Israeli fund may be in agorot and does not say so: the
user says it for each file, and :func:`far` finds a unit that does not fit what is known.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from statistics import median

from app.ledger.book import LedgerError
from app.ledger.csv_import import Table, day_of, decimal_comma, number, table

#: A file's prices this many times those known, or more, are in another unit (agorot are 100).
FAR = 30.0
_DAY_WORDS = ("date", "day", "תאריך")
_PRICE_WORDS = ("close", "price", "nav", "שער", "מחיר")


@dataclass(frozen=True, slots=True)
class PriceRow:
    """A row's price of a day, or why it has none."""

    line: int
    day: date | None
    price: float | None
    error: str | None = None


def _is_day(text: str) -> bool:
    try:
        day_of(text)
    except ValueError:
        try:
            day_of(text, day_first=False)
        except ValueError:
            return False
    return True


def _is_number(text: str) -> bool:
    try:
        return not _is_day(text) and number(text) is not None
    except ValueError:
        return False


def read(content: bytes) -> Table:
    """The file's table. One that starts with its first price has no header: its columns are named
    by their place. Raises LedgerError."""
    found = table(content)
    first = found.headers
    if not (any(map(_is_day, first)) and any(map(_is_number, first))):
        return found
    # ``csv_import`` took the first row for the header; its line is the one before the body's.
    names = [f"Column {n}" for n in range(1, len(first) + 1)]
    line = found.body[0][0] - 1 if found.body else 1
    return replace(found, headers=names, body=[(line, first), *found.body])


def guess(found: Table) -> tuple[str | None, str | None]:
    """The headers of the day and of the price: by their words, else by the first row's cells."""

    def named(words: Sequence[str], but: str | None = None) -> str | None:
        headers = [h for h in found.headers if h != but]
        return next((h for w in words for h in headers if w in h.lower()), None)

    cells = dict(zip(found.headers, found.body[0][1], strict=False)) if found.body else {}
    day = named(_DAY_WORDS) or next((h for h, c in cells.items() if _is_day(c)), None)
    price = named(_PRICE_WORDS, day) or next(
        (h for h, c in cells.items() if h != day and _is_number(c)), None
    )
    return day, price


def parse(
    found: Table, day: str, price: str, *, day_first: bool, agorot: bool, today: date
) -> list[PriceRow]:
    """Every row's day and price in the holding's currency, or why it is skipped. Raises
    LedgerError for a column the file does not have."""
    missing = [h for h in (day, price) if h not in found.headers]
    if missing:
        raise LedgerError(f"The file has no column {', '.join(missing)}")
    at_day, at_price = found.headers.index(day), found.headers.index(price)
    comma = decimal_comma(found, [at_price])
    seen: dict[date, float] = {}
    out: list[PriceRow] = []
    for line, cells in found.body:

        def cell(i: int, cells: list[str] = cells) -> str:
            return cells[i].strip() if i < len(cells) else ""

        when: date | None = None
        try:
            try:
                when = day_of(cell(at_day), day_first=day_first)
            except ValueError:
                raise LedgerError(f"'{cell(at_day)}' is not a date") from None
            try:
                value = number(cell(at_price), decimal_comma=comma)
            except ValueError:
                raise LedgerError(f"'{cell(at_price)}' is not a number") from None
            if value is None or value <= 0:
                raise LedgerError("no price above 0")
            if when > today:
                raise LedgerError("a day that has not come yet")
            value = value / 100 if agorot else value
            if when in seen:
                how = "twice" if seen[when] == value else "with two prices"
                raise LedgerError(f"the day is in the file {how}")
        except LedgerError as exc:
            out.append(PriceRow(line, when, None, exc.detail))
            continue
        seen[when] = value
        out.append(PriceRow(line, when, value))
    return out


def far(rows: Sequence[PriceRow], known: Sequence[tuple[date, float]]) -> float | None:
    """How many times the ``known`` price nearest in time the file's prices are, when that is
    :data:`FAR` or more, or as much under it; None: they fit, or nothing is known."""

    def nearest(day: date) -> float:
        return min(known, key=lambda k: abs((k[0] - day).days))[1]

    times = [
        r.price / nearest(r.day)
        for r in rows
        if r.price is not None and r.day is not None and known
    ]
    if not times:
        return None
    ratio = median(times)
    return ratio if ratio >= FAR or ratio <= 1 / FAR else None
