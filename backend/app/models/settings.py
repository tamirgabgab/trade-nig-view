"""The app's settings document (DEF0, ADR 0119): one ``AppSettings`` in ``app.db``.

Each section is a sub-model whose defaults are today's values, so nothing moves on the first day.
``my_defaults`` holds the user's own defaults of forms (the Risk card first): only what was saved,
a layer above the code's defaults, which never change. Later DEF rounds add fields and sections;
a stored document missing them reads with their defaults.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal, cast, get_args

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.analysis.meta_models import DEFAULT_MINIMUMS, Minimums
from app.assistant.claude import DEFAULT_EFFORT, DEFAULT_MODEL, MAX_TOKENS, Effort, ModelId
from app.backtest.portfolio import Limits
from app.backtest.profiles import ProfileId as P
from app.backtest.strategy import Sizing
from app.models import equity as eq
from app.models.agents import (
    ACCOUNT_CAPITAL,
    BACKGROUND_FROM,
    BACKGROUND_HOURS,
    BOARD_CAPITAL,
    BOARD_TARGET_VOLATILITY_PCT,
    LIMITS,
    POLL_S,
    RECOMMENDATIONS,
    RECOMMENDATIONS_RANGE,
    TARGET_VOLATILITY_PCT,
)
from app.models.bars import Interval
from app.models.calc import (
    CAPITAL,
    COST_PCT,
    CRYPTO_COST_PCT,
    DRAWS,
    FORM_SPREAD,
    HOLDOUT_PCT,
    MIN_TRADES,
    NEW_RISK_FREE_PCT,
    PASSPORT_KEEP_PCT,
    PROFILE,
    RISK_FALL_PCT,
    SEED,
    VAR_LEVEL_CHOICES,
    VAR_LEVELS,
    Calc,
    Draws,
    HoldoutPct,
    MinTrades,
    PassportKeepPct,
    ProfileId,
    RiskFallPct,
    Seed,
    SpreadMode,
    VarLevels,
)
from app.models.drawings import (
    PROFILE_ROWS,
    PROFILE_ROWS_RANGE,
    VALUE_AREA_PCT,
    VALUE_AREA_RANGE,
    DrawingStyle,
    DrawingType,
    HexColor,
    IconName,
)
from app.models.follow_ups import FollowUpSettings
from app.models.layouts import (
    INTERVAL_DESCRIPTION,
    MAX_INDICATORS,
    SWEEP_METRIC,
    Backdrop,
    ChartType,
    HigherInterval,
    LayoutIndicator,
    LayoutStyle,
    LineSource,
    ScaleMode,
    SweepMetric,
    omit_null,
)
from app.models.planner import (
    BACKGROUND_FROM_WORLDS,
    BLOCK_MAX,
    BLOCK_MONTHS,
    DIVIDEND_TAX_PCT,
    EARLY_STUDY_TAX_PCT,
    GAINS_TAX_PCT,
    INFLATION_MEAN_PCT,
    INFLATION_MODE,
    PROVIDENT,
    RETIRE_WORLDS,
    RETIREMENT_AGE,
    STUDY_WORLDS_MAX,
    WORLDS,
    WORLDS_MAX,
    WORLDS_MIN,
    WORLDS_SEED,
    InflationMode,
    LossSettings,
    ObjectiveDefaults,
    Provident,
)
from app.planner.equity_rules import CAPITAL_RATE, HOLDING_MONTHS, TOP_RATE
from app.planner.income_tax import DEFAULT_POINTS, FIRST_YEAR
from app.planner.vehicles import PRESETS, Kind

#: The settings document's schema (``DocumentStore`` migration steps go with it: v2, DEF2, moved
#: the time zone from ``chart`` to ``dates``; v3, DEF3, made the watchlist heatmap a strength; v4,
#: ER3, made a saved blue accent the theme's own; v5, BT1, made a risk-free rate of 0 the new
#: 2%; v6, BT5, moved Agents' start tab to its Home; v7, WV6, keeps notifications a year; v8, TX5,
#: gave each year an income of its own; v9, DP1, pins Portfolio to the rail).
SCHEMA_VERSION = 9

#: The light presets (Follow Windows' day) and the dark ones (its night).
DayTheme = Literal["light", "paper"]
NightTheme = Literal["dark", "midnight", "graphite", "amber", "contrast", "black"]
Theme = DayTheme | NightTheme
#: "theme": the preset's own (amber on Amber terminal, terracotta on Paper, blue on the rest).
Accent = Literal["theme", "blue", "purple", "teal", "amber"]


def _one_of(*allowed: float) -> AfterValidator:
    """A number that must be one of ``allowed`` (JSON Schema has no float enum in Literal)."""

    def check(value: float) -> float:
        if value not in allowed:
            raise ValueError(f"must be one of {', '.join(str(a) for a in allowed)}")
        return value

    return AfterValidator(check)


#: Text size: a factor on every text token.
TextScale = Annotated[float, _one_of(0.9, 1, 1.1, 1.25, 1.4)]
#: A VaR confidence level the Risk card offers (one of Settings > Calculations' choices).
RiskLevel = Annotated[float, _one_of(*VAR_LEVEL_CHOICES)]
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
    """The look: theme, accent, text, density, motion, colours and the chart's backdrop."""

    model_config = ConfigDict(extra="forbid")

    theme: Theme = "dark"
    #: ER3: the light or the dark preset by the system's colour scheme, instead of ``theme``.
    follow_system: bool = False
    day_theme: DayTheme = "light"
    night_theme: NightTheme = "dark"
    accent: Accent = "theme"
    text_scale: TextScale = 1
    backdrop: Backdrop = "solid"
    #: ER6: the background behind Today's and Markets' cards too (still kinds, half strength).
    page_backdrop: bool = False
    #: ER6: on Amber terminal, monospace numbers and amber candles (rising ones hollow).
    terminal_mode: bool = False
    watermark: bool = True
    pulse: bool = True
    #: The watchlist heatmap's tiles: off, or how strong their tint is (normal: 10-40 %).
    heatmap: Literal["off", "subtle", "normal", "strong"] = "normal"
    image_dim: float = Field(default=0.85, ge=0.7, le=0.95)
    image_blur: float = Field(default=0, ge=0, le=12)
    #: DEF3 (ADR 0123). Comfortable: 32 px controls and taller rows; the text is Text size's.
    density: Literal["compact", "comfortable"] = "compact"
    #: Follow the OS's reduced-motion, always reduce, or animate whatever the OS asks.
    motion: Literal["system", "reduced", "full"] = "system"
    #: The up/down colours everywhere: green/red, the reverse, or blue/orange; or the two colours
    #: below for numbers, cards and tinted cells, the chart keeping green/red (QW1).
    pnl: Literal["green_red", "reverse", "blue_orange", "my_colors"] = "green_red"
    #: QW1: My colors' two, or None for the theme's green or red.
    gain_color: HexColor | None = None
    loss_color: HexColor | None = None
    focus: Literal["thin", "bold"] = "thin"
    #: An installed font put in front of today's stack (a missing one falls back to it).
    font: Literal["system", "segoe", "calibri", "arial", "verdana", "tahoma"] = "system"
    #: The numbers' font where they are tabular: the text's, or a monospace one.
    number_font: Literal["text", "mono", "consolas", "cascadia"] = "text"
    #: The chart's own text in px, or None to follow Text size (12 px times it).
    chart_text: int | None = Field(default=None, ge=10, le=16)
    #: Correlation's pair (never the gain/loss colours).
    correlation: Literal["blue_orange", "purple_teal"] = "blue_orange"
    #: A gain or a loss as text: its colour, or its colour in weight 600.
    tone: Literal["normal", "bold"] = "normal"


PageTabResearch = Literal[
    "returns",
    "map",
    "strength",
    "correlation",
    "rotation",
    "breadth",
    "residuals",
    "portfolio",
    "etfs",
    "relations",
    "universe",
    "events",
    "last",
]
PageTabPlanner = Literal[
    "market", "hindsight", "home", "mortgage", "compare", "withdraw", "equity", "track", "last"
]
PageTabAgents = Literal[
    "home", "recommendations", "ranking", "accounts", "research", "paper", "reviews", "last"
]


class StartTabs(BaseModel):
    """The tab each page opens on ("last": the one open before)."""

    model_config = ConfigDict(extra="forbid")

    research: PageTabResearch = "returns"
    planner: PageTabPlanner = "market"
    agents: PageTabAgents = "home"


class Sounds(BaseModel):
    """A sound for an event (Web Audio, no files); all off by default."""

    model_config = ConfigDict(extra="forbid")

    alert: bool = False
    run: bool = False
    board: bool = False
    volume: int = Field(default=60, ge=0, le=100)


class Notify(BaseModel):
    """Browser notifications by kind, while the tab is hidden (the first three as before DEF3)."""

    model_config = ConfigDict(extra="forbid")

    alerts: bool = True
    accounts: bool = True
    board: bool = True
    runs: bool = False


#: Every button the right rail can show (UT2, ADR 0182): the side panel's tabs, Learn and the pages.
RailItem = Literal[
    "watchlist",
    "data",
    "objects",
    "alerts",
    "scan",
    "desk",
    "stats",
    "forecast",
    "volatility",
    "regime",
    "risk",
    "tradeplan",
    "equity",
    "news",
    "strategy",
    "quality",
    "gaps",
    "chat",
    "learn",
    "calendar",
    "screener",
    "board",
    "portfolio",
    "today",
    "plane",
    "schematic",
    "wall",
    "status",
]


def _pinned_once(items: list[RailItem]) -> list[RailItem]:
    if len(set(items)) != len(items):
        raise ValueError("a rail button is pinned once")
    return items


def _once[T](tabs: list[T]) -> list[T]:
    """Each once, in order: a duplicate from a client never refuses the whole document."""
    return list(dict.fromkeys(tabs))


#: Today's cards (DH6), in their first order: what is, then what is new.
TodayCard = Literal[
    "portfolio",
    "upcoming",
    "goals",
    "fired",
    "accounts",
    "journal",
    "calendar",
    "proposals",
    "problems",
    "movers",
]


class TodayLayout(BaseModel):
    """Today as a home page (DH6, ADR 0296): its cards' order, those not shown, and what the
    portfolio's small chart draws."""

    model_config = ConfigDict(extra="forbid")

    order: Annotated[list[TodayCard], AfterValidator(_once)] = Field(
        default_factory=lambda: list(get_args(TodayCard))
    )
    hidden: Annotated[list[TodayCard], AfterValidator(_once)] = Field(
        default_factory=list[TodayCard]
    )
    #: The value in shekels, or the growth beside the benchmark's.
    chart: Literal["value", "growth"] = "value"
    span: Literal["1M", "1Y", "All"] = "1Y"


class Rail(BaseModel):
    """The right rail (UT2, ADR 0182): names beside the icons, and the buttons it shows in their
    order; the others are under More tabs."""

    model_config = ConfigDict(extra="forbid")

    names: bool = False
    pinned: Annotated[list[RailItem], AfterValidator(_pinned_once)] = Field(
        default_factory=lambda: cast(
            "list[RailItem]",
            [
                "watchlist",
                "data",
                "alerts",
                "tradeplan",
                "strategy",
                "news",
                "chat",
                "learn",
                "today",
                "portfolio",
                "calendar",
            ],
        )
    )


#: The most symbols the pages' market strip holds (QW6).
STRIP_MAX = 4


def _symbols_once(symbols: list[str]) -> list[str]:
    """Each symbol once, in order: a duplicate from a client never refuses the whole document."""
    return list(dict.fromkeys(symbols))


class MarketStrip(BaseModel):
    """The market strip in the pages' top bar (QW6, ADR 0257): its symbols, in their order."""

    model_config = ConfigDict(extra="forbid")

    show: bool = True
    symbols: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=120)]],
        Field(max_length=STRIP_MAX),
        AfterValidator(_symbols_once),
    ] = Field(default_factory=lambda: ["^GSPC", "BTC-USD", "ILS=X"])


PlannerTab = Literal[
    "market", "hindsight", "home", "mortgage", "compare", "withdraw", "equity", "track"
]


class General(BaseModel):
    """How the app starts and tells the user things (DEF3, ADR 0123)."""

    model_config = ConfigDict(extra="forbid")

    #: The view at start-up ("last": the one open at closing); an address always wins.
    start_view: Literal[
        "chart", "markets", "research", "planner", "agents", "board", "today", "last"
    ] = "chart"
    start_tabs: StartTabs = Field(default_factory=StartTabs)
    #: Agents opens on the newest saved model's profile when the current one has none.
    agents_newest: bool = True
    #: Reopen the last charts (grid, indicators, side panel); off: one chart on the start-up symbol.
    restore_session: bool = True
    #: The last "Mark all as seen" on Today (UT5, ADR 0192; UTC s); null: never, a day back.
    today_seen: float | None = Field(default=None, ge=0)
    #: Today's cards: their order, those hidden and the chart (DH6).
    today: TodayLayout = Field(default_factory=TodayLayout)
    #: The Planner tabs whose run has shown its assumptions open once (UT7); later runs fold them.
    planner_seen: Annotated[list[PlannerTab], AfterValidator(_once)] = Field(
        default_factory=list[PlannerTab]
    )
    start_symbol: str = Field(default="AAPL", min_length=1, max_length=20)
    start_interval: Interval = Interval.D1
    #: Ask before a reversible action: never, the bulk removals (as before), or always.
    confirm: Literal["never", "bulk", "always"] = "bulk"
    #: How long a toast stays; None: until closed. One with Undo or Show stays 5 s at least.
    toast_seconds: Literal[3, 5, 8, 10, 15] | None = 5
    sounds: Sounds = Field(default_factory=Sounds)
    notify: Notify = Field(default_factory=Notify)
    rail: Rail = Field(default_factory=Rail)
    #: A symbol's quick look opens after a rest on its row (QW6); off: by its key alone.
    quick_look: bool = True
    strip: MarketStrip = Field(default_factory=MarketStrip)


class DefaultChart(BaseModel):
    """ "Save as default chart" (DEF4, ADR 0125): what a new chart opens with.

    The indicators keep their full values (as a saved layout does); the frontend drops quietly an
    indicator or a param the registry no longer has, or a value out of its limits.
    """

    model_config = ConfigDict(extra="forbid")

    interval: Interval
    chart_type: ChartType
    line_source: LineSource = "close"
    scale_mode: ScaleMode
    indicators: list[LayoutIndicator] = Field(
        default_factory=list[LayoutIndicator], max_length=MAX_INDICATORS
    )

    @model_validator(mode="after")
    def _unique_uids(self) -> DefaultChart:
        uids = [i.uid for i in self.indicators]
        if len(set(uids)) != len(uids):
            raise ValueError("indicator uids must be unique")
        return self


class GridSplit(BaseModel):
    """The chart grid's default split, in ‰ of the grid (a line dragged keeps its place)."""

    model_config = ConfigDict(extra="forbid")

    columns: int = Field(default=500, ge=250, le=750)
    rows: int = Field(default=500, ge=250, le=750)


class SmallChart(BaseModel):
    """Under either size a chart of a grid is small: a one-line legend and no watermark."""

    model_config = ConfigDict(extra="forbid")

    width: int = Field(default=600, ge=400, le=1000)
    height: int = Field(default=420, ge=300, le=800)


class ChartMarks(BaseModel):
    """What the chart marks on its bars (LP2, ADR 0150): the calendar's events of the symbol and
    your trades in it (the paper accounts' off unless asked)."""

    model_config = ConfigDict(extra="forbid")

    earnings: bool = True
    dividends: bool = True
    splits: bool = True
    half_days: bool = True
    journal: bool = True
    paper: bool = False
    #: The real portfolio's buys and sells and each account's average cost (XY16), on at first.
    ledger: bool = True
    #: The real accounts whose trades and cost line are hidden (a new account shows).
    ledger_off: list[int] = Field(default_factory=list[int], max_length=500)
    #: A line at the level of each active price alert (QW3, ADR 0251).
    alerts: bool = True


class ProfileDefaults(BaseModel):
    """The volume profile's (SA1, DEF12): the rows and value area of the visible range's, the
    sessions' and a new Volume profile drawing's (a drawing keeps its own), and the share of the
    pane the visible range's takes."""

    model_config = ConfigDict(extra="forbid")

    rows: int = Field(default=PROFILE_ROWS, ge=PROFILE_ROWS_RANGE[0], le=PROFILE_ROWS_RANGE[1])
    value_area_pct: int = Field(
        default=VALUE_AREA_PCT, ge=VALUE_AREA_RANGE[0], le=VALUE_AREA_RANGE[1]
    )
    width_pct: int = Field(default=25, ge=10, le=50)


class ChartPrefs(BaseModel):
    """What every chart shows (candle colours None = the theme's), at once on every chart; and
    what a new chart opens with (DEF4, ADR 0125): ETH, ADJ and the default chart."""

    model_config = ConfigDict(extra="forbid")

    up_color: HexColor | None = None
    down_color: HexColor | None = None
    last_price_line: bool = True
    volume: bool = True
    quiet_volume: bool = True
    #: The grid's lines: both (today), horizontal or vertical only, or none.
    grid: Literal["both", "horizontal", "vertical", "off"] = "both"
    #: Free (today), or the horizontal line held to the close or to the nearest of O H L C.
    crosshair: Literal["free", "close", "ohlc"] = "free"
    #: The legend's values: O H L C and the change (today), OHLC only, the change only.
    legend: Literal["both", "ohlc", "change"] = "both"
    #: Bars a chart shows when it opens (or its symbol or interval changes).
    bars_at_open: int = Field(default=150, ge=50, le=1000)
    #: Empty bars right of the last one (a forecast still widens it).
    right_margin: int = Field(default=5, ge=0, le=50)
    #: A dashed line before each day's first bar, intraday.
    session_breaks: bool = False
    #: The time to the last bar's close under its price label, while the bar is open.
    countdown: bool = False
    #: The strip under the main chart: the loaded history, the visible window as a box (UT8).
    navigator: bool = True
    #: A new chart's ETH and ADJ (a chart open keeps its own).
    extended: bool = False
    adjusted: bool = True
    split: GridSplit = Field(default_factory=GridSplit)
    #: None: a chart of a grid is never small.
    small_chart: SmallChart | None = Field(default_factory=SmallChart)
    default_chart: DefaultChart | None = None
    #: The markers on the bars (LP2): a document saved before reads today's defaults.
    marks: ChartMarks = Field(default_factory=ChartMarks)
    profile: ProfileDefaults = Field(default_factory=ProfileDefaults)
    #: The Logic analyzer's lanes (LK9b): a line between 0 and 1, or filled blocks.
    lane_style: Literal["wave", "filled"] = "wave"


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
    #: The calendar's .ics export (DEF12): a timed event's length, and how far ahead it goes
    #: (chosen by the Export button, kept for the next).
    ics_event_min: int = Field(default=30, ge=5, le=240)
    ics_months: Literal[3, 6, 12, 24] = 12


class Currency(BaseModel):
    """How an amount's currency is written (DEF2, ADR 0121)."""

    model_config = ConfigDict(extra="forbid")

    shekel: Literal["\u20aa", "ILS", "NIS"] = "\u20aa"
    dollar: Literal["$", "USD"] = "$"
    #: Before the number (₪1,234.00) or after it with a space (1,234.00 ₪).
    place: Literal["before", "after"] = "before"
    #: DEF5 (ADR 0129): the euro's and the pound's sign (a price in GBp is written in pence).
    euro: Literal["\u20ac", "EUR"] = "\u20ac"
    pound: Literal["\u00a3", "GBP"] = "\u00a3"
    #: The currency of the totals kept in shekels (accounts, the Planner's results): shown in
    #: dollars at each value's day's rate with USD; display only.
    home: Literal["ILS", "USD"] = "ILS"
    #: The other currency in brackets after a total, on the KPI cards.
    brackets: bool = False


#: A strategy run's newest bars (``app.api.strategies``): the default and the range Settings allows.
HISTORY_BARS = 250_000
HISTORY_BARS_RANGE = (50_000, 1_000_000)

ProviderId = Literal["yahoo", "alpaca", "tiingo"]
#: The first year Alpaca serves intraday bars (the backfill's floor).
BACKFILL_FIRST_YEAR = 2016


def _not_future(year: int) -> int:
    if year > dt.datetime.now(dt.UTC).year:
        raise ValueError("must not be after this year")
    return year


BackfillYear = Annotated[int, Field(ge=BACKFILL_FIRST_YEAR, le=2100), AfterValidator(_not_future)]


class BackfillFrom(BaseModel):
    """The year each intraday series is backfilled back to."""

    model_config = ConfigDict(extra="forbid")

    h1: BackfillYear = BACKFILL_FIRST_YEAR
    m5: BackfillYear = BACKFILL_FIRST_YEAR
    m1: BackfillYear = BACKFILL_FIRST_YEAR


class MarketData(BaseModel):
    """Where the bars come from and how fresh they are kept (DEF5, ADR 0129). ``None``: the
    value of ``.env`` (as before DEF5). The providers and Offline apply after a restart."""

    model_config = ConfigDict(extra="forbid")

    providers: list[ProviderId] | None = Field(default=None, min_length=1, max_length=3)
    #: Fixtures only (``OFFLINE=1`` in the environment always wins).
    offline: bool = False
    #: How often the screen asks for the watchlist's prices.
    quotes_s: Literal[3, 5, 10, 15, 30, 60] = 60
    #: How long 1s, 1m and 5m bars are served from the cache.
    minute_cache_s: int = Field(default=60, ge=10, le=300)
    #: How long other bars are served from the cache (``REFRESH_TTL_S``).
    bars_cache_min: int | None = Field(default=None, ge=1, le=60)
    #: How long the Bank of Israel's series are kept (``MACRO_TTL_S``).
    macro_hours: int | None = Field(default=None, ge=1, le=24)
    #: How often the headlines are asked for (the backend's poll and the screen).
    news_min: int = Field(default=5, ge=1, le=60)
    backfill_from: BackfillFrom = Field(default_factory=BackfillFrom)
    #: The dollar rate of a new plan or account: the Bank of Israel's (Yahoo after its last
    #: day), or Yahoo's (the Bank of Israel's before Yahoo's first day).
    fx_source: Literal["boi", "yahoo"] = "boi"
    #: How often the background threads (Relations, Ranking, the research agent's nightly run)
    #: look for a new closed session (DEF12); from the next look.
    background_min: int = Field(default=15, ge=5, le=60)

    @model_validator(mode="after")
    def _unique(self) -> MarketData:
        if self.providers is not None and len(set(self.providers)) != len(self.providers):
            raise ValueError("each provider at most once")
        return self


class Storage(BaseModel):
    """Backups and limits (DEF5, ADR 0129); at once."""

    model_config = ConfigDict(extra="forbid")

    #: ``app.db``'s backup: when a day old (None), or once a day from this hour (local time).
    backup_hour: int | None = Field(default=None, ge=0, le=23)
    keep_daily: int = Field(default=7, ge=1, le=30)
    keep_weekly: int = Field(default=4, ge=0, le=12)
    keep_monthly: int = Field(default=12, ge=0, le=36)
    bars_every: Literal["daily", "weekly", "monthly", "never"] = "weekly"
    bars_keep: int = Field(default=2, ge=1, le=5)
    #: A second folder for ``app.db``'s backups (None: ``BACKUP_DIR``); checked on save.
    backup_dir: str | None = Field(default=None, min_length=1, max_length=1024)
    #: The memory a request may need before it is refused.
    memory_gb: float = Field(default=2, ge=0.5, le=16)
    #: The newest bars a new strategy run reads (recorded in its result).
    history_bars: int = Field(
        default=HISTORY_BARS, ge=HISTORY_BARS_RANGE[0], le=HISTORY_BARS_RANGE[1]
    )


def settings_v1_to_v2(document: dict[str, object]) -> dict[str, object]:
    """DEF2: the time zone moved from ``chart`` to the new ``dates`` section."""
    chart = document.get("chart")
    if not isinstance(chart, dict) or "time_zone" not in chart:
        return document
    chart = cast("dict[str, object]", chart)
    rest = {k: v for k, v in chart.items() if k != "time_zone"}
    return {**document, "chart": rest, "dates": {"time_zone": chart["time_zone"]}}


def settings_v2_to_v3(document: dict[str, object]) -> dict[str, object]:
    """DEF3: the watchlist heatmap went from on/off to a strength (on is "normal")."""
    appearance = document.get("appearance")
    if not isinstance(appearance, dict):
        return document
    appearance = cast("dict[str, object]", appearance)
    heatmap = appearance.get("heatmap")
    if not isinstance(heatmap, bool):
        return document
    return {**document, "appearance": {**appearance, "heatmap": "normal" if heatmap else "off"}}


def settings_v3_to_v4(document: dict[str, object]) -> dict[str, object]:
    """ER3: blue was the default a document could not tell from a pick, so it becomes the theme's
    own (blue on every preset but Amber terminal and Paper)."""
    appearance = document.get("appearance")
    if not isinstance(appearance, dict):
        return document
    appearance = cast("dict[str, object]", appearance)
    if appearance.get("accent") != "blue":
        return document
    return {**document, "appearance": {**appearance, "accent": "theme"}}


def settings_v4_to_v5(document: dict[str, object]) -> dict[str, object]:
    """BT1: a rate of 0 was the default a document could not tell from a pick, and new runs now
    pay the rate on idle cash, so it becomes the new default."""
    calculations = document.get("calculations")
    if not isinstance(calculations, dict):
        return document
    calculations = cast("dict[str, object]", calculations)
    if calculations.get("risk_free_pct") != 0:
        return document
    calculations = {**calculations, "risk_free_pct": NEW_RISK_FREE_PCT}
    return {**document, "calculations": calculations}


def settings_v5_to_v6(document: dict[str, object]) -> dict[str, object]:
    """BT5: Agents opens on its new Home, which took Stages in (Recommendations was the default a
    document could not tell from a pick); the research agent's tab left Sectors, so Sectors
    opens on its first."""
    general = document.get("general")
    if not isinstance(general, dict):
        return document
    general = cast("dict[str, object]", general)
    tabs = general.get("start_tabs")
    if not isinstance(tabs, dict):
        return document
    tabs = {**cast("dict[str, object]", tabs)}
    if tabs.get("agents") in ("recommendations", "stages"):
        tabs["agents"] = "home"
    if tabs.get("research") == "agent":
        tabs["research"] = "returns"
    return {**document, "general": {**general, "start_tabs": tabs}}


#: The notification centre keeps a message this many days (30 until v7).
INBOX_DAYS = 365


def settings_v6_to_v7(document: dict[str, object]) -> dict[str, object]:
    """WV6: 30 days was the default a document could not tell from a pick, and a day's page can
    only show what fired while it is kept, so it becomes the new default."""
    notifications = document.get("notifications")
    if not isinstance(notifications, dict):
        return document
    notifications = cast("dict[str, object]", notifications)
    if notifications.get("inbox_days") != 30:  # noqa: PLR2004 - the default until v7
        return document
    return {**document, "notifications": {**notifications, "inbox_days": INBOX_DAYS}}


def settings_v7_to_v8(document: dict[str, object]) -> dict[str, object]:
    """TX5: the one yearly income was this year's whenever it was read. It was typed for 2026 (the
    user's answer) and holds until another is typed, so 2027 keeps it; 0 was "not counted", which
    is now no row. "Income next year" came on 2027-01-01, so it is 2028's."""
    portfolio = document.get("portfolio")
    if not isinstance(portfolio, dict):
        return document
    rest = dict(cast("dict[str, object]", portfolio))
    first, following = rest.pop("yearly_income_ils", None), rest.pop("next_income_ils", None)
    incomes = {"2026": first} if first else {}
    if following is not None:
        incomes["2028"] = following
    return {**document, "portfolio": {**rest, "incomes_ils": incomes}}


def settings_v8_to_v9(document: dict[str, object]) -> dict[str, object]:
    """DP1: Portfolio is a button of the rail (the user's answer), after Today, or last when Today
    is not pinned."""
    general = document.get("general")
    rail = cast("dict[str, object]", general).get("rail") if isinstance(general, dict) else None
    pinned = cast("dict[str, object]", rail).get("pinned") if isinstance(rail, dict) else None
    if not isinstance(pinned, list) or "portfolio" in pinned:
        return document
    items = cast("list[object]", pinned)
    at = items.index("today") + 1 if "today" in items else len(items)
    return {
        **document,
        "general": {
            **cast("dict[str, object]", general),
            "rail": {
                **cast("dict[str, object]", rail),
                "pinned": [*items[:at], "portfolio", *items[at:]],
            },
        },
    }


class RiskDefaults(BaseModel):
    """The Risk card's fields as the user saved them ("Save as my default")."""

    model_config = ConfigDict(extra="forbid")

    position: float = Field(gt=0, le=1e12)
    side: Literal["long", "short"]
    level: RiskLevel


class SetupHistoryDefaults(BaseModel):
    """The Trade plan's History form as the user saved it (DT1): the setup and the costs."""

    model_config = ConfigDict(extra="forbid")

    setup: Literal["orb", "level", "strategy"]
    minutes: int = Field(ge=1, le=390, description="The opening range's length (ORB)")
    cost_pct: float = Field(ge=0, le=5, description="Commission a fill, % of its value")
    slippage_bps: float = Field(ge=0, le=1000)
    spread: SpreadMode


#: The Trade plan's stop rules (DT3, ADR 0124).
StopRule = Literal["manual", "range_mid", "range_edge", "percent", "atr", "mae"]


class ExitDefaults(BaseModel):
    """The Trade plan's exit form as the user saved it (DT3): the stop rule and its numbers."""

    model_config = ConfigDict(extra="forbid")

    rule: StopRule
    percent: float = Field(gt=0, le=50, description="The % rule's distance")
    k: float = Field(gt=0, le=20, description="The ATR rule's multiple of ATR(14)")


class TradePlanDefaults(BaseModel):
    """The Trade plan's Plan tab as the user saved it (DEF6): the account and the risk a trade."""

    model_config = ConfigDict(extra="forbid")

    account: float = Field(gt=0, le=1e12)
    risk_pct: float = Field(gt=0, le=100)


class IndicatorDefaults(BaseModel):
    """An indicator's my default (DEF10, ADR 0139): the params and the outputs' styles that differ
    from the registry's, copied into an indicator when it is added (never read when drawing, so a
    saved layout never moves). ``PUT`` checks an entry it changes against ``IndicatorSpec``; one the
    registry no longer takes is dropped quietly where it is used."""

    model_config = ConfigDict(extra="forbid")

    params: dict[str, bool | int | float | str] = Field(
        default_factory=dict[str, bool | int | float | str]
    )
    styles: dict[str, LayoutStyle] = Field(default_factory=dict[str, LayoutStyle])
    interval: HigherInterval | None = Field(
        default=None, description=INTERVAL_DESCRIPTION, exclude_if=omit_null
    )


class DrawingDefaults(DrawingStyle):
    """A drawing tool's my default (DEF10): its colour, width and line style, the rectangle's fill
    and the text's size; copied into a drawing when it is drawn."""

    fill: bool | None = Field(default=None, description="Rectangle: shade the inside")
    font_size: int | None = Field(default=None, ge=8, le=48, description="Text: its size (px)")


def _props_of_their_tool(looks: dict[DrawingType, DrawingDefaults]) -> None:
    """A drawing takes `fill` (rectangle) and `font_size` (text) only on its own tool."""
    for tool, d in looks.items():
        if d.fill is not None and tool != "rectangle":
            raise ValueError(f"{tool} has no fill")
        if d.font_size is not None and tool != "text":
            raise ValueError(f"{tool} has no font size")


#: The indicators dialog's recently added it keeps (ADR 0076).
RECENT = 6
#: Symbol search's recently opened symbols it keeps (SA1), and the most Settings may ask (DEF12).
RECENT_SYMBOLS = 10
RECENT_SYMBOLS_MAX = 20
IndicatorId = Annotated[str, Field(min_length=1, max_length=40)]
SymbolId = Annotated[str, Field(min_length=1, max_length=120)]


#: A lane of the Logic analyzer: its place in its rule's tree, or minus a bus's number.
LaneId = Annotated[int, Field(ge=-9999, le=9999)]
LaneName = Annotated[str, Field(min_length=1, max_length=40)]
BusId = Annotated[int, Field(ge=1, le=9999)]
#: The lanes of one bus (at most four hex digits), and the buses of a rule.
BusLanes = Annotated[list[LaneId], Field(min_length=2, max_length=16)]
MAX_BUSES = 12


class LaneBus(BaseModel):
    """Lanes read as one value, in the rule's order from the left."""

    model_config = ConfigDict(extra="forbid")

    lanes: BusLanes
    format: Literal["bits", "hex", "count"] = "bits"


class LaneLook(BaseModel):
    """The names, colours and buses the user gave a rule's lanes (LK9b); the display's only."""

    model_config = ConfigDict(extra="forbid")

    names: dict[LaneId, LaneName] = Field(default_factory=dict[LaneId, LaneName], max_length=500)
    colors: dict[LaneId, HexColor] = Field(default_factory=dict[LaneId, HexColor], max_length=500)
    buses: dict[BusId, LaneBus] = Field(default_factory=dict[BusId, LaneBus], max_length=MAX_BUSES)


class Tools(BaseModel):
    """Settings > Indicators & drawings (DEF10, ADR 0139): the indicators dialog's favourites and
    recently added, the drawing tools' options, moved in from the browser, and the looks of the
    Logic analyzer's lanes."""

    model_config = ConfigDict(extra="forbid")

    favourites: list[IndicatorId] = Field(default_factory=list[IndicatorId], max_length=200)
    recent: list[IndicatorId] = Field(default_factory=list[IndicatorId], max_length=RECENT)
    #: The symbols last opened on the chart, most recent first (SA1).
    recent_symbols: list[SymbolId] = Field(
        default_factory=list[SymbolId], max_length=RECENT_SYMBOLS_MAX
    )
    #: How many of them it keeps and shows (DEF12); 0: none, and nothing is recorded.
    recent_symbols_kept: int = Field(default=RECENT_SYMBOLS, ge=0, le=RECENT_SYMBOLS_MAX)
    magnet: Literal["off", "weak", "strong"] = "off"
    stay_in_drawing: bool = False
    #: The tool each toolbar group repeats (its last one picked).
    last_tool: dict[Annotated[str, Field(max_length=40)], DrawingType] = Field(
        default_factory=dict[Annotated[str, Field(max_length=40)], DrawingType]
    )
    icon: IconName = "arrow-up"
    #: The look last set by hand on each tool's drawings (SA1): a new one starts with it.
    last_style: dict[DrawingType, DrawingDefaults] = Field(
        default_factory=dict[DrawingType, DrawingDefaults]
    )
    #: By rule (``watcher:<alert id>``, ``expression:<its text>``), the newest last.
    lanes: dict[Annotated[str, Field(max_length=600)], LaneLook] = Field(
        default_factory=dict[Annotated[str, Field(max_length=600)], LaneLook], max_length=100
    )

    @model_validator(mode="after")
    def _props_of_the_tool(self) -> Tools:
        _props_of_their_tool(self.last_style)
        return self


class MyDefaults(BaseModel):
    """The user's own defaults, one entry a form; None = the app's default (nothing saved)."""

    model_config = ConfigDict(extra="forbid")

    risk: RiskDefaults | None = None
    trade_plan: TradePlanDefaults | None = None
    setup_history: SetupHistoryDefaults | None = None
    exits: ExitDefaults | None = None
    #: By indicator id (DEF10): only those saved.
    indicators: dict[IndicatorId, IndicatorDefaults] = Field(
        default_factory=dict[IndicatorId, IndicatorDefaults]
    )
    #: By drawing tool (DEF10): only those saved.
    drawings: dict[DrawingType, DrawingDefaults] = Field(
        default_factory=dict[DrawingType, DrawingDefaults]
    )

    @model_validator(mode="after")
    def _props_of_the_tool(self) -> MyDefaults:
        _props_of_their_tool(self.drawings)
        return self


class Calculations(Calc):
    """Settings > Calculations (DEF6, ADR 0131): defaults of a new run from the screen; each run
    records what it used (``app.models.calc``)."""

    model_config = ConfigDict(extra="forbid", frozen=False)

    risk_free_pct: float = Field(default=NEW_RISK_FREE_PCT, ge=0, le=20, description="A year, %")
    cash_interest: bool = Field(default=True, description="Idle cash earns `risk_free_pct` (BT1)")
    var_levels: VarLevels = Field(default=list(VAR_LEVELS))
    draws: Draws = DRAWS
    seed: Seed = SEED
    holdout_pct: HoldoutPct = HOLDOUT_PCT
    min_trades: MinTrades = MIN_TRADES
    risk_fall_pct: RiskFallPct = Field(
        default=RISK_FALL_PCT,
        description="A cuts-risk model's deepest fall, at most this % of holding's (BT1)",
    )
    passport_keep_pct: PassportKeepPct = Field(
        default=PASSPORT_KEEP_PCT,
        description="The share of its Sharpe a row keeps to pass a passport's test, % (BT3)",
    )

    def interest(self) -> Calc:
        """What a new leaderboard run and a new live account take of it (BT1): the interest on idle
        cash, whose rate is then their Sharpe's hurdle too. Off: no rate at all, as before BT1."""
        if not self.cash_interest:
            return Calc()
        return Calc(risk_free_pct=self.risk_free_pct, cash_interest=True)


class Backtests(BaseModel):
    """Settings > Backtests (DEF6, ADR 0131): what the user's run forms (Strategy, Practice, a
    new agent) open with, and a new strategy's sizing. A form's own field still wins."""

    model_config = ConfigDict(extra="forbid")

    #: In the symbol's currency (100,000 of a run in dollars or in shekels).
    capital: float = Field(default=CAPITAL, gt=0, le=1e12)
    cost_pct: float = Field(default=COST_PCT, ge=0, le=5, description="Commission a fill, %")
    crypto_cost_pct: float = Field(
        default=CRYPTO_COST_PCT, ge=0, le=5, description="A coin's commission a fill, %"
    )
    per_unit: float = Field(default=0, ge=0, le=1000, description="Commission a unit")
    per_fill: float = Field(default=0, ge=0, le=1e6, description="Commission a fill")
    slippage_bps: float = Field(default=0, ge=0, le=1000)
    spread: SpreadMode = FORM_SPREAD
    auction_fills: bool = False
    #: A new strategy's sizing (a saved one and a Python file keep their own).
    sizing: Sizing = Field(default_factory=Sizing)
    #: The trader profile Strategy and the shared profile open on (an address wins).
    profile: ProfileId | Literal["last"] = PROFILE


class SetupHistorySettings(BaseModel):
    """The setup's history (DT1, ADR 0122): its windows and the verdict's knobs."""

    model_config = ConfigDict(extra="forbid")

    recent_days_intraday: int = Field(default=60, ge=5, le=3650)
    recent_days_daily: int = Field(default=365, ge=30, le=7300)
    #: The Wilson interval's confidence (widened for the configurations tried).
    confidence: float = Field(default=0.95, ge=0.8, le=0.999999)
    #: Points from break-even: under ``near`` is near it; from ``far`` well above or below.
    near_points: float = Field(default=5, ge=0, le=50)
    far_points: float = Field(default=15, ge=0, le=100)
    #: Firings a regime x volatility cell needs before it shows numbers.
    min_cell: int = Field(default=20, ge=1, le=1000)
    #: The share of firings hitting neither side above which the screen warns.
    neither_warn: float = Field(default=0.4, ge=0, le=1)

    @model_validator(mode="after")
    def _near_below_far(self) -> SetupHistorySettings:
        if self.near_points > self.far_points:
            raise ValueError("near_points must not exceed far_points")
        return self


#: A time of day on the exchange's clock, 'HH:MM' (24 hours).
HHMM = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


class SessionClockSettings(BaseModel):
    """The session clock (DT2, ADR 0124): the paths' window and flat-by."""

    model_config = ConfigDict(extra="forbid")

    #: Paths start within this many bars of the entry's place in its session.
    k: int = Field(default=2, ge=0, le=20)
    #: The exchange's close (early closes included), or the earlier of it and ``flat_by_time``.
    flat_by: Literal["close", "time"] = "close"
    flat_by_time: str = Field(default="15:55", pattern=HHMM)


class ExitSettings(BaseModel):
    """The Trade plan's exit rules (DT3, ADR 0124): the target and the checks."""

    model_config = ConfigDict(extra="forbid")

    #: The target offered with a stop rule, as a multiple of the risk.
    target_r: float = Field(default=2.0, gt=0, le=20)
    #: From the History tab: the stop beyond this percentile of the winners' MAE, the target at
    #: this percentile of every firing's MFE.
    stop_mae_pct: float = Field(default=90, ge=50, le=99)
    target_mfe_pct: float = Field(default=50, ge=5, le=95)
    #: A stop closer to the entry than this multiple of the spread at that time is refused.
    spread_multiple: float = Field(default=3.0, ge=0.5, le=20)


#: A limit in % of the account (null: off).
PercentLimit = Annotated[float | None, Field(gt=0, le=100)]
#: A limit in dollars (null: off).
DollarLimit = Annotated[float | None, Field(gt=0, le=1e12)]


class SizingSettings(BaseModel):
    """Sizing (DT4, ADR 0126): the account, the limits a size takes the smallest of, Kelly from
    the lower bound and the evidence ladder. A limit with both a % and a $ is the stricter; a
    null is off."""

    model_config = ConfigDict(extra="forbid")

    #: The account sized on (when no paper account is chosen), and its cash (null: all of it).
    account: float = Field(default=10_000, gt=0, le=1e12)
    cash: DollarLimit = None
    max_loss_pct: PercentLimit = 1.0
    max_loss_usd: DollarLimit = None
    position_cap_pct: PercentLimit = 25.0
    position_cap_usd: DollarLimit = None
    largest_order_usd: DollarLimit = 25_000.0
    cash_buffer_pct: float = Field(default=5.0, ge=0, lt=100)
    min_reward_risk: float = Field(default=1.5, ge=0, le=20)
    #: A fresh price older than this is not used (minutes).
    quote_max_age_min: float = Field(default=15, gt=0, le=1440)
    #: The share of Kelly at the hit rate's lower bound (0: Kelly off).
    kelly_fraction: float = Field(default=0.5, ge=0, le=1)
    #: The evidence ladder: firings, the interval's width, PBO, the recent firings for agreement.
    moderate_n: int = Field(default=30, ge=1, le=100_000)
    strong_n: int = Field(default=100, ge=1, le=100_000)
    moderate_width: float = Field(default=0.30, gt=0, le=1)
    strong_width: float = Field(default=0.15, gt=0, le=1)
    moderate_pbo: float = Field(default=0.5, ge=0, le=1)
    strong_pbo: float = Field(default=0.2, ge=0, le=1)
    recent_min: int = Field(default=10, ge=1, le=10_000)
    #: Each level's cap, a share of the max loss a trade.
    cap_thin: float = Field(default=0.25, ge=0, le=1)
    cap_moderate: float = Field(default=0.5, ge=0, le=1)
    cap_strong: float = Field(default=1.0, ge=0, le=1)
    #: Daily returns the correlation of two symbols is read on.
    correlation_days: int = Field(default=60, ge=20, le=750)
    #: A list's budget split: a slice under this share (or these dollars) is dropped.
    min_slice_pct: PercentLimit = 2.0
    min_slice_usd: DollarLimit = 500.0

    @model_validator(mode="after")
    def _ordered(self) -> SizingSettings:
        if self.moderate_n > self.strong_n or self.strong_width > self.moderate_width:
            raise ValueError("strong evidence must ask at least what moderate asks")
        if self.strong_pbo > self.moderate_pbo:
            raise ValueError("strong_pbo must not exceed moderate_pbo")
        if not self.cap_thin <= self.cap_moderate <= self.cap_strong:
            raise ValueError("the ladder's caps must grow from thin to strong")
        return self


class CheckSettings(BaseModel):
    """The pre-trade check (DT5, ADR 0126): the day's limits and the entry window."""

    model_config = ConfigDict(extra="forbid")

    #: The day's risk: the losses at the stops of today's entries and the new one.
    day_loss_pct: PercentLimit = 3.0
    day_loss_usd: DollarLimit = None
    trades_a_day: int | None = Field(default=5, ge=1, le=1000)
    #: Entries only inside this window, on the exchange's clock (an early close moves its end).
    window_start: str = Field(default="09:45", pattern=HHMM)
    window_end: str = Field(default="15:30", pattern=HHMM)

    @model_validator(mode="after")
    def _window(self) -> CheckSettings:
        if self.window_start >= self.window_end:
            raise ValueError("the entry window must start before it ends")
        return self


class ScanSettings(BaseModel):
    """The ORB scan (DT6, ADR 0127): the range, the volume check, the side, the ranking and the
    symbols scanned."""

    model_config = ConfigDict(extra="forbid")

    #: The opening range's length, on 5m bars.
    minutes: int = Field(default=15, ge=5, le=390)
    #: The trigger bar's volume at least this multiple of the range bars' mean (null: off).
    volume_x: float | None = Field(default=None, gt=0, le=100)
    side: Literal["long", "short", "both"] = "long"
    #: Most traded first: relative volume (today's volume to now over the same window's mean of
    #: ``rank_days`` sessions) or today's dollar volume.
    rank: Literal["relative_volume", "dollar_volume"] = "relative_volume"
    rank_days: int = Field(default=20, ge=2, le=250)
    #: Left out under this mean daily dollar volume over ``rank_days`` sessions (null: off).
    min_dollar_volume: DollarLimit = 5_000_000.0
    #: The universe's US stocks and ETFs, rather than the open watchlist.
    universe: bool = False


#: The alert service's defaults (DEF8, ADR 0138; ``app.data.alerts``): a price checked at least
#: this often (s), an indicator, an ``every`` price alert's cooldown, the firings the log keeps,
#: the days a dated alert is kept after its day, and how often the screen asks what fired (s).
ALERT_POLL_S = 15
ALERT_INDICATOR_S = 60
ALERT_COOLDOWN_S = 60
ALERT_LOG_SIZE = 200
ALERT_EXPIRED_DAYS = 7
ALERT_SCREEN_POLL_S = 5
#: The News tab: the earnings headlines beside the date, and the bars with headlines it lists.
EARNINGS_SHOWN = 3
NEWS_BARS = 30


class AlertSettings(BaseModel):
    """The alerts of the plan and the clock (DT7, ADR 0127): what a new alert starts with (an
    alert keeps the values it was made with); and the service's timings and log (DEF8, ADR 0138),
    read at each of its steps."""

    model_config = ConfigDict(extra="forbid")

    #: A re-arming price alert arms again once the price is back this far across its level (%).
    rearm_pct: float = Field(default=0.2, ge=0, le=20)
    #: A % move alert's move from yesterday's close.
    move_pct: float = Field(default=3.0, gt=0, le=100)
    #: Alert my plan: the flat-by alert rings this many minutes before the plan's flat-by.
    flat_by_lead_min: int = Field(default=5, ge=0, le=120)
    #: The opening bell rings this many minutes after the open (0: at the open).
    bell_after_min: int = Field(default=0, ge=0, le=120)
    price_check_s: Literal[5, 10, 15, 30, 60] = ALERT_POLL_S
    indicator_check_s: Literal[30, 60, 120, 300] = ALERT_INDICATOR_S
    cooldown_s: Literal[15, 30, 60, 120, 300, 600] = ALERT_COOLDOWN_S
    screen_refresh_s: Literal[2, 5, 10, 15, 30] = ALERT_SCREEN_POLL_S
    #: Lowered, the older firings go at the next one.
    history_size: int = Field(default=ALERT_LOG_SIZE, ge=50, le=1_000)
    expired_days: int = Field(default=ALERT_EXPIRED_DAYS, ge=1, le=90)


NewsTag = Literal[
    "earnings", "analyst", "legal", "deal", "capital", "people", "risk", "halt", "regulatory",
    "macro",
]  # fmt: skip


class NewsSettings(BaseModel):
    """News before the trade (DT8, ADR 0128): what the News tab marks and shows."""

    model_config = ConfigDict(extra="forbid")

    #: MOVING when the day's move from yesterday's close is at least this, either way (%).
    moving_pct: float = Field(default=3.0, gt=0, le=100)
    #: The tags shown beside a headline (display only: the counts and the study never change).
    tags: list[NewsTag] = Field(default_factory=lambda: list(get_args(NewsTag)), max_length=10)
    #: New since you looked, and the earnings headlines beside the date: the last this many days.
    days_back: int = Field(default=7, ge=1, le=90)
    #: The chart's marks under the unusual news bars (the legend's switch is this field).
    marks: bool = False
    earnings_shown: int = Field(default=EARNINGS_SHOWN, ge=1, le=10)
    bars_listed: int = Field(default=NEWS_BARS, ge=5, le=200)


class ProbabilitySettings(BaseModel):
    """One calibrated probability and conformal ranges (DT11, ADR 0130): the ranges' coverages,
    the calibration and the minimums under which no number is shown."""

    model_config = ConfigDict(extra="forbid")

    #: The two coverages of the conformal ranges (a share).
    coverage_low: float = Field(default=0.8, ge=0.5, le=0.99)
    coverage_high: float = Field(default=0.9, ge=0.5, le=0.995)
    #: Isotonic, Platt, or auto: isotonic from ``platt_below`` calibration points, Platt under it.
    calibration: Literal["auto", "isotonic", "platt"] = "auto"
    platt_below: int = Field(default=500, ge=10, le=100_000)
    #: Events of the smaller class (target or stop) a refit and a calibration need.
    min_events: int = Field(default=50, ge=5, le=10_000)
    #: Residuals a range needs.
    min_residuals: int = Field(default=100, ge=10, le=100_000)
    #: Points an isotonic end block holds at least: a thinner one pools with its neighbour, so a
    #: few top scores that all hit do not map to exactly 1 (DT16, ADR 0140).
    min_end_block: int = Field(default=20, ge=1, le=10_000)
    #: The one-sided confidence with which the combined model must beat the constant out of
    #: sample (a Diebold-Mariano test) before the badge says so (DT17, ADR 0144).
    beats_confidence: float = Field(default=0.95, ge=0.5, le=0.999)

    @model_validator(mode="after")
    def _low_below_high(self) -> ProbabilitySettings:
        if self.coverage_low >= self.coverage_high:
            raise ValueError("coverage_low must be below coverage_high")
        return self


class WhySettings(BaseModel):
    """What would change the decision (DT12, ADR 0132): how far and how finely the last bar's
    close and range are searched for the nearest flip."""

    model_config = ConfigDict(extra="forbid")

    #: The close is searched within +- this many sigma * sqrt(h) of the last close (sigma: the
    #: bar's Yang-Zhang).
    close_sigmas: float = Field(default=4.0, ge=0.5, le=20)
    #: The last bar's wicks are searched from 0 to this multiple of their actual length.
    range_max: float = Field(default=4.0, ge=1.5, le=20)
    #: The range's multiple is found to this tolerance (the close to one tick).
    range_tolerance: float = Field(default=0.01, ge=0.001, le=0.5)
    #: Grid points on each side before the bisection.
    steps: int = Field(default=40, ge=4, le=200)


class JournalSettings(BaseModel):
    """The decision journal (DT13, ADR 0133): the reliability diagram's bins and the least
    decisions under which a bin or a Brier score shows no number."""

    model_config = ConfigDict(extra="forbid")

    bins: int = Field(default=10, ge=2, le=20)
    #: Decisions a bin needs before it shows its share and interval.
    min_bin: int = Field(default=5, ge=1, le=1000)
    #: Closed decisions (target or stop) a Brier score needs.
    min_brier: int = Field(default=20, ge=1, le=10_000)
    #: Decisions a tag (or a weekday-hour cell) needs in the lessons (LP4, ADR 0153).
    min_tag: int = Field(default=5, ge=1, le=1000)


#: The desk's steps, in the pack's order (DT14, ADR 0135).
DeskStep = Literal[
    "scan",
    "news",
    "trigger",
    "exits",
    "history",
    "odds",
    "size",
    "check",
    "why",
    "alerts",
    "journal",
]


def _each_once(steps: list[DeskStep]) -> list[DeskStep]:
    if len(set(steps)) != len(steps):
        raise ValueError("a step is hidden once")
    return steps


class DeskSettings(BaseModel):
    """The day-trade desk (DT14, ADR 0135): what its Record decision asks for (the Check
    tab asks for neither), and the steps it does not show."""

    model_config = ConfigDict(extra="forbid")

    #: No decision is recorded from the desk without a History Run on the drawing.
    require_history: bool = True
    #: "Record as entered" is refused on the desk while the pre-trade check blocks.
    no_entered_on_block: bool = True
    #: Steps not shown; a hidden step is not counted as skipped.
    hidden: Annotated[list[DeskStep], AfterValidator(_each_once)] = Field(
        default_factory=list[DeskStep], max_length=11
    )


class DayTrading(BaseModel):
    """Section 18, Day trading (``docs/DEF_PLAN.md``): each DT round adds its own part."""

    model_config = ConfigDict(extra="forbid")

    setup_history: SetupHistorySettings = Field(default_factory=SetupHistorySettings)
    session_clock: SessionClockSettings = Field(default_factory=SessionClockSettings)
    exits: ExitSettings = Field(default_factory=ExitSettings)
    sizing: SizingSettings = Field(default_factory=SizingSettings)
    check: CheckSettings = Field(default_factory=CheckSettings)
    scan: ScanSettings = Field(default_factory=ScanSettings)
    alerts: AlertSettings = Field(default_factory=AlertSettings)
    news: NewsSettings = Field(default_factory=NewsSettings)
    probabilities: ProbabilitySettings = Field(default_factory=ProbabilitySettings)
    why: WhySettings = Field(default_factory=WhySettings)
    journal: JournalSettings = Field(default_factory=JournalSettings)
    desk: DeskSettings = Field(default_factory=DeskSettings)


class ProfileLimits(BaseModel):
    """A new account's limits by profile (AG4); each limit null: off. Plain defaults (pydantic
    copies them for each instance) so the schema carries them for the frontend's copy."""

    model_config = ConfigDict(extra="forbid")

    day: Limits = LIMITS[P.DAY]
    swing: Limits = LIMITS[P.SWING]
    position: Limits = LIMITS[P.POSITION]
    long_term: Limits = LIMITS[P.LONG_TERM]


class Agents(BaseModel):
    """Settings > Agents (DEF7, ADR 0134): a new account's, a new board's and the service's
    defaults (``app.models.agents``); an account already started keeps its definition's."""

    model_config = ConfigDict(extra="forbid")

    account_capital: float = Field(default=ACCOUNT_CAPITAL, gt=0, le=1e12, description="Shekels")
    limits: ProfileLimits = Field(default_factory=ProfileLimits)
    target_volatility_pct: float = Field(default=TARGET_VOLATILITY_PCT, gt=0, le=100)
    recommendations: int = Field(
        default=RECOMMENDATIONS, ge=RECOMMENDATIONS_RANGE[0], le=RECOMMENDATIONS_RANGE[1]
    )
    board_capital: float = Field(default=BOARD_CAPITAL, gt=0, le=1e12, description="Dollars")
    board_target_volatility_pct: float = Field(default=BOARD_TARGET_VOLATILITY_PCT, gt=0, le=100)
    show_filter: bool = Field(default=True, description="The meta-label line and Filter card")
    poll_s: Literal[10, 15, 30, 60, 120] = POLL_S
    background_from: int = Field(default=BACKGROUND_FROM, ge=0, le=23, description="Local hour")
    background_hours: int = Field(default=BACKGROUND_HOURS, ge=1, le=24)
    #: NT1 (ADR 0162): the hidden backend runs from the Windows sign-in and comes back when it
    #: falls (alerts around the clock); off: weekdays from ``background_from`` for
    #: ``background_hours``.
    background_always: bool = True
    min_events: int = Field(default=DEFAULT_MINIMUMS.events, ge=10, le=1000)
    epv_gam: float = Field(default=DEFAULT_MINIMUMS.epv_gam, ge=1, le=100)
    epv_up: float = Field(default=DEFAULT_MINIMUMS.epv_up, ge=1, le=100)
    epv_down: float = Field(default=DEFAULT_MINIMUMS.epv_down, ge=1, le=100)

    @model_validator(mode="after")
    def _hysteresis(self) -> Agents:
        if not self.epv_down <= self.epv_gam <= self.epv_up:
            raise ValueError("The EPV must be: down <= to the GAM <= up after the linear model")
        return self

    def limits_of(self) -> dict[P, Limits]:
        """A new account's limits, by profile."""
        return {p: getattr(self.limits, p.value) for p in P}

    def minimums(self) -> Minimums:
        return Minimums(self.min_events, self.epv_gam, self.epv_up, self.epv_down)


class ClaudeTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: ModelId = DEFAULT_MODEL
    effort: Effort = DEFAULT_EFFORT


#: The chat's limits (XY8 to XY11): tool calls and proposals an answer, the research runs it may
#: start a UTC day, and the conversations kept (a new one past it deletes the oldest); Settings >
#: Claude since DEF12.
CHAT_TOOL_CALLS = 8
CHAT_PROPOSALS = 5
CHAT_RESEARCH_A_DAY = 10
CHAT_KEPT = 200


ClaudeTaskId = Literal["translate", "ideas", "research", "leaderboard", "reviews", "why", "chat"]


class Claude(BaseModel):
    """Settings > Claude (DEF7, ADR 0134): each task's model and effort (its picker's first
    value; a picker wins), one answer's length, and a monthly budget above which no call goes."""

    model_config = ConfigDict(extra="forbid")

    translate: ClaudeTask = Field(default_factory=ClaudeTask)
    ideas: ClaudeTask = Field(default_factory=ClaudeTask)
    research: ClaudeTask = Field(default_factory=ClaudeTask)
    leaderboard: ClaudeTask = Field(default_factory=ClaudeTask)
    reviews: ClaudeTask = Field(default_factory=ClaudeTask)
    why: ClaudeTask = Field(default_factory=ClaudeTask)
    #: The chat beside every view (XY8, ADR 0180): Opus 5.5 at medium, the user's answer 3.
    chat: ClaudeTask = Field(default_factory=ClaudeTask)
    #: Thinking and the answer; above 21,333 the SDK asks for streaming (128,000 x 600 / 3,600).
    max_tokens: int = Field(default=MAX_TOKENS, ge=4_000, le=21_000)
    budget_usd: float | None = Field(default=None, ge=1, le=1_000, description="null: none")
    #: The chat's limits (DEF12): applied from the next answer (the conversations kept: when the
    #: next one starts).
    chat_tool_calls: int = Field(default=CHAT_TOOL_CALLS, ge=1, le=20)
    chat_proposals: int = Field(default=CHAT_PROPOSALS, ge=1, le=10)
    chat_research_a_day: int = Field(default=CHAT_RESEARCH_A_DAY, ge=0, le=50)
    chat_kept: int = Field(default=CHAT_KEPT, ge=20, le=1000)


class FundTerms(BaseModel):
    """A savings fund's terms of a new plan (M5, ADR 0096): its ceiling in 2026 shekels (moved
    by the plan's CPI, with the law's frozen years, ``app.planner.vehicles``) and its fees."""

    model_config = ConfigDict(extra="forbid")

    ceiling: float = Field(ge=0, le=10_000_000, description="Shekels a year, in 2026 shekels")
    management_pct: float = Field(ge=0, le=100, description="Of the balance, a year")
    deposit_pct: float = Field(default=0.0, ge=0, le=100, description="Of each deposit")


def _fund(kind: Kind) -> FundTerms:
    v = PRESETS[kind]
    return FundTerms(
        ceiling=v.ceiling,
        management_pct=round(v.management * 100, 10),
        deposit_pct=round(v.deposit_fee * 100, 10),
    )


class Planner(BaseModel):
    """Settings > Planner (DEF8, ADR 0138): a new plan's and a new run's defaults
    (``app.models.planner``); a run records what it used and a saved plan keeps its own."""

    model_config = ConfigDict(extra="forbid")

    #: Compare's and Withdraw's worlds; within both screens' ranges.
    worlds: int = Field(default=WORLDS, ge=WORLDS_MIN, le=STUDY_WORLDS_MAX)
    retire_worlds: int = Field(default=RETIRE_WORLDS, ge=WORLDS_MIN, le=STUDY_WORLDS_MAX)
    seed: Seed = WORLDS_SEED
    block_months: int = Field(default=BLOCK_MONTHS, ge=1, le=BLOCK_MAX)
    background_from_worlds: int = Field(default=BACKGROUND_FROM_WORLDS, ge=0, le=WORLDS_MAX)
    inflation_mode: InflationMode = INFLATION_MODE
    inflation_mean_pct: float = Field(default=INFLATION_MEAN_PCT, ge=-20, le=100)
    inflation_sd_pct: float = Field(default=0.0, ge=0, le=100)
    inflation_persistence: float = Field(default=0.0, ge=0, lt=1)
    gains_tax_pct: float = Field(default=GAINS_TAX_PCT, ge=0, le=100)
    dividend_tax_pct: float = Field(default=DIVIDEND_TAX_PCT, ge=0, le=100)
    #: What a tax year does with its losses, here and in the real portfolio (Settings > Tax, RM0).
    losses: LossSettings = LossSettings()
    study_fund: FundTerms = _fund(Kind.STUDY_FUND)
    provident_fund: FundTerms = _fund(Kind.PROVIDENT_FUND)
    #: Settings > Tax's strict choice (ES7, ADR 0275): a study fund's gain above its ceiling is
    #: the nominal one, not the real one of the law.
    study_nominal: bool = False
    retirement_age: int = Field(default=RETIREMENT_AGE, ge=60, le=75)
    provident: Provident = PROVIDENT
    early_study_tax_pct: float = Field(default=EARLY_STUDY_TAX_PCT, ge=0, lt=100)
    #: A new scenario's objective (TY0); a saved one keeps its own.
    objective: ObjectiveDefaults = ObjectiveDefaults()


class EsppDefaults(BaseModel):
    """A new ESPP plan's terms (ES3, ADR 0113): the endpoint's ranges."""

    model_config = ConfigDict(extra="forbid")

    contribution_pct: float = Field(default=eq.CONTRIBUTION_PCT, ge=0, le=50)
    discount_pct: float = Field(default=eq.DISCOUNT_PCT, ge=0, le=50)
    offering_months: int = Field(default=eq.OFFERING_MONTHS, ge=1, le=27)
    limit: bool = eq.LIMIT
    leftover: eq.Leftover = eq.LEFTOVER
    track: eq.Track = eq.TRACK
    period_start: eq.PeriodStart = eq.PERIOD_START
    sale: eq.Sale = eq.SALE
    hold_years: int = Field(default=eq.HOLD_YEARS, ge=1, le=20)


class RsuDefaults(BaseModel):
    """A new RSU plan's terms (ES4, ADR 0114)."""

    model_config = ConfigDict(extra="forbid")

    grant: float = Field(default=eq.GRANT, gt=0, le=1e9, description="Shares, or a value")
    grant_in: eq.GrantIn = eq.GRANT_IN
    grants: int = Field(default=eq.GRANTS, ge=1, le=20)
    vest_years: int = Field(default=eq.VEST_YEARS, ge=1, le=10)
    cliff_months: int = Field(default=eq.CLIFF_MONTHS, ge=0, le=24)
    vest_every: eq.VestEvery = eq.VEST_EVERY
    sale: eq.Sale = eq.SALE
    hold_years: int = Field(default=eq.HOLD_YEARS, ge=1, le=20)


class WorldsDefaults(BaseModel):
    """A new plan's Worlds (ES5, ADR 0116): the Equity endpoint's ranges."""

    model_config = ConfigDict(extra="forbid")

    mode: eq.WorldsMode = eq.WORLDS_MODE
    method: eq.WorldsMethod = eq.WORLDS_METHOD
    runs: int = Field(default=WORLDS, ge=WORLDS_MIN, le=WORLDS_MAX)
    seed: Seed = WORLDS_SEED
    block_months: int = Field(default=BLOCK_MONTHS, ge=1, le=BLOCK_MAX)
    years: int = Field(default=eq.WORLDS_YEARS, ge=1, le=40)
    #: The model's stock: estimated (its volatility, the index's mean), or the two below.
    estimate: bool = True
    mean_pct: float = Field(default=eq.STOCK_MEAN_PCT, ge=-50, le=100)
    sd_pct: float = Field(default=eq.STOCK_SD_PCT, ge=0, le=200)


class CompareDefaults(BaseModel):
    """The chart's Equity compare panel when it first opens on a chart (ES3a, ADR 0109)."""

    model_config = ConfigDict(extra="forbid")

    discount_pct: float = Field(default=eq.DISCOUNT_PCT, ge=0, le=50)
    lookback_months: int = Field(default=eq.OFFERING_MONTHS, ge=1, le=60)
    capital_rate_pct: float = Field(default=CAPITAL_RATE * 100, ge=0, lt=100)
    marginal_rate_pct: float = Field(default=TOP_RATE * 100, ge=0, lt=100)
    start: eq.PeriodStart = eq.PERIOD_START
    amount: float = Field(default=eq.COMPARE_AMOUNT, gt=0, le=1e12)
    unit: eq.CompareUnit = eq.COMPARE_UNIT
    net: bool = eq.COMPARE_NET


class SweepDefaults(BaseModel):
    """The panel's Sweep when it first opens (ES3c, ADR 0111)."""

    model_config = ConfigDict(extra="forbid")

    months_back: int = Field(default=eq.SWEEP_MONTHS_BACK, ge=12, le=240)
    step: float = Field(default=eq.SWEEP_STEP, gt=0, le=10_000, description="Trading days")
    holding_months: int = Field(default=HOLDING_MONTHS, ge=1, le=120)
    metric: SweepMetric = SWEEP_METRIC


class Equity(BaseModel):
    """Settings > Equity (DEF9, ADR 0137): a new Equity plan's and a chart's first Equity compare
    panel's defaults (``app.models.equity``), the assumed CPI of a new run and the display's
    choices; a run returns what it used and a plan already set keeps its own."""

    model_config = ConfigDict(extra="forbid")

    growth_pct: float = Field(default=eq.GROWTH_PCT, ge=-50, le=100)
    points: float = Field(default=DEFAULT_POINTS, ge=0, le=20)
    insurance: bool = eq.INSURANCE
    #: A new plan's, and the real portfolio's employer shares'.
    linkage: eq.Linkage = eq.LINKAGE
    index_symbol: Annotated[str, Field(min_length=1, max_length=20)] = eq.INDEX_SYMBOL
    start_years_back: int = Field(default=eq.START_YEARS_BACK, ge=0, le=25)
    start_month: int = Field(default=eq.START_MONTH, ge=1, le=12)
    espp: EsppDefaults = Field(default_factory=EsppDefaults)
    rsu: RsuDefaults = Field(default_factory=RsuDefaults)
    worlds: WorldsDefaults = Field(default_factory=WorldsDefaults)
    assumed_cpi_pct: float = Field(default=eq.ASSUMED_CPI_PCT, ge=0, le=10)
    #: A new Market plan adds the Equity tab's sales as deposits.
    add_to_market: bool = False
    compare: CompareDefaults = Field(default_factory=CompareDefaults)
    sweep: SweepDefaults = Field(default_factory=SweepDefaults)
    #: The Worlds' concentration line, %; null: off.
    concentration_pct: float | None = Field(default=eq.CONCENTRATION_PCT, ge=1, le=50)
    values: eq.Values = eq.VALUES
    open_view: eq.OpenView = eq.OPEN_VIEW


#: The log's levels Settings offers (``logging``'s names).
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Privacy(BaseModel):
    """Settings > Keys & privacy (DEF11, ADR 0141): the log level, applied at once; whether
    Claude may read the real portfolio (XY16); and the top bar's Hide amounts (QW5)."""

    model_config = ConfigDict(extra="forbid")

    #: None: ``LOG_LEVEL`` of ``.env``.
    log_level: LogLevel | None = None
    #: The real portfolio's read tools exist for the chat and the MCP server only while this is
    #: on (CLAUDE.md §10, XY16); off at first. No skill reads the ledger.
    portfolio_tools: bool = False
    #: The screen writes every amount of the user's as dots (ADR 0254). Display only: the API's
    #: answers, exports and messages to the phone keep the numbers.
    hide_amounts: bool = False


#: The horizons QB8 tests a feature on, in trading days (ADR 0155).
RankingHorizon = Literal[1, 2, 3, 5, 10, 15, 21, 42, 63]


class Quant(BaseModel):
    """Settings > Quant (QB1, ADR 0142): the residual's regression window and the half-life band
    where its s-score is defined (``app.analysis.beta``), read by the Sectors view's Residuals tab
    and DT11's s-score source; the s-score level the tab marks. QB2a (ADR 0143): the Portfolio
    tab's covariance and optimum (``app.analysis.optimal``). QB3 (ADR 0147): the tests on a
    family of strategies."""

    model_config = ConfigDict(extra="forbid")

    #: Daily returns in each regression (Avellaneda and Lee's 60).
    window: int = Field(default=60, ge=20, le=500)
    #: The half-life band, in bars, where the residual counts as mean-reverting.
    min_half_life: float = Field(default=2.0, ge=1, le=500)
    max_half_life: float = Field(default=30.0, ge=1, le=500)
    #: A candidate beyond this |s| (the classic 1.25).
    entry: float = Field(default=1.25, gt=0, le=10)
    #: QB2a (ADR 0143): the Sectors view's Portfolio tab. Daily returns in the covariance's
    #: window (a year); its estimator; EWMA's decay a day (RiskMetrics' 0.94).
    cov_window: int = Field(default=252, ge=60, le=1000)
    cov_estimator: Literal["sample", "ledoit_wolf", "ewma", "hybrid"] = "ledoit_wolf"
    ewma_lambda: float = Field(default=0.94, ge=0.5, le=0.999)
    #: The mean-variance optimum's lambda in max w'mu - lambda/2 w'Sigma w (no unit).
    risk_aversion: float = Field(default=3.0, ge=0.1, le=100)
    #: The mean the optimum and tangency read: Jorion's Bayes-Stein or the sample's.
    mean: Literal["bayes_stein", "sample"] = "bayes_stein"
    #: QB2b (ADR 0145): the constrained portfolios (``app.analysis.etf_lab``). Each weight's
    #: most, long-only (raised to 1/N); the L1 limit (1 long-only, 1.6 130/30); L2 and the
    #: turnover cost, each in the window's average variance.
    cap: float = Field(default=0.25, gt=0, le=1)
    l1_limit: float = Field(default=1.6, ge=1, le=5)
    l2: float = Field(default=1.0, ge=0, le=100)
    turnover_cost: float = Field(default=0.5, ge=0, le=100)
    #: QB3 (ADR 0147): the tests on a family (``app.backtest.evaluation``). The false discovery
    #: rate q and its method (Benjamini-Hochberg, or Benjamini-Yekutieli under any dependence);
    #: SPA's and StepM's alpha; the bootstrap's mean block in trading days (a month). Its draws
    #: and seed are Settings > Calculations'.
    fdr_q: float = Field(default=0.10, ge=0.001, le=0.5)
    fdr_method: Literal["bh", "by"] = "bh"
    family_alpha: float = Field(default=0.05, ge=0.001, le=0.5)
    family_block_days: int = Field(default=21, ge=1, le=252)
    #: QB4 (ADR 0148): the first year of the research universe's daily bars (2016: Alpaca's
    #: first, for the past members Yahoo no longer lists; the membership file starts there).
    research_from: int = Field(default=2016, ge=2016, le=2025)
    #: QB5 (ADR 0149): the relationships lab (``app.analysis.relations``, ``breaks``, ``factors``).
    #: The matrix's series (log returns, or QB1's residuals) and its window in days (N/T near 1
    #: with about 500 stocks); a break's rolling window, its range's coverage (one-sided) and the
    #: days its calibration looks back over; the most nodes the map shows; a stock's factor
    #: regression's days.
    relations_source: Literal["returns", "residuals"] = "returns"
    relations_window: int = Field(default=504, ge=126, le=1260)
    break_window: int = Field(default=63, ge=21, le=252)
    break_coverage: float = Field(default=0.95, ge=0.8, le=0.995)
    break_history: int = Field(default=756, ge=252, le=2520)
    map_nodes: int = Field(default=50, ge=10, le=200)
    factor_window: int = Field(default=504, ge=126, le=2520)
    #: QB8 (ADR 0155): the ranking across stocks (``app.analysis.ranking``). The horizons the
    #: features are tested on (trading days) and the board's; the stocks a day's rank-IC needs;
    #: the quantile groups; the cost a side without a measured spread (bps); the board's most
    #: candidates, the candidates its odds are computed for, and the correlation a candidate must
    #: stay under with each one taken; the regime sources' trend (days); the candidate's stop and
    #: target in its volatility over the horizon.
    ranking_horizons: list[RankingHorizon] = Field(
        default_factory=lambda: [1, 5, 10, 21], min_length=1, max_length=6
    )
    ranking_horizon: RankingHorizon = 10
    ic_min_stocks: int = Field(default=30, ge=10, le=500)
    ranking_quantiles: int = Field(default=5, ge=2, le=10)
    ranking_cost_bps: float = Field(default=10.0, ge=0, le=100)
    ranking_candidates: int = Field(default=10, ge=1, le=50)
    ranking_pool: int = Field(default=20, ge=1, le=100)
    ranking_max_rho: float = Field(default=0.7, ge=0.1, le=1)
    regime_days: int = Field(default=63, ge=5, le=252)
    plan_stop_sigma: float = Field(default=1.0, gt=0, le=5)
    plan_target_sigma: float = Field(default=1.5, gt=0, le=10)
    #: NT5 (ADR 0168): the event study (``app.analysis.event_research``). Its horizons in bars,
    #: the one Watch this opens with (NT4's 10), and the fewest counted occurrences a rate needs.
    #: Its block, FDR and draws are the family tests' above and Settings > Calculations'.
    event_horizons: list[Annotated[int, Field(ge=1, le=252)]] = Field(
        default_factory=lambda: [1, 5, 10, 21], min_length=1, max_length=6
    )
    event_horizon: int = Field(default=10, ge=1, le=252)
    event_minimum: int = Field(default=20, ge=2, le=1000)
    #: NT7 (ADR 0170): the research agent (``app.analysis.agent_search``). Its holdout (the last
    #: share of the set's days, never seen by the search; its own, so a backtest's holdout does
    #: not move it), the candidates a run tries, the finalists the holdout judges, the most a
    #: run proposes, its horizon, the nightly run (off by default; its set) and its Telegram
    #: message. Its FDR, level, block and minimum are the fields above.
    agent_holdout_pct: int = Field(default=30, ge=10, le=50)
    agent_budget: int = Field(default=1000, ge=50, le=10_000)
    agent_finalists: int = Field(default=20, ge=2, le=100)
    agent_proposals: int = Field(default=5, ge=1, le=20)
    agent_horizon: int = Field(default=10, ge=1, le=252)
    agent_nightly: bool = False
    agent_nightly_set: Literal["research", "universe"] = "research"
    agent_telegram: bool = True
    #: DEF13 (ADR 0188): the calculations' own defaults. Seasonality (``app.analysis.seasonality``):
    #: the fewest days a cell needs for its interval and test, the trading days after the turn
    #: of the month, and the Holm level a cell is marked under (its own, not ``family_alpha``).
    seasonality_min_n: int = Field(default=30, ge=10, le=200)
    seasonality_turn_days: int = Field(default=3, ge=1, le=5)
    seasonality_alpha: float = Field(default=0.05, ge=0.001, le=0.2)
    #: A break's fewest calibration rows (``breaks.MIN_N``); a factor regression's fewest days
    #: and the |t| from which a factor reads as significant (``factors``).
    break_min_rows: int = Field(default=126, ge=63, le=504)
    factor_min_days: int = Field(default=60, ge=30, le=504)
    factor_t: float = Field(default=2.0, ge=1, le=4)
    #: The research agent's most conditions a candidate and the pairs' share (%) of the budget past
    #: the singles (``agent_space``); the board's calibration bins (``ranking_board``).
    agent_max_atoms: int = Field(default=3, ge=1, le=4)
    agent_pair_share: int = Field(default=60, ge=0, le=100)
    board_bins: int = Field(default=10, ge=5, le=20)

    @model_validator(mode="after")
    def _ordered(self) -> Quant:
        if self.min_half_life > self.max_half_life:
            raise ValueError("min_half_life must not be above max_half_life")
        if self.ranking_horizon not in self.ranking_horizons:
            raise ValueError("ranking_horizon must be one of ranking_horizons")
        if len(set(self.ranking_horizons)) != len(self.ranking_horizons):
            raise ValueError("ranking_horizons must not repeat")
        if self.ranking_pool < self.ranking_candidates:
            raise ValueError("ranking_pool must not be under ranking_candidates")
        if self.event_horizon not in self.event_horizons:
            raise ValueError("event_horizon must be one of event_horizons")
        if len(set(self.event_horizons)) != len(self.event_horizons):
            raise ValueError("event_horizons must not repeat")
        if self.break_min_rows > self.break_history:
            raise ValueError("break_min_rows must not be above break_history")
        return self


AlertKind = Literal[
    "price", "indicator", "time", "bell", "move", "orb", "break", "plan", "drawing", "watcher",
    "follow_up",
]  # fmt: skip
ALERT_KINDS: tuple[AlertKind, ...] = get_args(AlertKind)


class Channels(BaseModel):
    """Where one kind of alert rings (NT1): the app's message, its sound and the browser's
    notification (each also needs General's own switch), and Telegram."""

    model_config = ConfigDict(extra="forbid")

    app: bool = True
    sound: bool = True
    browser: bool = True
    telegram: bool = True


class Notifications(BaseModel):
    """Telegram and where each kind of alert rings (NT1, ADR 0162). Times of day are Settings >
    Dates' time zone's."""

    model_config = ConfigDict(extra="forbid")

    #: Telegram on (it also needs the bot in ``.env``: ``scripts/telegram-setup``).
    telegram: bool = True
    #: Each kind's channels; a new alert's Telegram switch starts from its kind's.
    channels: dict[AlertKind, Channels] = Field(
        default_factory=lambda: {kind: Channels() for kind in ALERT_KINDS}
    )
    #: Quiet hours: no message from ``quiet_from`` to ``quiet_to``; what rings meanwhile waits and
    #: goes as one summary when they end (``quiet_drop``: it is dropped).
    quiet: bool = True
    quiet_from: str = Field(default="00:00", pattern=HHMM)
    quiet_to: str = Field(default="07:00", pattern=HHMM)
    quiet_drop: bool = False
    #: Telegram messages of alerts a day (from midnight); one summary message when reached.
    daily_cap: int = Field(default=50, ge=1, le=1000)
    #: An unsent message is marked stale after this many hours (quiet hours not counted).
    stale_hours: int = Field(default=6, ge=1, le=48)
    #: "Back up after a gap": ChartLab was not running (or the computer slept) this long.
    gap_message: bool = True
    gap_minutes: int = Field(default=30, ge=5, le=1440)
    #: A daily "alive" message at this time.
    alive: bool = True
    alive_at: str = Field(default="08:00", pattern=HHMM)
    #: Watchers (NT2, ADR 0165): the most watcher x symbol pairs (the research universe's nightly
    #: check is not counted); the false bars in a row a new watcher re-arms after; the time the
    #: research universe's nightly check starts (NYSE trading days, once the members have the
    #: newest close).
    watcher_cap: int = Field(default=1000, ge=10, le=10_000)
    watcher_rearm_bars: int = Field(default=3, ge=1, le=50)
    research_at: str = Field(default="06:00", pattern=HHMM)
    #: The live board (NT6, ADR 0169): its prices are sent every this many seconds, batched.
    board_price_s: int = Field(default=2, ge=1, le=30)
    #: Money amounts in messages (NT4's follow-ups are the first to carry one: a unit's profit).
    money: bool = True
    #: The follow-ups (NT4, ADR 0167): the default plan, check-ins, record and spread assumed.
    follow_up: FollowUpSettings = Field(default_factory=FollowUpSettings)
    #: The notification centre (UT4, ADR 0189): a message is kept this many days.
    inbox_days: int = Field(default=INBOX_DAYS, ge=1, le=365)


#: The portfolio's rules (RM4, ADR 0228): Risk's five warnings, the drift from the targets, the US
#: assets against $60,000 and the ledger's health.
GuardRule = Literal[
    "holding", "currency", "sector", "var_share", "top5", "drift", "us_assets", "health"
]
GUARD_RULES: tuple[GuardRule, ...] = get_args(GuardRule)


#: Holdings' columns (QW4, ADR 0253); the symbol always shows, and the account beside it when there
#: is more than one.
HoldingColumn = Literal[
    "units",
    "price",
    "day",
    "value",
    "weight",
    "gain",
    "gain_pct",
    "average_cost",
    "cost",
    "average_cost_ils",
    "cost_ils",
    "lots",
    "tax",
]


class HoldingSort(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: HoldingColumn | Literal["symbol", "account"]
    descending: bool


class HoldingsView(BaseModel):
    """How the portfolio's Holdings show: a table or a map (QW5); and, as a watchlist's view, the
    table's columns and sort (None: by account and symbol)."""

    model_config = ConfigDict(extra="forbid")

    columns: list[HoldingColumn] = Field(
        default_factory=lambda: list[HoldingColumn](
            ["units", "price", "day", "value", "weight", "gain", "gain_pct"]
        ),
        max_length=len(get_args(HoldingColumn)),
    )
    sort: HoldingSort | None = None
    view: Literal["table", "map"] = "table"


#: What the monthly report holds (DH8), in its order on paper.
ReportPart = Literal["summary", "chart", "worth", "goals", "holdings", "transactions"]


class PortfolioSettings(BaseModel):
    """Settings > Portfolio (XY14 and XY15, ADR 0194): the real portfolio's rebalancing plan and
    its risk warnings, and the capital gain's base, shown in Settings > Tax (RM0, ADR 0216) with
    ``Planner``'s rates and loss rules. The fee and the tax exemption are each account's own."""

    model_config = ConfigDict(extra="forbid")

    #: A trade below this many shekels, or whose fee is above this share of it, is not listed.
    min_trade_ils: float = Field(default=1000.0, ge=0, le=10_000_000)
    max_fee_pct: float = Field(default=1.0, gt=0, le=100)
    #: A sale's capital gain by the law (the CPI or the dollar as its index) or nominal.
    tax_base: Literal["law", "nominal"] = "law"
    #: The taxable income besides the portfolio of each year, for the surtax (RM1, TX5). A year
    #: with none takes the last one before it; before the first the surtax is not counted. 0 is a
    #: year with no other income. Next year's moves Now, or wait alone until its year starts.
    incomes_ils: dict[
        Annotated[int, Field(ge=FIRST_YEAR, le=2100)],
        Annotated[float, Field(ge=0, le=1_000_000_000)],
    ] = Field(default_factory=dict[int, float])
    #: The tax on interest from cash (RM11): dollars count as linked, to the dollar; shekels that
    #: are not linked (the 2025 annual-return guide, fields 21 to 23).
    interest_usd_tax_pct: float = Field(default=25.0, ge=0, le=100)
    interest_ils_tax_pct: float = Field(default=15.0, ge=0, le=100)
    #: A loss whose symbol was bought again near its sale (RM2): counted, counted and marked, or
    #: not counted; None: as ``Planner.losses`` has it (``bought_back.rule_of``).
    bought_back: Literal["count", "mark", "exclude"] | None = None
    #: The days before and after the sale: the user's caution, the law names none.
    bought_back_days: int = Field(default=7, ge=0, le=60)
    #: How the bank counts a sale of a year's last days, as the user was told by it (TX1): by the
    #: trade's day or by the settlement's. Dates and warnings only: no amount moves with it.
    bank_year: Literal["unknown", "trade", "settlement"] = "unknown"
    #: The year-end list leaves out a sale that saves less than this many shekels of tax.
    min_saving_ils: float = Field(default=100.0, ge=0, le=1_000_000)
    #: Now, or wait (TX3), and no amount anywhere else: the longest wait it shows, in days to the
    #: last one before the change; the yearly rate a put-off advance earns (None: the Bank of
    #: Israel's); and the CPI's yearly rise until a later sale (0: today's index).
    max_wait_days: int = Field(default=365, ge=1, le=365)
    wait_rate_pct: float | None = Field(default=None, ge=0, le=100)
    wait_inflation_pct: float = Field(default=0.0, ge=-20, le=100)
    #: The losses the half-year advance counts (RM3): by the Tax Authority's guidance those not
    #: used yet, of accounts with no tax withheld and of earlier years; ``lenient`` the ones of
    #: accounts with tax withheld too; ``strict`` the same half-year's only.
    advance_losses: Literal["guidance", "lenient", "strict"] = "guidance"
    #: Today reminds this many days before 31 January and 31 July; 0: it does not.
    advance_remind_days: int = Field(default=30, ge=0, le=90)
    #: The VaR's and ES's level, a day ahead (QB2's methods, Settings > Quant's window).
    var_level_pct: float = Field(default=95.0, ge=80, le=99.9)
    #: A warning above these (percent): one holding, one currency, one sector, one holding's
    #: share of the VaR, and the five largest holdings together.
    warn_holding_pct: float = Field(default=20.0, gt=0, le=100)
    warn_currency_pct: float = Field(default=70.0, gt=0, le=100)
    warn_sector_pct: float = Field(default=40.0, gt=0, le=100)
    warn_var_share_pct: float = Field(default=30.0, gt=0, le=100)
    warn_top5_pct: float = Field(default=60.0, gt=0, le=100)
    #: And, with targets, a group this many points of a percent from its own (RM4).
    warn_drift_pct: float = Field(default=5.0, gt=0, le=100)
    #: The rules that write to the notification centre when crossed, and speak again only once
    #: they were this many points below their threshold.
    guard_rules: list[GuardRule] = Field(
        default_factory=lambda: list[GuardRule](["holding", "us_assets", "health"])
    )
    guard_band_pct: float = Field(default=1.0, ge=0, le=20)
    #: A Telegram message too: that a rule was crossed, and nothing of the portfolio.
    guard_telegram: bool = False
    #: A balance or a price typed by hand is old after this many days.
    typed_days: int = Field(default=90, ge=1, le=3650)
    #: Today asks to look at a holding's thesis again this many months after it was written (RM9).
    thesis_months: int = Field(default=12, ge=1, le=120)
    #: A goal's monthly deposit (RM10) is the one that is enough in this share of the worlds, and
    #: its cautious odds take this yearly growth above prices when the past's was higher.
    goal_odds_pct: float = Field(default=80.0, ge=50, le=99)
    goal_real_pct: float = Field(default=3.0, ge=0, le=20)
    #: Holdings' columns and sort, chosen on the page itself.
    holdings: HoldingsView = Field(default_factory=HoldingsView)
    #: The monthly report's parts (DH8), ticked in its own dialog.
    report_parts: Annotated[list[ReportPart], AfterValidator(_once)] = Field(
        default_factory=lambda: list(get_args(ReportPart))
    )


class AppSettings(BaseModel):
    """The whole settings document: display settings and the user's own defaults."""

    model_config = ConfigDict(extra="forbid")

    general: General = Field(default_factory=General)
    appearance: Appearance = Field(default_factory=Appearance)
    chart: ChartPrefs = Field(default_factory=ChartPrefs)
    numbers: Numbers = Field(default_factory=Numbers)
    dates: Dates = Field(default_factory=Dates)
    currency: Currency = Field(default_factory=Currency)
    market_data: MarketData = Field(default_factory=MarketData)
    storage: Storage = Field(default_factory=Storage)
    calculations: Calculations = Field(default_factory=Calculations)
    backtests: Backtests = Field(default_factory=Backtests)
    day_trading: DayTrading = Field(default_factory=DayTrading)
    agents: Agents = Field(default_factory=Agents)
    claude: Claude = Field(default_factory=Claude)
    planner: Planner = Field(default_factory=Planner)
    equity: Equity = Field(default_factory=Equity)
    tools: Tools = Field(default_factory=Tools)
    privacy: Privacy = Field(default_factory=Privacy)
    quant: Quant = Field(default_factory=Quant)
    notifications: Notifications = Field(default_factory=Notifications)
    portfolio: PortfolioSettings = Field(default_factory=PortfolioSettings)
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
