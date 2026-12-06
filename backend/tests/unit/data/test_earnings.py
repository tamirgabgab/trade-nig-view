"""An earnings date inside a planned trade (DT8, ADR 0128): the trade's end on the exchange's
sessions (h bars, a half day, flat-by, daily bars); a report inside the trade, on its edges,
outside it, and unknown (no date, a date before the trade, a calendar not modelled); none for an
ETF. On the calendar alone (no network, no clock)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.data import earnings as er
from app.errors import ChartLabError
from app.models.bars import Interval
from app.models.symbols import SymbolInfo, SymbolType
from app.storage.documents import DocumentStore

NY = ZoneInfo("America/New_York")


def make(kind: SymbolType = "stock", exchange: str = "NASDAQ") -> SymbolInfo:
    return SymbolInfo(symbol="AAPL", display="AAPL", name="AAPL", type=kind, group="G",
                      exchange=exchange)  # fmt: skip


def at(day: str, hhmm: str) -> int:
    return int(datetime.fromisoformat(f"{day}T{hhmm}").replace(tzinfo=NY).timestamp())


US = make()


def test_the_trade_ends_after_h_bars_on_the_sessions() -> None:
    assert er.trade_end(US, Interval.MIN5, at("2026-12-04", "10:00"), 3, None) == at(
        "2026-12-04", "10:20"
    )  # the bars of 10:05, 10:10 and 10:15
    # Across the close of Friday into Monday: 15:50, 15:55, then Monday's 09:30.
    assert er.trade_end(US, Interval.MIN5, at("2026-12-04", "15:45"), 3, None) == at(
        "2026-12-07", "09:35"
    )


def test_a_half_day_ends_its_bars_at_its_early_close() -> None:
    # Fri 27 Nov 2026 closes at 13:00 New York; Mon 30 opens at 09:30.
    assert er.trade_end(US, Interval.H1, at("2026-11-27", "12:30"), 1, None) == at(
        "2026-11-30", "10:30"
    )
    assert er.trade_end(US, Interval.MIN30, at("2026-11-27", "12:00"), 1, None) == at(
        "2026-11-27", "13:00"
    )


def test_flat_by_cuts_the_trade_at_the_entry_sessions_flat_by() -> None:
    entry = at("2026-12-04", "15:00")
    assert er.trade_end(US, Interval.MIN5, entry, 50, "close") == at("2026-12-04", "16:00")
    assert er.trade_end(US, Interval.MIN5, entry, 50, "15:30") == at("2026-12-04", "15:30")
    assert er.trade_end(US, Interval.MIN5, entry, 3, "15:30") == at("2026-12-04", "15:20")


def test_out_of_hours_counts_from_the_next_session() -> None:
    assert er.trade_end(US, Interval.MIN5, at("2026-12-04", "18:00"), 1, None) == at(
        "2026-12-07", "09:35"
    )


def test_a_daily_trade_ends_at_the_close_of_its_last_session() -> None:
    entry = int(datetime(2026, 11, 25).timestamp()) // 86_400 * 86_400  # the bar's 00:00 UTC
    # Wed 25, then Fri 27 (a half day; Thanksgiving is closed) and Mon 30.
    assert er.trade_end(US, Interval.D1, entry, 1, None) == at("2026-11-27", "13:00")
    assert er.trade_end(US, Interval.D1, entry, 2, None) == at("2026-11-30", "16:00")


def test_a_calendar_not_modelled_has_no_end() -> None:
    assert er.trade_end(make(exchange="TASE"), Interval.MIN5, 0, 3, None) is None


ENTRY, END = at("2026-12-07", "15:00"), at("2026-12-08", "10:00")  # Monday 15:00 to Tuesday 10:00


def status(report: er.EarningsDate | None, entry: int = ENTRY, end: int | None = END) -> str:
    return er.exposure(US, report, entry, end).status


@pytest.mark.parametrize(
    ("day", "when", "expected"),
    [
        ("2026-12-07", "after_close", "inside"),  # held over Monday's close
        ("2026-12-08", "before_open", "inside"),  # held at Tuesday's open
        ("2026-12-07", "unknown", "inside"),  # the entry's day, time unknown
        ("2026-12-08", "unknown", "inside"),  # the exit's day, time unknown
        ("2026-12-08", "after_close", "outside"),  # after the exit
        ("2026-12-09", "before_open", "outside"),
        ("2026-12-04", "after_close", "unknown"),  # before the trade: the next one not known
        ("2026-12-07", "before_open", "unknown"),  # Monday's open, before the 15:00 entry
    ],
)
def test_inside_outside_and_unknown(day: str, when: er.When, expected: str) -> None:
    assert status(er.EarningsDate(date=day, when=when)) == expected


def test_the_edges_an_entry_at_the_open_and_an_exit_at_the_close() -> None:
    before = er.EarningsDate(date="2026-12-08", when="before_open")
    assert status(before, entry=at("2026-12-08", "09:30")) == "unknown"  # bought after it
    assert status(before, entry=at("2026-12-08", "09:29")) == "inside"
    after = er.EarningsDate(date="2026-12-07", when="after_close")
    assert status(after, end=at("2026-12-07", "16:00")) == "outside"  # sold at the close
    assert status(after, end=at("2026-12-07", "16:05")) == "inside"


def test_never_a_silent_pass() -> None:
    assert status(None) == "unknown"
    found = er.exposure(US, None, ENTRY, END)
    assert found.text == "Earnings date unknown: none entered (News tab)"
    assert status(er.EarningsDate(date="2026-12-05")) == "unknown"  # a Saturday
    assert status(er.EarningsDate(date="2026-12-08"), end=None) == "unknown"  # not modelled


def test_only_a_stock_reports() -> None:
    assert er.exposure(make(kind="etf"), None, ENTRY, END).status == "none"


def test_the_stored_date_through_the_store(tmp_path: Path) -> None:
    store = DocumentStore(tmp_path / "app.db", "earnings", ChartLabError)
    assert er.stored(store, "AAPL") is None
    store.put("AAPL", 0, {"date": "2026-12-07", "when": "after_close"})
    span = er.TradeSpan(interval=Interval.MIN5, entry_time=ENTRY, bars=12)
    assert er.check(store, US, span).status == "inside"
    store.close()
