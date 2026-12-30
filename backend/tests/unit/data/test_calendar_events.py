"""The calendar's events (LP1): the NYSE's days off, the Bank of Israel's decisions file, Alpaca's
dividends and splits, Yahoo's earnings dates, the user's date winning its quarter, the cache in
``bars.db`` and the daily refresh. Hand-built responses only: no network, no clock."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from app.config import REPO_ROOT
from app.data import calendar_events as ce
from app.data.cache.event_cache import EventCache
from app.data.earnings import EarningsDate
from app.data.providers.yahoo import Report, YahooProvider, earnings_from_yahoo
from app.data.ratelimit import TokenBucket
from app.data.trading_calendar import days_off_until, nyse_days_off, sessions, tase_days_off
from app.errors import ChartLabError
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

BOI_FILE = REPO_ROOT / "backend" / "config" / "boi_rate_decisions.toml"
MACRO_FILE = REPO_ROOT / "backend" / "config" / "us_macro_events.toml"


def stock(symbol: str = "AAPL", kind: str = "stock", exchange: str = "NASDAQ") -> SymbolInfo:
    return SymbolInfo.model_validate(
        {
            "symbol": symbol,
            "display": symbol,
            "name": symbol,
            "type": kind,
            "group": "G",
            "exchange": exchange,
        }
    )


# ------------------------------------------------------------------ the NYSE's days off


def test_thanksgiving_week_has_a_holiday_and_a_half_day() -> None:
    days = nyse_days_off(date(2026, 11, 23), date(2026, 11, 29))
    assert [(d.day, d.kind, d.close) for d in days] == [
        (date(2026, 11, 26), "holiday", None),
        (date(2026, 11, 27), "early_close", "13:00"),
    ]
    assert days[0].name == "Thanksgiving"


def test_weekends_are_not_days_off() -> None:
    assert nyse_days_off(date(2026, 12, 5), date(2026, 12, 6)) == []


def test_nothing_past_the_calendars_last_known_day() -> None:
    """Past it every weekday would read as closed: no event is better than a made-up one."""
    _, _, last = sessions("nyse")
    after = date.fromordinal(date(1970, 1, 1).toordinal() + last + 1)
    assert nyse_days_off(after, date(after.year + 2, 12, 31)) == []


def test_an_unnamed_closure_is_still_a_holiday() -> None:
    """2025-01-09 (a national day of mourning) is not a regular holiday."""
    (day,) = nyse_days_off(date(2025, 1, 9), date(2025, 1, 9))
    assert day.kind == "holiday"
    assert day.name == "Market closed"


# ------------------------------------------------------------------ the Bank of Israel's file


def test_the_boi_file_parses_sorted_and_without_duplicates() -> None:
    found = ce.boi_decisions(BOI_FILE)
    events = found.events
    days = [e.day for e in events]
    assert days == sorted(days)
    assert len(set(days)) == len(days)
    assert {e.kind for e in events} == {"boi_rate"}
    assert {e.source for e in events} == {"boi"}
    assert date(2026, 11, 23) in days  # the decision of the press release of that day
    assert date(2027, 1, 4) in days
    assert found.until == days[-1]
    assert {e.read_on for e in events} == {date(2026, 12, 12)}


def test_the_boi_file_names_its_source() -> None:
    with BOI_FILE.open("rb") as f:
        doc = tomllib.load(f)
    assert str(doc["source"]).startswith("https://www.boi.org.il/")
    assert date.fromisoformat(str(doc["read_on"]))


@pytest.mark.parametrize(
    "body",
    [
        'dates = ["2026-02-23", "2026-01-05"]',
        'dates = ["2026-01-05", "2026-01-05"]',
        'dates = ["2026-02-30"]',
    ],
)
def test_a_bad_boi_file_fails(tmp_path: Path, body: str) -> None:
    path = tmp_path / "boi.toml"
    path.write_text(f'source = "https://www.boi.org.il/x"\nread_on = "2026-12-12"\n{body}\n')
    with pytest.raises(ValueError, match=r"sorted|Invalid|day is out of range"):
        ce.boi_decisions(path)


# ------------------------------------------------------------------ Tel Aviv's days off (DH3)

#: The Bank of Israel's "Markets Department business days for 2027": Israel's bank and public
#: holidays that fall on Tel Aviv's trading days (Monday to Friday).
BANK_2027 = {
    date(2027, 3, 23): "Purim",
    date(2027, 4, 22): "Passover",
    date(2027, 4, 28): "Last day of Passover",
    date(2027, 5, 12): "Independence Day",
    date(2027, 6, 11): "Shavuot",
    date(2027, 8, 12): "Tisha B'Av",
    date(2027, 10, 11): "Yom Kippur",
}


def test_tel_aviv_is_closed_on_every_bank_holiday_of_2027() -> None:
    closed = {
        d.day: d.name
        for d in tase_days_off(date(2027, 1, 1), date(2027, 12, 31))
        if d.kind == "holiday"
    }
    assert BANK_2027.items() <= closed.items()
    # The rest are eves, Memorial Day and the Friday between the high holidays.
    assert len(closed) == 15


def test_a_friday_is_no_half_day_and_the_week_changed_in_2026() -> None:
    year = tase_days_off(date(2026, 1, 5), date(2026, 12, 31))
    early = [d for d in year if d.kind == "early_close"]
    assert [(d.day, d.close) for d in early] == [
        (date(2026, 4, 6), "14:15"),
        *((date(2026, 9, n), "14:15") for n in (28, 29, 30)),
        (date(2026, 10, 1), "14:15"),
    ]
    # Before 2026-01-05 Sunday was a trading day and Friday was not.
    before = {d.day.isoweekday() for d in tase_days_off(date(2015, 1, 1), date(2025, 12, 31))}
    assert 7 in before
    assert not before & {5, 6}


def test_past_the_known_days_nothing_is_made_up() -> None:
    last = days_off_until()
    after = date.fromordinal(last.toordinal() + 40)
    assert tase_days_off(after, date(after.year + 2, 12, 31)) == []


# ------------------------------------------------------------------ the US releases (DH3)


def test_the_macro_file_has_five_releases_on_weekdays_at_new_yorks_times() -> None:
    found = ce.macro_events(MACRO_FILE)
    by_title: dict[str, list[ce.CalendarEvent]] = {}
    for e in found.events:
        by_title.setdefault(e.title, []).append(e)
    counts = {t: len(v) for t, v in by_title.items()}
    monthly = dict.fromkeys(("US CPI", "US jobs report", "US GDP", "US PCE inflation"), 12)
    assert counts == {"Fed rate decision": 7, **monthly}
    assert all(e.day.isoweekday() <= 5 for e in found.events)
    assert not {d.day for d in nyse_days_off(date(2027, 1, 1), date(2027, 12, 31))} & {
        e.day for e in found.events if e.source != "bls"
    }
    assert {e.time for e in found.events if e.source == "fed"} == {"14:00"}
    assert {e.time for e in found.events if e.source != "fed"} == {"08:30"}
    # The Fed's meeting of 26-27 October 2027 decides no rate (its release of 2026-11-12).
    assert date(2027, 10, 27) not in {e.day for e in found.events if e.source == "fed"}
    assert found.until == date(2027, 12, 31)


@pytest.mark.parametrize(
    ("dates", "why"),
    [
        ('["2027-02-01", "2027-01-01"]', "sorted"),
        ('["2028-01-05"]', "outside 2027-01-01 to 2027-12-31"),
        ('["2026-12-31"]', "outside"),
        ('["2027-02-30"]', "Invalid|out of range"),
    ],
)
def test_a_bad_macro_file_fails(tmp_path: Path, dates: str, why: str) -> None:
    path = tmp_path / "macro.toml"
    path.write_text(
        'read_on = "2026-12-29"\nfrom = "2027-01-01"\nuntil = "2027-12-31"\n[[release]]\n'
        f'title = "US CPI"\nsource = "bls"\ntime = "08:30"\ndates = {dates}\n'
    )
    with pytest.raises(ValueError, match=why):
        ce.macro_events(path)


# ------------------------------------------------------------------ Alpaca's dividends and splits


def test_alpaca_dividends_and_splits_on_their_ex_dates() -> None:
    raw: Mapping[str, Sequence[Mapping[str, Any]]] = {
        "cash_dividends": [
            {
                "symbol": "BRK.B",
                "ex_date": "2026-11-10",
                "rate": 0.26,
                "payable_date": "2026-11-13",
                "process_date": "2026-11-13",
            },
            {
                "symbol": "BRK.B",
                "ex_date": "2016-02-04",
                "rate": 0.52,
                "process_date": "2016-02-04",
            },  # an old row: no payable date
            {"symbol": "OTHER", "ex_date": "2026-11-10", "rate": 9.0},
        ],
        "forward_splits": [
            {
                "symbol": "BRK.B",
                "ex_date": "2020-08-31",
                "new_rate": 4,
                "old_rate": 1,
                "payable_date": "2020-08-28",
            },
        ],
        "reverse_splits": [
            {"symbol": "BRK.B", "ex_date": "2024-01-02", "new_rate": 1, "old_rate": 10},
        ],
        "name_changes": [
            {"old_symbol": "BRK.B", "new_symbol": "BRK.C", "process_date": "2026-1-1"}
        ],
    }
    events = ce.alpaca_calendar(raw, "BRK.B", "BRK-B")
    assert [(e.day, e.kind, e.symbol, e.amount, e.pay_date, e.ratio) for e in events] == [
        (date(2016, 2, 4), "dividend", "BRK-B", 0.52, None, None),
        (date(2020, 8, 31), "split", "BRK-B", None, None, 4.0),
        (date(2024, 1, 2), "split", "BRK-B", None, None, 0.1),
        (date(2026, 11, 10), "dividend", "BRK-B", 0.26, date(2026, 11, 13), None),
    ]
    assert {e.source for e in events} == {"alpaca"}
    assert events[2].title == "Reverse split"


def test_an_alpaca_row_without_an_ex_date_is_left_out() -> None:
    raw = {"cash_dividends": [{"symbol": "AAPL", "rate": 0.26, "ex_date": None}]}
    assert ce.alpaca_calendar(raw, "AAPL", "AAPL") == []


def test_a_split_row_without_both_positive_rates_is_left_out_not_the_symbol() -> None:
    # LP11: one such row raised, so the symbol's every dividend and split was lost and retried.
    raw = {
        "cash_dividends": [{"symbol": "AAPL", "rate": 0.26, "ex_date": "2026-02-09"}],
        "forward_splits": [
            {"symbol": "AAPL", "new_rate": 4, "old_rate": 0, "ex_date": "2026-03-02"},
            {"symbol": "AAPL", "old_rate": 1, "ex_date": "2026-03-03"},
            {"symbol": "AAPL", "new_rate": "x", "old_rate": 1, "ex_date": "2026-03-04"},
        ],
    }
    assert [e.kind for e in ce.alpaca_calendar(raw, "AAPL", "AAPL")] == ["dividend"]


# ------------------------------------------------------------------ Yahoo's earnings dates


def _dates(*stamps: str) -> pd.DataFrame:
    # As yfinance gives it: the index in New York's zone.
    index = pd.DatetimeIndex(pd.to_datetime(list(stamps), utc=True), name="Earnings Date")
    index = index.tz_convert("America/New_York")
    return pd.DataFrame({"EPS Estimate": [1.0] * len(stamps)}, index=index)


def test_yahoo_dates_in_new_york_with_the_time_of_day() -> None:
    frame = _dates(
        "2027-01-28 16:00:00-05:00",  # after the close
        "2026-10-30 07:00:00-04:00",  # before the open
        "2026-07-31 00:00:00-04:00",  # midnight: no time given
        "2026-05-01 12:00:00-04:00",  # inside the session: not before nor after
        "2026-01-30 20:00:00-05:00",  # 01:00 UTC the next day: still the 30th in New York
    )
    reports = earnings_from_yahoo(frame, {})
    assert reports == [
        Report(date(2026, 1, 30), "after_close", estimated=False),
        Report(date(2026, 5, 1), "unknown", estimated=False),
        Report(date(2026, 7, 31), "unknown", estimated=False),
        Report(date(2026, 10, 30), "before_open", estimated=False),
        Report(date(2027, 1, 28), "after_close", estimated=False),
    ]


def test_yahoo_dates_elsewhere_in_their_exchanges_zone_time_unknown() -> None:
    # 06:00 in Tel Aviv on 11-18 is 23:00 on 11-17 in New York.
    frame = _dates("2026-11-17 23:00:00-05:00")
    assert earnings_from_yahoo(frame, {}, "Asia/Jerusalem") == [
        Report(date(2026, 11, 18), "unknown")
    ]


def test_a_yahoo_window_marks_the_next_date_estimated() -> None:
    frame = _dates("2027-01-28 16:00:00-05:00", "2026-10-30 16:00:00-04:00")
    window = {"Earnings Date": [date(2027, 1, 27), date(2027, 2, 1)]}
    reports = earnings_from_yahoo(frame, window)
    assert reports[-1] == Report(date(2027, 1, 28), "after_close", estimated=True)
    assert not reports[0].estimated


def test_the_calendars_date_alone_is_used_when_the_dates_have_none() -> None:
    reports = earnings_from_yahoo(pd.DataFrame(), {"Earnings Date": [date(2027, 1, 28)]})
    assert reports == [Report(date(2027, 1, 28), "unknown", estimated=False)]


def test_no_dates_no_reports() -> None:
    assert earnings_from_yahoo(pd.DataFrame(), {}) == []


def test_the_provider_reads_both_and_waits_its_turn() -> None:
    asked: list[str] = []

    def dates(ticker: str) -> pd.DataFrame:
        asked.append(f"dates {ticker}")
        return _dates("2027-01-28 16:00:00-05:00")

    def calendar(ticker: str) -> Mapping[str, Any]:
        asked.append(f"calendar {ticker}")
        return {}

    provider = YahooProvider(
        earnings_dates=dates, earnings_calendar=calendar, bucket=TokenBucket(1e9, 1e9)
    )
    assert provider.fetch_earnings(stock()) == [Report(date(2027, 1, 28), "after_close", False)]
    assert asked == ["dates AAPL", "calendar AAPL"]


# ------------------------------------------------------------------ the user's date wins


def _yahoo(day: str, symbol: str = "AAPL") -> ce.CalendarEvent:
    return ce.CalendarEvent(
        day=date.fromisoformat(day),
        kind="earnings",
        source="yahoo",
        symbol=symbol,
        title="Earnings",
        when="after_close",
    )


def test_the_users_date_replaces_yahoos_in_the_same_quarter() -> None:
    yahoo = [_yahoo("2026-10-29"), _yahoo("2027-01-28"), _yahoo("2027-01-29", "MSFT")]
    user = {"AAPL": EarningsDate(date="2027-02-02", when="before_open")}
    merged = ce.merge_earnings(user, yahoo)
    assert [(e.day, e.symbol, e.source, e.when) for e in merged] == [
        (date(2026, 10, 29), "AAPL", "yahoo", "after_close"),
        (date(2027, 1, 29), "MSFT", "yahoo", "after_close"),
        (date(2027, 2, 2), "AAPL", "user", "before_open"),
    ]


# ------------------------------------------------------------------ the cache and the refresh


def _store(tmp_path: Path, *, offline: list[ce.CalendarEvent] | None = None) -> ce.CalendarStore:
    earnings = DocumentStore(tmp_path / "app.db", "earnings", ChartLabError)
    return ce.CalendarStore(
        EventCache(tmp_path / "bars.db"),
        earnings,
        ce.boi_decisions(BOI_FILE),
        ce.macro_events(MACRO_FILE),
        offline=offline,
    )


def _dividend(day: str, symbol: str = "AAPL") -> ce.CalendarEvent:
    return ce.CalendarEvent(
        day=date.fromisoformat(day),
        kind="dividend",
        source="alpaca",
        symbol=symbol,
        title="Dividend",
        amount=0.26,
    )


def test_the_store_answers_from_the_cache_by_window_symbol_and_kind(tmp_path: Path) -> None:
    store = _store(tmp_path)
    cache = EventCache(tmp_path / "bars.db")
    cache.replace("AAPL", "alpaca", [_dividend("2026-11-10"), _dividend("2026-08-11")])
    cache.replace("MSFT", "alpaca", [_dividend("2026-11-19", "MSFT")])
    got = store.events(date(2026, 11, 1), date(2026, 11, 30), ["AAPL"], {"dividend", "holiday"})
    assert [(e.day, e.kind, e.symbol) for e in got] == [
        (date(2026, 11, 10), "dividend", "AAPL"),
        (date(2026, 11, 26), "holiday", None),
    ]


def test_market_events_come_whatever_the_symbols(tmp_path: Path) -> None:
    got = _store(tmp_path).events(date(2026, 11, 20), date(2026, 11, 30), [], set(ce.KINDS))
    assert [(e.day, e.kind) for e in got] == [
        (date(2026, 11, 23), "boi_rate"),
        (date(2026, 11, 26), "holiday"),
        (date(2026, 11, 27), "early_close"),
    ]


def test_the_users_earnings_date_is_in_the_store(tmp_path: Path) -> None:
    store = _store(tmp_path)
    earnings = DocumentStore(tmp_path / "app.db", "earnings", ChartLabError)
    earnings.put("AAPL", 0, {"date": "2027-01-28", "when": "after_close"})
    got = store.events(date(2027, 1, 1), date(2027, 1, 31), ["AAPL"], {"earnings"})
    assert [(e.day, e.source, e.when) for e in got] == [(date(2027, 1, 28), "user", "after_close")]


def test_yahoos_past_dates_survive_a_refresh_its_future_ones_are_replaced(tmp_path: Path) -> None:
    cache = EventCache(tmp_path / "bars.db")
    today = date(2026, 12, 12)
    cache.replace("AAPL", "yahoo", [_yahoo("2026-10-29"), _yahoo("2027-01-28")], keep_before=today)
    cache.replace("AAPL", "yahoo", [_yahoo("2027-01-30")], keep_before=today)
    got = cache.read(["AAPL"], date(2026, 1, 1), date(2027, 12, 31))
    assert [e.day for e in got] == [date(2026, 10, 29), date(2027, 1, 30)]


def test_offline_the_store_reads_its_fixtures_only(tmp_path: Path) -> None:
    store = _store(tmp_path, offline=[_dividend("2026-11-10")])
    EventCache(tmp_path / "bars.db").replace("AAPL", "alpaca", [_dividend("2026-11-11")])
    got = store.events(date(2026, 11, 1), date(2026, 11, 15), ["AAPL"], {"dividend"})
    assert [e.day for e in got] == [date(2026, 11, 10)]


def test_events_round_trip_through_json() -> None:
    event = ce.CalendarEvent(
        day=date(2026, 11, 10),
        kind="dividend",
        source="alpaca",
        symbol="AAPL",
        title="Dividend",
        amount=0.26,
        pay_date=date(2026, 11, 13),
    )
    assert ce.from_json(ce.to_json(event)) == event


class _Fakes:
    def __init__(self) -> None:
        self.alpaca: list[str] = []
        self.yahoo: list[str] = []
        self.fail = False

    def actions(self, info: SymbolInfo, start: date, end: date) -> dict[str, list[dict[str, Any]]]:
        self.alpaca.append(info.symbol)
        if self.fail:
            raise RuntimeError("Alpaca is down")
        assert start <= date(2016, 1, 1)
        assert end > date(2027, 1, 1)
        return {"cash_dividends": [{"symbol": info.symbol, "ex_date": "2026-11-10", "rate": 1}]}

    def earnings(self, info: SymbolInfo) -> list[Report]:
        self.yahoo.append(info.symbol)
        return [Report(date(2027, 1, 28), "after_close", estimated=True)]


def _refresher(tmp_path: Path, fakes: _Fakes, symbols: list[SymbolInfo]) -> ce.CalendarRefresher:
    return ce.CalendarRefresher(
        EventCache(tmp_path / "bars.db"),
        lambda: symbols,
        alpaca=fakes.actions,
        yahoo=fakes.earnings,
        today=lambda: date(2026, 12, 12),
    )


def test_the_refresh_reads_each_source_once_a_day(tmp_path: Path) -> None:
    fakes = _Fakes()
    etf = stock("SPY", "etf", "NYSE Arca")
    tase = stock("TEVA.TA", "stock", "TASE")
    refresher = _refresher(tmp_path, fakes, [stock(), etf, tase])
    refresher.refresh()
    refresher.refresh()  # the same day: nothing asked again
    assert fakes.alpaca == ["AAPL", "SPY"]  # US stocks and ETFs only
    assert fakes.yahoo == ["AAPL", "TEVA.TA"]  # stocks only: an ETF reports no earnings
    got = EventCache(tmp_path / "bars.db").read(["AAPL"], date(2026, 1, 1), date(2027, 12, 31))
    assert [(e.day, e.kind, e.source, e.estimated) for e in got] == [
        (date(2026, 11, 10), "dividend", "alpaca", False),
        (date(2027, 1, 28), "earnings", "yahoo", True),
    ]
    assert refresher.pending([stock(), etf]) == []


def test_a_symbol_asked_for_is_refreshed_and_pending_until_then(tmp_path: Path) -> None:
    fakes = _Fakes()
    refresher = _refresher(tmp_path, fakes, [])
    nvda = stock("NVDA")
    assert refresher.pending([nvda]) == ["NVDA"]
    refresher.ask([nvda])
    refresher.refresh()
    assert fakes.alpaca == ["NVDA"]
    assert refresher.pending([nvda]) == []


def test_a_failed_source_is_not_marked_done_and_not_retried_at_once(tmp_path: Path) -> None:
    fakes = _Fakes()
    fakes.fail = True
    refresher = _refresher(tmp_path, fakes, [stock()])
    refresher.refresh()
    refresher.refresh()  # within the retry wait
    assert fakes.alpaca == ["AAPL"]
    assert refresher.pending([stock()]) == []  # waits for its retry: the page stops asking


def test_a_few_failed_symbols_are_no_fault_of_the_refresh_and_most_are(tmp_path: Path) -> None:
    fakes = _Fakes()
    names = [stock("AAPL"), stock("MSFT"), stock("OLD")]
    actions = fakes.actions

    def one_gone(info: SymbolInfo, start: date, end: date) -> object:
        if info.symbol == "OLD":
            raise RuntimeError("no such symbol")
        return actions(info, start, end)

    fakes.actions = one_gone  # pyright: ignore[reportAttributeAccessIssue]
    refresher = _refresher(tmp_path, fakes, names)
    refresher.refresh()
    refresher.refresh()  # only the one that failed is left, waiting: still no fault
    assert (refresher.failing, refresher.pulse.error) == (1, None)
    fakes.fail = True
    gone = _refresher(tmp_path / "gone", fakes, names)
    gone.refresh()
    assert gone.failing == 3
    assert gone.pulse.error is not None
    gone.refresh()  # each waits for its retry: it still does not work
    assert gone.pulse.error is not None
    fakes.fail = False
    gone._failed.clear()  # pyright: ignore[reportPrivateUsage] - an hour later
    gone.refresh()
    assert (gone.failing, gone.pulse.error) == (1, None)


def test_the_first_time_none_answers_it_is_asked_again_within_minutes(tmp_path: Path) -> None:
    """DH9: the computer woke before its network did; an outage that goes on waits the hour."""
    now = [10_000.0]
    fakes = _Fakes()
    fakes.fail = True
    refresher = _refresher(tmp_path, fakes, [stock("SPY", "etf", "NYSE Arca")])
    refresher._clock = lambda: now[0]  # pyright: ignore[reportPrivateUsage]

    def asked(after: float) -> int:
        now[0] += after
        refresher.refresh()
        return len(fakes.alpaca)

    assert [asked(s) for s in (0, ce.SOON_S - 1, 1, ce.SOON_S, ce.RETRY_S)] == [1, 1, 2, 2, 3]
    fakes.fail = False
    assert asked(ce.RETRY_S) == 4
    assert refresher.pulse.error is None


def test_the_one_stock_among_funds_that_fails_is_no_fault(tmp_path: Path) -> None:
    """Yahoo is asked for the stocks alone: one of one is not the source."""
    funds = [stock(s, "etf", "NYSE Arca") for s in ("SPY", "QQQ", "IWM")]
    fakes = _Fakes()

    def none(info: SymbolInfo) -> list[Report]:
        raise RuntimeError(f"No earnings of {info.symbol}")

    fakes.earnings = none
    refresher = _refresher(tmp_path, fakes, [stock(), *funds])
    refresher.refresh()
    assert (refresher.failing, refresher.pulse.error) == (1, None)


def test_a_yahoo_date_that_moved_is_replaced_even_once_past(tmp_path: Path) -> None:
    cache = EventCache(tmp_path / "bars.db")
    old = [Report(date(2026, 7, 30), "after_close"), Report(date(2026, 10, 28), "unknown", True)]
    lists = [old, [Report(date(2026, 7, 30), "after_close"), Report(date(2026, 11, 4), "unknown")]]
    refresher = ce.CalendarRefresher(
        cache, lambda: [stock()], alpaca=None, yahoo=lambda _: lists.pop(0),
        today=lambda: date(2026, 10, 20) if len(lists) == 2 else date(2026, 10, 29),
    )  # fmt: skip
    refresher.refresh()
    refresher.refresh()  # the next day: the estimated 10-28 was never held, 11-04 is
    got = cache.read(["AAPL"], date(2026, 1, 1), date(2027, 12, 31))
    assert [e.day for e in got] == [date(2026, 7, 30), date(2026, 11, 4)]


def test_two_dividends_on_one_day_are_both_held(tmp_path: Path) -> None:
    cache = EventCache(tmp_path / "bars.db")
    special = ce.CalendarEvent(date(2026, 11, 10), "dividend", "alpaca", "AAPL", "Dividend", 1.0)
    cache.replace("AAPL", "alpaca", [_dividend("2026-11-10"), special])
    got = cache.read(["AAPL"], date(2026, 11, 1), date(2026, 11, 30))
    assert [e.amount for e in got] == [0.26, 1.0]  # the regular and the special one
