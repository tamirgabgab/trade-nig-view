"""Symbol metadata (the curated universe in ``backend/config/universe.toml``)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SymbolType = Literal["index", "etf", "stock", "future", "forex", "crypto", "synthetic"]
Sector = Literal[
    "Information Technology",
    "Communication Services",
    "Consumer Discretionary",
    "Financials",
    "Health Care",
    "Industrials",
    "Consumer Staples",
    "Energy",
    "Utilities",
    "Materials",
    "Real Estate",
]
"""The eleven GICS sectors, as the S&P sector ETFs hold them (E0, ``docs/SECTORS_PLAN.md``)."""

MINUTES_PER_DAY = 1440


def parse_session_start(value: str) -> int:
    """``"HH:MM"`` -> minutes after midnight (``"18:00"`` -> 1080)."""
    hours, sep, minutes = value.partition(":")
    if not sep or not hours.isdigit() or not minutes.isdigit() or len(minutes) != 2:  # noqa: PLR2004
        raise ValueError(f"session_start must look like 'HH:MM', got {value!r}")
    total = int(hours) * 60 + int(minutes)
    if int(minutes) >= 60 or not 0 < total < MINUTES_PER_DAY:  # noqa: PLR2004
        raise ValueError(f"session_start must be between 00:01 and 23:59, got {value!r}")
    return total


#: A trading calendar (``app.data.trading_calendar.calendar_for``).
Calendar = Literal["always", "nyse", "tase", "weekdays"]


class SymbolInfo(BaseModel):
    """One tradable or reference instrument."""

    model_config = ConfigDict(frozen=True)

    symbol: str = Field(description="Provider symbol, e.g. 'AAPL', '^GSPC', 'GC=F'")
    display: str = Field(description="Short display name, e.g. 'SPX'")
    name: str
    type: SymbolType
    group: str = Field(description="Watchlist section, e.g. 'Indices'")
    exchange: str
    currency: str = "USD"
    timezone: str = "America/New_York"
    has_volume: bool = True
    sector: Sector | None = Field(
        default=None, description="GICS sector of a stock, or the sector a sector ETF holds"
    )
    industry: str | None = Field(
        default=None, description="Industry of a stock, e.g. 'Semiconductors'"
    )
    about: str | None = Field(
        default=None, description="One line on what the symbol is, shown under its name"
    )
    decimals: int = Field(default=2, ge=0, le=8, description="Price display precision")
    session_start: str | None = Field(
        default=None,
        description="Local 'HH:MM' start of a trading session that spans midnight (CME futures"
        " '18:00', forex '17:00'); null when each session lies within one calendar day",
    )

    cash_hours: str | None = Field(
        default=None,
        description="Local 'HH:MM-HH:MM' regular session Monday to Thursday (and Friday unless "
        "friday_hours is set); null = the US cash session 09:30-16:00",
    )
    friday_hours: str | None = Field(
        default=None, description="Local 'HH:MM-HH:MM' Friday session when it differs"
    )
    has_extended_hours: bool = Field(
        default=False,
        description="Bars of the extended hours exist (a US stock or ETF, 1m to 30m); set by "
        "/api/symbols",
    )
    has_seconds: bool = Field(
        default=False,
        description="Bars to the second exist (built from Alpaca's trades: a US stock or ETF, "
        "with alpaca in DATA_PROVIDERS); set by /api/symbols, not by the universe file",
    )
    legs: list[str] | None = Field(
        default=None,
        description="A pair symbol's two market symbols, [a, b] (LP7); null for any other symbol",
    )
    calendar: Calendar | None = Field(
        default=None,
        description="A pair's trading calendar, its first leg's (LP11); left out for any other "
        "symbol, whose calendar follows from its type and exchange",
        exclude_if=lambda value: value is None,
    )

    @field_validator("session_start")
    @classmethod
    def _check_session_start(cls, value: str | None) -> str | None:
        if value is not None:
            parse_session_start(value)
        return value

    @field_validator("cash_hours", "friday_hours")
    @classmethod
    def _check_hours(cls, value: str | None) -> str | None:
        if value is not None:
            start, sep, end = value.partition("-")
            if not sep or parse_session_start(start) >= parse_session_start(end):
                raise ValueError(f"hours must be 'HH:MM-HH:MM' with start < end, not {value!r}")
        return value

    @property
    def always_open(self) -> bool:
        """A market that never closes (crypto, E5, ADR 0070): every day is a session, and a day
        runs from midnight to midnight in the symbol's time zone (UTC)."""
        return self.type == "crypto"

    @property
    def never_closes(self) -> bool:
        """Its sessions run from midnight to midnight: a coin, or a pair whose first leg is one
        (LP11). Its sessions and calendar only: a pair's data and live price are its legs'."""
        return self.always_open or self.calendar == "always"

    @property
    def session_start_minutes(self) -> int | None:
        """``session_start`` in minutes after local midnight (see ``app.data.sessions``)."""
        return None if self.session_start is None else parse_session_start(self.session_start)


#: The watchlist section of the securities added from Yahoo's search (XY11b).
ADDED_GROUP = "Added"


class TaseFound(BaseModel):
    """One Tel Aviv share or ETF of Yahoo's search (XY11b)."""

    symbol: str = Field(description="Yahoo's symbol, e.g. 'ESLT.TA'")
    name: str
    type: Literal["stock", "etf"]
    known: bool = Field(description="Already in the universe (curated or added): opened, not added")


class TasePreview(BaseModel):
    """What adding a Tel Aviv security would give, read from Yahoo before it is added (XY11b)."""

    info: SymbolInfo = Field(description="The symbol as it would be added (decimals included)")
    first: str = Field(description="The first daily bar's day, YYYY-MM-DD (kept bars only)")
    last: str = Field(description="The last daily bar's day, YYYY-MM-DD")
    bars: int = Field(description="Daily bars kept after the checks")
    dropped: int = Field(
        description="Daily bars dropped by the checks (an open outside its high-low range, a "
        "bond fund's base price)"
    )
    open_days: int | None = Field(
        description="Tel Aviv's open days from the first bar to the last; null without a calendar"
    )
    unpriced_days: int | None = Field(description="Of those, the days with no bar")
