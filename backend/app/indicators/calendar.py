r"""Calendar: the date and time of each bar, for rules such as "weekday = Monday" (C0, ADR 0038).

For bar :math:`t` with session day :math:`d_t` (``frame.session`` for intraday bars, else the bar's
date; day 0 = 1970-01-01, a Thursday):

* weekday :math:`((d_t + 3) \bmod 7) + 1` (ISO: Monday = 1 ... Sunday = 7), day of the month, month
  (1 to 12);
* hour and minute of the bar's **start** in the symbol's time zone (``zone``: by exchange, else
  the calendar's; intraday bars only; ``NaN`` on daily and longer bars);
* trading day of the month :math:`k_t = |\{s \in S : m_0 \le s \le d_t\}|` and trading days left
  :math:`r_t = |\{s \in S : d_t < s < m_1\}|`, with :math:`S` the calendar's sessions and
  :math:`[m_0, m_1)` the month of :math:`d_t`. The first trading day of a month has
  :math:`k = 1`, the last :math:`r = 0`. ``NaN`` where the calendar is not known (NYSE before 1990
  or beyond about a year ahead).

The sessions come from the exchange calendar (``app.data.trading_calendar``), which is published
in advance: :math:`r_t` reads the calendar, never later bars, so every value at bar :math:`t`
depends on bar :math:`t`'s own date only (no lookahead; ``check_no_lookahead`` holds).
``calendar = auto`` takes the chart symbol's exchange (``for_symbol``); without a symbol it is
Monday to Friday.
"""

from __future__ import annotations

import numpy as np

from app.data.sessions import local_wall_seconds
from app.data.trading_calendar import CALENDARS, TIMEZONES, calendar_for, sessions
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec, ParamValue
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray
from app.models.symbols import SymbolInfo

#: Time zones for the hour and minute (the universe's exchanges, and UTC).
ZONES = ("America/New_York", "Asia/Jerusalem", "UTC")


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    name = str(params["calendar"])
    name = "weekdays" if name == "auto" else name
    days = frame.time // SECONDS_PER_DAY if frame.session is None else frame.session
    months = days.astype("datetime64[D]").astype("datetime64[M]")
    first_day = months.astype("datetime64[D]").astype(np.int64)
    next_first = (months + np.timedelta64(1, "M")).astype("datetime64[D]").astype(np.int64)
    if frame.session is None:  # daily and longer bars have no time of day
        hour = minute = np.full(len(frame), np.nan)
    else:
        zone = TIMEZONES[name] if params["zone"] == "auto" else str(params["zone"])
        seconds = local_wall_seconds(frame.time, zone) % SECONDS_PER_DAY
        hour, minute = (
            (seconds // 3600).astype(np.float64),
            (seconds % 3600 // 60).astype(np.float64),
        )
    known_sessions, known_from, known_to = sessions(name)
    upto = np.searchsorted(known_sessions, days, side="right")
    known = (first_day >= known_from) & (next_first - 1 <= known_to)
    trading_day = (upto - np.searchsorted(known_sessions, first_day, side="left")).astype(
        np.float64
    )
    left = (np.searchsorted(known_sessions, next_first, side="left") - upto).astype(np.float64)
    return {
        "weekday": ((days + 3) % 7 + 1).astype(np.float64),
        "day": (days - first_day + 1).astype(np.float64),
        "month": (months.astype(np.int64) % 12 + 1).astype(np.float64),
        "hour": hour,
        "minute": minute,
        "trading_day": np.where(known, trading_day, np.nan),
        "trading_days_left": np.where(known, left, np.nan),
    }


def for_symbol(params: dict[str, ParamValue], info: SymbolInfo) -> dict[str, ParamValue]:
    """``auto`` becomes the symbol's exchange calendar and time zone (a zone not listed stays the
    calendar's)."""
    bound = dict(params)
    if bound.get("calendar") == "auto":
        bound["calendar"] = calendar_for(info)
    if bound.get("zone") == "auto" and info.timezone in ZONES:
        bound["zone"] = info.timezone
    return bound


def _output(name: str, label: str, color: str) -> OutputSpec:
    return OutputSpec(name, label, "line", color, line_width=1, style={"line_type": "step"})


SPEC = IndicatorSpec(
    id="calendar",
    higher_interval=False,
    version=1,
    name="Calendar",
    short_name="Calendar",
    category="structure",
    overlay=False,
    inputs=(),
    params=(
        ParamSpec(
            "calendar",
            "enum",
            "auto",
            "Calendar",
            options=("auto", *CALENDARS),
            option_labels=(
                "By exchange",
                "NYSE",
                "TASE (weekdays)",
                "Monday to Friday",
                "Every day",
            ),
        ),
        ParamSpec(
            "zone",
            "enum",
            "auto",
            "Time zone",
            options=("auto", *ZONES),
            option_labels=("By exchange", "New York", "Jerusalem", "UTC"),
        ),
    ),
    outputs=(
        _output("weekday", "Weekday (Mon = 1)", "#2962FF"),
        _output("day", "Day of month", "#089981"),
        _output("month", "Month", "#FF9800"),
        _output("hour", "Hour", "#9C27B0"),
        _output("minute", "Minute", "#787B86"),
        _output("trading_day", "Trading day of month", "#00BCD4"),
        _output("trading_days_left", "Trading days left", "#F23645"),
    ),
    warmup=lambda _p: 0,
    compute=compute,
    learn_slug="calendar",
    description="Weekday, day, month, time of day and trading day of the month (exchange "
    "calendar).",
    lookback=lambda _p: 0,
    for_symbol=for_symbol,
)
