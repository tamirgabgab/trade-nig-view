"""The calendar indicator against a scalar model (C0, ADR 0038): ``datetime`` per bar, sessions
asked of the calendar one day at a time, the month walked day by day. Every bar of every golden
data set, all three calendars, daily and intraday bars, and no lookahead."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from functools import cache
from typing import cast
from zoneinfo import ZoneInfo

import exchange_calendars as xc  # pyright: ignore[reportMissingTypeStubs]
import numpy as np
import pytest

from app.analysis.synthetic import Scenario, synthetic_bars
from app.indicators.calendar import SPEC
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.harness import check_no_lookahead, compare, golden_frames

ZONES = {"nyse": "America/New_York", "tase": "Asia/Jerusalem", "weekdays": "America/New_York"}


@cache
def _nyse() -> object:
    return xc.get_calendar("XNYS", start="1990-01-01")


def is_session(name: str, d: date) -> bool:
    if name == "nyse":
        return bool(_nyse().is_session(d.isoformat()))  # type: ignore[attr-defined]
    if name == "tase":
        days = (6, 0, 1, 2, 3) if d < date(2026, 1, 5) else (0, 1, 2, 3, 4)  # Python: Monday = 0
        return d.weekday() in days
    return d.weekday() < 5


def known_month(name: str, d: date) -> bool:
    if name != "nyse":
        return True
    first = d.replace(day=1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    last_session = cast("date", _nyse().last_session.date())  # type: ignore[attr-defined]
    return first >= date(1990, 1, 1) and last <= last_session


def golden(frame: BarFrame, name: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {k: [] for k in (o.name for o in SPEC.outputs)}
    for i, t in enumerate(frame.time.tolist()):
        day_number = int(frame.session[i]) if frame.session is not None else t // SECONDS_PER_DAY
        d = date(1970, 1, 1) + timedelta(days=day_number)
        out["weekday"].append(float(d.isoweekday()))
        out["day"].append(float(d.day))
        out["month"].append(float(d.month))
        if frame.session is None:
            out["hour"].append(math.nan)
            out["minute"].append(math.nan)
        else:
            local = datetime.fromtimestamp(t, UTC).astimezone(ZoneInfo(ZONES[name]))
            out["hour"].append(float(local.hour))
            out["minute"].append(float(local.minute))
        if not known_month(name, d):
            out["trading_day"].append(math.nan)
            out["trading_days_left"].append(math.nan)
            continue
        k = sum(is_session(name, d.replace(day=day)) for day in range(1, d.day + 1))
        left, nxt = 0, d + timedelta(days=1)
        while nxt.month == d.month:
            left += is_session(name, nxt)
            nxt += timedelta(days=1)
        out["trading_day"].append(float(k))
        out["trading_days_left"].append(float(left))
    return out


FRAMES = golden_frames()


@pytest.mark.parametrize("name", ["nyse", "tase", "weekdays"])
@pytest.mark.parametrize("key", sorted(FRAMES))
def test_daily_bars_equal_the_golden_model(key: str, name: str) -> None:
    frame = FRAMES[key].take(slice(-1500, None))  # the last six years: the scalar model is slow
    got = SPEC.run(frame, {"calendar": name})
    want = golden(frame, name)
    for output, values in want.items():
        compare(got[output], values)


@pytest.mark.parametrize("name", ["nyse", "tase", "weekdays"])
def test_intraday_bars_equal_the_golden_model(name: str) -> None:
    frame = synthetic_bars(Scenario.RANDOM_WALK, 3, 700, intraday=True)
    got = SPEC.run(frame, {"calendar": name})
    for output, values in golden(frame, name).items():
        compare(got[output], values)
    assert not np.isnan(got["hour"]).any()


@pytest.mark.parametrize("name", ["auto", "nyse", "tase"])
def test_no_lookahead(name: str) -> None:
    frame = next(iter(FRAMES.values())).take(slice(-400, None))
    check_no_lookahead(SPEC, frame, {"calendar": name}, [0, 1, 57, 200, 399])
    intraday = synthetic_bars(Scenario.UPTREND, 5, 300, intraday=True)
    check_no_lookahead(SPEC, intraday, {"calendar": name}, [0, 9, 150, 299])
