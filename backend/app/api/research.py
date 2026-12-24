"""``/api/research`` - research in depth on a backtest (P4 C2, ADR 0041).

One request runs the strategy many times: at other costs, with each number of its rules moved, on
the other symbols of the watchlist open in the app (cached bars only), and on shuffled copies of
the symbol (the luck check); and splits the run itself by year and by the market regime. The
answer has a summary from a fixed template. Claude may explain it in words (``/research/explain``),
and a research is saved in a list of its own.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field, field_validator

from app.api import trials as tr
from app.api.backtest import (
    WholeHistoryRequest,
    engine_settings,
    require_forecast,
    run_on,
    volatility_note,
)
from app.api.deps import (
    get_bar_service,
    get_claude,
    get_meter,
    get_python_strategies,
    get_research,
    get_secrets,
    get_spread_profiles,
    get_trials,
)
from app.api.realized import RealizedSizing
from app.api.strategies import (
    HISTORY_LIMIT,
    Evaluated,
    evaluate,
    row_days,
    signals_of,
)
from app.assistant.claude import ERRORS, ClaudeChoice, Tally, Turn, Usage, call, text_of
from app.assistant.meter import Ledger
from app.backtest import research as rs
from app.backtest.engine import Settings
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import Traded, fills_of, hold, plain_metrics, start_of, trade
from app.backtest.signals import IndicatorSource
from app.backtest.sizing import har_volatility
from app.backtest.strategy import Strategy
from app.data.bar_service import BarService
from app.data.resample import resample
from app.data.spread_profile import SpreadProfiles
from app.data.synthetic_shuffle import shuffled
from app.errors import ChartLabError, DataUnavailableError
from app.models.bars import Interval, ts_to_iso_dates
from app.models.calc import COST_PCT
from app.models.layouts import DocumentName
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

if TYPE_CHECKING:
    import anthropic

router = APIRouter(tags=["research"])


class ResearchNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "research_not_found"


class ResearchRequest(WholeHistoryRequest):
    symbols: list[Annotated[str, Field(min_length=1, max_length=20)]] = Field(
        default_factory=list[str],
        max_length=200,
        description="The watchlist open in the app: run there too, from cached bars only",
    )


# --- Running --------------------------------------------------------------------------------------


def _scores(t: Traded) -> dict[str, Any]:
    """The numbers every row of a research shows for one run."""
    return {
        "total_return": t.metrics.total_return,
        "cagr": t.metrics.cagr,
        "trades": t.metrics.trades,
    }


def _runner(ev: Evaluated, start: int) -> Callable[..., Traded]:
    """``trade`` on the run's own bars: (signals, strategy, settings) -> the run."""
    return partial(trade, ev.bars.frame, ev.interval, ev.profile, ev.bars.symbol, start=start)


def _costs(
    ev: Evaluated, body: ResearchRequest, settings: Settings, start: int
) -> list[rs.CostRow]:
    go = _runner(ev, start)
    unit = body.settings.cost_pct or COST_PCT  # a run without costs still tries some
    rows: list[rs.CostRow] = []
    for pct in sorted({unit * m for m in rs.COST_MULTIPLES}):
        t = go(ev.signals, body.strategy, replace(settings, cost=pct / 100))
        rows.append(rs.CostRow(cost_pct=pct, **_scores(t)))
    return rows


def _variations(
    ev: Evaluated,
    strategy: Strategy,
    settings: Settings,
    start: int,
    files: PythonStrategies,
    trials: DocumentStore,
) -> list[rs.VariantRow]:
    """Each variation, counted among the trials of the rules on the symbol (B4)."""
    go = _runner(ev, start)
    python = tr.params_of(strategy, files)
    rows: list[rs.VariantRow] = []
    sharpes: dict[str, float] = {}
    for v in rs.variants(strategy, ev.profile.default_max_trades, python):
        try:
            signals = signals_of(v.strategy, ev.source, files)
        except (ChartLabError, ValueError):
            continue  # this value cannot run (an indicator rejects it): not a variation tried
        t = go(signals, v.strategy, settings)
        sharpes[tr.config(v.strategy, ev.interval, python)[1]] = (
            plain_metrics(t, settings.capital).sharpe or 0.0
        )
        rows.append(
            rs.VariantRow(what=v.what, base=v.base, value=v.value, change=v.change, **_scores(t))
        )
    tr.record(trials, tr.config(strategy, ev.interval, python)[0], ev.bars.symbol.symbol, sharpes)
    return rows


def _watchlist(
    ev: Evaluated,
    body: ResearchRequest,
    settings: Settings,
    service: BarService,
    files: PythonStrategies,
) -> list[rs.SymbolRow]:
    cached = service.cache_only()  # never a download (the user, 2026-11-28)
    if settings.realized is not None:  # the 5m bars of a HAR-RV size from the cache too
        settings = replace(settings, realized=RealizedSizing(cached))
    rows: list[rs.SymbolRow] = []
    for symbol in dict.fromkeys(body.symbols):  # in order, once each
        if symbol in (ev.bars.symbol.symbol, ev.bars.symbol.display):
            continue  # the run itself
        dates = (body.start, body.until)
        try:
            w = run_on(symbol, body.strategy, ev.interval, dates, settings, cached, files)
        except DataUnavailableError:
            rows.append(rs.SymbolRow(symbol=symbol, note=f"No cached bars for {symbol}"))
            continue
        except (ChartLabError, ValueError) as e:
            rows.append(rs.SymbolRow(symbol=symbol, note=str(e)))
            continue
        unsized = volatility_note(settings, w.ev.bars.symbol)
        if unsized is not None:  # nothing opened: no scores to show
            rows.append(rs.SymbolRow(symbol=symbol, note=unsized))
            continue
        rows.append(
            rs.SymbolRow(
                symbol=w.ev.bars.symbol.symbol, buy_and_hold_cagr=w.held.cagr, **_scores(w.traded)
            )
        )
    return rows


def _luck(
    ev: Evaluated,
    body: ResearchRequest,
    settings: Settings,
    real: float,
    service: BarService,
    files: PythonStrategies,
) -> tuple[rs.Luck | None, str | None]:
    if ev.interval.is_intraday:
        return None, "No luck check on minute bars yet: the shuffled copies are daily (B4)."
    if body.strategy.sizing.forecast == "har_rv":
        # A copy keeps the dates and reorders the days: the 5m bars of a date are not its day's.
        return None, "No luck check for a size by the HAR-RV forecast: the copies have no 5m bars."
    daily = service.get_bars(
        ev.bars.symbol.symbol, Interval.D1, until=body.until, limit=HISTORY_LIMIT
    ).frame
    # Only the days traded are shuffled: the warm-up before them stays (V1a-2), so every copy
    # trades the same days' moves, in another order, from the same close.
    begin = int(ev.bars.frame.time[start_of(ev.bars.frame, ev.interval, body.start)])
    first = max(1, int(np.searchsorted(daily.time, begin)))
    context = ev.profile.context_for(ev.interval)
    returns: list[float] = []
    try:
        for seed in range(rs.COPIES):
            bars = partial(resample, shuffled(daily, rs.BLOCK_DAYS, seed, first))
            frame = bars(ev.interval)
            source = IndicatorSource(frame, ev.interval, bars, context, ev.bars.symbol)
            signals = signals_of(body.strategy, source, files)
            if source.read_peers:  # a copy shuffles this symbol's days only, not SPY's or the ETF's
                return None, "No luck check for the s-score: the copies shuffle one symbol's days."
            start = start_of(frame, ev.interval, body.start)
            t = trade(
                frame,
                ev.interval,
                ev.profile,
                ev.bars.symbol,
                signals,
                body.strategy,
                settings,
                start,
            )
            returns.append(t.metrics.total_return)
    except (ChartLabError, ValueError) as e:
        return None, f"No luck check: {e}."
    return rs.luck(real, returns), None


@router.post("/research/run", response_model=rs.ResearchResult)
def run_research(
    body: ResearchRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
) -> rs.ResearchResult:
    """The backtest, then the research around it (module docstring); tens of runs, seconds."""
    ev = evaluate(body, service, files)
    frame, strategy = ev.bars.frame, body.strategy
    start = start_of(frame, ev.interval, body.start)
    settings = engine_settings(body.settings, ev.profile, profiles, service)
    info = ev.bars.symbol
    require_forecast(settings, strategy, info, frame, ev.interval)
    main = _runner(ev, start)(ev.signals, strategy, settings)
    tr.record_run(
        trials,
        strategy,
        info.symbol,
        ev.interval,
        plain_metrics(main, settings.capital),
        tr.params_of(strategy, files),
    )
    held_equity, held = hold(frame, start, settings, ev.bars.symbol)
    trades = main.result.trades
    # The bar an entry was decided on: its own for a fill at its close (C0), else the one before.
    fills = fills_of(strategy)
    close = {
        1: fills is not None and fills.long_entry == "close",
        -1: fills is not None and fills.short_entry == "close",
    }
    decided = [t.entry_index if close[t.side] else max(t.entry_index - 1, 0) for t in trades]
    costs = _costs(ev, body, settings, start)
    luck, luck_note = _luck(ev, body, settings, main.metrics.total_return, service, files)
    first, last = ts_to_iso_dates(frame.time[[start, -1]])
    result = rs.ResearchResult(
        symbol=ev.bars.symbol.symbol,
        interval=ev.interval,
        history_limit=body.history_limit or HISTORY_LIMIT,
        calc=body.settings.calc,
        first=first,
        last=last,
        bars=len(frame) - start,
        strategy=main.metrics,
        buy_and_hold=held,
        years=rs.by_year(
            row_days(ev, body.until, service)[start:],
            main.result.equity,
            held_equity,
            [t.entry_index - start for t in trades],
            settings.capital,
        ),
        costs=costs,
        break_even_cost_pct=rs.break_even(  # above what idle cash alone earned (BT1)
            [c.cost_pct for c in costs],
            [
                c.total_return - (0.0 if (g := main.result.idle) is None else float(g[-1]) - 1)
                for c in costs
            ],
        ),
        variations=_variations(ev, strategy, settings, start, files, trials),
        watchlist=_watchlist(ev, body, settings, service, files),
        regimes=rs.by_regime(ev.source("regime", None, {})["regime"], start, trades, decided),
        volatility=rs.by_volatility(
            # The forecast the run sized by, when it sized by one (as a watchlist's risk parity).
            har_volatility(frame, main.market.bars_per_year)
            if main.market.vol is None
            else main.market.vol,
            start,
            trades,
            decided,
        ),
        luck=luck,
        luck_note=luck_note,
        summary="",
    )
    c = body.settings
    others = bool(
        c.per_unit or c.per_fill or c.slippage_bps or c.slippage_range_pct or c.borrow_pct
    )
    return result.model_copy(update={"summary": rs.summary(result, c.cost_pct, others)})


# --- Claude's explanation -------------------------------------------------------------------------

EXPLAIN = """\
You read the results of a research on a trading strategy, made in ChartLab, a personal app that \
backtests strategies on past data (paper research: nothing trades real money). Explain in English, \
in plain words and at most 250 words, what the numbers show: where the result holds (years, costs, \
variations of its numbers, other symbols, market regimes, the luck check against shuffled copies) \
and where it is fragile, and what to check next (the Evaluate section tests the rules \
walk-forward and corrects for the variations tried). \
Say what the past shows; do not predict, do not promise, do not advise buying or selling. Quote \
the numbers you rely on. Plain text, no Markdown headings."""


class ExplainRequest(ClaudeChoice):
    research: rs.ResearchResult
    strategy: Strategy


class Explanation(BaseModel):
    text: str
    usage: Usage


@router.post("/research/explain", response_model=Explanation, responses=ERRORS)
def explain_research(
    body: ExplainRequest,
    client: Annotated[object, Depends(get_claude)],
    meter: Annotated[Ledger, Depends(get_meter)],
    secrets: Annotated[tuple[str, ...], Depends(get_secrets)],
) -> Explanation:
    """Claude's reading of a research's numbers (sent: the numbers and the rules, no bars)."""
    numbers = body.research.model_dump(mode="json")
    if numbers.get("luck"):
        numbers["luck"].pop("copy_returns", None)  # the share says it; fifty numbers say no more
    facts = json.dumps({"strategy": body.strategy.model_dump(mode="json"), "research": numbers})
    plan = meter.plan("research", body)
    message = call(
        cast("anthropic.Anthropic", client),
        plan,
        [{"type": "text", "text": EXPLAIN}],
        [Turn(role="user", text=facts)],
        None,
        secrets,
    )
    tally = Tally()
    tally.add(message)
    text = text_of(message, plan.max_tokens)
    return Explanation(text=text, usage=tally.usage(message.model, plan))


# --- Saved researches -----------------------------------------------------------------------------


class SavedResearch(BaseModel):
    request: ResearchRequest
    result: rs.ResearchResult
    explanation: str | None = None

    @field_validator("request", mode="before")
    @classmethod
    def _without_cursor(cls, request: object) -> object:
        """A research saved with a cursor (ignored before V1a-9, refused now) still opens."""
        if isinstance(request, dict):
            return {k: v for k, v in cast("dict[str, Any]", request).items() if k != "cursor"}
        return request


class ResearchSummary(BaseModel):
    name: str
    revision: int
    updated_at: str
    symbol: str
    profile: str


class ResearchDocument(BaseModel):
    name: str
    revision: int
    updated_at: str
    research: SavedResearch


class ResearchUpdate(BaseModel):
    revision: int = Field(ge=0, description="Revision the client last read; 0 = create")
    research: SavedResearch


_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No research with this name (problem+json)"}
}
_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere: reload (problem+json)"}
}


def _summary(name: str, revision: int, updated_at: str, doc: Document) -> ResearchSummary:
    """Two fields read as stored: one document that no longer validates hides no other."""

    stored = cast("dict[str, Any]", doc.get("research") or {})
    try:
        symbol = str(stored["result"]["symbol"])
        profile = str(stored["request"]["strategy"]["profile"])
    except (KeyError, TypeError):
        symbol = profile = ""
    return ResearchSummary(
        name=name, revision=revision, updated_at=updated_at, symbol=symbol, profile=profile
    )


@router.get("/research", response_model=list[ResearchSummary])
def list_research(
    store: Annotated[DocumentStore, Depends(get_research)],
) -> list[ResearchSummary]:
    """Saved researches, newest first (without their results)."""
    return [_summary(*row) for row in store.list()]


@router.get("/research/{name}", response_model=ResearchDocument, responses=_NOT_FOUND)
def get_research_doc(
    name: DocumentName, store: Annotated[DocumentStore, Depends(get_research)]
) -> ResearchDocument:
    found = store.get(name)
    if found is None:
        raise ResearchNotFoundError(f"No research named {name!r}")
    revision, document, updated_at = found
    research = SavedResearch.model_validate(document["research"])
    return ResearchDocument(name=name, revision=revision, updated_at=updated_at, research=research)


@router.put("/research/{name}", response_model=ResearchDocument, responses=_CONFLICT)
def put_research(
    name: DocumentName, body: ResearchUpdate, store: Annotated[DocumentStore, Depends(get_research)]
) -> ResearchDocument:
    """Create (``revision`` 0) or replace a research; a stale ``revision`` is a 409."""
    document: Document = {
        "schema_version": SCHEMA_VERSION,
        "research": body.research.model_dump(mode="json"),
    }
    revision, updated_at = store.put(name, body.revision, document)
    return ResearchDocument(
        name=name, revision=revision, updated_at=updated_at, research=body.research
    )


@router.delete(
    "/research/{name}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_research(
    name: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_research)],
) -> None:
    store.delete(name, revision)
