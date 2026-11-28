"""Calendar indicator (C0): hand vectors on known dates, the calendars, binding to a symbol."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from app.data.trading_calendar import calendar_for
from app.indicators.calendar import SPEC
from app.indicators.registry import bind_symbol
from app.models.bars import BarFrame, date_to_ts
from app.models.symbols import SymbolInfo


def _frame(*days: date) -> BarFrame:
    return BarFrame.from_columns([date_to_ts(d) for d in days], *([np.ones(len(days))] * 4))


def _info(exchange: str, **extra: object) -> SymbolInfo:
    return SymbolInfo.model_validate(
        {"symbol": "X", "display": "X", "name": "X", "type": "stock", "group": "G",
         "exchange": exchange, **extra}
    )  # fmt: skip


def test_known_nyse_days() -> None:
    # 2024: Jan 1 (Monday) and Jan 15 (MLK) closed; Nov 28 Thanksgiving; Dec 25 Christmas.
    f = _frame(date(2024, 1, 2), date(2024, 1, 16), date(2024, 1, 31), date(2024, 11, 29),
               date(2024, 12, 31))  # fmt: skip
    out = SPEC.run(f, {"calendar": "nyse"})
    assert out["weekday"].tolist() == [2, 2, 3, 5, 2]
    assert out["day"].tolist() == [2, 16, 31, 29, 31]
    assert out["month"].tolist() == [1, 1, 1, 11, 12]
    assert out["trading_day"].tolist() == [1, 10, 21, 20, 21]  # Jan 16 is the 10th (MLK closed)
    assert out["trading_days_left"].tolist() == [20, 11, 0, 0, 0]
    assert np.isnan(out["hour"]).all()
    assert np.isnan(out["minute"]).all()


def test_monday_to_friday_ignores_holidays() -> None:
    out = SPEC.run(_frame(date(2024, 1, 2), date(2024, 1, 16)), {"calendar": "weekdays"})
    assert out["trading_day"].tolist() == [2, 12]  # Jan 1 and Jan 15 count as weekdays


def test_tase_moves_to_monday_to_friday_in_2026() -> None:
    # Thursday 2026-01-01 (Sunday to Thursday), Sunday 2026-01-04 (still a session), Friday 01-09.
    f = _frame(date(2026, 1, 1), date(2026, 1, 4), date(2026, 1, 9))
    out = SPEC.run(f, {"calendar": "tase"})
    assert out["weekday"].tolist() == [4, 7, 5]
    assert out["trading_day"].tolist() == [1, 2, 7]  # Jan 1, 4; then Mon 5 .. Fri 9


def test_an_unknown_month_is_empty() -> None:
    out = SPEC.run(_frame(date(1985, 6, 3), date(2099, 6, 1)), {"calendar": "nyse"})
    assert np.isnan(out["trading_day"]).all()
    assert out["weekday"].tolist() == [1, 1]  # the date itself is always known


def test_the_time_of_an_intraday_bar_in_exchange_time() -> None:
    start = date_to_ts(date(2024, 7, 1)) + 13 * 3600 + 30 * 60  # 09:30 New York (summer)
    f = BarFrame.from_columns([start, start + 3600], *([np.ones(2)] * 4)).with_session(
        np.array([date_to_ts(date(2024, 7, 1)) // 86_400] * 2, dtype=np.int64)
    )
    nyse = SPEC.run(f, {"calendar": "nyse"})
    assert (nyse["hour"].tolist(), nyse["minute"].tolist()) == ([9, 10], [30, 30])
    tase = SPEC.run(f, {"calendar": "tase"})
    assert tase["hour"].tolist() == [16, 17]  # the same instants in Jerusalem


@pytest.mark.parametrize(
    ("exchange", "extra", "want"),
    [
        ("NASDAQ", {}, "nyse"),
        ("NYSE Arca", {}, "nyse"),
        ("TASE", {"timezone": "Asia/Jerusalem"}, "tase"),
        ("FX", {"session_start": "17:00"}, "weekdays"),
        ("COMEX", {"session_start": "18:00"}, "weekdays"),
        ("Synthetic", {}, "weekdays"),
    ],
)
def test_the_calendar_of_a_symbol(exchange: str, extra: dict[str, object], want: str) -> None:
    info = _info(exchange, **extra)
    assert calendar_for(info) == want
    assert bind_symbol(SPEC, {"calendar": "auto"}, info) == {"calendar": want}
    assert bind_symbol(SPEC, {"calendar": "tase"}, info) == {"calendar": "tase"}  # chosen stays
    assert bind_symbol(SPEC, {"calendar": "auto"}, None) == {"calendar": "auto"}


def test_hours_in_the_symbols_time_zone() -> None:
    start = date_to_ts(date(2024, 7, 1)) + 13 * 3600 + 30 * 60  # 16:30 in Jerusalem
    f = BarFrame.from_columns([start], *([np.ones(1)] * 4)).with_session(
        np.array([date_to_ts(date(2024, 7, 1)) // 86_400], dtype=np.int64)
    )
    tase = _info("TASE", timezone="Asia/Jerusalem")
    bound = bind_symbol(SPEC, {"calendar": "weekdays", "zone": "auto"}, tase)
    assert bound == {"calendar": "weekdays", "zone": "Asia/Jerusalem"}  # the chosen calendar stays
    assert SPEC.run(f, bound)["hour"].tolist() == [16]
    assert SPEC.run(f, {"calendar": "weekdays", "zone": "UTC"})["hour"].tolist() == [13]
