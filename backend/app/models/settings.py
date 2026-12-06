"""The app's settings document (DEF0, ADR 0119): one ``AppSettings`` in ``app.db``.

Each section is a sub-model whose defaults are today's values, so nothing moves on the first day.
``my_defaults`` holds the user's own defaults of forms (the Risk card first): only what was saved,
a layer above the code's defaults, which never change. Later DEF rounds add fields and sections;
a stored document missing them reads with their defaults.
"""

from __future__ import annotations

from typing import Annotated, Literal, cast

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.models.drawings import HexColor

#: The settings document's schema (``DocumentStore`` migration steps go with it: v2, DEF2, moved
#: the time zone from ``chart`` to ``dates``).
SCHEMA_VERSION = 2

Theme = Literal["dark", "light", "midnight", "graphite", "amber", "paper"]
Accent = Literal["blue", "purple", "teal", "amber"]


def _one_of(*allowed: float) -> AfterValidator:
    """A number that must be one of ``allowed`` (JSON Schema has no float enum in Literal)."""

    def check(value: float) -> float:
        if value not in allowed:
            raise ValueError(f"must be one of {', '.join(str(a) for a in allowed)}")
        return value

    return AfterValidator(check)


#: Text size: a factor on every text token.
TextScale = Annotated[float, _one_of(1, 1.1, 1.25)]
#: A VaR confidence level the Risk card offers.
RiskLevel = Annotated[float, _one_of(0.9, 0.95, 0.99)]
Backdrop = Literal["solid", "gradient", "topo", "ghost", "image", "candles", "ticker", "aurora"]
TimeZone = Literal[
    "exchange",
    "UTC",
    "Asia/Jerusalem",
    "America/New_York",
    "America/Chicago",
    "Europe/London",
    "Europe/Berlin",
    "Asia/Tokyo",
    "Asia/Hong_Kong",
    "Australia/Sydney",
]


class Appearance(BaseModel):
    """The look: theme, accent, text size and what is drawn behind the chart."""

    model_config = ConfigDict(extra="forbid")

    theme: Theme = "dark"
    accent: Accent = "blue"
    text_scale: TextScale = 1
    backdrop: Backdrop = "solid"
    watermark: bool = True
    pulse: bool = True
    heatmap: bool = True
    image_dim: float = Field(default=0.85, ge=0.7, le=0.95)
    image_blur: float = Field(default=0, ge=0, le=12)


class ChartPrefs(BaseModel):
    """What every chart shows: candle colours (None = the theme's), price line and volume."""

    model_config = ConfigDict(extra="forbid")

    up_color: HexColor | None = None
    down_color: HexColor | None = None
    last_price_line: bool = True
    volume: bool = True
    quiet_volume: bool = True


#: Digits after the point of a decimal kind: the user's rule caps them at 2 (ADR 0105).
Decimals = Annotated[int, Field(ge=0, le=2)]
#: Digits of an exception (statistics, the ₪/$ rate): up to 4.
WideDecimals = Annotated[int, Field(ge=0, le=4)]
#: The rounding modes, by ``Intl.NumberFormat``'s names (Python's ``decimal`` has each).
Rounding = Literal["halfExpand", "halfEven", "ceil", "floor", "trunc"]


class Digits(BaseModel):
    """The digits after the point of each kind (``fraction`` follows ``percent``)."""

    model_config = ConfigDict(extra="forbid")

    percent: Decimals = 2
    money: Decimals = 2
    ratio: Decimals = 2
    number: Decimals = 2
    bps: Decimals = 2
    quantity: Decimals = 2
    stat: WideDecimals = 3
    fx: WideDecimals = 3


class Numbers(BaseModel):
    """How numbers are written (DEF1, ADR 0120); display only, never a computed value."""

    model_config = ConfigDict(extra="forbid")

    digits: Digits = Field(default_factory=Digits)
    #: A price by its symbol's tick, or ``price_digits`` for every price.
    price: Literal["tick", "fixed"] = "tick"
    price_digits: int = Field(default=2, ge=0, le=8)
    rounding: Rounding = "halfExpand"
    #: The thousands separator: a comma, a narrow no-break space, or none.
    grouping: Literal["comma", "space", "none"] = "comma"
    #: A negative number: a minus, brackets, or the sign dropped where the value is coloured.
    negative: Literal["minus", "parens", "red"] = "minus"
    #: "+" on a positive change (the values that are signed).
    plus: bool = True
    #: Money, numbers, quantities and counts compact (1.23M) from this size; volume always.
    compact: Literal["off", "10K", "100K", "1M", "1B"] = "off"
    #: Zero with the kind's digits ("0.00") or bare ("0").
    zero: Literal["digits", "bare"] = "digits"
    #: A gain or a loss in the up/down colour (else the text colour).
    color_gains: bool = True


class Dates(BaseModel):
    """How dates and times are written (DEF2, ADR 0121); display only, values stay ISO / UTC."""

    model_config = ConfigDict(extra="forbid")

    #: DD/MM/YYYY, YYYY-MM-DD, MM/DD/YYYY or "20 Nov 2026"; a typed date is read the same way.
    format: Literal["dmy", "iso", "mdy", "named"] = "dmy"
    clock: Literal["24h", "12h"] = "24h"
    week_start: Literal["sunday", "monday"] = "sunday"
    #: Where seconds show: the bottom bar's clock only (today), also events' times, or nowhere.
    seconds: Literal["clock", "everywhere", "none"] = "clock"
    #: Events' times (alerts, news, saves): the date and time, or "3 min ago" up to a week.
    relative: bool = False
    #: The display time zone: the chart's axis, the clock and every time of day.
    time_zone: TimeZone = "Asia/Jerusalem"


class Currency(BaseModel):
    """How an amount's currency is written (DEF2, ADR 0121)."""

    model_config = ConfigDict(extra="forbid")

    shekel: Literal["\u20aa", "ILS", "NIS"] = "\u20aa"
    dollar: Literal["$", "USD"] = "$"
    #: Before the number (₪1,234.00) or after it with a space (1,234.00 ₪).
    place: Literal["before", "after"] = "before"


def settings_v1_to_v2(document: dict[str, object]) -> dict[str, object]:
    """DEF2: the time zone moved from ``chart`` to the new ``dates`` section."""
    chart = document.get("chart")
    if not isinstance(chart, dict) or "time_zone" not in chart:
        return document
    chart = cast("dict[str, object]", chart)
    rest = {k: v for k, v in chart.items() if k != "time_zone"}
    return {**document, "chart": rest, "dates": {"time_zone": chart["time_zone"]}}


class RiskDefaults(BaseModel):
    """The Risk card's fields as the user saved them ("Save as my default")."""

    model_config = ConfigDict(extra="forbid")

    position: float = Field(gt=0, le=1e12)
    side: Literal["long", "short"]
    level: RiskLevel


class MyDefaults(BaseModel):
    """The user's own defaults, one entry a form; None = the app's default (nothing saved)."""

    model_config = ConfigDict(extra="forbid")

    risk: RiskDefaults | None = None


class AppSettings(BaseModel):
    """The whole settings document: display settings and the user's own defaults."""

    model_config = ConfigDict(extra="forbid")

    appearance: Appearance = Field(default_factory=Appearance)
    chart: ChartPrefs = Field(default_factory=ChartPrefs)
    numbers: Numbers = Field(default_factory=Numbers)
    dates: Dates = Field(default_factory=Dates)
    currency: Currency = Field(default_factory=Currency)
    my_defaults: MyDefaults = Field(default_factory=MyDefaults)


class SettingsDocument(BaseModel):
    """``GET``/``PUT /api/settings``: the document and its revision (0 = never saved)."""

    revision: int = Field(ge=0, description="Revision to save on top of (0 = never saved)")
    updated_at: str | None = Field(default=None, description="When it was saved (UTC), if ever")
    settings: AppSettings


class SettingsUpdate(BaseModel):
    """``PUT /api/settings`` body: the whole document on top of ``revision``."""

    model_config = ConfigDict(extra="forbid")

    revision: int = Field(ge=0, description="The revision this window read (0 = never saved)")
    settings: AppSettings
