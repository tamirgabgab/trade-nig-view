"""Reading a broker's CSV into ledger transactions (XY12, ADR 0190), through a column mapping the
user saves: no parser per broker.

No official description of an Israeli bank's or broker's export was found, so the reader is
lenient where those files are known to differ:

* **Encoding**: UTF-8 (with or without a BOM), UTF-16 with its BOM, else Windows-1255 (Excel's
  "CSV" in a Hebrew Windows). Hebrew headers and values are read as text.
* **Delimiter**: a comma, a semicolon, a tab or a bar, whichever the first lines agree on.
* **The header row**: the first row with the most cells without a digit (headers are words, a data
  row's dates and numbers are not, a report's title above is one cell), unless the mapping names
  the line. A blank header is named
  "Column n" and a repeated one "name (2)", so each column can be mapped.
* **Numbers**: ``1,234.56``, ``1234,56`` and ``1.234,56`` (the last mark is the decimal one),
  ``0,125`` (a leading zero is never thousands), and ``12,345`` is 12.345 in a file whose number
  columns write decimal commas (``3250,5``, more of them than decimal points, or a semicolon file
  where no mark tells); ``(12.5)`` and
  ``12.5-`` as negatives,
  the minus sign U+2212, a currency sign or code beside the number (₪, $, ש"ח, NIS, USD).
  Amounts and units are read as their size: a buy shown negative is a buy, and a tax refund is a
  kind value the mapping names ``tax_refund``. Interest shown negative is interest paid: a fee.
* **Dates**: day first (``dd/mm/yyyy``, ``dd.mm.yy``, ``dd-mm-yyyy``) unless the mapping says
  month first; a four-digit first part is year first; a time after the date is ignored.
* **Kinds**: a split (proposed from the corporate actions) and a conversion (two currencies) are
  entered in the form, not imported.
* **Currency**: a column (₪, ש"ח, שקל, NIS, ILS; $, דולר, USD) or the mapping's one for every row.

A file's text is data: it is parsed into numbers, dates and the kinds the mapping names, and never
reaches Claude (the ledger is behind XY16's switch).
"""

from __future__ import annotations

import csv
import io
import math
import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal, get_args

from pydantic import BaseModel, Field

from app.ledger.book import CURRENCIES, KINDS, Currency, Kind, LedgerError, Txn, normalize, same

Field_ = Literal[
    "day",
    "kind",
    "symbol",
    "units",
    "price",
    "amount",
    "fee",
    "tax",
    "currency",
    "value_date",
    "note",
]
FIELDS: tuple[Field_, ...] = get_args(Field_)
#: What a value of the file's kind column maps to: a kind, or a tax refund (a file's amounts are
#: sizes, so the sign of a refund comes from its kind).
KindValue = Kind | Literal["tax_refund"]
REQUIRED: tuple[Field_, ...] = ("day", "kind")
MAX_BYTES = 2_000_000
MAX_ROWS = 5000
MAX_COLUMNS = 500
DELIMITERS = ",;\t|"
#: How an .xlsx (a zip) and an .xls begin.
_EXCEL = (b"PK\x03\x04", b"\xd0\xcf\x11\xe0")
MINUS = "\u2212"
#: A date's parts, a year written in full, and a two-digit year below this is 20xx.
DATE_PARTS, FULL_YEAR, PIVOT = 3, 4, 70

_CURRENCY_WORDS: dict[str, Currency] = {
    "₪": "ILS",
    'ש"ח': "ILS",
    "ש״ח": "ILS",
    "שח": "ILS",
    "שקל": "ILS",
    "שקלים": "ILS",
    "nis": "ILS",
    "ils": "ILS",
    "$": "USD",
    "דולר": "USD",
    "דולרים": "USD",
    "usd": "USD",
}
_SIGNS = re.compile(r'₪|\$|ש["״]?ח|\bnis\b|\bils\b|\busd\b', re.IGNORECASE)
_THOUSANDS = re.compile(r"^[1-9]\d{0,2}(,\d{3})+(\.\d+)?$")
_DOT_THOUSANDS = re.compile(r"^[1-9]\d{0,2}(\.\d{3})+$")
#: A mark that can only be decimal: one, two, or four or more digits after it (three are thousands).
_DECIMAL = {mark: re.compile(rf"\d\{mark}(\d{{1,2}}|\d{{4,}})(?!\d)") for mark in ",."}
NUMBERS: tuple[Field_, ...] = ("units", "price", "amount", "fee", "tax")


class ColumnMapping(BaseModel):
    """Which header holds each field, and how the file writes its kinds and dates."""

    columns: dict[Field_, str] = Field(description="A field to its header in the file")
    kinds: dict[str, KindValue] = Field(
        default_factory=dict[str, KindValue],
        description="A value of the kind column to a transaction kind (case and spaces ignored);"
        " a value that is a kind's own name needs no entry; tax_refund: a tax with its amount"
        " below 0",
    )
    day_first: bool = Field(default=True, description="False: month first (mm/dd/yyyy)")
    currency: Currency = Field(default="ILS", description="Every row's, without a currency column")
    agorot: bool = Field(
        default=False, description="The price column of a shekel row is in agorot (÷100)"
    )
    header_line: int | None = Field(
        default=None, ge=1, le=100, description="The header's line in the file; None: found"
    )


@dataclass(frozen=True, slots=True)
class ParsedRow:
    line: int
    cells: list[str]
    txn: Txn | None
    error: str | None


def known(rows: Sequence[ParsedRow], saved: Sequence[Txn]) -> set[int]:
    """The lines whose transaction the ledger has already (UI2): each saved one stands for one row
    of the file, so a second equal trade of a day is still new. An edited row is first what its own
    file gave, and what it is now only for a row that nothing else stands for."""
    lines: set[int] = set()
    taken: set[int] = set()
    for pool in ([t.as_imported or t for t in saved], [t for t in saved if t.as_imported]):
        ids: defaultdict[tuple[object, ...], list[int]] = defaultdict(list)
        for t in pool:
            if t.id not in taken:
                ids[same(t)].append(t.id)
        for r in rows:
            free = None if r.txn is None or r.line in lines else ids.get(same(r.txn))
            if free:
                taken.add(free.pop())
                lines.add(r.line)
    return lines


@dataclass(frozen=True, slots=True)
class Table:
    encoding: str
    delimiter: str
    headers: list[str]
    body: list[tuple[int, list[str]]]


def decode(content: bytes) -> tuple[str, str]:
    """The file's text and the encoding it was read in."""
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16"), "utf-16"
    if content.startswith(b"\xef\xbb\xbf"):
        return content.decode("utf-8-sig"), "utf-8"
    try:
        return content.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return content.decode("cp1255", errors="replace"), "windows-1255"


def delimiter_of(text: str) -> str:
    sample = "\n".join(text.splitlines()[:20])
    try:
        return csv.Sniffer().sniff(sample, delimiters=DELIMITERS).delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in DELIMITERS}
        return max(counts, key=lambda d: counts[d]) if any(counts.values()) else ","


def number(text: str, *, decimal_comma: bool = False) -> float | None:
    """A number as an Israeli export writes it (module docstring); None when empty. Raises
    ValueError when the cell is not a number. ``decimal_comma``: the file's comma is decimal."""
    s = _SIGNS.sub("", text).replace("\u00a0", "").replace(" ", "").strip()
    if not s or s in {"-", MINUS}:
        return None
    negative = False
    if s.startswith("(") and s.endswith(")"):
        negative, s = True, s[1:-1]
    if s.endswith(("-", MINUS)):
        negative, s = True, s[:-1]
    if s.startswith(("-", MINUS)):
        negative, s = not negative, s[1:]
    s = s.lstrip("+")
    if "," in s and "." in s:  # the last mark is the decimal one
        s = (
            s.replace(".", "").replace(",", ".")
            if s.rfind(",") > s.rfind(".")
            else s.replace(",", "")
        )
    elif "," in s:
        thousands = not decimal_comma and _THOUSANDS.match(s)
        s = s.replace(",", "") if thousands else s.replace(",", ".")
    elif decimal_comma and _DOT_THOUSANDS.match(s):
        s = s.replace(".", "")
    value = float(s)
    if not math.isfinite(value):
        raise ValueError(text)
    return -value if negative else value


def day_of(text: str, *, day_first: bool = True) -> date:
    """A date (module docstring). Raises ValueError."""
    token = text.strip().split()[0] if text.strip() else ""
    parts = re.split(r"[/.\-]", token)
    if len(parts) != DATE_PARTS or not all(p.isdigit() for p in parts):
        raise ValueError(text)
    a, b, c = (int(p) for p in parts)
    if len(parts[0]) == FULL_YEAR:
        year, month, day = a, b, c
    else:
        day, month = (a, b) if day_first else (b, a)
        year = c if len(parts[2]) == FULL_YEAR else c + (2000 if c < PIVOT else 1900)
    return date(year, month, day)


def currency_of(text: str) -> Currency:
    key = text.strip().lower()
    if key.upper() in CURRENCIES:
        return key.upper()  # pyright: ignore[reportReturnType] - checked just above
    found = _CURRENCY_WORDS.get(key)
    if found is None:
        raise ValueError(f"the currency '{text.strip()}' is not ILS or USD")
    return found


def _header_index(rows: list[list[str]], line: int | None) -> int:
    if line is not None:
        return line - 1
    # Headers are words; a data row's dates and numbers have digits, a title is one cell.
    words = [
        sum(1 for c in r if c.strip() and not any(ch.isdigit() for ch in c)) for r in rows[:100]
    ]
    most = max(words, default=0)
    return next((i for i, n in enumerate(words) if n == most), 0)


def rows_of(content: bytes) -> tuple[list[list[str]], str, str]:
    """The file's rows, its encoding and its delimiter. Raises LedgerError for a file it cannot
    read at all."""
    if len(content) > MAX_BYTES:
        raise LedgerError(f"The file is larger than {MAX_BYTES // 1_000_000} MB")
    if content.startswith(_EXCEL):
        raise LedgerError("This is an Excel file: save it as CSV first")
    try:
        text, encoding = decode(content)
        delimiter = delimiter_of(text)
        # newline=None: an old Mac's lines end with a carriage return alone.
        rows = list(csv.reader(io.StringIO(text, newline=None), delimiter=delimiter))
    except (csv.Error, UnicodeDecodeError) as exc:
        raise LedgerError("This is not a CSV file: save it as CSV first") from exc
    if not rows:
        raise LedgerError("The file is empty")
    if max(map(len, rows)) > MAX_COLUMNS:
        raise LedgerError(f"The file has more than {MAX_COLUMNS} columns: it is not a table")
    return rows, encoding, delimiter


def table(content: bytes, header_line: int | None = None) -> Table:
    """The file's headers and its non-empty data rows with their line numbers. Raises
    LedgerError for a file it cannot read at all."""
    rows, encoding, delimiter = rows_of(content)
    at = _header_index(rows, header_line)
    if at >= len(rows):
        raise LedgerError(f"The file has no line {at + 1}")
    body = [(at + 2 + i, r) for i, r in enumerate(rows[at + 1 :]) if any(c.strip() for c in r)]
    if len(body) > MAX_ROWS:
        raise LedgerError(f"The file has more than {MAX_ROWS} rows")
    return Table(encoding, delimiter, _unique([h.strip() for h in rows[at]]), body)


def _unique(headers: list[str]) -> list[str]:
    """Every header a name of its own: a blank one is "Column n", a repeated one "name (2)"."""
    out: list[str] = []
    for n, h in enumerate(headers, start=1):
        name, k = h or f"Column {n}", 2
        while name in out:
            name, k = f"{h or f'Column {n}'} ({k})", k + 1
        out.append(name)
    return out


def parse(found: Table, mapping: ColumnMapping, account_id: int) -> list[ParsedRow]:
    """Every data row as a transaction of ``account_id`` (ids -1, -2, ... in file order) or the
    reason it is not one. Raises LedgerError when the mapping does not fit the file."""
    missing = [f for f in REQUIRED if f not in mapping.columns]
    if missing:
        raise LedgerError(f"Map the {', '.join(missing)} column first")
    unknown = sorted({h for h in mapping.columns.values() if h not in found.headers})
    if unknown:
        raise LedgerError(f"The file has no column {', '.join(unknown)}")
    index: dict[Field_, int] = {f: found.headers.index(h) for f, h in mapping.columns.items()}
    kinds: dict[str, KindValue] = {k.strip().lower(): v for k, v in mapping.kinds.items()}
    comma = decimal_comma(found, [i for f, i in index.items() if f in NUMBERS])
    out: list[ParsedRow] = []
    for n, (line, cells) in enumerate(found.body, start=1):
        try:
            txn = _row(cells, index, mapping, kinds, account_id, -n, comma)
            out.append(ParsedRow(line, cells, txn, None))
        except (ValueError, LedgerError) as exc:
            reason = exc.detail if isinstance(exc, LedgerError) else str(exc)
            out.append(ParsedRow(line, cells, None, reason))
    return out


def decimal_comma(found: Table, columns: list[int]) -> bool:
    """True when the file's number columns write more decimal commas than decimal points, or as
    many (none: every mark has three digits after it) in a semicolon file (Excel where the decimal
    mark is a comma)."""
    cells = [r[i] for _, r in found.body for i in columns if i < len(r)]
    count = {m: sum(bool(p.search(c)) for c in cells) for m, p in _DECIMAL.items()}
    return count[","] > count["."] or (count[","] == count["."] and found.delimiter == ";")


def _row(
    cells: list[str],
    index: dict[Field_, int],
    mapping: ColumnMapping,
    kinds: dict[str, KindValue],
    account_id: int,
    txn_id: int,
    decimal_comma: bool,
) -> Txn:
    def cell(f: Field_) -> str:
        i = index.get(f)
        return cells[i].strip() if i is not None and i < len(cells) else ""

    def amount(f: Field_) -> float | None:
        try:
            value = number(cell(f), decimal_comma=decimal_comma)
        except ValueError:
            raise ValueError(f"the {f.replace('_', ' ')} '{cell(f)}' is not a number") from None
        return None if value is None else abs(value)

    raw_kind = cell("kind")
    kind = kinds.get(raw_kind.lower()) or (raw_kind.lower() if raw_kind.lower() in KINDS else None)
    if kind is None:
        raise ValueError(f"the kind '{raw_kind}' is not mapped")
    refund = kind == "tax_refund"
    if refund:
        kind = "tax"
    if kind in ("split", "fx"):
        raise ValueError(f"a {'split' if kind == 'split' else 'conversion'} is entered in the form")

    def when(f: Field_) -> date | None:
        try:
            return day_of(cell(f), day_first=mapping.day_first) if cell(f) else None
        except ValueError:
            name = "date" if f == "day" else "value date"
            raise ValueError(f"the {name} '{cell(f)}' is not a date") from None

    day = when("day")
    if day is None:
        raise ValueError("the date is empty")
    value_date = when("value_date")
    currency = currency_of(cell("currency")) if cell("currency") else mapping.currency
    price = amount("price")
    if price is not None and mapping.agorot and currency == "ILS":
        price /= 100
    units = amount("units")
    total = amount("amount")
    if kind == "interest" and (number(cell("amount"), decimal_comma=decimal_comma) or 0.0) < 0:
        kind = "fee"  # paid on borrowed cash, not received
    txn = Txn(
        id=txn_id,
        account_id=account_id,
        day=day,
        kind=kind,  # pyright: ignore[reportArgumentType] - a Kind: mapped or one of KINDS
        currency=currency,
        symbol=cell("symbol") or None,
        units=units,
        amount=-total if refund and total is not None else total,
        fee=amount("fee") or 0.0,
        tax=amount("tax") or 0.0,
        value_date=value_date,
        note=cell("note")[:500],
    )
    return normalize(txn, price)
