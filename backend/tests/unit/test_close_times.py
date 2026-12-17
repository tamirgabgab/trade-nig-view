"""``close_times`` and ``open_times`` (AG0) against a scalar model, one bar at a time in
``zoneinfo`` (the rules ``last_closed`` read before them): every market kind, every interval,
across DST changes."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.backtest.market import close_times, open_times
from app.models.bars import Interval
from app.models.symbols import SymbolInfo, parse_session_start

US = SymbolInfo(symbol="AAPL", display="AAPL", name="A", type="stock", group="S", exchange="X")
TASE = US.model_copy(
    update={
        "timezone": "Asia/Jerusalem",
        "cash_hours": "09:59-17:25",
        "friday_hours": "09:59-13:50",
    }
)
CME = US.model_copy(
    update={"type": "future", "timezone": "America/Chicago", "session_start": "17:00"}
)
COIN = US.model_copy(update={"type": "crypto", "timezone": "UTC"})
MARKETS = [US, TASE, CME, COIN]
INTERVALS = [Interval.MIN5, Interval.H1, Interval.D1, Interval.W1, Interval.M1]


def _minutes(info: SymbolInfo, day: date) -> tuple[int, int]:
    """(start, end) of ``day``'s session, local minutes from its midnight."""
    if info.always_open:
        return 0, 24 * 60
    if info.session_start is not None:
        start = parse_session_start(info.session_start)
        return start - 24 * 60, start
    hours = info.friday_hours if day.weekday() == 4 and info.friday_hours else info.cash_hours
    start, _, end = (hours or "09:30-16:00").partition("-")
    return parse_session_start(start), parse_session_start(end)


def _close_minute(info: SymbolInfo, day: date) -> int:
    return _minutes(info, day)[1]


def _local(day: date, minutes: int, tz: ZoneInfo) -> int:
    """The moment of ``minutes`` after ``day``'s local midnight; a wall time that comes twice is
    its later one, as ``market._utc`` reads it (the user's decision, 2026-12-17, docs/FLAKES.md)."""
    wall = datetime(day.year, day.month, day.day) + timedelta(minutes=minutes)
    return int(wall.replace(tzinfo=tz, fold=1).timestamp())


def _model(t: int, interval: Interval, info: SymbolInfo) -> int:
    tz = ZoneInfo(info.timezone)
    if interval.is_intraday:
        opened = datetime.fromtimestamp(t, tz)
        end = t + interval.seconds
        if info.session_start is None and not info.always_open:
            m = _close_minute(info, opened.date())
            close = opened.replace(hour=m // 60, minute=m % 60, second=0, microsecond=0)
            if close > opened:
                end = min(end, int(close.timestamp()))
        return end
    day = date(1970, 1, 1) + timedelta(days=t // 86_400)
    if interval is Interval.D1:
        return _local(day, _close_minute(info, day), tz)
    if interval is Interval.W1:
        return _local(day + timedelta(days=7 - day.weekday()), 0, tz)
    first = date(day.year + day.month // 12, day.month % 12 + 1, 1)
    return _local(first, 0, tz)


@settings(max_examples=200, deadline=None)
@given(
    st.sampled_from(MARKETS),
    st.sampled_from(INTERVALS),
    st.lists(st.integers(0, 30 * 365 * 24 * 12), min_size=1, max_size=40),
)
# TASE's weeks whose closing Monday midnight came twice (summer time ended at 01:00 on 2001-09-24
# and 2002-10-07): the later midnight closes them.
@example(TASE, Interval.W1, [179_424, 288_288])
def test_each_bar_closes_where_the_scalar_model_says(
    info: SymbolInfo, interval: Interval, steps: list[int]
) -> None:
    # Bar times on the interval's grid from 2000 (daily and longer: a day's midnight UTC).
    base = int(datetime(2000, 1, 3, tzinfo=UTC).timestamp())
    unit = interval.seconds if interval.is_intraday else 86_400
    times = np.array(sorted({base + s * 300 // unit * unit for s in steps}), dtype=np.int64)
    got = close_times(times, interval, info)
    assert got.tolist() == [_model(int(t), interval, info) for t in times]
    assert open_times(times, interval, info).tolist() == [
        _open(int(t), interval, info) for t in times
    ]


def _open(t: int, interval: Interval, info: SymbolInfo) -> int:
    if interval.is_intraday:
        return t
    day = date(1970, 1, 1) + timedelta(days=t // 86_400)
    return _local(day, _minutes(info, day)[0], ZoneInfo(info.timezone))


def test_a_us_session_ends_its_last_bar_early_and_a_day_at_its_close() -> None:
    opened = int(datetime(2026, 7, 2, 15, 30, tzinfo=ZoneInfo("America/New_York")).timestamp())
    assert close_times(np.array([opened]), Interval.H1, US).tolist() == [opened + 1800]
    after = opened + 1800  # an hour from the close on (an extended-hours bar): a whole hour
    assert close_times(np.array([after]), Interval.H1, US).tolist() == [after + 3600]
    day = (date(2026, 7, 2) - date(1970, 1, 1)).days * 86_400
    closed = datetime(2026, 7, 2, 16, tzinfo=ZoneInfo("America/New_York"))
    assert close_times(np.array([day]), Interval.D1, US).tolist() == [int(closed.timestamp())]


def test_a_futures_day_opens_the_evening_before_and_a_short_friday_keeps_its_cash_hours() -> None:
    day = (date(2026, 7, 2) - date(1970, 1, 1)).days * 86_400
    evening = datetime(2026, 7, 1, 17, tzinfo=ZoneInfo("America/Chicago"))
    assert open_times(np.array([day]), Interval.D1, CME).tolist() == [int(evening.timestamp())]
    friday = (date(2026, 7, 3) - date(1970, 1, 1)).days * 86_400
    unset = TASE.model_copy(update={"friday_hours": ""})  # none: its cash hours, not the US's
    closed = datetime(2026, 7, 3, 17, 25, tzinfo=ZoneInfo("Asia/Jerusalem"))
    assert close_times(np.array([friday]), Interval.D1, unset).tolist() == [int(closed.timestamp())]
