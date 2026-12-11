"""``POST /api/setup-history`` - the setup's own history (DT1, ADR 0122,
``app.analysis.setup_history``): every past firing of a setup played to the Trade plan drawing's
target, stop and horizon, gross and net of costs, against every eligible bar. A Run is a POST: it
adds its configuration to the symbol's count of configurations tried. A research tool, not advice.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Self, cast

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, TypeAdapter, model_validator

from app.analysis import session_clock as sc
from app.analysis import setup_history as sh
from app.analysis.volatility import unit_volatility
from app.api.deps import (
    LARGEST,
    get_bar_service,
    get_python_strategies,
    get_spread_profiles,
    get_strategies,
    get_trials,
)
from app.api.strategies import HISTORY_LIMIT, HistoryLimit, bar_times, signals_of, source_of
from app.api.trade_plan import MAX_HORIZON, InvalidPlanError, NotEnoughHistoryError
from app.backtest.market import close_times
from app.backtest.measured import TableSpread
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.backtest.strategy import PythonStrategy, Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.data.trading_calendar import hours_of
from app.errors import RevisionConflictError
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.calc import COST_PCT, SpreadMode
from app.models.layouts import DocumentName
from app.models.settings import HHMM, SetupHistorySettings
from app.models.symbols import SymbolInfo
from app.storage.documents import SCHEMA_VERSION, DocumentStore

router = APIRouter(tags=["setup-history"])

#: The firings listed one by one (the newest).
LISTED = 20
_STRATEGY: TypeAdapter[Strategy] = TypeAdapter(Strategy)


class SetupStrategy(BaseModel):
    source: Literal["saved", "python"] = Field(description="A saved strategy or a Python file")
    name: Annotated[str, Field(min_length=1, max_length=64)]


class SetupSpec(BaseModel):
    kind: Literal["orb", "level", "strategy"]
    minutes: int = Field(default=15, ge=1, le=390, description="The opening range's length")
    level: float | None = Field(default=None, gt=0, le=LARGEST, description="The level's price")
    strategy: SetupStrategy | None = None

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if self.kind == "level" and self.level is None:
            raise ValueError("a level setup needs its level")
        if self.kind == "strategy" and self.strategy is None:
            raise ValueError("a strategy setup needs its strategy")
        return self


class DrawnPlanRequest(BaseModel):
    """A Trade plan drawing on a symbol's bars: what DT1's History and DT11's Odds read."""

    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    interval: Interval = Interval.D1
    adjusted: bool = True
    time: int = Field(description="The drawing's entry anchor (UTC epoch seconds): the origin")
    entry: float = Field(gt=0, le=LARGEST)
    target: float = Field(gt=0, le=LARGEST)
    stop: float = Field(gt=0, le=LARGEST)
    h: int = Field(ge=1, le=MAX_HORIZON, description="Bars to hold at most")
    cursor: int | None = Field(default=None, description="Replay cursor (UTC s): no later bar")
    flat_by: str | None = Field(
        default=None,
        pattern=HHMM,
        description="Flat-by of the user's own on the exchange's clock (intraday; null: the close)",
    )
    history_limit: HistoryLimit = None


class SetupHistoryRequest(DrawnPlanRequest):
    setup: SetupSpec
    cost_pct: float = Field(default=COST_PCT, ge=0, le=5, description="Commission, %")
    slippage_bps: float = Field(default=0, ge=0, le=1000, description="Slippage, bps")
    spread: SpreadMode = Field(default="paid", description="The measured spread (intraday)")
    settings: SetupHistorySettings = Field(default_factory=SetupHistorySettings)
    exit_quantiles: tuple[float, float] = Field(
        default=(0.9, 0.5),
        description="The stop's quantile of the winners' MAE and the target's of every MFE (DT3)",
    )

    @model_validator(mode="after")
    def _quantiles(self) -> Self:
        if not all(0 < q < 1 for q in self.exit_quantiles):
            raise ValueError("exit_quantiles lie between 0 and 1")
        return self


class ExitLevels(BaseModel):
    """Stop and target distances read from the counted firings (DT3), in R of the drawing's risk:
    in-sample, on the same history the verdict reads."""

    stop_r: float | None = Field(description="The winners' MAE at its quantile (null: no winner)")
    target_r: float | None = Field(description="Every firing's MFE at its quantile")
    stop_quantile: float
    target_quantile: float
    winners: int
    firings: int


class SetupGroup(BaseModel):
    """One sample of firings (or of random bars): counts, R and the verdict's numbers."""

    n: int
    target: int
    stop: int = Field(description="Stop exits, the bars that touched both levels included")
    both: int
    neither: int
    mean_gross: float | None
    mean_net: float | None
    win_net: float | None = Field(description="Mean net R of the target exits")
    loss_net: float | None = Field(description="Mean net R of the stop exits")
    break_even: float | None = Field(description="p*: the hit rate that breaks even, net")
    hit: float | None = Field(description="Targets over the firings that hit a side")
    ci: list[float | None] = Field(description="Wilson interval of hit, widened (Sidak)")
    verdict: Literal["none", "costs", "above", "below", "unclear"]
    points: float | None = Field(description="100 (hit - break_even)")
    bridge_hit: float | None = Field(description="hit with each two-level bar split (bridge)")
    bridge_mean_net: float | None
    lift: float | None = Field(description="mean_net minus the random bar's")
    t: float | None = Field(description="lift over the standard error of mean_net")


class SetupCell(BaseModel):
    regime: Literal[-1, 0, 1] = Field(description="1 trend, 0 random, -1 reversion (G1)")
    high_vol: bool = Field(description="The volatility's percentile at the firing from 50")
    n: int
    summary: SetupGroup | None = Field(description="Null below the cell's minimum")


class SetupExcursion(BaseModel):
    group: Literal["all", "winners", "losers"]
    mae: list[float] = Field(description="MAE in R at each quantile (empty: no firing)")
    mfe: list[float]


Outcome = Literal["target", "stop", "both", "neither"]


class SetupFiring(BaseModel):
    time: str | int = Field(description="The firing bar, as in /api/bars")
    outcome: Outcome
    r_gross: float
    r_net: float


class SetupHistoryResponse(BaseModel):
    symbol: str
    interval: Interval
    side: Literal["long", "short"]
    h: int
    origin_time: str | int
    recent_from: str | int = Field(description="The first bar of the recent window")
    sigma: float = Field(description="The plan's per-bar volatility (Yang-Zhang, a month)")
    target_sigmas: float = Field(description="The target's distance in sigmas")
    stop_sigmas: float
    all: SetupGroup
    recent: SetupGroup
    baseline: SetupGroup = Field(description="Every eligible bar through the same exits and costs")
    baseline_recent: SetupGroup
    cells: list[SetupCell]
    quantiles: list[float]
    excursions: list[SetupExcursion]
    firings: list[SetupFiring] = Field(description="The newest counted firings, newest last")
    skipped: int = Field(description="Firings that could not enter (no volatility, too late)")
    open: int = Field(description="A firing still running at the origin (not counted)")
    trials: int = Field(description="Configurations tried on the symbol (this one included)")
    confidence: float = Field(description="The interval's confidence per test after Sidak")
    spread: Literal["charged", "not_charged", "off"]
    spread_note: str | None
    exit_levels: ExitLevels


def _num(x: float) -> float | None:
    return x if math.isfinite(x) else None


def _group(s: sh.Summary) -> SetupGroup:
    return SetupGroup(
        n=s.n,
        target=s.target,
        stop=s.stop,
        both=s.both,
        neither=s.neither,
        mean_gross=_num(s.mean_gross),
        mean_net=_num(s.mean_net),
        win_net=_num(s.win_net),
        loss_net=_num(s.loss_net),
        break_even=_num(s.break_even),
        hit=_num(s.hit),
        ci=[_num(s.ci[0]), _num(s.ci[1])],
        verdict=s.verdict,
        points=_num(s.points),
        bridge_hit=_num(s.bridge_hit),
        bridge_mean_net=_num(s.bridge_mean_net),
        lift=_num(s.lift),
        t=_num(s.t),
    )


def count_trial(store: DocumentStore, symbol: str, config: dict[str, Any]) -> int:
    """Add ``config`` to the configurations tried on ``symbol`` (each once); all of them so far.
    Kept beside B4's trials (``app.api.trials``), under its own name."""
    name = hashlib.sha1(f"setup-history|{symbol}".encode()).hexdigest()  # noqa: S324 - a key
    key = json.dumps(config, sort_keys=True)
    while True:  # another request saved meanwhile: read again
        found = store.get(name)
        revision, document = (0, {}) if found is None else found[:2]
        tried = cast("dict[str, Any]", document.get("configs") or {})
        if key in tried:
            return len(tried)
        configs = {**tried, key: 1}
        try:
            store.put(name, revision, {"schema_version": SCHEMA_VERSION, "configs": configs})
        except RevisionConflictError:
            continue
        return len(configs)


def _strategy(ref: SetupStrategy, interval: Interval, saved: DocumentStore) -> Strategy:
    if ref.source == "saved":
        found = saved.get(TypeAdapter(DocumentName).validate_python(ref.name))
        if found is None:
            raise InvalidPlanError(f"No strategy named {ref.name!r}")
        return _STRATEGY.validate_python(found[1]["strategy"])
    profile = next((p for p in PROFILES.values() if interval in p.decision_intervals), None)
    if profile is None:
        raise InvalidPlanError(f"no trader profile decides on {interval} bars")
    return PythonStrategy(profile=profile.id, module=ref.name)


def _configuration(body: SetupHistoryRequest, side: sh.Side, flat_by: str | None) -> dict[str, Any]:
    """What a Run tries: the setup's own fields, the exits as distances from the entry (in % to
    0.01, so the same drawing run again counts once) and the horizon."""
    setup = body.setup
    own = {
        "orb": {"minutes": setup.minutes},
        "level": {"level": setup.level},
        "strategy": {} if setup.strategy is None else setup.strategy.model_dump(),
    }[setup.kind]
    config: dict[str, Any] = {
        "kind": setup.kind,
        **own,
        "side": side,
        "target": round(100 * abs(math.log(body.target / body.entry)), 2),
        "stop": round(100 * abs(math.log(body.stop / body.entry)), 2),
        "h": body.h,
        "interval": body.interval.value,
    }
    if flat_by is not None:
        config["flat_by"] = flat_by  # DT2: only a time of the user's own is a new try
    return config


def _bars(
    body: DrawnPlanRequest,
    setup: SetupSpec | None,
    service: BarService,
    saved: DocumentStore,
    files: PythonStrategies,
) -> tuple[BarFrame, SymbolInfo, sh.Bools | None]:
    """The bars up to the replay cursor, and a strategy's entries on them: the strategy runs on
    its own decision bars (as the Strategy tab), its entries are marked on these by time, so every
    setup is played on the same bars against the same random bar."""
    result = service.get_bars(
        body.symbol, body.interval, adjusted=body.adjusted, limit=1_000_000_000
    )
    frame = result.frame
    if body.cursor is not None:
        frame = frame.take(frame.time <= body.cursor)
    ref = None if setup is None else setup.strategy
    if setup is None or setup.kind != "strategy" or ref is None:
        return frame, result.symbol, None
    strategy = _strategy(ref, body.interval, saved)
    until = None if body.cursor is None else datetime.fromtimestamp(body.cursor, UTC).date()
    limit = body.history_limit or HISTORY_LIMIT
    profile = PROFILES[strategy.profile]
    own, source = source_of(body.symbol, profile, body.interval, until, service, limit)
    signals = signals_of(strategy, source, files)
    entries = signals.long_entry if body.target > body.entry else signals.short_entry
    # shortcut: the strategy sees its newest ``limit`` bars only (about 2.5 years of 1m), so
    # older bars are in the baseline but cannot fire; mark them by time if it matters.
    return frame, result.symbol, np.isin(frame.time, own.frame.time[entries])


def strategy_entry(
    body: DrawnPlanRequest,
    setup: SetupSpec | None,
    service: BarService,
    saved: DocumentStore,
    files: PythonStrategies,
    origin_time: int,
) -> Callable[[BarFrame, BarFrame], bool] | None:
    """For DT12's what-if: whether the History form's strategy enters on the last bar of a
    (hypothetical) frame ending at the origin, rerun on its decision bars up to that bar, the last
    one moved by the same ratios as the frame's. None with no strategy, or when its decision bars
    do not end on the origin bar (its flag is then kept). Its context bars are not moved."""
    ref = None if setup is None else setup.strategy
    if setup is None or setup.kind != "strategy" or ref is None:
        return None
    strategy = _strategy(ref, body.interval, saved)
    until = None if body.cursor is None else datetime.fromtimestamp(body.cursor, UTC).date()
    profile = PROFILES[strategy.profile]
    limit = body.history_limit or HISTORY_LIMIT
    own, source = source_of(body.symbol, profile, body.interval, until, service, limit)
    n = int(np.searchsorted(own.frame.time, origin_time, side="right"))
    if n == 0 or int(own.frame.time[n - 1]) != origin_time:
        return None
    base = source.prefix(n)
    entries_of = "long_entry" if body.target > body.entry else "short_entry"

    def enters(moved: BarFrame, actual: BarFrame) -> bool:
        """``moved``'s last bar against ``actual``'s, as ratios on the strategy's own bar."""
        frame = base.frame
        columns = {
            k: np.concatenate(
                (getattr(frame, k)[:-1], [getattr(frame, k)[-1] * getattr(moved, k)[-1]
                                          / getattr(actual, k)[-1]])
            )
            for k in ("open", "high", "low", "close")
        }  # fmt: skip
        ratio = moved.close[-1] / actual.close[-1]  # the adjusted close moves with the close
        columns["adj_close"] = np.concatenate((frame.adj_close[:-1], [frame.adj_close[-1] * ratio]))
        out = base.prefix(n)  # its own, empty cache of the decision bars' outputs
        out.frame = replace(frame, **columns)
        return bool(getattr(signals_of(strategy, out, files), entries_of)[-1])

    return enters


@dataclass(frozen=True, slots=True)
class Drawn:
    """The drawing read on its bars up to the origin: the side, the per-bar volatility, the
    levels in sigmas, the setup's firings, each bar's session close (or flat-by) and last bar."""

    past: BarFrame
    info: SymbolInfo
    side: sh.Side
    sigma: FloatArray
    sigma0: float
    kt: float
    ks: float
    fired: sh.Bools | None  # None: no setup
    closes: sh.Ints | None
    last: sh.Ints | None
    flat_by: str | None
    #: The s-score against the market and the sector ETF on bars ending at the origin (DT11's
    #: sixth source, QB1); None: not a US stock with a sector ETF, or their bars are not here.
    residual: Callable[[BarFrame], FloatArray] | None = None
    #: The origin is the last closed bar now (a forming bar after it is not closed): the
    #: journal's rule for DT11's p (DT16, DT-D4), which the Odds tab reports.
    last_closed: bool = False


def drawn(
    body: DrawnPlanRequest,
    setup: SetupSpec | None,
    service: BarService,
    saved: DocumentStore,
    files: PythonStrategies,
) -> Drawn:
    """The drawing's levels and its setup's firings up to its entry bar (the origin); long when
    the target is above the entry."""
    if not (min(body.target, body.stop) < body.entry < max(body.target, body.stop)):
        raise InvalidPlanError("the entry must lie between the target and the stop")
    if setup is not None and setup.kind == "orb" and not body.interval.is_intraday:
        raise InvalidPlanError("an opening-range breakout needs intraday bars")
    side: sh.Side = "long" if body.target > body.entry else "short"
    if body.cursor is not None and body.time > body.cursor:
        raise InvalidPlanError("the entry is after the replay cursor: step the replay to it")
    frame, info, fired_all = _bars(body, setup, service, saved, files)
    origin = int((frame.time <= body.time).sum()) - 1
    if origin < 1:
        raise NotEnoughHistoryError(f"{body.symbol}: no history before the entry")
    past = frame.take(slice(0, origin + 1))
    if past.session is not None and not sc.supported(info):  # DT16, DT-D8: as the clock
        raise InvalidPlanError(
            f"{body.symbol}: on intraday bars the history reads the NYSE's sessions or a coin's "
            "UTC days, not this exchange's: use daily bars"
        )
    sigma = unit_volatility(past)
    sigma0 = float(sigma[-1])
    if not math.isfinite(sigma0) or sigma0 <= 0:
        raise NotEnoughHistoryError(
            f"{body.symbol}: no volatility at the entry yet: it needs about a month of bars"
            " before the entry (backfill this interval)"
        )
    kt = abs(math.log(body.target / body.entry)) / sigma0
    ks = abs(math.log(body.stop / body.entry)) / sigma0
    if fired_all is not None:
        fired = fired_all[: origin + 1]
    elif setup is None:
        fired = None
    elif setup.kind == "orb":
        fired = sh.orb_firings(past, setup.minutes, side)
    else:  # a level (the request's validator holds it)
        fired = sh.level_firings(past, cast("float", setup.level), side)
    closes = last = None
    # DT2: my flat-by on the calendars it models (intraday only), else the close as before.
    flat_by = body.flat_by if past.session is not None else None
    if past.session is not None:
        _, opens, ends = hours_of(info)
        closes = sh.session_closes(past, opens, ends)
        if flat_by is not None:
            closes, last = flat_last(past, info, flat_by)
            _flat_after_open(past, opens, closes, flat_by)
    tail = frame.time[origin : origin + 2]
    shut = tail[close_times(tail, body.interval, info) <= datetime.now(UTC).timestamp()]
    last_closed = len(shut) > 0 and int(shut[-1]) == int(past.time[-1])
    return Drawn(
        past, info, side, sigma, sigma0, kt, ks, fired, closes, last, flat_by,
        last_closed=last_closed,
    )  # fmt: skip


def _flat_after_open(past: BarFrame, opens: sh.Ints, flats: sh.Ints, flat_by: str) -> None:
    """Refuse a flat-by at or before the entry session's open: every firing would close before it
    enters (DT17, A11; the Plan tab refuses it too)."""
    day = int(sc.session_index(past.time[-1:], opens)[0])
    if flats[-1] <= opens[day]:
        raise InvalidPlanError(
            f"flat-by {flat_by} is not after the session's open: set Settings > Session clock's "
            "Flat by later, or to the close"
        )


def flat_last(frame: BarFrame, info: SymbolInfo, flat_by: str) -> tuple[sh.Ints, sh.Ints]:
    """DT2: each intraday bar's session flat-by (UTC s) and the last bar of its session that ends
    by it (``session_clock.last_inside``)."""
    opens, ends, flats = sc.hours(info, flat_by)
    day = sc.session_index(frame.time, opens)
    bar_end = sc.bar_ends(frame.time, sc.step_of(frame.time), ends, day)
    session = cast("sh.Ints", frame.session)
    return flats[day], sc.last_inside(session, bar_end, flats[day])


@router.post("/setup-history", response_model=SetupHistoryResponse)
def post_setup_history(
    body: SetupHistoryRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    saved: Annotated[DocumentStore, Depends(get_strategies)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
) -> SetupHistoryResponse:
    """The setup's firings up to the drawing's entry bar (the origin), each entered at the next
    open and played to the drawing's target and stop (in sigmas of its own bar) or its horizon
    (intraday: the session's close at the latest); long when the target is above the entry."""
    d = drawn(body, body.setup, service, saved, files)
    past, info, side, sigma, sigma0 = d.past, d.info, d.side, d.sigma, d.sigma0
    kt, ks, closes, last, flat_by = d.kt, d.ks, d.closes, d.last, d.flat_by
    fired = cast("sh.Bools", d.fired)
    origin = len(past) - 1
    costs, spread, note = _costs(body, profiles, info, past)
    m = count_trial(trials, info.symbol, _configuration(body, side, flat_by))
    cfg = body.settings
    days = cfg.recent_days_intraday if body.interval.is_intraday else cfg.recent_days_daily
    recent_from = int(past.time[-1]) - days * 86_400
    result = sh.history(
        past,
        sigma,
        fired,
        kt,
        ks,
        body.h,
        side,
        costs,
        sh.sidak_z(cfg.confidence, m),
        recent_from,
        CATALOG["regime"].run(past)["regime"],
        CATALOG["hv_percentile"].run(past)["rank"],
        cfg.min_cell,
        closes,
        last,
    )

    first_recent = min(int(np.searchsorted(past.time, recent_from)), origin)
    shown = result.firings.take(
        np.arange(max(0, len(result.firings.bar) - LISTED), len(result.firings.bar))
    )
    times = bar_times(past.time[shown.bar], body.interval)
    outcome: dict[int, Outcome] = {
        sh.TARGET: "target",
        sh.STOP: "stop",
        sh.BOTH: "both",
        sh.NEITHER: "neither",
    }
    return SetupHistoryResponse(
        symbol=info.symbol,
        interval=body.interval,
        side=side,
        h=body.h,
        origin_time=bar_times(past.time[-1:], body.interval)[0],
        recent_from=bar_times(past.time[first_recent : first_recent + 1], body.interval)[0],
        sigma=sigma0,
        target_sigmas=kt,
        stop_sigmas=ks,
        all=_group(result.all),
        recent=_group(result.recent),
        baseline=_group(result.baseline),
        baseline_recent=_group(result.baseline_recent),
        cells=[
            SetupCell(
                regime=cast("Literal[-1, 0, 1]", c.regime),
                high_vol=c.high_vol,
                n=c.n,
                summary=None if c.summary is None else _group(c.summary),
            )
            for c in result.cells
        ],
        quantiles=list(sh.QUANTILES),
        excursions=[
            SetupExcursion(
                group=cast("Literal['all', 'winners', 'losers']", g), mae=list(a), mfe=list(b)
            )
            for g, (a, b) in result.excursions.items()
        ],
        firings=[
            SetupFiring(
                time=t,
                outcome=outcome[int(code)],
                r_gross=float(g),
                r_net=float(n),
            )
            for t, code, g, n in zip(times, shown.code, shown.r_gross, shown.r_net, strict=True)
        ],
        skipped=result.skipped,
        open=result.open,
        trials=m,
        confidence=cfg.confidence ** (1 / m),
        spread=spread,
        spread_note=note,
        exit_levels=_exit_levels(result.firings, body.exit_quantiles),
    )


def _exit_levels(firings: sh.Played, quantiles: tuple[float, float]) -> ExitLevels:
    winners = firings.code == sh.TARGET
    q_stop, q_target = quantiles

    def at(x: np.ndarray, q: float) -> float | None:
        return float(np.quantile(x, q)) if len(x) else None

    return ExitLevels(
        stop_r=at(firings.mae[winners], q_stop),
        target_r=at(firings.mfe_held, q_target),
        stop_quantile=q_stop,
        target_quantile=q_target,
        winners=int(winners.sum()),
        firings=len(firings.code),
    )


def _costs(
    body: SetupHistoryRequest, profiles: SpreadProfiles, info: SymbolInfo, past: BarFrame
) -> tuple[sh.Costs, Literal["charged", "not_charged", "off"], str | None]:
    """The engine's costs, and half the measured spread at each bar's open and close."""
    base = sh.Costs(commission=body.cost_pct / 100, slippage=body.slippage_bps / 10_000)
    if body.spread == "off":
        return base, "off", None
    if not body.interval.is_intraday:
        return base, "not_charged", "daily bars pay no spread (their fills are the auctions)"
    halves = TableSpread(profiles, body.spread).halves(info, past.time)
    if halves is None:
        return base, "not_charged", "the symbol's spread table is not ready (it is being sampled)"
    return (
        sh.Costs(base.commission, base.slippage, halves[0], halves[1]),
        "charged",
        None,
    )
