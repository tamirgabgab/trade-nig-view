"""The follow-up's models (NT4, ADR 0167): an alert's plan, Settings' defaults and a shadow trade
as stored and served (``app.analysis.follow_up`` has the arithmetic)."""

from __future__ import annotations

import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.follow_up import DELAY, Code
from app.backtest.strategy import Level
from app.models.bars import Interval

Exit = Literal["none", "rule_false", "expression"]
TradeState = Literal["waiting", "open", "closed"]


class FollowUpPlan(BaseModel):
    """What a firing's shadow trade does: its side, horizon, optional stop and target, the exit
    condition and the benchmark (null: the market's default)."""

    model_config = ConfigDict(extra="forbid")

    on: bool = Field(default=True, description="A shadow trade per firing")
    side: Literal["long", "short"] = "long"
    horizon: int = Field(default=10, ge=1, le=1000, description="Bars, or sessions with by_days")
    by_days: bool = Field(default=False, description="The horizon counts sessions, not bars")
    stop: Level | None = None
    target: Level | None = None
    exit: Exit = Field(default="none", description="A rows watcher's exit condition")
    exit_expr: str | None = Field(default=None, max_length=500, description="exit: expression")
    benchmark: str | None = Field(default=None, min_length=1, max_length=20)

    @model_validator(mode="after")
    def _exit(self) -> Self:
        if (self.exit == "expression") != bool(self.exit_expr and self.exit_expr.strip()):
            raise ValueError("exit_expr: an exit expression goes with exit = expression only")
        return self


class FollowUpSettings(BaseModel):
    """Settings > Notifications' follow-ups (NT4): the default plan, the check-ins, the record's
    minimum, the spread assumed where none is measured, the market benchmarks and how long closed
    trades are kept (0: forever)."""

    model_config = ConfigDict(extra="forbid")

    plan: FollowUpPlan = Field(default_factory=FollowUpPlan)
    check_ins: list[str] = Field(
        default_factory=lambda: ["1h", "1d", "1w"],
        max_length=6,
        description="Delays after the firing in trading time (m, h, d, w); the exit always",
    )
    minimum: int = Field(default=20, ge=2, le=1000, description="The record's fewest trades")
    spread_us_pct: float = Field(default=0.02, ge=0, le=5, description="Half a spread a side, %")
    spread_tase_pct: float = Field(default=0.10, ge=0, le=5)
    spread_coin_pct: float = Field(default=0.05, ge=0, le=5)
    benchmark_us: str = Field(default="SPY", min_length=1, max_length=20)
    benchmark_tase: str = Field(default="^TA125.TA", min_length=1, max_length=20)
    benchmark_coin: str = Field(default="BTC-USD", min_length=1, max_length=20)
    keep_days: int = Field(default=0, ge=0, le=36_500, description="Closed trades; 0: forever")

    @model_validator(mode="after")
    def _delays(self) -> Self:
        for delay in self.check_ins:
            if re.match(DELAY, delay) is None:
                raise ValueError(f"check_ins: {delay!r} is a count and m, h, d or w (e.g. 1h)")
        if len(set(self.check_ins)) != len(self.check_ins):
            raise ValueError("check_ins must not repeat")
        return self


class CheckIn(BaseModel):
    delay: str
    due: float | None = Field(description="When it falls (UTC s; null: past the calendar)")
    sent: bool = False


class ShadowTrade(BaseModel):
    """One firing's paper trade (``app.analysis.follow_up``): frozen inputs, then its state as
    the bars after it arrive. Prices are of one unit in the symbol's currency, in the bars' units
    now (``split`` > 1 after a split: the stored entry times it)."""

    id: str
    alert_id: str
    title: str = Field(description="The alert's name")
    symbol: str
    kind: Literal["watcher", "price", "indicator"]
    interval: Interval
    extended: bool = Field(default=False, description="The watcher's extended-hours bars")
    research: bool = Field(default=False, description="The research universe's nightly check")
    plan: FollowUpPlan
    side: Literal["long", "short"]
    benchmark: str
    fired_at: float = Field(description="When it fired (UTC s)")
    fired_bar: int | None = Field(default=None, description="The firing bar's time; null: price")
    fired_price: float | None = None
    seq: int = Field(description="The firing's seq in the alerts' log")
    state: TradeState = "waiting"
    entry_time: int | None = Field(default=None, description="The entry bar's time (UTC s)")
    entry_at: float | None = Field(default=None, description="The entry's instant (UTC s)")
    entry: float | None = Field(default=None, description="The fill, in the bars' units then")
    entry_open: float | None = Field(default=None, description="Its bar's open then (splits)")
    split: float = Field(default=1.0, description="The bars' units now over the entry's")
    target_x: float | None = Field(default=None, description="Oriented log ratio (null: none)")
    stop_x: float | None = None
    target_price: float | None = None
    stop_price: float | None = None
    commission: float = 0.0
    slippage: float = 0.0
    spread: Literal["measured", "assumed"] = "assumed"
    spread_pct: float = Field(default=0.0, description="The half spread assumed a side, %")
    code: Code | None = None
    both: bool = False
    exit_time: int | None = Field(default=None, description="The exit bar's time (UTC s)")
    exit_price: float | None = Field(default=None, description="Open: the last close")
    last_time: int | None = Field(default=None, description="The last bar read (UTC s)")
    gross: float | None = None
    net: float | None = None
    r_gross: float | None = None
    r_net: float | None = None
    best: float | None = None
    worst: float | None = None
    dividend: float = Field(default=0.0, description="Dividends held, a unit")
    bench_return: float | None = Field(default=None, description="The benchmark's, same time")
    hold: float | None = Field(default=None, description="Buy-and-hold over the window, net")
    signal_time: int | None = Field(default=None, description="The exit condition's bar")
    fired_while_open: int = Field(default=0, description="Firings it took no trade for")
    check_ins: list[CheckIn] = Field(default_factory=list[CheckIn])
    note: str | None = Field(default=None, description="Why it is not played now, if so")
    decision_id: str | None = Field(default=None, description="'I took it': its decision")
    closed_at: float | None = None


class Bounds(BaseModel):
    low: float
    high: float


class ResearchLink(BaseModel):
    """The study a watcher came from (NT5's Watch this): its mean net return's interval at the
    plan's horizon, which the watcher's live record is compared with."""

    model_config = ConfigDict(extra="forbid")

    study: str = Field(min_length=1, max_length=200, description="The study in words")
    horizon: int = Field(ge=1, le=1000, description="Bars, as the plan's")
    side: Literal["long", "short"] = "long"
    n: int = Field(ge=0, description="The study's counted occurrences")
    mean_net: float
    low: float
    high: float


class ResearchComparison(ResearchLink):
    """The record against its study: ``decayed`` when the record has its minimum and its
    interval of the mean does not overlap the study's ("the edge may have decayed")."""

    decayed: bool = False


class FollowUpRecord(BaseModel):
    """A watcher's (or alert's) record on its closed trades (``follow_up.record``): every rate
    null under Settings' minimum ("too few")."""

    alert_id: str
    title: str
    kind: Literal["watcher", "price", "indicator"]
    n: int = Field(description="Closed trades")
    live: int = Field(description="Waiting and open trades")
    fired_while_open: int = Field(description="Firings no trade was taken for")
    too_few: bool
    minimum: int
    mean_net: float | None = None
    mean_ci: Bounds | None = Field(default=None, description="Bootstrap interval of the mean")
    win_rate: float | None = None
    win_ci: Bounds | None = Field(default=None, description="Wilson interval")
    mean_r: float | None = None
    r_ci: Bounds | None = None
    hit_rate: float | None = Field(default=None, description="Target first (stop and target)")
    hit_ci: Bounds | None = None
    hold: float | None = Field(default=None, description="Buy-and-hold, same windows, mean net")
    random: float | None = Field(default=None, description="DT1's random bar, mean net")
    random_n: int = 0
    research: ResearchComparison | None = Field(
        default=None, description="Against the study it came from (NT5's Watch this)"
    )


class FollowUps(BaseModel):
    """``GET /api/follow-ups``: the trades, newest first, and each alert's record."""

    trades: list[ShadowTrade]
    records: list[FollowUpRecord]
