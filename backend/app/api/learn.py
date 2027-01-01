"""Learn platform: ``GET /api/learn`` (page index), ``GET /api/learn/{slug}`` (a page, Markdown
with LaTeX math), ``GET /api/learn/guide/img/{name}`` (a picture of the user guide) and
``POST /api/learn/lab`` (indicators + conditions + event study on synthetic or real bars)."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from functools import partial
from http import HTTPStatus
from pathlib import Path
from typing import Annotated, Literal, get_args

import numpy as np
from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.analysis.conditions import Condition, evaluate
from app.analysis.events import Stats, event_study
from app.analysis.synthetic import Scenario, synthetic_bars
from app.api.deps import get_bar_service
from app.api.forecast import ForecastResponse, forecast_cache, forecast_frame
from app.api.indicators import ParamValue
from app.api.regime import RegimeResponse, regime_response
from app.api.risk import RiskResponse, risk_response
from app.api.volatility import Estimator, VolatilityResponse, volatility_response
from app.config import Settings, get_settings
from app.data.bar_service import BarService
from app.errors import ChartLabError
from app.indicators.catalog import CATALOG, get_spec
from app.indicators.registry import (
    CATEGORY_LABELS,
    Category,
    IndicatorSpec,
    bind_symbol,
    load_peers,
    resolve_params,
)
from app.models.bars import BarFrame, FloatArray, Interval, ts_to_iso_dates
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["learn"])

#: Concept pages (``docs/indicators/<slug>.md``) that are not about one indicator: slug -> title.
CONCEPT_PAGES: dict[str, str] = {
    "combinations": "Combining indicators",
    "gaps": "Gaps",
    "bars-and-sessions": "Bars and sessions",
    "adjusted-prices": "Adjusted prices",
    "warm-up": "Warm-up",
    "lookahead-and-replay": "Lookahead and replay",
    "lag-and-noise": "Lag and noise",
    "guided-exercises": "Guided exercises",
    "glossary": "Glossary",
    "forecasting": "Forecasting OHLC",
    "trade-plan": "Trade plan",
    "setup-history": "Setup history",
    "trade-sizing": "Sizing a trade and the pre-trade check",
    # Setups and alerts (DT6, DT7, ADR 0127).
    "daily-close-high": "20-day closing high",
    "daily-bull-flag": "Bull flag",
    "daily-reclaim-mean": "Reclaim of the 20-day mean",
    "daily-rsi-oversold": "RSI under 30",
    "daily-oversold-bounce": "Oversold bounce",
    "orb-scan": "The ORB scan",
    "plan-alerts": "Alerts of the plan and the clock",
    # News before the trade (DT8, ADR 0128).
    "news-before-the-trade": "News before the trade",
    # One calibrated probability and conformal ranges (DT11, ADR 0130).
    "odds": "Odds: a calibrated probability and conformal ranges",
    # Why, and what would change the decision (DT12, ADR 0132).
    "odds-why": "Why: the terms and what would change the decision",
    # The decision journal (DT13, ADR 0133).
    "decision-journal": "The decision journal: how sure against how often right",
    # The day-trade desk (DT14, ADR 0135).
    "day-trade-desk": "The day-trade desk: one trade, step by step",
    # The path of a day trade, page by page (DT16).
    "day-trading": "Day trading: the path, page by page",
    # The planner (Phase H, ADR 0025).
    "xirr": "Yearly return (XIRR)",
    "mortgage-tracks": "Mortgage tracks",
    "rent-or-buy": "Rent or buy: the apartment's ledger",
    "same-money": "The same money rule",
    "overlapping-windows": "Overlapping windows",
    "simulated-worlds": "Simulated worlds",
    "risk-metrics": "Risk metrics",
    "what-the-answer-depends-on": "What the answer depends on",
    # The objective (Phase TY, TY0, ADR 0199).
    "what-counts-as-better": "What counts as better",
    # Compare's charts (Phase TY, TY8 and TY9, ADR 0208).
    "net-worth-fan": "The net worth fan",
    "outcome-scatter": "One point per world or start",
    "waterfall": "Where the end value comes from",
    "breakeven-map": "The breakeven map",
    # The pair at constant rates (CR2, ADR 0277).
    "constant-rates": "Constant rates",
    # What reaches a net goal in a Market plan (CR3, ADR 0278).
    "reaching-a-goal": "Reaching a goal",
    # The mortgage: repaying it early, and replacing it (Phase MG, MG5, ADRs 0300 and 0303).
    "repay-or-invest": "Repay a mortgage early, or invest",
    "refinancing": "Refinancing a mortgage",
    # The best route in hindsight (Phase MX, MX10, ADR 0289).
    "hindsight": "Hindsight: the most it could have made",
    # The plan against reality (Phase TY, TY10, ADR 0211).
    "plan-against-reality": "The plan against reality",
    # The withdrawals (Phase J, ADR 0030).
    "withdrawals": "Withdrawals: what is left, and for how long",
    "cost-basis": "The cost of what is sold",
    "sustainable-withdrawals": "How much can be taken",
    # The tax across the years (Phase M, M4, ADR 0096).
    "tax-years": "Tax by year",
    # The savings vehicles (M5, ADR 0096).
    "savings-vehicles": "Savings vehicles",
    # The deposit rules and the glide path (Phase TY, TY4, ADR 0205).
    "deposit-rules": "Deposit rules",
    # Retirement in two phases (M6, ADR 0099).
    "retirement": "Retirement in two phases",
    # The real rate and what was known when (M2's charts, M7).
    "real-rate": "The real rate, and what was known when",
    # The employee's equity (Phase ES: ES1, ADR 0106; ES6, ADR 0118).
    "income-tax": "Income tax",
    "espp": "ESPP",
    "rsu": "RSU",
    "section-102": "Section 102",
    # The synthetic symbols (Phase K, ADR 0032).
    "synthetic-symbols": "Synthetic symbols",
    # Backtesting (Phase 4, B6, ADR 0049).
    "backtesting-honestly": "Backtesting honestly",
    "position-sizing": "Position sizing",
    "profile-day": "The Day profile",
    "profile-swing": "The Swing profile",
    "profile-position": "The Position profile",
    "profile-long-term": "The Long-term profile",
    # Sector research (Phase E, ADR 0067).
    "sector-returns": "Sector returns",
    "relative-strength": "Relative strength",
    # Sector research II (ADR 0068).
    "correlation": "Correlation",
    "sector-rotation": "Sector rotation",
    "market-breadth": "Market breadth",
    # Realized volatility from the 5m bars (E6, ADR 0071).
    "realized-volatility": "Realized volatility",
    # The paper agent (Phase 5, AG8).
    "paper-trading": "Paper trading and forward testing",
    "reading-a-recommendation": "Reading a recommendation",
    "backtest-vs-live": "Backtest vs live: why they differ",
    "risk-limits": "Risk limits and the kill switch",
    "meta-labeling": "Meta-labeling",
    # The trend portfolio and the robustness check (Phase BT: BT2 and BT3, ADRs 0261 and 0262).
    "trend-portfolio": "A trend portfolio, and is a model robust?",
    # Optimal weights (QB2a, ADR 0143).
    "portfolio-optimization": "Portfolio optimization",
    # Constrained portfolios and the ETF lab (QB2b, ADR 0145).
    "constrained-portfolios": "Constrained portfolios and the ETF lab",
    # Tests on a family of strategies (QB3, ADR 0147).
    "multiple-testing": "Tests on a family: FDR, SPA and StepM",
    # Small additions (SA1).
    "seasonality": "Seasonality: months, weekdays and the turn of the month",
    "volume-profile": "Volume profile: where the volume traded by price",
    # The relationships lab (QB5, ADR 0149).
    "relationships": "Relationships: clusters, the tree and correlation breaks",
    "factor-exposure": "Factor exposure",
    # The ranking across stocks (QB8, ADR 0155).
    "cross-sectional-ranking": "Cross-sectional ranking: rank-IC, the composite and the board",
    # The research universe (QB4, ADR 0148), and Phase QB's pages by topic (QB9).
    "research-universe": "The research universe: the S&P 500, point in time",
    "quant": "Quant: relationships, portfolio risk and ranking, page by page",
    # Phase LP's pages (LP11): the events calendar (LP1), another interval (LP8), the screener.
    "events-calendar": "The events calendar: dates the market and your symbols keep",
    "higher-interval": "An indicator from a longer interval",
    "screener": "The free screener: filters on the last closed daily bar",
    # Phase NT's pages (NT8, ADR 0171): watchers, follow-ups, the event study, the agent.
    "watchers": "Watchers: a rule on every closed bar, and when it fires",
    "follow-up": "The follow-up: was the alert right?",
    "event-study": "The event study: what happened after X?",
    "research-agent": "The research agent: a search that cannot buy a finding",
    "notifications": "Notifications and watchers, page by page",
    # Phase LK's tools for a rule: the language, the lanes, the plane, the schematic (LK16).
    "rules-and-logic": "Rules and logic, page by page",
    # Phase XY's pages: drawdown periods and rolling statistics (XY1, ADR 0172).
    "drawdowns-rolling": "Drawdowns and rolling statistics",
    # The real portfolio's returns, risk and tax (XY17, the user's answer 2 before XY17).
    "portfolio-returns": "The real portfolio's returns",
    "portfolio-risk-tax": "The real portfolio's risk and tax",
    # Goals and the employer's shares (RM11, the user's answer before it: one new page).
    "portfolio-goals": "Goals and the employer's shares",
    # One tax year and a sale put off (Phase TX, TX4, ADRs 0310 and 0311).
    "one-tax-year": "One tax year: sell now, or in January",
}
#: The user guide's chapters (``docs/guide/<slug without "guide-">.md``, Phase PU), in reading
#: order: slug -> title.
GUIDE_PAGES: dict[str, str] = {
    "guide-getting-started": "Getting started",
    "guide-chart": "The chart",
    "guide-indicators-and-analysis": "Indicators and analysis",
    "guide-desk": "The day-trade desk",
    "guide-data": "Data",
    "guide-strategies": "Strategies",
    "guide-markets": "Markets",
    "guide-research": "Research",
    "guide-notifications": "Notifications and watchers",
    "guide-planner": "Planner",
    "guide-agents": "The paper agent",
    "guide-portfolio": "The real portfolio",
    "guide-phone": "On the phone",
    "guide-skills": "Claude skills",
    "guide-settings": "Settings",
    "guide-troubleshooting": "Troubleshooting and FAQ",
    "guide-reference": "Reference",
}
GUIDE_PREFIX = "guide-"
_GUIDE_IMAGE = re.compile(r"[a-z0-9][a-z0-9-]*\.png")
_HEADING_ID = re.compile(r"\s*\(`[^`]*`\)\s*$")
_CATEGORY_ORDER: dict[str | None, int] = {c: i for i, c in enumerate(get_args(Category))}


class LearnPageNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "learn_page_not_found"


class InvalidLabRequestError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_lab_request"


class LearnPage(BaseModel):
    slug: str
    markdown: str


class LearnIndexEntry(BaseModel):
    slug: str
    title: str
    kind: Literal["indicator", "concept", "guide"]
    category: Category | None = Field(description="Indicator category; null for concept pages")
    category_label: str | None = Field(
        default=None, description="The category's name in the UI; null for concept pages"
    )
    indicator_id: str | None = Field(description="Indicator the page is about; null for concepts")


class LearnIndex(BaseModel):
    pages: list[LearnIndexEntry] = Field(
        description="The guide's chapters in reading order, then indicator pages by category then "
        "title, then concept pages"
    )


def _indicator_pages() -> dict[str, IndicatorSpec]:
    """learn_slug -> the (first registered) spec whose metadata the page is listed under."""
    pages: dict[str, IndicatorSpec] = {}
    for spec in CATALOG.values():
        pages.setdefault(spec.learn_slug, spec)
    return pages


def _page_title(path: Path, fallback: str) -> str:
    """The page's first ``# `` heading without its trailing ``(`id`)``, else ``fallback``."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return _HEADING_ID.sub("", line[2:]).strip() or fallback
    return fallback


@router.get("/learn", response_model=LearnIndex)
def learn_index(settings: Annotated[Settings, Depends(get_settings)]) -> LearnIndex:
    """Every learn page that exists: the guide's chapters, one per indicator learn slug, then the
    concept pages."""
    indicators = sorted(
        (
            LearnIndexEntry(
                slug=slug,
                title=_page_title(settings.learn_dir / f"{slug}.md", spec.name),
                kind="indicator",
                category=spec.category,
                category_label=CATEGORY_LABELS[spec.category],
                indicator_id=spec.id,
            )
            for slug, spec in _indicator_pages().items()
            if (settings.learn_dir / f"{slug}.md").is_file()
        ),
        key=lambda e: (_CATEGORY_ORDER[e.category], e.title.lower()),
    )
    concepts = sorted(
        (
            LearnIndexEntry(
                slug=slug, title=title, kind="concept", category=None, indicator_id=None
            )
            for slug, title in CONCEPT_PAGES.items()
            if (settings.learn_dir / f"{slug}.md").is_file()
        ),
        key=lambda e: e.title.lower(),
    )
    guide = [
        LearnIndexEntry(slug=slug, title=title, kind="guide", category=None, indicator_id=None)
        for slug, title in GUIDE_PAGES.items()
        if _guide_path(settings, slug).is_file()
    ]
    return LearnIndex(pages=guide + indicators + concepts)


def _guide_path(settings: Settings, slug: str) -> Path:
    return settings.guide_dir / f"{slug.removeprefix(GUIDE_PREFIX)}.md"


@router.get("/learn/guide/img/{name}", response_class=FileResponse)
def guide_image(name: str, settings: Annotated[Settings, Depends(get_settings)]) -> FileResponse:
    """A picture of the user guide (``docs/guide/img/<name>``; a plain ``.png`` name only, so
    no path is built from arbitrary input)."""
    path = settings.guide_dir / "img" / name
    if not _GUIDE_IMAGE.fullmatch(name) or not path.is_file():
        raise LearnPageNotFoundError(f"No guide picture '{name}'")
    return FileResponse(path, media_type="image/png")


@router.get("/learn/{slug}", response_model=LearnPage)
def learn_page(slug: str, settings: Annotated[Settings, Depends(get_settings)]) -> LearnPage:
    """The page of a registered indicator's ``learn_slug``, of a concept or of a guide chapter
    (only those: no path is built from arbitrary input)."""
    markdown = page_markdown(settings, slug)
    if markdown is None:
        raise LearnPageNotFoundError(f"No learn page '{slug}'")
    return LearnPage(slug=slug, markdown=markdown)


def page_markdown(settings: Settings, slug: str) -> str | None:
    """A learn page's or guide chapter's Markdown; None when there is no such page."""
    if slug in GUIDE_PAGES:
        path = _guide_path(settings, slug)
    elif slug in {spec.learn_slug for spec in CATALOG.values()} | CONCEPT_PAGES.keys():
        path = settings.learn_dir / f"{slug}.md"
    else:
        return None
    return path.read_text(encoding="utf-8") if path.is_file() else None


# --- lab ------------------------------------------------------------------------------------------

LabBars = Annotated[int, Field(ge=100, le=2000, description="Number of bars")]


LabInterval = Literal["1D", "1h"]


class SyntheticSource(BaseModel):
    kind: Literal["synthetic"]
    scenario: Scenario = Scenario.RANDOM_WALK
    seed: Annotated[int, Field(ge=0, le=1_000_000)] = 1
    bars: LabBars = 500
    interval: LabInterval = Field(
        default="1D", description="1h: seven bars per session, with sessions (VWAP)"
    )


class SymbolSource(BaseModel):
    kind: Literal["symbol"]
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    bars: LabBars = Field(default=500, description="The last `bars` (adjusted) bars")
    interval: LabInterval = "1D"


class LabIndicator(BaseModel):
    id: Annotated[str, Field(min_length=1, max_length=40, description="Indicator id")]
    params: dict[str, ParamValue] = Field(
        default_factory=dict[str, ParamValue], description="Missing parameters use defaults"
    )


class LabRequest(BaseModel):
    source: Annotated[SyntheticSource | SymbolSource, Field(discriminator="kind")]
    indicators: list[LabIndicator] = Field(default_factory=list[LabIndicator], max_length=4)
    conditions: list[Condition] = Field(
        default_factory=list[Condition],
        max_length=3,
        description="ANDed; an empty list means no event study",
    )
    horizon: Annotated[int, Field(ge=1, le=60, description="Forward return horizon in bars")] = 10


class LabIndicatorResult(BaseModel):
    id: str
    params: dict[str, ParamValue] = Field(description="Parameters used (defaults filled in)")
    outputs: dict[str, list[float | None]] = Field(
        description="One value per bar in `time`; null during warm-up"
    )
    display_shift: int = Field(description="As in /api/indicators/compute")


class StatsBlock(BaseModel):
    n: int
    mean: float | None
    median: float | None
    std: float | None = Field(description="Sample standard deviation (ddof=1); null if n < 2")
    hit_rate: float | None = Field(description="Share of returns > 0")


class Histogram(BaseModel):
    edges: list[float] = Field(description="22 shared bin edges (1st-99th baseline percentile)")
    events: list[float] = Field(description="Fraction of event returns per bin")
    baseline: list[float] = Field(description="Fraction of baseline returns per bin")


class LabStudy(BaseModel):
    horizon: int
    events: StatsBlock = Field(description="Forward log returns after the counted signal bars")
    baseline: StatsBlock = Field(description="Forward log returns after every bar")
    edge: float | None = Field(description="Mean of events minus mean of baseline")
    se: float | None = Field(description="Standard error of the event mean")
    t_stat: float | None
    ci95: list[float | None] = Field(description="[low, high] of edge +- 1.96 se")
    histogram: Histogram
    event_index: list[int] = Field(description="Bar indices (into `time`) of the counted events")


class LabResponse(BaseModel):
    time: list[str | int] = Field(
        description="Bar times, as in /api/bars ('YYYY-MM-DD' daily, UTC epoch seconds for 1h)"
    )
    open: list[float]
    high: list[float]
    low: list[float]
    close: list[float]
    volume: list[float]
    indicators: list[LabIndicatorResult]
    study: LabStudy | None = Field(description="Null when there are no conditions")


def _num(x: float) -> float | None:
    return x if math.isfinite(x) else None


def _values(y: FloatArray) -> list[float | None]:
    return [float(v) if np.isfinite(v) else None for v in y.tolist()]


def _stats_block(s: Stats) -> StatsBlock:
    return StatsBlock(
        n=s.n, mean=_num(s.mean), median=_num(s.median), std=_num(s.std), hit_rate=_num(s.hit_rate)
    )


def _check_operands(conditions: Iterable[Condition], specs: list[IndicatorSpec]) -> None:
    for i, c in enumerate(conditions):
        for side, op in (("left", c.left), ("right", c.right)):
            if op.indicator is None:
                continue
            where = f"conditions[{i}].{side}"
            if op.indicator >= len(specs):
                raise InvalidLabRequestError(
                    f"{where}: indicator {op.indicator} is out of range ({len(specs)} given)"
                )
            spec = specs[op.indicator]
            names = spec.rule_outputs()
            if op.output not in names:
                raise InvalidLabRequestError(
                    f"{where}: {spec.id} has no output '{op.output}' (outputs: {', '.join(names)})"
                )


def _peer_bars(service: BarService, interval: Interval, limit: int, symbol: str) -> BarFrame:
    return service.get_bars(symbol, interval, limit=limit).frame


def _lab_frame(
    source: SyntheticSource | SymbolSource, service: BarService
) -> tuple[BarFrame, SymbolInfo | None]:
    """The bars, and the symbol they belong to (what an indicator may take from it)."""
    if isinstance(source, SyntheticSource):
        bars = synthetic_bars(
            source.scenario, source.seed, source.bars, intraday=source.interval == "1h"
        )
        return bars, None
    result = service.get_bars(source.symbol, Interval(source.interval), limit=source.bars)
    return result.frame, result.symbol


@router.post("/learn/lab", response_model=LabResponse)
def learn_lab(
    request: LabRequest, service: Annotated[BarService, Depends(get_bar_service)]
) -> LabResponse:
    """Bars (synthetic scenario or a symbol's last bars), indicators computed over all of them,
    and, when there are conditions, an event study of the forward returns after the signal
    (``app.analysis.events``: an illustration, not a backtest)."""
    specs = [get_spec(ind.id) for ind in request.indicators]
    params = [
        resolve_params(spec, ind.params)
        for spec, ind in zip(specs, request.indicators, strict=True)
    ]
    _check_operands(request.conditions, specs)
    frame, info = _lab_frame(request.source, service)
    source = request.source
    outputs: list[dict[str, FloatArray]] = []
    for spec, p in zip(specs, params, strict=True):
        bound = bind_symbol(spec, p, info)
        interval = None if isinstance(source, SyntheticSource) else Interval(source.interval)
        peers = (
            None  # made-up bars: no other symbol's bars match them
            if interval is None
            else load_peers(spec, bound, partial(_peer_bars, service, interval, source.bars))
        )
        outputs.append(spec.run(frame, bound, peers=peers, interval=interval))
    study = None
    if request.conditions:
        es = event_study(frame.close, evaluate(request.conditions, frame, outputs), request.horizon)
        study = LabStudy(
            horizon=es.horizon,
            events=_stats_block(es.events),
            baseline=_stats_block(es.baseline),
            edge=_num(es.edge),
            se=_num(es.se),
            t_stat=_num(es.t_stat),
            ci95=[_num(es.ci95[0]), _num(es.ci95[1])],
            histogram=Histogram(
                edges=es.edges.tolist(),
                events=es.events_hist.tolist(),
                baseline=es.baseline_hist.tolist(),
            ),
            event_index=es.event_index.tolist(),
        )
    return LabResponse(
        time=[int(t) for t in frame.time]
        if request.source.interval == "1h"
        else list(ts_to_iso_dates(frame.time)),
        open=frame.open.tolist(),
        high=frame.high.tolist(),
        low=frame.low.tolist(),
        close=frame.close.tolist(),
        volume=frame.volume.tolist(),
        indicators=[
            LabIndicatorResult(
                id=spec.id,
                params=p,
                outputs={name: _values(y) for name, y in out.items()},
                display_shift=spec.display_shift(p),
            )
            for spec, p, out in zip(specs, params, outputs, strict=True)
        ],
        study=study,
    )


class LabForecastRequest(BaseModel):
    source: Annotated[SyntheticSource | SymbolSource, Field(discriminator="kind")]
    k: Annotated[int, Field(ge=1, le=20, description="Bars ahead")] = 5
    model: Literal["a", "c"] = "c"


@router.post("/learn/forecast", response_model=ForecastResponse)
def learn_forecast(
    body: LabForecastRequest,
    request: Request,
    service: Annotated[BarService, Depends(get_bar_service)],
) -> ForecastResponse:
    """The OHLC forecast (``GET /api/forecast``, auto-tuned) on a lab source: a synthetic
    scenario or a symbol's last bars, for the learn page's widget."""
    source = body.source
    frame, _ = _lab_frame(source, service)
    origin: tuple[object, ...] = (
        ("synthetic", source.scenario, source.seed, source.bars)
        if isinstance(source, SyntheticSource)
        else ("lab-symbol", source.symbol, source.bars)
    )
    name = source.scenario.value if isinstance(source, SyntheticSource) else source.symbol
    return forecast_frame(
        forecast_cache(request),
        origin,
        frame,
        Interval(source.interval),
        name,
        body.k,
        body.model,
        None,
    )


class LabVolatilityRequest(BaseModel):
    source: Annotated[SyntheticSource | SymbolSource, Field(discriminator="kind")]
    estimator: Estimator = "yang_zhang"


@router.post("/learn/volatility", response_model=VolatilityResponse)
def learn_volatility(
    body: LabVolatilityRequest, service: Annotated[BarService, Depends(get_bar_service)]
) -> VolatilityResponse:
    """The volatility cone (``GET /api/volatility``, default squeeze) on a lab source, for the
    learn page's widget."""
    source = body.source
    frame, _ = _lab_frame(source, service)
    name = source.scenario.value if isinstance(source, SyntheticSource) else source.symbol
    return volatility_response(
        frame, Interval(source.interval), name, body.estimator, "month", 10.0, 1.5
    )


class LabSourceRequest(BaseModel):
    source: Annotated[SyntheticSource | SymbolSource, Field(discriminator="kind")]


@router.post("/learn/risk", response_model=RiskResponse)
def learn_risk(
    body: LabSourceRequest, service: Annotated[BarService, Depends(get_bar_service)]
) -> RiskResponse:
    """VaR and ES (``GET /api/risk``) on a lab source, for the learn page's widget."""
    source = body.source
    frame, _ = _lab_frame(source, service)
    name = source.scenario.value if isinstance(source, SyntheticSource) else source.symbol
    return risk_response(frame, Interval(source.interval), name)


@router.post("/learn/regime", response_model=RegimeResponse)
def learn_regime(
    body: LabSourceRequest, service: Annotated[BarService, Depends(get_bar_service)]
) -> RegimeResponse:
    """The market regime (``GET /api/regime``) on a lab source, for the learn page's widget."""
    source = body.source
    frame, _ = _lab_frame(source, service)
    name = source.scenario.value if isinstance(source, SyntheticSource) else source.symbol
    return regime_response(frame, Interval(source.interval), name)
