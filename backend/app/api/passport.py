"""``/api/leaderboard/{profile}/passport`` and ``/api/trend-portfolio/passport`` - a row's
robustness passport (BT3, ADR 0261): the six tests of ``app.backtest.passport`` on the row's own
out-of-sample account, as a background job behind the leaderboards' gate (one runs at a time).

The result is kept with the row, and with every model saved from it. No day of the holdout is read:
the replays end where it starts, and the shuffled copies are made of the bars before it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import partial
from http import HTTPStatus
from typing import Annotated, cast

import numpy as np
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app.api.backtest import engine_settings
from app.api.deps import (
    get_bar_service,
    get_leaderboard,
    get_leaderboard_jobs,
    get_spread_profiles,
    get_strategies,
)
from app.api.ideas import why
from app.api.leaderboard import (
    BUSY,
    Job,
    Jobs,
    LeaderboardConfig,
    LeaderboardError,
    PassportRun,
    RowNotFoundError,
    RowOut,
    families,
    read_run,
    rows_of,
    run_listings,
    saved_models,
    shares_of,
    walk_of,
    write_run,
)
from app.api.strategies import HISTORY_LIMIT, SavedModel
from app.api.trend_portfolio import NAME, TrendConfig, load, points_in
from app.api.trend_portfolio import read_run as read_portfolio
from app.api.trend_portfolio import rows_of as portfolio_rows
from app.backtest import leaderboard as lb
from app.backtest import trend_portfolio as tp
from app.backtest.account import AgainstHolding, Role, against, curves_of, passes
from app.backtest.families import SIDE_DROPS, Family, Side
from app.backtest.passport import (
    SHUFFLES,
    Change,
    Passport,
    Plan,
    Replayed,
    doubled,
    passport,
    plan_of,
    runs_of,
)
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.research import BLOCK_DAYS, moved, numbers
from app.backtest.signals import IndicatorSource
from app.backtest.strategy import RulesStrategy
from app.backtest.trend_portfolio import Way
from app.data.bar_service import BarService
from app.data.resample import resample
from app.data.spread_profile import SpreadProfiles
from app.data.synthetic_shuffle import shuffled_together
from app.data.trading_calendar import calendar_for
from app.errors import RevisionConflictError
from app.indicators.catalog import get_spec
from app.models.bars import BarFrame, Interval
from app.models.calc import PASSPORT_KEEP_PCT, PassportKeepPct
from app.models.symbols import SymbolInfo
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["leaderboard"])
logger = logging.getLogger(__name__)

KEY = "passport"
_ANSWERS = {**BUSY, 404: {"description": "No such row (problem+json)"}}


class PassportRequest(BaseModel):
    keep_pct: PassportKeepPct = PASSPORT_KEEP_PCT


class RowPassportRequest(PassportRequest):
    family: str
    side: Side


class WayPassportRequest(PassportRequest):
    way: Way


type Replays = tuple[Callable[[Change], Replayed | None], Plan, float]


# --- A profile's row ------------------------------------------------------------------------------


def _shifted(
    family: Family, side: Side, values: list[float], axis: int, step: float, max_trades: int
) -> list[float]:
    """``values`` with the ``axis``'s number moved by ``step`` of it, inside its limits."""
    a = family.axes[axis]
    known = numbers(family.at(side, values), max_trades, ())
    limits = {path: (integer, low, high) for _, _, integer, low, high, path in known}
    integer, low, high = limits.get(a.path, (a.integer, None, None))
    return [moved(v, step, integer, low, high) if k == axis else v for k, v in enumerate(values)]


def row_replays(
    profile: ProfileId,
    row: RowOut,
    family: Family,
    document: Document,
    service: BarService,
    profiles: SpreadProfiles,
    stopped: Callable[[], bool],
) -> Replays:
    """The replays of a profile's row: its symbols on one account, each window's numbers as the
    run chose them."""
    prof = PROFILES[profile]
    config = LeaderboardConfig.model_validate(document["config"])
    listings, _ = run_listings(profile, document, service)
    interval = listings[0].source.interval
    settings = engine_settings(config.settings, prof, profiles)
    holdout = int(cast("int", document["holdout_ts"]))
    inside, outside = config.in_sample_years, config.out_of_sample_years
    first = min(int(x.frame.time[0]) for x in listings)
    chosen = {w.first: w.values for w in row.windows}
    spans = [(s, chosen.get(lb.day_of(s[1]))) for s in lb.windows(first, holdout, inside, outside)]
    begin = next(s[1] for s, values in spans if values is not None)
    points = list(family.points(row.side))
    at = partial(family.at, row.side)

    until = date.fromisoformat(str(document["until"]))
    copies = _Copies(profile, listings, begin, holdout, until, service)

    def replay(c: Change) -> Replayed | None:
        if stopped():
            raise lb.Stopped
        used = doubled(settings) if c.costs else settings
        on = listings if c.seed is None else copies.at(c.seed)
        if c.start:
            runs = lb.walk(
                points,
                on,
                prof,
                interval,
                used,
                holdout,
                inside,
                outside,
                key=lambda _: "",
                tick=stopped,
                later=c.start * outside,
            ).runs
        else:
            values = [v for _, v in spans]
            if c.axis is not None:
                cap = prof.default_max_trades
                values = [
                    None if v is None else _shifted(family, row.side, v, c.axis, c.step, cap)
                    for v in values
                ]
                if values == [v for _, v in spans]:
                    return None  # an integer too small to move, or already at its limit
            choices: list[tuple[tuple[int, int, int], RulesStrategy | None]] = []
            for (span, _), v in zip(spans, values, strict=True):
                try:
                    choices.append((span, None if v is None else at(v)))
                except ValueError:
                    return None  # the rules refuse this number
            runs = lb.replay(choices, on, prof, interval, used, c.late)
        curves = curves_of(shares_of(on, runs), used.capital, used.calc)
        if curves is None:
            return None
        account, held = curves
        return Replayed(
            against(account, held, used.capital), account.times, account.equity, held, account.idle
        )

    axes = [k for k, a in enumerate(family.axes) if a.moves(SIDE_DROPS.get(row.side))]
    return replay, plan_of(axes, _shuffles(family, listings, interval)), settings.capital


def _shuffles(family: Family, listings: list[lb.Listing], interval: Interval) -> list[Change] | str:
    if interval.is_intraday:
        return "The copies are of daily bars: not on 5-minute or hourly rules"
    if any(get_spec(i.id).with_peers is not None for i in family.strategy.indicators):
        return "Its indicator reads other symbols' bars, which the copies do not have"
    if len({calendar_for(x.info) for x in listings}) > 1:
        return "Its symbols trade on different days: no one order fits them all"
    return SHUFFLES


@dataclass(slots=True)
class _Copies:
    """The shuffled copies of ``listings``: the days from ``begin`` to the holdout in one new order
    for all of them, on the days they share."""

    profile: ProfileId
    listings: list[lb.Listing]
    begin: int
    holdout: int
    until: date
    service: BarService
    _days: tp.Assets | None = None

    def at(self, seed: int) -> list[lb.Listing]:
        if self._days is None:
            self._days = self._load()
        days, prof = self._days, PROFILES[self.profile]
        interval = self.listings[0].source.interval
        first = max(1, int(np.searchsorted(days.times, self.begin)))
        out: list[lb.Listing] = []
        frames = shuffled_together(days.frames, first, BLOCK_DAYS, seed)
        for info, f in zip(days.infos, frames, strict=True):
            bars, context = partial(resample, f), prof.context_for(interval)
            source = IndicatorSource(bars(interval), interval, bars, context, info)
            out.append(lb.Listing(info, source))
        return out

    def _load(self) -> tp.Assets:
        pairs: list[tuple[SymbolInfo, BarFrame]] = []
        for x in self.listings:
            f = self.service.get_bars(
                x.info.symbol, Interval.D1, until=self.until, limit=HISTORY_LIMIT
            ).frame
            pairs.append((x.info, f.take(f.time < self.holdout)))
        return tp.assets_of(pairs)


# --- The portfolio's row --------------------------------------------------------------------------


def way_replays(
    way: Way, document: Document, service: BarService, stopped: Callable[[], bool]
) -> Replays:
    """The replays of the portfolio's ``way``: axis 0 scales every trend time together, axis 1
    the days its volatility is read on."""
    config = TrendConfig.model_validate(document["config"])
    x, _ = load(document, service)
    menu = config.menu
    chosen = points_in(portfolio_rows(document)[way], len(x.starts), menu)
    before = tp.assets_of(
        [(i, f.take(f.time < x.assets.times[x.end])) for i, f in _pairs(x.assets)]
    )
    ready = x.ready[: x.end]

    def replay(c: Change) -> Replayed | None:
        if stopped():
            raise lb.Stopped
        used = doubled(x.settings) if c.costs else x.settings
        assets = before
        if c.seed is not None:
            frames = shuffled_together(before.frames, x.starts[0], BLOCK_DAYS, c.seed)
            assets = tp.assets_of(list(zip(before.infos, frames, strict=True)))
        tweak = tp.Tweak(
            times=1 + c.step if c.axis == 0 else 1,
            vol=1 + c.step if c.axis == 1 else 1,
            late=c.late,
            shift=c.start,
        )
        run = tp.walked(assets, way, chosen, menu, x.starts, x.end, used, tweak)
        held = tp.holding(assets, run, ready, used)
        account = tp.against_holding(run, held, used.capital)
        return Replayed(account, run.times, run.equity[:, 0], held, run.idle)

    return replay, plan_of([0, 1], SHUFFLES), x.settings.capital


def _pairs(a: tp.Assets) -> list[tuple[SymbolInfo, BarFrame]]:
    return list(zip(a.infos, a.frames, strict=True))


# --- The job --------------------------------------------------------------------------------------


def _start(
    jobs: Jobs,
    run: PassportRun,
    replays: Callable[[Callable[[], bool]], Replays],
    role: Role | None,
    fall_pct: int,
    keep_pct: int,
    save: Callable[[Passport], None],
) -> PassportRun:
    """The row's tests in the background; called inside ``jobs.idle()``."""

    def keeps_role(a: AgainstHolding) -> bool:
        return role is not None and passes(role, fall_pct, a)

    def body(job: Job) -> None:
        ended = run
        try:
            replay, plan, capital = replays(job.stop.is_set)
            job.total = runs_of(plan)

            def counted(c: Change) -> Replayed | None:
                out = replay(c)
                job.done += 1
                return out

            judge = None if role is None else keeps_role
            save(passport(counted, plan, judge, keep_pct, capital, date.today()))
            ended = run.model_copy(update={"status": "done"})
        except lb.Stopped:
            ended = run.model_copy(update={"status": "stopped"})
        except Exception as e:
            logger.exception("The passport of %s %s failed", run.board, run.row)
            ended = run.model_copy(update={"status": "failed", "error": why(e)})
        jobs.passport = ended.model_copy(update={"done": job.done, "total": job.total})

    jobs.passport = run
    jobs.start(KEY, body)
    return run


@router.post("/leaderboard/{profile}/passport", response_model=PassportRun, responses=_ANSWERS)
def start_row_passport(
    profile: ProfileId,
    body: RowPassportRequest,
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
) -> PassportRun:
    """Run the row's robustness tests; the passport is kept with the row and the models saved
    from it."""
    key = f"{body.family}:{body.side}"
    with jobs.idle():
        revision, document = read_run(store, profile)
        row = None if document is None else rows_of(document).get(key)
        family = next((f for f in families(store, profile) if f.id == body.family), None)
        if document is None or row is None or family is None:
            raise RowNotFoundError(f"No {body.family} ({body.side}) row in the last run")
        _worth(row.account)
        config = LeaderboardConfig.model_validate(document["config"])

        def save(done: Passport) -> None:
            rows = cast("dict[str, dict[str, object]]", document["rows"])
            rows[key]["passport"] = done.model_dump(mode="json")
            write_run(store, profile, revision, document)
            _on_models(strategies, profile, row, document, done)

        return _start(
            jobs,
            PassportRun(board=profile, row=key, status="running"),
            partial(row_replays, profile, row, family, document, service, profiles),
            config.role,
            config.risk_fall_pct,
            body.keep_pct,
            save,
        )


@router.post("/trend-portfolio/passport", response_model=PassportRun, responses=_ANSWERS)
def start_portfolio_passport(
    body: WayPassportRequest,
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    service: Annotated[BarService, Depends(get_bar_service)],
) -> PassportRun:
    """Run the robustness tests of one of the portfolio's rows; kept with it."""
    with jobs.idle():
        revision, document = read_portfolio(store)
        row = None if document is None else portfolio_rows(document).get(body.way)
        if document is None or row is None:
            raise RowNotFoundError(f"No {body.way} row in the last run")
        _worth(row.account)
        config = TrendConfig.model_validate(document["config"])

        def save(done: Passport) -> None:
            rows = cast("dict[str, dict[str, object]]", document["rows"])
            rows[body.way]["passport"] = done.model_dump(mode="json")
            store.put(NAME, revision, document)

        return _start(
            jobs,
            PassportRun(board=NAME, row=body.way, status="running"),
            partial(way_replays, body.way, document, service),
            config.role,
            config.risk_fall_pct,
            body.keep_pct,
            save,
        )


@router.post("/passport/stop", status_code=HTTPStatus.NO_CONTENT, response_class=Response)
def stop_passport(jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)]) -> None:
    jobs.stop(KEY)


def _worth(account: AgainstHolding | None) -> None:
    if account is None:
        raise LeaderboardError("This row has no account: run the board again first")
    if (account.strategy.sharpe or 0) <= 0:
        raise LeaderboardError("Its Sharpe out of sample is not above zero: nothing to keep")


def _on_models(
    strategies: DocumentStore, profile: ProfileId, row: RowOut, document: Document, done: Passport
) -> None:
    """The passport on the models saved from this row of this run."""
    for _, name in saved_models(strategies, profile):
        while True:  # its text edited meanwhile: read it again
            found = strategies.get(name)
            data = None if found is None else found[1].get("model")
            if found is None or data is None:
                break
            model = SavedModel.model_validate(data)
            if not _same_walk(model, row, document) or model.evidence is None:
                break
            evidence = model.evidence.model_copy(update={"passport": done})
            model = model.model_copy(update={"evidence": evidence})
            try:
                strategies.put(name, found[0], {**found[1], "model": model.model_dump(mode="json")})
                break
            except RevisionConflictError:
                continue


def _same_walk(model: SavedModel, row: RowOut, document: Document) -> bool:
    w, e = model.walk, model.evidence
    if w is None or e is None or (w.family, e.side) != (row.family, row.side):
        return False
    config = LeaderboardConfig.model_validate(w.config).model_dump(mode="json")
    now = LeaderboardConfig.model_validate(document["config"]).model_dump(mode="json")
    return (
        walk_of(config) == walk_of(now)
        and w.symbols == document.get("loaded")
        and str(model.data_until) == str(document["until"])
    )
