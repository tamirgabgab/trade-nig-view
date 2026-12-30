"""DH3 (ADR 0293): the prices of a holding with no bars, from a file."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.ledger import price_file
from app.ledger.book import LedgerError

TODAY = date(2026, 12, 29)


def rows(
    text: str | bytes, *, day_first: bool = True, agorot: bool = False
) -> list[price_file.PriceRow]:
    found = price_file.read(text if isinstance(text, bytes) else text.encode())
    day, price = price_file.guess(found)
    assert day is not None
    assert price is not None
    return price_file.parse(found, day, price, day_first=day_first, agorot=agorot, today=TODAY)


def test_a_hebrew_file_of_a_bank_in_agorot() -> None:
    text = "שם קרן;תאריך;שער קניה\nקרן כספית;30/11/2026;12.345,5\nקרן כספית;31/10/2026;12.301,2\n"  # noqa: RUF001
    got = rows(text.encode("cp1255"), agorot=True)
    assert [(r.line, r.day, r.price) for r in got] == [
        (2, date(2026, 11, 30), 123.455),
        (3, date(2026, 10, 31), 123.012),
    ]


def test_a_file_with_no_header_keeps_its_first_price() -> None:
    got = rows("2026-11-30,101.5\n2026-10-30,100\n")
    assert [(r.line, r.day, r.price) for r in got] == [
        (1, date(2026, 11, 30), 101.5),
        (2, date(2026, 10, 30), 100.0),
    ]
    (only,) = rows("30/11/2026,101.5\n")
    assert (only.line, only.price) == (1, 101.5)


def test_a_file_with_no_header_is_told_by_its_first_row_alone() -> None:
    """A later row with no price, or a price equal to another cell's, does not make a header."""
    got = rows("30/11/2026,101\n31/10/2026,-\n30/09/2026,99\n")
    assert [(r.line, r.price) for r in got] == [(1, 101.0), (2, None), (3, 99.0)]
    assert [r.price for r in rows("30/11/2026,101,101\n31/10/2026,100,100\n")] == [101.0, 100.0]


def test_a_file_with_no_header_holds_as_many_rows_as_can_be_saved() -> None:
    one = "2026-11-30,101.5\n"
    assert len(price_file.read((one * price_file.MAX_ROWS).encode()).body) == price_file.MAX_ROWS
    with pytest.raises(LedgerError, match="more than"):
        price_file.read((one * (price_file.MAX_ROWS + 1)).encode())


def test_three_decimals_are_not_thousands_where_no_price_has_a_comma() -> None:
    assert [r.price for r in rows("Date;Close\n30/11/2026;101.123\n31/10/2026;99.456\n")] == [
        101.123,
        99.456,
    ]
    assert [r.price for r in rows("Date;Close\n30/11/2026;1.101,5\n31/10/2026;99,5\n")] == [
        1101.5,
        99.5,
    ]


@pytest.mark.parametrize(
    ("content", "says"),
    [
        (b"PK\x03\x04rest of a workbook", "Excel"),
        (b"\xd0\xcf\x11\xe0\xa1\xb1", "Excel"),
        ("Date,Close\n2026-01-02,3\n".encode("utf-16")[:-1], "not a CSV"),
        (b'Date,Close\n2026-01-02,"' + b"9" * 200_000 + b'"\n', "not a CSV"),
    ],
)
def test_a_file_that_is_no_csv_is_refused_in_words(content: bytes, says: str) -> None:
    with pytest.raises(LedgerError, match=says):
        price_file.read(content)


def test_an_old_macs_file_is_read() -> None:
    assert [r.price for r in rows("Date,Close\r2026-11-30,101\r2026-10-30,100\r")] == [101.0, 100.0]


def test_each_row_that_is_no_price_says_why() -> None:
    got = rows(
        "Date,Close\n30/11/2026,101\nsoon,5\n01/11/2026,abc\n02/11/2026,\n03/11/2026,0\n"
        "04/11/2026,-7\n30/12/2026,102\n30/11/2026,101\n30/11/2026,99\n31/02/2026,8\n"
    )
    assert [r.error for r in got] == [
        None,
        "'soon' is not a date",
        "'abc' is not a number",
        "no price above 0",
        "no price above 0",
        "no price above 0",
        "a day that has not come yet",
        "the day is in the file twice",
        "the day is in the file with two prices",
        "'31/02/2026' is not a date",
    ]
    assert [r.price for r in got] == [101.0, *[None] * 9]


def test_month_first_is_asked_for_and_not_guessed() -> None:
    text = "Date,Price\n11/30/2026,10\n10/05/2026,9\n"
    assert [r.error is None for r in rows(text)] == [False, True]
    assert [r.day for r in rows(text, day_first=False)] == [date(2026, 11, 30), date(2026, 10, 5)]


def test_the_columns_are_found_by_name_or_by_their_cells() -> None:
    def columns(text: str) -> tuple[str | None, str | None]:
        return price_file.guess(price_file.read(text.encode()))

    assert columns("Open,Trade date,Close price\n1,2026-01-02,3\n") == ("Trade date", "Close price")
    assert columns("a,b\n2026-01-02,3\n") == ("a", "b")
    assert columns("a,b\nx,y\n") == (None, None)
    assert columns("Date,Previous close,Close,Change\n2026-01-02,3,4,1\n") == ("Date", "Close")
    assert columns("תאריך,שינוי בשער,שער\n02/01/2026,1,3\n") == ("תאריך", "שער")
    assert columns("תאריך,שינוי בשער,שער קניה\n02/01/2026,1,3\n") == ("תאריך", "שער קניה")


def test_a_column_that_is_not_there_and_an_empty_file_are_refused() -> None:
    found = price_file.read(b"Date,Close\n2026-01-02,3\n")
    with pytest.raises(LedgerError, match="no column NAV"):
        price_file.parse(found, "Date", "NAV", day_first=True, agorot=False, today=TODAY)
    with pytest.raises(LedgerError, match="empty"):
        price_file.read(b"")


@pytest.mark.parametrize(
    ("price", "times"), [("12000", 100.0), ("1.2", 0.01), ("130", None), ("2400", None)]
)
def test_another_unit_is_told_by_the_known_price_nearest_in_time(
    price: str, times: float | None
) -> None:
    known = [(date(2020, 1, 1), 1.0), (date(2026, 11, 1), 120.0)]
    got = price_file.far(rows(f"Date,Close\n2026-11-30,{price}\n"), known)
    assert got == (None if times is None else pytest.approx(times))
    assert price_file.far(rows(f"Date,Close\n2026-11-30,{price}\n"), []) is None


def test_the_nearest_known_price_is_found_among_many_whatever_their_order() -> None:
    known = [(TODAY - timedelta(days=3 * n), float(n + 1)) for n in range(4000)]
    file = [price_file.PriceRow(2, TODAY - timedelta(days=3 * n + 1), 100.0 * (n + 1))
            for n in range(4000)]  # fmt: skip
    assert price_file.far(file, known) == pytest.approx(100)
    assert price_file.far([price_file.PriceRow(2, date(1990, 1, 1), 4000.0)], known) is None


def test_a_file_that_is_no_table_is_refused_at_once() -> None:
    with pytest.raises(LedgerError, match="columns"):
        price_file.read(b"{" + b"1," * 200_000 + b"}\n")
