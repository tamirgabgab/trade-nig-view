"""The first research's models (NT5, ADR 0168): what a study asks ("what happened after X?" on a
set of symbols) and what it answers (``app.analysis.event_research`` has the arithmetic)."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.data.alerts import readable
from app.models.bars import Interval
from app.models.follow_ups import Bounds
from app.models.screens import ScreenFilters

StudyInterval = Literal["1D", "1h", "5m"]
SetKind = Literal["symbols", "watchlist", "universe", "research"]
EventKind = Literal["earnings", "dividend", "holiday", "early_close", "boi_rate"]
#: Kinds published in advance: a window may start before them (the user's answer, 2026-12-14).
AHEAD_KINDS: frozenset[str] = frozenset({"holiday", "early_close", "boi_rate"})
Side = Literal["long", "short"]
MAX_VALUES = 10
MAX_SAVED = 50
MAX_HORIZON = 252


class StudySet(BaseModel):
    """The symbols: some by name (one, a list, a group of ETFs), a watchlist, the trading
    universe or QB4's research universe (daily bars only, its members point in time)."""

    model_config = ConfigDict(extra="forbid")

    kind: SetKind
    symbols: list[str] = Field(default_factory=list[str], max_length=200)
    watchlist: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def _named(self) -> Self:
        if self.kind == "symbols" and not self.symbols:
            raise ValueError("set: name at least one symbol")
        if self.kind == "watchlist" and not self.watchlist:
            raise ValueError("set: name the watchlist")
        return self


class TimeWindow(BaseModel):
    """Bars whose start falls on one of these weekdays (ISO, Monday 1), months or hours (the
    exchange's time, intraday only); an empty list allows any."""

    model_config = ConfigDict(extra="forbid")

    weekdays: list[int] = Field(default_factory=list[int], max_length=7)
    months: list[int] = Field(default_factory=list[int], max_length=12)
    hours: list[int] = Field(default_factory=list[int], max_length=24)

    @model_validator(mode="after")
    def _ranges(self) -> Self:
        for name, values, low, high in (
            ("weekdays", self.weekdays, 1, 7),
            ("months", self.months, 1, 12),
            ("hours", self.hours, 0, 23),
        ):
            if any(not low <= v <= high for v in values):
                raise ValueError(f"window.{name}: from {low} to {high}")
        return self

    @property
    def empty(self) -> bool:
        return not (self.weekdays or self.months or self.hours)


class AroundEvent(BaseModel):
    """The bars ``start`` to ``end`` (trading bars, inclusive) from a calendar event's bar 0: the
    first bar that closes after the event was known (``app.analysis.event_research``)."""

    model_config = ConfigDict(extra="forbid")

    kind: EventKind
    start: int = Field(default=0, ge=-20, le=20)
    end: int = Field(default=0, ge=-20, le=20)

    @model_validator(mode="after")
    def _known(self) -> Self:
        if self.start > self.end:
            raise ValueError("around: start must not be after end")
        if self.start < 0 and self.kind not in AHEAD_KINDS:
            raise ValueError(
                f"around: a {self.kind.replace('_', ' ')} is known only once it happens: "
                "start at 0 or later"
            )
        return self


class Sweep(BaseModel):
    """Variants: the number on the right of one row of the filters, each value a variant."""

    model_config = ConfigDict(extra="forbid")

    group: int = Field(ge=0)
    row: int = Field(ge=0)
    values: list[float] = Field(min_length=2, max_length=MAX_VALUES)


class EventStudyRequest(BaseModel):
    """``POST /api/research/events``: "what happened after X?" (X: the filters, a time window and
    a window around an event, all of them together)."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="Event study", min_length=1, max_length=200, description="In words")
    set: StudySet
    interval: StudyInterval = "1D"
    filters: ScreenFilters = Field(default_factory=ScreenFilters)
    window: TimeWindow = Field(default_factory=TimeWindow)
    around: AroundEvent | None = None
    side: Side = "long"
    horizons: list[int] | None = Field(
        default=None, min_length=1, max_length=6, description="Bars; null: Settings > Quant's"
    )
    sweep: Sweep | None = None
    regime: bool = Field(default=True, description="Split by G1's regime at each occurrence")

    @model_validator(mode="after")
    def _asks(self) -> Self:
        if not self.filters.groups and self.window.empty and self.around is None:
            raise ValueError("ask something: a condition, a time window or an event")
        if self.set.kind == "research" and self.interval != "1D":
            raise ValueError("the research universe has daily bars only: use 1D")
        if self.window.hours and self.interval == "1D":
            raise ValueError("window.hours: a time of day needs 1h or 5m bars")
        if self.horizons is not None and any(not 1 <= h <= MAX_HORIZON for h in self.horizons):
            raise ValueError("horizons: from 1 to 252 bars")
        if self.horizons is not None and len(set(self.horizons)) != len(self.horizons):
            raise ValueError("horizons must not repeat")
        rows = [row for group in self.filters.groups for row in group.rows]
        if any(side.field == "age_days" for row in rows for side in row.sides):
            raise ValueError(
                "filters: Age (days) is the run's, not the past bar's: a study cannot read it"
            )
        if self.set.kind == "research" and any(i.interval for i in self.filters.indicators):
            raise ValueError("the research universe's indicators are on its daily bars")
        if self.filters.groups:
            readable(self.filters, self.bar_interval)  # what a watcher reads (NT2)
        if self.sweep is not None:
            try:
                row = self.filters.groups[self.sweep.group].rows[self.sweep.row]
            except IndexError:
                raise ValueError("sweep: no such row") from None
            if row.right is None or row.right.value is None:
                raise ValueError("sweep: the row's right side must be a number")
            if row.until is not None and not all(row.band(v) for v in self.sweep.values):
                raise ValueError(
                    f"sweep: every value must leave a band before the row's until ({row.until:g})"
                )
        return self

    @property
    def bar_interval(self) -> Interval:
        return Interval(self.interval)


class GroupStats(BaseModel):
    label: str
    n: int
    mean_net: float | None = None
    hit_rate: float | None = None


class HorizonStats(BaseModel):
    """One horizon's answer on the counted occurrences (episodes); every rate null under
    Settings' minimum ("too few")."""

    horizon: int
    n: int = Field(description="Counted occurrences (episodes)")
    too_few: bool
    mean_net: float | None = None
    mean_gross: float | None = None
    median_net: float | None = None
    quantiles: list[float] = Field(default_factory=list[float], description="5, 25, 50, 75, 95 %")
    hit_rate: float | None = Field(default=None, description="Net > 0")
    hit_ci: Bounds | None = Field(default=None, description="Wilson")
    mean_ci: Bounds | None = Field(default=None, description="Block bootstrap over dates")
    mfe: float | None = Field(default=None, description="Mean best gross along the way")
    mae: float | None = Field(default=None, description="Mean worst gross along the way")
    baseline_n: int = 0
    baseline_mean: float | None = None
    baseline_hit: float | None = None
    edge: float | None = Field(
        default=None, description="Mean of each occurrence's net less its symbol's baseline"
    )
    edge_ci: Bounds | None = None
    dates: int = Field(default=0, description="Distinct dates (clusters)")
    p: float | None = Field(default=None, description="Block bootstrap, two-sided")
    q: float | None = Field(default=None, description="FDR over the run's family")
    significant: bool = False
    nw_t: float | None = Field(default=None, description="Newey-West on every occurrence")
    nw_p: float | None = None
    nw_n: int = 0
    random_mean: float | None = Field(default=None, description="Matched random times")
    random_band: Bounds | None = Field(default=None, description="Their 5 to 95 %")
    random_percentile: float | None = None
    years: list[GroupStats] = Field(default_factory=list[GroupStats])
    regimes: list[GroupStats] = Field(default_factory=list[GroupStats])


class SymbolHorizon(BaseModel):
    n: int
    mean_net: float | None = None
    hit_rate: float | None = None
    p: float | None = None
    q: float | None = None


class SymbolStats(BaseModel):
    symbol: str
    horizons: list[SymbolHorizon]


class EventPathPoint(BaseModel):
    bar: int = Field(description="Bars after the occurrence (1: the entry bar's close)")
    mean: float | None = None
    low: float | None = Field(default=None, description="10 %")
    high: float | None = Field(default=None, description="90 %")
    baseline: float | None = None


class Variant(BaseModel):
    value: float | None = Field(description="The swept number (null: no sweep)")
    horizons: list[HorizonStats]
    symbols: list[SymbolStats]
    path: list[EventPathPoint]


class Occurrence(BaseModel):
    symbol: str
    time: int = Field(description="The occurrence bar's time (UTC s)")
    variant: int
    entry: float = Field(description="The next bar's open")
    nets: list[float | None] = Field(description="One per horizon; null: its window is open")
    counted: list[bool] = Field(description="Counted (an episode) at each horizon")
    mfe: float | None = None
    mae: float | None = None
