r"""An earnings date inside a planned trade (DT8, ADR 0128).

**The date** is the user's own, one per symbol in ``app.db`` (``EarningsDate``): the day of the
next report and when in it, before the open, after the close or unknown. No source gives it here:
Alpaca's corporate actions have no earnings type, and a new source waits for the user (DT9).

**The trade** runs from its entry time :math:`t_0` to its end :math:`t_1` (``trade_end``): the end
of the :math:`h`-th bar after the entry's bar on the exchange's sessions (early closes included),
or with DT2's flat-by the earlier of that and the entry session's flat-by; a daily bar ends at its
session's close.

**Inside.** With the report's session opening at :math:`O` and closing at :math:`C`:

- before the open: inside when :math:`t_0 < O \le t_1` (bought before the open, still held at it;
  an entry at the open buys after the report);
- after the close: inside when :math:`t_0 \le C < t_1` (held over the close; an exit at the close
  sells before the report);
- unknown time: inside when the trade touches the report's date at all,
  :math:`t_0 \le D_\text{end}` and :math:`t_1 \ge D_\text{start}` (the exchange's calendar day),
  the conservative reading.

**Never a silent pass.** No date, a date before the trade (the next report after it is not known)
or a calendar ChartLab does not model is ``unknown``, with its reason. Only a stock reports
earnings: an ETF, a coin, a future or an index is ``none``.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.analysis import session_clock as sc
from app.data.trading_calendar import TIMEZONES, calendar_for
from app.models.bars import Interval
from app.models.symbols import SymbolInfo
from app.storage.documents import DocumentStore

When = Literal["before_open", "after_close", "unknown"]
Status = Literal["inside", "outside", "unknown", "none"]

WHEN_TEXT: dict[When, str] = {
    "before_open": "before the open",
    "after_close": "after the close",
    "unknown": "time unknown",
}


class EarningsDate(BaseModel):
    """The user's date of a symbol's next report."""

    model_config = ConfigDict(extra="forbid")

    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$", description="The report's day (exchange's)")
    when: When = "unknown"

    @field_validator("date")
    @classmethod
    def _a_real_day(cls, v: str) -> str:
        date.fromisoformat(v)  # 2026-02-30 matches the pattern: a 422, not a 500 later
        return v


class Exposure(BaseModel):
    status: Status
    text: str = Field(description="What it means, in one line")


def trade_end(
    info: SymbolInfo, interval: Interval, entry_time: int, bars: int, flat_by: str | None
) -> int | None:
    """:math:`t_1`, UTC s (module docstring); None on a calendar not modelled or past its end.
    ``flat_by`` is DT2's flat-by when the plan's Same time of day is on ('close', 'HH:MM'), else
    None."""
    if not sc.supported(info):
        return None
    mine = None if flat_by in (None, "close") else flat_by
    opens, closes, flats = sc.hours(info, mine)
    if not interval.is_intraday:  # a daily bar's time is its date's 00:00, before the open
        if interval is Interval.D1:
            first = int(np.searchsorted(opens, entry_time))
            return int(closes[min(first + bars, len(closes) - 1)])
        last = int(np.searchsorted(opens, entry_time + bars * interval.seconds, side="right")) - 1
        return int(closes[max(last, 0)])
    step = interval.seconds
    day = int(np.searchsorted(opens, entry_time, side="right")) - 1
    if day < 0 or entry_time >= closes[day]:  # out of hours: count from the next session
        if day + 1 >= len(opens):
            return None  # past the calendar's last session: not checked
        day, t = day + 1, int(opens[day + 1]) - step
    else:
        t = entry_time
    first, end, left = day, t, bars
    while left > 0 and day < len(opens):
        t += step
        if t >= closes[day]:
            day += 1
            if day >= len(opens):
                break
            t = int(opens[day])
        end, left = min(t + step, int(closes[day])), left - 1
    if flat_by is not None:
        end = min(end, int(flats[first]))
    return end


def _day_bounds(info: SymbolInfo, day: str) -> tuple[int, int, int, int] | None:
    """(the calendar day's start and end, the session's open and close) of ``day``, UTC s; None
    when the exchange has no session that day."""
    zone = ZoneInfo("UTC" if info.always_open else TIMEZONES[calendar_for(info)])
    on = date.fromisoformat(day)
    start = int(datetime.combine(on, time(0), zone).timestamp())
    end = int(datetime.combine(on + timedelta(days=1), time(0), zone).timestamp()) - 1
    opens, closes, _ = sc.hours(info, None)
    k = int(np.searchsorted(opens, start))
    if k >= len(opens) or opens[k] > end:
        return None
    return start, end, int(opens[k]), int(closes[k])


def exposure(  # noqa: PLR0911 - one return for each case of the docstring
    info: SymbolInfo, report: EarningsDate | None, entry_time: int, end: int | None
) -> Exposure:
    """Whether the trade from ``entry_time`` to ``end`` (``trade_end``) holds the report."""
    if info.type != "stock":
        return Exposure(status="none", text=f"No earnings: {info.symbol} is not a stock")
    if end is None:
        return Exposure(status="unknown", text="Earnings not checked: this exchange's calendar "
                        "is not modelled, or the trade is past its end")  # fmt: skip
    if report is None:
        return Exposure(status="unknown", text="Earnings date unknown: none entered (News tab)")
    on = f"{report.date}, {WHEN_TEXT[report.when]}"
    bounds = _day_bounds(info, report.date)
    if bounds is None:
        return Exposure(status="unknown", text=f"Earnings {on}: not a trading day; check it")
    start, stop, opens, closes = bounds
    if report.when == "before_open":
        inside = entry_time < opens <= end
    elif report.when == "after_close":
        inside = entry_time <= closes < end
    else:
        inside = entry_time <= stop and end >= start
    if inside:
        return Exposure(status="inside", text=f"Earnings inside the trade: {on}")
    if closes >= end if report.when == "after_close" else opens > end:
        return Exposure(status="outside", text=f"Next earnings after the trade: {on}")
    return Exposure(status="unknown", text=f"Earnings date unknown: {on} is before the trade; "
                    "enter the next one")  # fmt: skip


class TradeSpan(BaseModel):
    """A planned trade's span: the Trade plan drawing's entry and its holding time."""

    interval: Interval
    entry_time: int = Field(ge=0, description="The entry's bar (UTC epoch s of its open)")
    bars: int = Field(ge=1, le=250, description="The holding time in bars (the box's width)")
    flat_by: str | None = Field(
        default=None,
        pattern=r"^(close|([01]\d|2[0-3]):[0-5]\d)$",
        description="DT2's flat-by when Same time of day is on ('close' or 'HH:MM'), else null",
    )


def stored(store: DocumentStore, symbol: str) -> EarningsDate | None:
    """The user's date of ``symbol``'s next report, if one is entered."""
    found = store.get(symbol)
    if found is None:
        return None
    return EarningsDate.model_validate({k: v for k, v in found[1].items() if k in ("date", "when")})


def check(store: DocumentStore, info: SymbolInfo, span: TradeSpan) -> Exposure:
    """``exposure`` of the trade ``span`` of ``info``, against its stored date."""
    end = trade_end(info, span.interval, span.entry_time, span.bars, span.flat_by)
    return exposure(info, stored(store, info.symbol), span.entry_time, end)
