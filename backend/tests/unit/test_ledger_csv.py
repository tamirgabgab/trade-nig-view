"""XY12 (ADR 0190): reading a broker's CSV through a column mapping: encodings, Hebrew, numbers
with commas, day-first dates, a currency per row, and a row that is wrong."""

from __future__ import annotations

from datetime import date

import pytest

from app.ledger.book import LedgerError
from app.ledger.csv_import import ColumnMapping, currency_of, day_of, number, parse, table

HEBREW = (
    "דוח תנועות בחשבון\n"
    "\n"
    "תאריך,סוג פעולה,נייר,כמות,שער,סכום,עמלה,מטבע\n"
    '05/01/2026,קנייה,TEVA.TA,100,"6,250.00","-6,250.00",12.5,ש"ח\n'
    '06/01/2026,קנייה,AAPL,10,190.5,"1,905.00",1,$\n'
    "07/01/2026,דיבידנד,AAPL,,,2.4,,USD\n"
    "08/01/2026,העברה,AAPL,1,1,1,,USD\n"
    "31/02/2026,קנייה,AAPL,1,1,1,,USD\n"
)
MAPPING = ColumnMapping(
    columns={
        "day": "תאריך",
        "kind": "סוג פעולה",
        "symbol": "נייר",
        "units": "כמות",
        "price": "שער",
        "amount": "סכום",
        "fee": "עמלה",
        "currency": "מטבע",
    },
    kinds={"קנייה": "buy", "דיבידנד": "dividend"},
)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1255", "utf-16"])
def test_a_hebrew_file_reads_in_every_encoding_excel_writes(encoding: str) -> None:
    found = table(HEBREW.encode(encoding))
    assert found.headers[0] == "תאריך"  # the title line and the empty one skipped
    rows = parse(found, MAPPING, account_id=7)
    teva, aapl, dividend, unmapped, bad_day = rows
    assert teva.txn is not None
    assert (teva.txn.day, teva.txn.kind, teva.txn.symbol) == (date(2026, 1, 5), "buy", "TEVA.TA")
    assert (teva.txn.units, teva.txn.amount, teva.txn.fee, teva.txn.currency) == (
        100,
        6250,
        12.5,
        "ILS",
    )
    assert teva.line == 4
    assert aapl.txn is not None
    assert aapl.txn.currency == "USD"
    assert aapl.txn.amount == 1905
    assert dividend.txn is not None
    assert dividend.txn.amount == 2.4
    assert unmapped.txn is None
    assert unmapped.error == "the kind 'העברה' is not mapped"
    assert bad_day.txn is None
    assert bad_day.error is not None
    assert "date" in bad_day.error
    assert [r.txn.id for r in rows if r.txn is not None] == [-1, -2, -3]
    assert all(r.txn is None or r.txn.account_id == 7 for r in rows)


def test_interest_shown_negative_is_interest_paid() -> None:
    """RM11: what cash earned is interest, and what a debit balance cost is a fee."""
    text = "Date,Type,Amount,Tax\n05/01/2026,Credit,12.5,3\n06/01/2026,Credit,(4.2),\n"
    mapping = ColumnMapping(
        columns={"day": "Date", "kind": "Type", "amount": "Amount", "tax": "Tax"},
        kinds={"Credit": "interest"},
        currency="USD",
    )
    earned, paid = (r.txn for r in parse(table(text.encode()), mapping, account_id=1))
    assert earned is not None
    assert (earned.kind, earned.symbol, earned.amount, earned.tax) == ("interest", None, 12.5, 3)
    assert paid is not None
    assert (paid.kind, paid.amount) == ("fee", 4.2)


def test_a_semicolon_file_with_decimal_commas_and_agorot() -> None:
    text = "Date;Type;Symbol;Qty;Price\n05.01.26;buy;LUMI.TA;10;3250,5\n"
    mapping = ColumnMapping(
        columns={
            "day": "Date",
            "kind": "Type",
            "symbol": "Symbol",
            "units": "Qty",
            "price": "Price",
        },
        agorot=True,
    )
    found = table(text.encode())
    assert found.delimiter == ";"
    (row,) = parse(found, mapping, 1)
    assert row.txn is not None
    assert row.txn.day == date(2026, 1, 5)
    assert row.txn.amount == pytest.approx(10 * 32.505)


def test_month_first_and_year_first_dates() -> None:
    assert day_of("01/05/2026", day_first=False) == date(2026, 1, 5)
    assert day_of("2026-01-05") == date(2026, 1, 5)
    assert day_of("05/01/2026 10:31") == date(2026, 1, 5)
    for bad in ("", "5 Jan 2026", "05/13/2026", "1/2"):
        with pytest.raises(ValueError, match=r".*"):
            day_of(bad)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("1,234.56", 1234.56),
        ("1234,56", 1234.56),
        ("1,234", 1234.0),
        ("(12.5)", -12.5),
        ("12.5-", -12.5),
        ("\u221212.5", -12.5),
        ("₪ 1,000", 1000.0),
        ('1,000 ש"ח', 1000.0),
        ("$3.5", 3.5),
        ("  ", None),
        ("-", None),
    ],
)
def test_numbers_as_israeli_exports_write_them(text: str, value: float | None) -> None:
    assert number(text) == value


@pytest.mark.parametrize(
    ("text", "comma", "value"),
    [
        ("0,125", False, 0.125),  # a leading zero is never thousands
        ("1.234,56", False, 1234.56),  # the last mark is the decimal one
        ("1,234.56", True, 1234.56),
        ("12,345", True, 12.345),  # a semicolon file's comma is decimal
        ("1.500", True, 1500.0),
        ("1,500", False, 1500.0),
    ],
)
def test_the_decimal_mark_is_the_last_one_or_the_files(
    text: str, comma: bool, value: float
) -> None:
    assert number(text, decimal_comma=comma) == value


def test_a_semicolon_files_comma_is_decimal_in_the_rows() -> None:
    text = "Date;Type;Symbol;Qty;Price;Amount\n05.01.26;buy;LUMI.TA;10;12,345;123,45\n"
    mapping = ColumnMapping(
        columns={
            "day": "Date",
            "kind": "Type",
            "symbol": "Symbol",
            "units": "Qty",
            "price": "Price",
            "amount": "Amount",
        },
        currency="ILS",
    )
    (row,) = parse(table(text.encode()), mapping, 1)
    assert row.txn is not None
    assert (row.txn.price, row.txn.amount) == (12.345, 123.45)


def test_a_semicolon_file_with_decimal_points_keeps_them() -> None:
    """The decimal mark is the file's numbers', not its delimiter's: dots after one or two digits
    are decimal, so ``2.500`` units are 2.5 and a ``1,234`` fee is a thousand and more."""
    text = "Date;Type;Symbol;Qty;Price;Fee\n05.01.26;buy;AAA;2.500;1.25;1,234\n"
    mapping = ColumnMapping(
        columns={
            "day": "Date",
            "kind": "Type",
            "symbol": "Symbol",
            "units": "Qty",
            "price": "Price",
            "fee": "Fee",
        },
        currency="ILS",
    )
    (row,) = parse(table(text.encode()), mapping, 1)
    assert row.txn is not None
    assert (row.txn.units, row.txn.price, row.txn.fee) == (2.5, 1.25, 1234)


def test_a_semicolon_file_whose_numbers_do_not_tell_reads_decimal_commas() -> None:
    """Every mark with three digits after it: a semicolon file is Excel's where the comma is
    decimal, so ``12,345`` is 12.345 and ``1.234`` a thousand."""
    text = "Date;Type;Symbol;Qty;Price;Fee\n05.01.26;buy;AAA;100;12,345;1.234\n"
    mapping = ColumnMapping(
        columns={
            "day": "Date",
            "kind": "Type",
            "symbol": "Symbol",
            "units": "Qty",
            "price": "Price",
            "fee": "Fee",
        },
        currency="ILS",
    )
    (row,) = parse(table(text.encode()), mapping, 1)
    assert row.txn is not None
    assert (row.txn.price, row.txn.fee) == (12.345, 1234)


def test_a_cell_that_is_not_a_number_is_a_row_error() -> None:
    with pytest.raises(ValueError, match="abc"):
        number("abc")
    text = "day,kind,symbol,units,amount\n2026-01-05,buy,AAA,ten,100\n"
    mapping = ColumnMapping(
        columns={
            "day": "day",
            "kind": "kind",
            "symbol": "symbol",
            "units": "units",
            "amount": "amount",
        }
    )
    (row,) = parse(table(text.encode()), mapping, 1)
    assert row.error == "the units 'ten' is not a number"


def test_currencies() -> None:
    assert [currency_of(c) for c in ("₪", 'ש"ח', "NIS", "ils", "$", "דולר", "USD")] == [
        "ILS",
        "ILS",
        "ILS",
        "ILS",
        "USD",
        "USD",
        "USD",
    ]
    with pytest.raises(ValueError, match="EUR"):
        currency_of("EUR")


def test_a_mapping_that_does_not_fit_the_file_is_refused() -> None:
    found = table(b"a,b\n1,2\n")
    with pytest.raises(LedgerError, match="Map the day, kind column first"):
        parse(found, ColumnMapping(columns={"symbol": "a"}), 1)
    with pytest.raises(LedgerError, match="no column x"):
        parse(found, ColumnMapping(columns={"day": "a", "kind": "x"}), 1)
    with pytest.raises(LedgerError):
        table(b"")


def test_a_split_or_a_conversion_is_not_imported() -> None:
    text = "day,kind,symbol,units\n2026-01-05,split,AAA,4\n2026-01-05,fx,,1\n"
    mapping = ColumnMapping(
        columns={"day": "day", "kind": "kind", "symbol": "symbol", "units": "units"}
    )
    rows = parse(table(text.encode()), mapping, 1)
    assert [r.error for r in rows] == [
        "a split is entered in the form",
        "a conversion is entered in the form",
    ]


def test_the_header_line_can_be_named() -> None:
    text = "x,y,z\nday,kind,amount\n2026-01-05,deposit,100\n"
    mapping = ColumnMapping(
        columns={"day": "day", "kind": "kind", "amount": "amount"}, header_line=2
    )
    (row,) = parse(table(text.encode(), mapping.header_line), mapping, 1)
    assert row.txn is not None
    assert row.txn.amount == 100


def test_blank_and_repeated_headers_each_get_a_name_of_their_own() -> None:
    """Two "סכום" columns (shekels and dollars) and Excel's trailing delimiter: each column can be
    mapped, the second "סכום" included."""
    text = "תאריך,סוג,סכום,סכום,\n2026-01-05,deposit,100,30,\n"
    found = table(text.encode())
    assert found.headers == ["תאריך", "סוג", "סכום", "סכום (2)", "Column 5"]
    mapping = ColumnMapping(columns={"day": "תאריך", "kind": "סוג", "amount": "סכום (2)"})
    (row,) = parse(found, mapping, 1)
    assert row.txn is not None
    assert row.txn.amount == 30


def test_a_tax_refund_is_a_kind_value_the_mapping_names() -> None:
    """A file's amounts are sizes: a refund shown -150 or 150 is a tax of -150 by its kind's value,
    and a tax paid shown -150 stays a tax of 150."""
    text = "day,kind,amount\n2026-01-05,החזר מס,-150\n2026-01-06,החזר מס,150\n2026-01-07,מס,-150\n"
    mapping = ColumnMapping(
        columns={"day": "day", "kind": "kind", "amount": "amount"},
        kinds={"החזר מס": "tax_refund", "מס": "tax"},
    )
    rows = parse(table(text.encode()), mapping, 1)
    assert [(r.txn.kind, r.txn.amount) for r in rows if r.txn is not None] == [
        ("tax", -150),
        ("tax", -150),
        ("tax", 150),
    ]


def test_a_bad_value_date_names_the_value_date() -> None:
    text = "day,kind,amount,value\n05/01/2026,deposit,100,soon\n"
    mapping = ColumnMapping(
        columns={"day": "day", "kind": "kind", "amount": "amount", "value_date": "value"}
    )
    (row,) = parse(table(text.encode()), mapping, 1)
    assert row.error == "the value date 'soon' is not a date"


def test_a_header_with_a_blank_cell_is_still_the_header() -> None:
    """A row-number column with no header: the first data row is not taken for the header."""
    text = "Report title\n,date,kind,amount\n1,05/01/2026,deposit,100\n2,06/01/2026,deposit,50\n"
    found = table(text.encode())
    assert found.headers == ["Column 1", "date", "kind", "amount"]
    assert [line for line, _ in found.body] == [3, 4]


@pytest.mark.parametrize(
    ("text", "value"), [("100 NIS", 100.0), ("USD 1,234.50", 1234.5), ("1,234.56 ILS", 1234.56)]
)
def test_a_currency_code_beside_the_number_is_read(text: str, value: float) -> None:
    assert number(text) == value
