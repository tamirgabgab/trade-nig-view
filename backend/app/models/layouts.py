"""Layout document (ARCHITECTURE §5.3): a named, saved setup of one to four charts.

The symbols, the indicator ids, their params and style keys are checked against the universe and
the indicator catalog by the endpoint (``app.api.layouts``); these models check the shape.

Schema v2 (G9, ADR 0085): ``charts`` holds every chart opened in the layout (hidden ones too),
``grid`` how many are shown and how, ``active`` the one the toolbar acts on, ``sync`` what they
share. A v1 document (one chart's fields at the top) is read, and accepted on ``PUT``, as that
chart alone in the one-chart grid (``layout_v1_to_v2``).
"""

from __future__ import annotations

import unicodedata
from datetime import date
from typing import Annotated, Literal, cast

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models import equity as eq
from app.models.bars import HIGHER_INTERVALS, Interval
from app.models.drawings import HexColor
from app.planner.equity_rules import CAPITAL_RATE, HOLDING_MONTHS, TOP_RATE

SCHEMA_VERSION = 2
MAX_INDICATORS = 20
#: Charts a layout holds at most (the 2x2 grid).
MAX_CHARTS = 4


def _plain_name(value: str) -> str:
    if "/" in value or any(unicodedata.category(ch) == "Cc" for ch in value):
        raise ValueError("a name cannot contain '/' or control characters")
    if set(value) == {"."}:
        raise ValueError("a name cannot be only dots (a URL path step)")
    return value


def saveable_name(name: str, fallback: str) -> str:
    """``name`` as a ``DocumentName`` takes it (a name Claude wrote): ``/`` and control characters
    as ``-``, 60 characters at most, ``fallback`` when nothing but dots is left."""
    plain = "".join("-" if c == "/" or unicodedata.category(c) == "Cc" else c for c in name)
    plain = plain.strip()[:60].strip()
    return plain if plain and set(plain) != {"."} else fallback


#: Name of a saved layout or watchlist (also its URL path segment).
DocumentName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=60),
    AfterValidator(_plain_name),
]

ChartType = Literal["candles", "hollow", "bars", "line", "area", "heikin_ashi", "baseline"]
#: "indexed": the first visible bar is 100 (LP7).
ScaleMode = Literal["normal", "log", "percent", "indexed"]
#: The bar field a Line or Area chart (and its compared symbols) draws.
LineSource = Literal["open", "high", "low", "close"]


#: A line output's dash (DEF10): the registry's own when not set.
OutputLineStyle = Literal["solid", "dashed", "dotted"]


class LayoutStyle(BaseModel):
    """One output's look on the chart; ``line_style`` and ``visible`` came with DEF10, so a style
    saved before reads as the registry's dash, shown."""

    model_config = ConfigDict(extra="forbid")

    color: HexColor
    line_width: int = Field(ge=1, le=4)
    line_style: OutputLineStyle | None = Field(
        default=None, description="A line output's dash; None = the registry's"
    )
    visible: bool = True


def _higher(interval: Interval) -> Interval:
    if interval not in HIGHER_INTERVALS:
        raise ValueError(f"{interval} is not one of {', '.join(HIGHER_INTERVALS)}")
    return interval


def omit_null(value: object) -> bool:
    """Left out when null, so a document saved before LP8 reads byte for byte as it did."""
    return value is None


#: An indicator's own interval, longer than the chart's (LP8, ADR 0160); None: the chart's.
HigherInterval = Annotated[Interval, AfterValidator(_higher)]
INTERVAL_DESCRIPTION = (
    "The indicator's own interval (1h, 4h, 1D, 1W or 1M), shown on the chart's bars when longer"
    " than the chart's; null: the chart's"
)


class LayoutIndicator(BaseModel):
    model_config = ConfigDict(extra="forbid")

    uid: str = Field(min_length=1, max_length=40, description="Client id of this instance")
    id: str = Field(description="Indicator id from GET /api/indicators")
    params: dict[str, bool | int | float | str] = Field(
        default_factory=dict[str, bool | int | float | str],
        description="Params that differ from the defaults (validated like /api/indicators)",
    )
    styles: dict[str, LayoutStyle] = Field(
        default_factory=dict[str, LayoutStyle], description="Style per output name"
    )
    visible: bool = True
    pane_stretch: float | None = Field(default=None, gt=0, le=100)
    interval: HigherInterval | None = Field(
        default=None, description=INTERVAL_DESCRIPTION, exclude_if=omit_null
    )


#: Symbols a chart compares with at most.
MAX_COMPARE = 3

#: A chart background (Settings > Appearance, ADR 0015); a layout's chart may have its own (ER5).
Backdrop = Literal[
    "solid",
    "gradient",
    "topo",
    "ghost",
    "image",
    "candles",
    "ticker",
    "aurora",
    "dots",
    "blueprint",
    "grain",
    "hatch",
    "regime",
]


class VisibleRange(BaseModel):
    """Visible bar times, in the ``/api/bars`` format (``YYYY-MM-DD`` or UTC epoch seconds)."""

    model_config = ConfigDict(extra="forbid")

    from_: str | int = Field(alias="from")
    to: str | int
    ahead: int | None = Field(
        default=None,
        ge=0,
        description="Empty bars right of ``to`` when it was the newest bar: the chart opens on its"
        " newest bar again, with this room. None: the view ended inside the history",
        exclude_if=omit_null,
    )


EsppSource = Literal["close", "open", "hl2", "oc2"]


SweepParam = Literal["t0", "holding", "sale", "marginal", "vesting"]
SweepUnit = Literal["trading", "calendar", "months"]
SweepMetric = Literal[
    "espp_vs_regular", "rsu_vs_regular", "net_regular", "net_espp", "net_rsu", "annual_regular",
    "annual_espp", "money_regular", "money_espp", "money_rsu", "winner",
]  # fmt: skip
SWEEP_METRIC: SweepMetric = "espp_vs_regular"


class SweepAxisSettings(BaseModel):
    """One swept parameter's range (ES3c): dates as UTC epoch seconds (null: the default, the
    sweep's ``months_back`` to the last bar), months, or a fraction for the marginal rate."""

    model_config = ConfigDict(extra="forbid")

    param: SweepParam = "t0"
    start: float | None = None
    stop: float | None = None
    step: float = Field(default=eq.SWEEP_STEP, gt=0, le=10_000)
    unit: SweepUnit = "trading"


class EquitySweepSettings(BaseModel):
    """The Equity compare panel's Sweep tab (ES3c): one or two axes, the sale and the metric."""

    model_config = ConfigDict(extra="forbid")

    x: SweepAxisSettings = Field(default_factory=SweepAxisSettings)
    y: SweepAxisSettings | None = None
    holding_months: int = Field(default=HOLDING_MONTHS, ge=1, le=120)
    #: One sale day for every purchase (UTC epoch seconds); null: the same holding.
    sale: int | None = Field(default=None, ge=0)
    metric: SweepMetric = SWEEP_METRIC
    #: An open date axis starts this many months before the last bar (DEF9).
    months_back: int = Field(default=eq.SWEEP_MONTHS_BACK, ge=12, le=240)
    #: The employer's other stock (ES2), swept instead of the chart's symbol; null: the chart's.
    symbol: str | None = Field(default=None, max_length=20)


class EquityCompareSettings(BaseModel):
    """The chart's Equity compare panel (ES3a, ADR 0109): t0, its terms and what it shows.
    Rates and p, q are fractions; every field has its default, so a partial state is read."""

    model_config = ConfigDict(extra="forbid")

    time: int | None = Field(default=None, ge=0, description="t0, UTC epoch seconds; null: none")
    discount: float = Field(default=eq.DISCOUNT_PCT, ge=0, le=50, description="%")
    lookback_months: int = Field(default=eq.OFFERING_MONTHS, ge=1, le=60)
    source: EsppSource = "close"
    rsu_source: EsppSource = "close"
    capital_rate: float = Field(default=CAPITAL_RATE, ge=0, lt=1)
    marginal_rate: float = Field(default=TOP_RATE, ge=0, lt=1)
    start: eq.PeriodStart = eq.PERIOD_START
    vesting: bool = False
    vesting_months: int = Field(default=12, ge=0, le=48)
    same_amount: bool = False
    amount: float = Field(default=eq.COMPARE_AMOUNT, gt=0, le=1e12)
    p: float = Field(default=0.0, ge=-0.5, le=5.0)
    q: float = Field(default=1.0, ge=0, le=10.0)
    unit: eq.CompareUnit = eq.COMPARE_UNIT
    net: bool = eq.COMPARE_NET
    regular_breakeven: bool = False
    rsu_breakeven: bool = False
    show_regular: bool = True
    show_espp: bool = True
    show_rsu: bool = True
    #: The sweep's case shown on the chart: its sale bar (a "Sale" line, the card read there).
    sale_time: int | None = Field(default=None, ge=0)
    sweep: EquitySweepSettings = Field(default_factory=EquitySweepSettings)


#: Earlier periods a chart draws over itself at most.
MAX_PERIODS = 2


class LayoutPeriod(BaseModel):
    """An earlier period of the symbol, drawn over its chart (WV2, ADR 0260). A time is a day, or
    a bar's instant in UTC epoch seconds."""

    model_config = ConfigDict(extra="forbid")

    start: int | date = Field(description="Its first bar is the first one on or after this")
    end: date | None = Field(description="Its last day; null: up to the bar it is drawn from")
    over: int | date = Field(description="The chart's bar its first bar is drawn on")


def omit_empty(value: list[object]) -> bool:
    """Left out when empty, so a document saved before the field reads as it did."""
    return not value


class LayoutChart(BaseModel):
    """One chart of a layout (a whole v1 layout)."""

    model_config = ConfigDict(extra="forbid")

    symbol: str
    interval: Interval
    chart_type: ChartType
    line_source: LineSource = Field(
        default="close", description="The bar field a Line or Area chart and its compares draw"
    )
    scale_mode: ScaleMode
    auto_scale: bool = True
    adjusted: bool = True
    indicators: list[LayoutIndicator] = Field(
        default_factory=list[LayoutIndicator], max_length=MAX_INDICATORS
    )
    visible_range: VisibleRange | None = None
    compare: list[str] = Field(
        default_factory=list[str],
        max_length=MAX_COMPARE,
        description="Symbols drawn as % lines over the chart (Compare)",
    )
    periods: list[LayoutPeriod] = Field(
        default_factory=list[LayoutPeriod],
        max_length=MAX_PERIODS,
        description="Earlier periods of the symbol drawn over the chart",
        exclude_if=omit_empty,
    )
    equity_compare: EquityCompareSettings | None = None
    backdrop: Backdrop | None = Field(
        default=None,
        description="This chart's own background (ER5); None: Settings > Appearance's",
        exclude_if=omit_null,
    )

    @field_validator("indicators")
    @classmethod
    def _unique_uids(cls, indicators: list[LayoutIndicator]) -> list[LayoutIndicator]:
        uids = [i.uid for i in indicators]
        if len(set(uids)) != len(uids):
            raise ValueError("indicator uids must be unique")
        return indicators


#: How the charts are shown: rows x columns ("1x2": two side by side, "2x1": two stacked).
Grid = Literal["1x1", "1x2", "2x1", "2x2"]
GRID_CHARTS: dict[str, int] = {"1x1": 1, "1x2": 2, "2x1": 2, "2x2": 4}


class LayoutSync(BaseModel):
    """What the shown charts share."""

    model_config = ConfigDict(extra="forbid")

    symbol: bool = False
    interval: bool = False
    crosshair: bool = Field(default=True, description="The bar under the pointer, by time")
    time: bool = Field(default=True, description="The visible time span")


def layout_v1_to_v2(document: dict[str, object]) -> dict[str, object]:
    """A v1 layout (one chart's fields at the top) as v2: that chart alone in the 1x1 grid."""
    fields = LayoutChart.model_fields.keys()
    chart = {k: v for k, v in document.items() if k in fields}
    rest = {k: v for k, v in document.items() if k not in fields}
    return {**rest, "grid": "1x1", "active": 0, "charts": [chart]}


class LayoutBody(BaseModel):
    """Fields shared by the stored document and the ``PUT`` body."""

    model_config = ConfigDict(extra="forbid")

    grid: Grid = "1x1"
    active: int = Field(default=0, ge=0, lt=MAX_CHARTS, description="Index in ``charts``")
    sync: LayoutSync = Field(default_factory=LayoutSync)
    charts: list[LayoutChart] = Field(
        min_length=1,
        max_length=MAX_CHARTS,
        description="Every chart opened in the layout, the hidden ones too, in grid order",
    )

    @model_validator(mode="after")
    def _shown(self) -> LayoutBody:
        shown = GRID_CHARTS[self.grid]
        if len(self.charts) < shown:
            raise ValueError(f"the {self.grid} grid shows {shown} charts, the layout has fewer")
        if self.active >= shown:
            raise ValueError("the active chart must be a shown one")
        return self


class LayoutUpdate(LayoutBody):
    """``PUT`` body: the whole layout, and the revision it was based on (optimistic locking)."""

    revision: int = Field(ge=0, description="Revision the client last read; 0 = create")

    @model_validator(mode="before")
    @classmethod
    def _from_v1(cls, data: object) -> object:
        # A v1 body (a tab still running the previous app version) is one chart.
        if not isinstance(data, dict):
            return data
        body = cast("dict[str, object]", data)
        return body if "charts" in body else layout_v1_to_v2(body)


class LayoutDocument(LayoutBody):
    schema_version: int = SCHEMA_VERSION
    name: str
    revision: int = Field(ge=1, description="Bumped by every save")
    updated_at: str = Field(description="UTC ISO time of the last save")


class LayoutSummary(BaseModel):
    name: str
    revision: int
    updated_at: str
    symbol: str = Field(description="The active chart's")
    interval: Interval = Field(description="The active chart's")
    grid: Grid


class LayoutList(BaseModel):
    layouts: list[LayoutSummary] = Field(description="Newest first")
