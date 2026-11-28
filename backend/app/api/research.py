"""``/api/research`` - research in depth on a backtest (P4 C2, ADR 0041).

One request runs the strategy many times: at other costs, with each number of its rules moved, on
the other symbols of the watchlist open in the app (cached bars only), and on shuffled copies of
the symbol (the luck check); and splits the run itself by year and by the market regime. The
answer has a summary from a fixed template. Claude may explain it in words (``/research/explain``),
and a research is saved in a list of its own.
"""

from __future__ import annotations

import json
from dataclasses import replace
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, cast

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field

from app.api.backtest import BacktestRequest, engine_settings
from app.api.deps import get_bar_service, get_claude, get_python_strategies, get_research
from app.api.strategies import (
    HISTORY_LIMIT,
    Evaluated,
    SignalsRequest,
    evaluate,
    signals_of,
)
from app.assistant.claude import Effort, ModelId, Tally, Turn, Usage, call, text_of
from app.backtest import research as rs
from app.backtest.engine import Settings
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import fills_of, hold, start_of, trade
from app.backtest.signals import IndicatorSource, bar_days
from app.backtest.strategy import PythonStrategy, Strategy
from app.data.bar_service import BarService
from app.data.resample import resample
from app.data.synthetic_shuffle import shuffled
from app.errors import ChartLabError
from app.models.bars import BarFrame, Interval, ts_to_iso_dates
from app.models.layouts import DocumentName
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

if TYPE_CHECKING:
    import anthropic

router = APIRouter(tags=["research"])


class ResearchNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "research_not_found"


class ResearchRequest(BacktestRequest):
    symbols: list[Annotated[str, Field(min_length=1, max_length=20)]] = Field(
        default_factory=list[str],
        max_length=200,
        description="The watchlist open in the app: run there too, from cached bars only",
    )


# --- Running --------------------------------------------------------------------------------------


def _costs(
    ev: Evaluated, body: ResearchRequest, settings: Settings, start: int
) -> list[rs.CostRow]:
    frame = ev.bars.frame
    base = body.settings.cost_pct
    pcts = sorted({base * m for m in rs.COST_MULTIPLES} if base > 0 else set(rs.NO_COST_SWEEP))
    rows: list[rs.CostRow] = []
    for pct in pcts:
        t = trade(
            frame,
            ev.interval,
            ev.profile,
            ev.bars.symbol,
            ev.signals,
            body.strategy,
            replace(settings, cost=pct / 100),
            start,
        )
        rows.append(
            rs.CostRow(
                cost_pct=pct,
                total_return=t.metrics.total_return,
                cagr=t.metrics.cagr,
                trades=t.metrics.trades,
            )
        )
    return rows


def _variations(
    ev: Evaluated, strategy: Strategy, settings: Settings, start: int, files: PythonStrategies
) -> list[rs.VariantRow]:
    frame = ev.bars.frame
    python = files.load(strategy.module).params if isinstance(strategy, PythonStrategy) else ()
    rows: list[rs.VariantRow] = []
    for v in rs.variants(strategy, ev.profile.default_max_trades, python):
        try:
            signals = signals_of(v.strategy, ev.source, files)
        except (ChartLabError, ValueError):
            continue  # this value cannot run (an indicator rejects it): not a variation tried
        t = trade(
            frame, ev.interval, ev.profile, ev.bars.symbol, signals, v.strategy, settings, start
        )
        rows.append(
            rs.VariantRow(
                what=v.what,
                base=v.base,
                value=v.value,
                change=v.change,
                total_return=t.metrics.total_return,
                cagr=t.metrics.cagr,
                trades=t.metrics.trades,
            )
        )
    return rows


def _watchlist(
    ev: Evaluated,
    body: ResearchRequest,
    settings: Settings,
    service: BarService,
    files: PythonStrategies,
) -> list[rs.SymbolRow]:
    rows: list[rs.SymbolRow] = []
    for symbol in dict.fromkeys(body.symbols):  # in order, once each
        if symbol in (ev.bars.symbol.symbol, ev.bars.symbol.display):
            continue  # the run itself
        request = SignalsRequest(
            symbol=symbol, strategy=body.strategy, interval=ev.interval, until=body.until
        )
        try:
            w = evaluate(request, service, files, cached_only=True)
            start = start_of(w.bars.frame, ev.interval, body.start)
            t = trade(
                w.bars.frame,
                ev.interval,
                ev.profile,
                w.bars.symbol,
                w.signals,
                body.strategy,
                settings,
                start,
            )
            _, held = hold(w.bars.frame, start, settings, t.years, t.market.bars_per_year)
        except (ChartLabError, ValueError) as e:
            note = e.detail if isinstance(e, ChartLabError) else str(e)
            rows.append(rs.SymbolRow(symbol=symbol, note=note))
            continue
        rows.append(
            rs.SymbolRow(
                symbol=w.bars.symbol.symbol,
                total_return=t.metrics.total_return,
                cagr=t.metrics.cagr,
                buy_and_hold_cagr=held.cagr,
                trades=t.metrics.trades,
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
    daily = service.get_bars(
        ev.bars.symbol.symbol, Interval.D1, until=body.until, limit=HISTORY_LIMIT
    ).frame
    context = ev.profile.context_for(ev.interval)
    returns: list[float] = []
    try:
        for seed in range(rs.COPIES):
            copy = shuffled(daily, rs.BLOCK_DAYS, seed)
            frame = resample(copy, ev.interval)

            def bars(iv: Interval, copy: BarFrame = copy) -> BarFrame:
                return resample(copy, iv)

            source = IndicatorSource(frame, ev.interval, bars, context, ev.bars.symbol)
            signals = signals_of(body.strategy, source, files)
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
        detail = e.detail if isinstance(e, ChartLabError) else str(e)
        return None, f"No luck check: {detail}."
    return rs.luck(real, returns), None


@router.post("/research/run", response_model=rs.ResearchResult)
def run_research(
    body: ResearchRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
) -> rs.ResearchResult:
    """The backtest, then the research around it (module docstring); tens of runs, seconds."""
    ev = evaluate(body, service, files)
    frame, strategy = ev.bars.frame, body.strategy
    start = start_of(frame, ev.interval, body.start)
    settings = engine_settings(body.settings, ev.profile)
    main = trade(
        frame, ev.interval, ev.profile, ev.bars.symbol, ev.signals, strategy, settings, start
    )
    held_equity, held = hold(frame, start, settings, main.years, main.market.bars_per_year)
    entries = [t.entry_index - start for t in main.result.trades]
    # The bar an entry was decided on: its own for a fill at its close (C0), else the one before.
    fills = fills_of(strategy)
    at_close = {1: False, -1: False}
    if fills is not None:
        at_close = {1: fills.long_entry == "close", -1: fills.short_entry == "close"}
    decided = [
        t.entry_index if at_close[t.side] else max(t.entry_index - 1, 0) for t in main.result.trades
    ]
    costs = _costs(ev, body, settings, start)
    luck, luck_note = _luck(ev, body, settings, main.metrics.total_return, service, files)
    first, last = ts_to_iso_dates(frame.time[[start, -1]])
    result = rs.ResearchResult(
        symbol=ev.bars.symbol.symbol,
        interval=ev.interval,
        first=first,
        last=last,
        bars=len(frame) - start,
        strategy=main.metrics,
        buy_and_hold=held,
        years=rs.by_year(
            bar_days(frame, ev.interval)[start:],
            main.result.equity,
            held_equity,
            entries,
            settings.capital,
        ),
        costs=costs,
        break_even_cost_pct=rs.break_even(
            [c.cost_pct for c in costs], [c.total_return for c in costs]
        ),
        variations=_variations(ev, strategy, settings, start, files),
        watchlist=_watchlist(ev, body, settings, service, files),
        regimes=rs.by_regime(
            ev.source("regime", None, {})["regime"], start, main.result.trades, decided
        ),
        luck=luck,
        luck_note=luck_note,
        summary="",
    )
    return result.model_copy(update={"summary": rs.summary(result, body.settings.cost_pct)})


# --- Claude's explanation -------------------------------------------------------------------------

EXPLAIN = """\
You read the results of a research on a trading strategy, made in ChartLab, a personal app that \
backtests strategies on past data (paper research: nothing trades real money). Explain in English, \
in plain words and at most 250 words, what the numbers show: where the result holds (years, costs, \
variations of its numbers, other symbols, market regimes, the luck check against shuffled copies) \
and where it is fragile, and what to check next (walk-forward testing comes later in the app). \
Say what the past shows; do not predict, do not promise, do not advise buying or selling. Quote \
the numbers you rely on. Plain text, no Markdown headings."""


class ExplainRequest(BaseModel):
    research: rs.ResearchResult
    strategy: Strategy
    model: ModelId = "claude-opus-5-5"
    effort: Effort = "medium"


class Explanation(BaseModel):
    text: str
    usage: Usage


@router.post("/research/explain", response_model=Explanation)
def explain_research(
    body: ExplainRequest, client: Annotated[object, Depends(get_claude)]
) -> Explanation:
    """Claude's reading of a research's numbers (sent: the numbers and the rules, no bars)."""
    numbers = body.research.model_dump(mode="json")
    if numbers.get("luck"):
        numbers["luck"].pop("copy_returns", None)  # the share says it; fifty numbers say no more
    facts = json.dumps({"strategy": body.strategy.model_dump(mode="json"), "research": numbers})
    message = call(
        cast("anthropic.Anthropic", client),
        body.model,
        body.effort,
        [{"type": "text", "text": EXPLAIN}],
        [Turn(role="user", text=facts)],
        None,
    )
    tally = Tally()
    tally.add(message)
    return Explanation(text=text_of(message), usage=tally.usage(message.model))


# --- Saved researches -----------------------------------------------------------------------------


class SavedResearch(BaseModel):
    request: ResearchRequest
    result: rs.ResearchResult
    explanation: str | None = None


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
