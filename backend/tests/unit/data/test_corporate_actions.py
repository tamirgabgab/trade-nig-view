"""Corporate actions: Alpaca's list read and checked against Yahoo's, on hand-made payloads in the
shape the user recorded (``scripts/record-corporate-actions.ps1``, 2026-11-30)."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx2
import pandas as pd
import pytest

from app.data.bar_service import BarService
from app.data.cache.bar_cache import BarCache
from app.data.corporate_actions import (
    MARGIN,
    START,
    CorporateActions,
    Event,
    RawActions,
    Row,
    alpaca_events,
    compare,
)
from app.data.providers.alpaca import AlpacaProvider
from app.data.providers.base import ProviderError, RateLimitedError
from app.data.providers.yahoo import YahooProvider, events_from_history
from app.data.ratelimit import TokenBucket
from app.data.universe import Universe
from app.errors import DataUnavailableError
from app.models.symbols import SymbolInfo

NVDA = SymbolInfo(
    symbol="NVDA", display="NVDA", name="NVIDIA", type="stock", group="Stocks", exchange="NASDAQ"
)
BRKB = SymbolInfo(
    symbol="BRK-B", display="BRK.B", name="Berkshire", type="stock", group="Stocks", exchange="NYSE"
)
NO_WAIT = TokenBucket(rate=1e9, capacity=1e9)


def dividend(symbol: str, ex: str, rate: float) -> dict[str, object]:
    # An old row: no cusip, record or payable date; process_date is the ex date.
    return {"cusip": "", "ex_date": ex, "foreign": False, "id": "x", "process_date": ex,
            "rate": rate, "special": False, "symbol": symbol}  # fmt: skip


def split(symbol: str, ex: str, new: float, old: float = 1) -> dict[str, object]:
    # A split is payable before its ex date (due bills).
    return {"ex_date": ex, "new_rate": new, "old_rate": old, "payable_date": "2020-01-01",
            "process_date": ex, "symbol": symbol}  # fmt: skip


MLNX: dict[str, object] = {
    "acquiree_symbol": "MLNX",
    "acquirer_symbol": "NVDA",
    "effective_date": "2020-04-27",
    "process_date": "2020-04-27",
    "rate": 125,
}
NVDA_ACTIONS: dict[str, list[dict[str, object]]] = {
    "cash_dividends": [
        dividend("NVDA", "2019-02-28", 0.16),
        dividend("NVDA", "2022-03-02", 0.04),
        dividend("NVDA", "2024-09-12", 0.01),
        dividend("AAPL", "2019-02-08", 0.73),  # another symbol of the same answer
    ],
    "forward_splits": [split("NVDA", "2021-07-20", 4), split("NVDA", "2024-06-10", 10)],
    "cash_mergers": [MLNX],
}


# ---------------------------------------------------------------- Alpaca's list


def test_a_dividend_is_divided_by_the_later_splits_only() -> None:
    events, _ = alpaca_events(NVDA_ACTIONS, "NVDA")
    dividends = {e.ex_date: e.value for e in events if e.kind == "dividend"}
    assert dividends == {
        date(2019, 2, 28): pytest.approx(0.16 / 40),  # before both splits
        date(2022, 3, 2): pytest.approx(0.04 / 10),  # before the second
        date(2024, 9, 12): 0.01,  # after both
    }
    assert {(e.ex_date, e.value) for e in events if e.kind == "split"} == {
        (date(2021, 7, 20), 4.0),
        (date(2024, 6, 10), 10.0),
    }


def test_a_split_after_until_divides_no_dividend() -> None:
    actions = {
        "cash_dividends": [dividend("X", "2024-01-02", 1.0)],
        "forward_splits": [split("X", "2024-06-03", 4)],
    }
    assert alpaca_events(actions, "X", date(2024, 5, 31))[0][0].value == 1.0  # not applied yet
    assert alpaca_events(actions, "X", date(2024, 6, 3))[0][0].value == 0.25


def test_a_reverse_split_is_a_ratio_below_one() -> None:
    actions = {
        "reverse_splits": [split("X", "2023-05-01", 1, 10)],
        "cash_dividends": [dividend("X", "2022-01-03", 2.0)],
    }
    events, _ = alpaca_events(actions, "X")
    assert sorted((e.kind, e.value) for e in events) == [("dividend", 20.0), ("split", 0.1)]


def test_dividends_of_one_ex_date_are_summed() -> None:
    events, _ = alpaca_events(
        {"cash_dividends": [dividend("X", "2024-01-05", 0.5), dividend("X", "2024-01-05", 2)]}, "X"
    )
    assert events == [Event("dividend", date(2024, 1, 5), 2.5)]


def test_a_merger_where_the_symbol_buys_is_not_its_action() -> None:
    assert alpaca_events(NVDA_ACTIONS, "NVDA")[1] == []
    other = alpaca_events(NVDA_ACTIONS, "MLNX")[1]
    assert [(o.type, o.date) for o in other] == [("cash_mergers", date(2020, 4, 27))]
    assert other[0].detail == "acquiree_symbol MLNX, acquirer_symbol NVDA, rate 125"


def test_a_malformed_action_is_a_provider_error() -> None:
    with pytest.raises(ProviderError, match="corporate action"):
        alpaca_events({"cash_dividends": [{"symbol": "X", "rate": 1}]}, "X")
    with pytest.raises(ProviderError, match="corporate action"):
        alpaca_events({"forward_splits": [split("X", "2024-01-02", 2, 0)]}, "X")


# ---------------------------------------------------------------- the comparison


def div(day: str, value: float) -> Event:
    return Event("dividend", date.fromisoformat(day), value)


@pytest.mark.parametrize(
    ("alpaca", "yahoo", "status"),
    [
        (div("2024-03-01", 0.26), div("2024-03-01", 0.26), "match"),
        (div("2024-03-01", 0.26), div("2024-03-04", 0.26), "match"),  # Friday, Monday
        (div("2024-03-01", 0.26), div("2024-03-05", 0.26), "date"),  # two weekdays
        (div("2024-03-01", 0.26), div("2024-03-01", 0.2699), "match"),  # within a cent
        (div("2024-03-01", 0.26), div("2024-03-01", 0.2701), "amount"),
        (div("2024-03-01", 10.0), div("2024-03-01", 10.049), "match"),  # within 0.5 %
        (div("2024-03-01", 10.0), div("2024-03-01", 10.051), "amount"),
        (Event("split", date(2024, 6, 10), 10), Event("split", date(2024, 6, 10), 10), "match"),
        (Event("split", date(2024, 6, 10), 10), Event("split", date(2024, 6, 10), 4), "amount"),
    ],
)
def test_a_pair_matches_within_a_weekday_and_a_cent_or_half_a_percent(
    alpaca: Event, yahoo: Event, status: str
) -> None:
    assert [r.status for r in compare([alpaca], [yahoo])] == [status]


def test_events_on_one_side_only_and_kinds_never_pair() -> None:
    rows = compare(
        [div("2024-03-01", 0.26), Event("split", date(2024, 6, 10), 10)],
        [div("2024-06-10", 0.26), div("2024-12-02", 0.27)],
    )
    assert rows == [  # newest first
        Row("dividend", None, None, date(2024, 12, 2), 0.27, "only_yahoo"),
        Row("split", date(2024, 6, 10), 10, None, None, "only_alpaca"),
        Row("dividend", None, None, date(2024, 6, 10), 0.26, "only_yahoo"),
        Row("dividend", date(2024, 3, 1), 0.26, None, None, "only_alpaca"),
    ]


def test_each_yahoo_event_pairs_once_with_the_nearest() -> None:
    rows = compare(
        [div("2024-03-01", 0.26), div("2024-03-04", 0.26)],
        [div("2024-03-04", 0.26)],
    )
    assert sorted(r.status for r in rows) == ["match", "only_alpaca"]
    assert next(r for r in rows if r.status == "match").alpaca_date == date(2024, 3, 4)


# ---------------------------------------------------------------- the providers


def test_yahoo_events_come_from_the_actions_columns() -> None:
    index = pd.DatetimeIndex(["2020-08-28", "2020-08-31", "2020-09-01"]).tz_localize(
        "America/New_York"
    )
    history = pd.DataFrame(
        {"Close": [1.0, 1, 1], "Dividends": [0.0, 0, 0.205], "Stock Splits": [0.0, 4, 0]},
        index=index,
    )
    events, last = events_from_history(history)
    assert events == [div("2020-09-01", 0.205), Event("split", date(2020, 8, 31), 4.0)]
    assert last == date(2020, 9, 1)
    assert events_from_history(pd.DataFrame()) == ([], None)


def test_yahoo_asks_its_daily_history_with_the_actions() -> None:
    asked: list[tuple[str, date, date]] = []

    def history(ticker: str, start: date, end: date) -> pd.DataFrame:
        asked.append((ticker, start, end))
        return pd.DataFrame()

    YahooProvider(actions_history=history, bucket=NO_WAIT).fetch_actions(
        BRKB, date(2016, 1, 1), date(2026, 11, 30)
    )
    assert asked == [("BRK-B", date(2016, 1, 1), date(2026, 12, 1))]  # the end is exclusive


def test_a_tel_aviv_shares_dividends_are_in_shekels_like_its_bars() -> None:
    index = pd.DatetimeIndex(["2026-08-03", "2026-08-04"]).tz_localize("Asia/Jerusalem")
    history = pd.DataFrame(
        {"Close": [3500.0, 3500], "Dividends": [0.0, 45], "Stock Splits": [2.0, 0]}, index=index
    )
    lumi = BRKB.model_copy(update={"symbol": "LUMI.TA", "exchange": "TASE"})

    def actions(ticker: str, start: date, end: date) -> pd.DataFrame:
        return history

    yahoo = YahooProvider(actions_history=actions, bucket=NO_WAIT)
    events, _ = yahoo.fetch_actions(lumi, date(2026, 8, 1), date(2026, 8, 5))
    assert events == [div("2026-08-04", 0.45), Event("split", date(2026, 8, 3), 2.0)]


def test_alpaca_asks_every_type_in_a_range_and_joins_the_pages() -> None:
    seen: list[httpx2.Request] = []
    pages = [
        {"corporate_actions": {"cash_dividends": [dividend("BRK.B", "2020-01-02", 1)]},
         "next_page_token": "p2"},
        {"corporate_actions": {"cash_dividends": [dividend("BRK.B", "2021-01-04", 1)],
                               "forward_splits": [split("BRK.B", "2022-01-03", 2)]},
         "next_page_token": None},
    ]  # fmt: skip

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=pages[len(seen) - 1])

    client = httpx2.Client(
        base_url="https://data.alpaca.markets", transport=httpx2.MockTransport(handler)
    )
    found = AlpacaProvider("k", "s", client=client, bucket=NO_WAIT).corporate_actions(
        BRKB, date(2015, 11, 2), date(2026, 12, 1)
    )
    assert seen[0].url.path == "/v1/corporate-actions"
    assert dict(seen[0].url.params) == {
        "symbols": "BRK.B", "start": "2015-11-02", "end": "2026-12-01", "limit": "1000"
    }  # fmt: skip
    assert seen[1].url.params["page_token"] == "p2"  # noqa: S105 (a page token)
    assert {k: len(v) for k, v in found.items()} == {"cash_dividends": 2, "forward_splits": 1}


# ---------------------------------------------------------------- the check


class Sources:
    def __init__(self) -> None:
        self.calls: list[tuple[str, date, date]] = []
        self.yahoo_last: date | None = date(2024, 9, 13)
        self.fail = False

    def alpaca(self, info: SymbolInfo, start: date, end: date) -> RawActions:
        self.calls.append(("alpaca", start, end))
        if self.fail:
            raise ProviderError("down")
        return {
            **NVDA_ACTIONS,
            "cash_dividends": [
                *NVDA_ACTIONS["cash_dividends"],
                dividend("NVDA", "2015-11-18", 0.115),  # before 2016
                dividend("NVDA", "2024-12-05", 0.01),  # after Yahoo's last bar
            ],
            "forward_splits": [
                *NVDA_ACTIONS["forward_splits"],
                split("NVDA", "2024-10-01", 2),  # announced, after Yahoo's last bar
            ],
        }

    def yahoo(self, info: SymbolInfo, start: date, end: date) -> tuple[list[Event], date | None]:
        self.calls.append(("yahoo", start, end))
        return [
            div("2019-02-28", 0.004),
            div("2022-03-02", 0.004),
            div("2024-09-12", 0.01),
            Event("split", date(2021, 7, 20), 4),
            Event("split", date(2024, 6, 10), 10),
        ], self.yahoo_last


def test_the_check_compares_inside_2016_to_yahoos_last_bar() -> None:
    sources = Sources()
    days = iter([date(2024, 9, 14)])
    check = CorporateActions(sources.alpaca, sources.yahoo, today=lambda: next(days)).check(NVDA)
    assert (check.start, check.end) == (START, date(2024, 9, 13))
    assert sources.calls == [
        ("yahoo", START, date(2024, 9, 14)),
        ("alpaca", START - MARGIN, date(2024, 9, 13) + MARGIN),
    ]
    # The split announced for after Yahoo's last bar divides no dividend, and is not compared.
    assert [r.status for r in check.rows] == ["match"] * 5
    assert check.disagreements == 0
    assert check.other == []  # Mellanox was bought by NVDA


def test_the_check_is_kept_for_the_day_and_not_after_a_failure() -> None:
    sources = Sources()
    today = [date(2024, 9, 14)]
    actions = CorporateActions(sources.alpaca, sources.yahoo, today=lambda: today[0])
    sources.fail = True
    with pytest.raises(DataUnavailableError, match="Alpaca's corporate actions for NVDA: down"):
        actions.check(NVDA)
    sources.fail = False
    first = actions.check(NVDA)
    assert actions.check(NVDA) is first
    assert len(sources.calls) == 4  # the failed pair, then one pair
    today[0] = date(2024, 9, 15)
    assert actions.check(NVDA) is not first
    assert len(sources.calls) == 6


def test_without_yahoos_bars_the_check_ends_today() -> None:
    sources = Sources()
    sources.yahoo_last = None
    check = CorporateActions(sources.alpaca, sources.yahoo, today=lambda: date(2025, 1, 2)).check(
        NVDA
    )
    assert check.end == date(2025, 1, 2)
    assert check.rows[0].status == "only_alpaca"  # 2024-12-05: Yahoo has none


def test_yahoos_actions_go_through_its_breaker_and_backoff(tmp_path: Path) -> None:
    answers: list[pd.DataFrame | Exception] = [RateLimitedError("slow down"), pd.DataFrame()]

    def history(ticker: str, start: date, end: date) -> pd.DataFrame:
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    yahoo = YahooProvider(actions_history=history, bucket=NO_WAIT)
    service = BarService(
        Universe([NVDA]), BarCache(tmp_path / "bars.db"), [yahoo], retry_sleep=lambda _s: None
    )
    assert service.yahoo_actions(NVDA, START, date(2026, 11, 30)) == ([], None)  # retried
    answers[:] = [ProviderError("broken")] * 10
    for _ in range(10):
        with pytest.raises(DataUnavailableError):
            service.yahoo_actions(NVDA, START, date(2026, 11, 30))
    assert len(answers) < 10  # the breaker opened: the last calls never reached Yahoo
    no_yahoo = BarService(Universe([NVDA]), BarCache(tmp_path / "other.db"), [])
    with pytest.raises(DataUnavailableError, match="not in DATA_PROVIDERS"):
        no_yahoo.yahoo_actions(NVDA, START, date(2026, 11, 30))
