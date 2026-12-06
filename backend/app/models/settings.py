"""The app's settings document (DEF0, ADR 0119): one ``AppSettings`` in ``app.db``.

Each section is a sub-model whose defaults are today's values, so nothing moves on the first day.
``my_defaults`` holds the user's own defaults of forms (the Risk card first): only what was saved,
a layer above the code's defaults, which never change. Later DEF rounds add fields and sections;
a stored document missing them reads with their defaults.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.models.drawings import HexColor

#: The settings document's schema (``DocumentStore`` migration steps go with it).
SCHEMA_VERSION = 1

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
    """What every chart shows: its time zone, candle colours (None = the theme's), price line and
    volume."""

    model_config = ConfigDict(extra="forbid")

    time_zone: TimeZone = "Asia/Jerusalem"
    up_color: HexColor | None = None
    down_color: HexColor | None = None
    last_price_line: bool = True
    volume: bool = True
    quiet_volume: bool = True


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
