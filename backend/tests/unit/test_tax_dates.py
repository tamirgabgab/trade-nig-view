"""TX1 (ADR 0310): the last day of a tax year a holding can be sold on, by its exchange's own
holidays and by what the bank counts. The expected days are written out from the calendars."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, get_args

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from app.ledger.book import Currency
from app.ledger.tax_dates import (
    Venue,
    last_days,
    open_days,
    settle_days,
    settles,
    turns_year,
    venue_of,
)
from app.models.symbols import SymbolInfo

VENUES: tuple[Venue, ...] = get_args(Venue)


@pytest.mark.parametrize(
    ("venue", "year", "safe", "trade", "after"),
    [
        # A Thursday. London: the 28th is a bank holiday, and so is 1 January; two days.
        ("new_york", 2026, 30, 31, "2027-01-04"),
        ("tel_aviv", 2026, 30, 31, "2027-01-01"),
        ("london", 2026, 29, 31, "2027-01-05"),
        # A Friday. London takes one day by then, and 3 January is a bank holiday in its place.
        ("new_york", 2027, 30, 31, "2028-01-03"),
        ("tel_aviv", 2027, 30, 31, "2028-01-03"),
        ("london", 2027, 30, 31, "2028-01-04"),
        # A Sunday: the last day it is open is a Friday, and the one before it is the safe one.
        ("new_york", 2028, 28, 29, "2029-01-02"),
        # Tel Aviv's week was Sunday to Thursday until 2026: 31 December 2021 was a Friday.
        ("tel_aviv", 2021, 29, 30, "2022-01-02"),
        ("tel_aviv", 2023, 28, 31, "2024-01-01"),  # a Sunday it was open on
        # New York took two days until May 2024, and three until September 2017.
        ("new_york", 2023, 27, 29, "2024-01-03"),
        ("new_york", 2016, 27, 30, "2017-01-05"),
        # And five until June 1995; London three until October 2014.
        ("new_york", 1994, 22, 30, "1995-01-09"),
        ("london", 2013, 24, 31, "2014-01-06"),
        ("london", 2014, 29, 31, "2015-01-05"),
        ("europe", 2026, 29, 31, "2027-01-04"),  # by weekdays alone
        ("crypto", 2028, 31, 31, "2028-12-31"),  # a Sunday, done at once
        ("fund", 2026, 30, 31, "2027-01-01"),
    ],
)
def test_the_last_days_of_a_year(
    venue: Venue, year: int, safe: int, trade: int, after: str
) -> None:
    got = last_days(venue, year)
    assert (got.safe, got.trade) == (date(year, 12, safe), date(year, 12, trade))
    assert settles(venue, got.trade) == date.fromisoformat(after)
    assert (got.by("unknown"), got.by("settlement"), got.by("trade")) == (
        got.safe,
        got.safe,
        got.trade,
    )


def _info(**known: Any) -> SymbolInfo:
    row = {"symbol": "X", "display": "X", "name": "X", "type": "stock", "group": ""}
    return SymbolInfo.model_validate(row | {"exchange": "", "currency": "USD"} | known)


@pytest.mark.parametrize(
    ("symbol", "info", "currency", "venue"),
    [
        ("AAPL", _info(exchange="NASDAQ"), "USD", "new_york"),
        ("AAPL", _info(exchange="NASDAQ"), "ILS", "new_york"),  # kept in shekels at the bank
        ("SCHD", _info(), "USD", "new_york"),  # not of the universe
        ("SCHD", _info(), "ILS", "fund"),  # nor of it, in shekels: it may be a fund's name
        ("BRK.B", _info(), "USD", "new_york"),  # a class of shares, not an exchange
        ("TEVA.TA", _info(exchange="TASE"), "ILS", "tel_aviv"),
        ("CSPX.L", _info(), "USD", "london"),
        ("cspx.l", None, "USD", "london"),
        ("VWCE.DE", _info(), "USD", "europe"),
        ("BTC-USD", _info(type="crypto", exchange="CCC"), "USD", "crypto"),
        ("DOGE-USD", _info(), "ILS", "crypto"),  # a coin that is not of the universe
        ("5113022", _info(), "ILS", "fund"),  # an Israeli mutual fund's number
        ("5113022", None, "ILS", "fund"),
    ],
)
def test_where_a_holding_is_sold(
    symbol: str, info: SymbolInfo | None, currency: Currency, venue: Venue
) -> None:
    assert venue_of(symbol, info, currency) == venue


@given(st.sampled_from(VENUES), st.integers(2014, 2040), st.integers(1, 31))
def test_the_safe_day_is_the_last_one_that_settles_inside_the_year(
    venue: Venue, year: int, day: int
) -> None:
    got, sold = last_days(venue, year), date(year, 12, day)
    assume(sold in open_days(venue, year))
    assert got.safe <= got.trade <= date(year, 12, 31)
    assert got.safe == got.trade or venue != "crypto"
    # Every day up to it settles inside the year, and every one after it does not.
    assert turns_year(venue, sold) is (sold > got.safe)
    wait = settles(venue, sold) - sold
    assert timedelta(days=settle_days(venue, sold)) <= wait <= timedelta(days=9)


def test_no_sale_before_december_turns_the_year() -> None:
    assert not any(turns_year(v, date(2026, m, 28)) for v in VENUES for m in range(1, 12))
