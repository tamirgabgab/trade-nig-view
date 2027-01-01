"""FastAPI application factory.

Run with ``uv run python -m uvicorn --factory app.main:create_app --reload``. Importing this
module must not create ``data/bars.db`` (tech debt T1), so ``app`` is built lazily.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager, nullcontext
from datetime import date
from functools import partial
from http import HTTPStatus
from typing import cast
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import SecretStr

from app import __version__, display, status, ui
from app.agent.journal import Journal
from app.agent.meta_filter import Filters
from app.agent.reconcile import AlpacaTape
from app.agent.record import Records
from app.agent.service import AgentService
from app.api import (
    accounts,
    added_symbols,
    agents,
    alerts,
    analysis,
    assistant,
    backfill,
    backtest,
    backtest_runs,
    backups,
    bars,
    board,
    calendar,
    chat,
    data_settings,
    demo,
    drawings,
    equity_compare,
    equity_plan,
    equity_sweep,
    equity_worlds,
    etf_lab,
    evaluate,
    evaluation,
    event_research,
    expressions,
    forecast,
    halts,
    health,
    hindsight,
    hindsight_compare,
    hindsight_fund,
    hindsight_known,
    hindsight_periods,
    home,
    ideas,
    income_tax,
    indicators,
    jobs,
    journal,
    journal_days,
    lanes,
    layouts,
    leaderboard,
    learn,
    lifecycle,
    live,
    machines,
    macro,
    market_goal,
    markets,
    mortgage,
    mortgage_history,
    mortgage_refinance,
    news,
    notify,
    optimal,
    passport,
    phone,
    plane,
    planner,
    practice,
    privacy_settings,
    quality,
    quotes,
    ranking,
    recommendations,
    regime,
    relations,
    research,
    research_universe,
    reviews,
    risk,
    scan,
    scenario,
    scenario_constant,
    scenario_map,
    scenarios,
    schematic,
    screens,
    seasonality,
    sectors,
    setup_history,
    simulate,
    spread,
    strategies,
    symbol_notes,
    symbols,
    synthetic,
    templates,
    tracked,
    trade_exits,
    trade_plan,
    trade_size,
    trend_portfolio,
    volatility,
    wall,
    watchlist_runs,
    watchlists,
    why,
    withdraw,
    withdraw_retire,
    withdraw_risk,
    withdraw_study,
)
from app.api import agent as agent_research
from app.api import day as day_api
from app.api import follow_ups as follow_ups_api
from app.api import inbox as inbox_api
from app.api import ledger as ledger_api
from app.api import ledger_allocation as ledger_allocation_api
from app.api import ledger_costs as ledger_costs_api
from app.api import ledger_decisions as ledger_decisions_api
from app.api import ledger_employer as ledger_employer_api
from app.api import ledger_explain as ledger_explain_api
from app.api import ledger_goals as ledger_goals_api
from app.api import ledger_guard as ledger_guard_api
from app.api import ledger_month as ledger_month_api
from app.api import ledger_mortgage as ledger_mortgage_api
from app.api import ledger_one_day as ledger_one_day_api
from app.api import ledger_overview as ledger_overview_api
from app.api import ledger_papers as ledger_papers_api
from app.api import ledger_performance as ledger_performance_api
from app.api import ledger_rules as ledger_rules_api
from app.api import ledger_sale as ledger_sale_api
from app.api import ledger_sales as ledger_sales_api
from app.api import ledger_stress as ledger_stress_api
from app.api import ledger_tax_year as ledger_tax_year_api
from app.api import ledger_var as ledger_var_api
from app.api import ledger_wait as ledger_wait_api
from app.api import ledger_worth as ledger_worth_api
from app.api import ledger_year_end as ledger_year_end_api
from app.api import (
    odds as odds_api,
)
from app.api import (
    settings as settings_api,
)
from app.api import symbol_page as symbol_page_api
from app.api import today as today_api
from app.api.deps import LARGEST
from app.api.ranking_run import Ranking
from app.api.relations_run import Relations
from app.api.tracked import TrackedNotFoundError
from app.assistant.meter import Ledger
from app.backtest.family_returns import FamilyReturns
from app.backtest.python_loader import PythonStrategies
from app.config import Settings, get_settings
from app.data.alerts import Alert, AlertNotFoundError, AlertService, Fired, ResearchFeed
from app.data.auction_service import AuctionService
from app.data.backfill import BackfillQueue, FileLock
from app.data.bar_service import BarService
from app.data.board import BoardService, BoardStore, TelegramState
from app.data.cache.auction_cache import AuctionCache
from app.data.cache.bar_cache import BarCache
from app.data.cache.event_cache import EventCache
from app.data.cache.flow_cache import FlowCache
from app.data.cache.halt_cache import HaltCache
from app.data.cache.news_cache import NewsCache
from app.data.cache.spread_cache import SpreadCache
from app.data.calendar_events import (
    BOI_FILE,
    MACRO_FILE,
    CalendarRefresher,
    CalendarStore,
    boi_decisions,
    macro_events,
    offline_events,
)
from app.data.corporate_actions import CorporateActions
from app.data.flow_service import FlowService
from app.data.follow_ups import FollowUpService
from app.data.halt_feed import HaltFeed
from app.data.live import CRYPTO, LiveFeed, LiveFeeds
from app.data.news_service import NewsPoller, NewsService
from app.data.pairs import Rate
from app.data.providers.alpaca import AlpacaProvider, serves
from app.data.providers.base import DataProvider, ProviderError
from app.data.providers.fixtures import FixtureProvider
from app.data.providers.synthetic import SyntheticProvider
from app.data.providers.tiingo import TiingoProvider
from app.data.providers.yahoo import YahooProvider
from app.data.research import ResearchUniverse
from app.data.spread_profile import SpreadProfiles
from app.data.spread_service import SpreadService
from app.data.tase_search import RecordedTase, TaseFinder
from app.data.universe import Universe
from app.demo.day import DemoDay
from app.errors import ChartLabError, problem, register_error_handlers
from app.ledger.guard import GuardService, Said, telegram_text
from app.macro.boi import BoiSource
from app.macro.fixtures import MacroFixtureSource
from app.macro.service import MacroCache, MacroService
from app.models.bars import BarFrame, Interval
from app.models.layouts import layout_v1_to_v2
from app.models.symbols import SymbolInfo
from app.models.synthetic import is_synthetic
from app.notify import inbox_feed, telegram
from app.notify.service import Notifier, Outbox, zone_of
from app.phone import pairing
from app.phone.door import Door, Zipped
from app.planner.data import usd_ils
from app.privacy import ANTHROPIC_URL, apply_log_level
from app.settings_live import LiveSettings, settings_store
from app.storage import schema
from app.storage.added_symbols import AddedSymbols
from app.storage.backtest_runs import BacktestRuns
from app.storage.backup import BackupService
from app.storage.conversations import Conversations
from app.storage.decisions import Decisions
from app.storage.documents import DocumentStore
from app.storage.drawings import DrawingsRepository
from app.storage.follow_ups import FollowUps
from app.storage.inbox import Inbox
from app.storage.journal_tags import JournalTags
from app.storage.ledger import LedgerStore
from app.storage.marks import Marks
from app.storage.synthetic import SyntheticSymbols

API_PREFIX = "/api"

logger = logging.getLogger(__name__)


def build_providers(settings: Settings) -> list[DataProvider]:
    """Provider chain from ``DATA_PROVIDERS``; OFFLINE=1 serves committed fixtures only."""
    if settings.offline:
        return [FixtureProvider(settings.fixtures_dir)]
    providers: list[DataProvider] = []
    for provider_id in settings.data_providers:
        if provider_id == "yahoo":
            providers.append(YahooProvider())
        elif provider_id == "alpaca":
            key_id, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
            if key_id is None or secret is None:
                logger.info(
                    "Alpaca disabled: ALPACA_API_KEY_ID or ALPACA_API_SECRET_KEY is not set"
                )
                continue
            providers.append(AlpacaProvider(key_id.get_secret_value(), secret.get_secret_value()))
        elif provider_id == "tiingo":
            if settings.tiingo_api_key is None:
                logger.info("Tiingo disabled: TIINGO_API_KEY is not set")
                continue
            providers.append(TiingoProvider(settings.tiingo_api_key.get_secret_value()))
        else:
            logger.warning("Ignoring unknown data provider '%s' in DATA_PROVIDERS", provider_id)
    return providers


def build_live_feed(
    settings: Settings, providers: list[DataProvider], universe: Universe
) -> LiveFeeds | None:
    """Live prices from Alpaca's IEX stream (A3) and its crypto stream (E5), when Alpaca is among
    ``providers``. Neither opens a connection until a page subscribes one of its symbols."""
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    key_id, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
    if alpaca is None or key_id is None or secret is None:
        return None
    key, secret_key = key_id.get_secret_value(), secret.get_secret_value()

    def is_coin(symbol: str) -> bool:
        info = universe.resolve(symbol)
        return info is not None and info.always_open

    return LiveFeeds(
        LiveFeed(key, secret_key, alpaca.latest_trades),
        LiveFeed(key, secret_key, None, venue=CRYPTO),
        is_coin,
    )


def build_halt_feed(
    settings: Settings, providers: list[DataProvider], universe: Universe, cache: HaltCache
) -> HaltFeed | None:
    """The trading halts of the universe's US stocks and ETFs, recorded from Alpaca's stream of
    statuses while the app runs (E8), when Alpaca is among ``providers``; started here."""
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    key_id, secret = settings.alpaca_api_key_id, settings.alpaca_api_secret_key
    if alpaca is None or key_id is None or secret is None:
        return None
    us = [i for i in universe.symbols if serves(i)]
    feed = HaltFeed(key_id.get_secret_value(), secret.get_secret_value(), cache, us, alpaca)
    feed.start()
    return feed


def build_corporate_actions(
    providers: list[DataProvider], service: BarService
) -> CorporateActions | None:
    """Alpaca's corporate actions against Yahoo's (A4b), when both are among ``providers``."""
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    if alpaca is None or not any(isinstance(p, YahooProvider) for p in providers):
        return None
    return CorporateActions(alpaca.corporate_actions, service.yahoo_actions)


def build_calendar(
    settings: Settings,
    providers: list[DataProvider],
    universe: Universe,
    watchlists_store: DocumentStore,
    earnings: DocumentStore,
) -> tuple[CalendarStore, CalendarRefresher | None]:
    """The calendar's events (LP1) and their daily refresh from Alpaca and Yahoo, started here;
    offline (fixtures only) or without either provider there is no refresh."""
    cache = EventCache(settings.chartlab_data_dir / "bars.db")
    fixtures = settings.fixtures_dir / "calendar" / "events.json"
    store = CalendarStore(
        cache,
        earnings,
        boi_decisions(BOI_FILE),
        macro_events(MACRO_FILE),
        offline=offline_events(fixtures) if settings.offline else None,
    )
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    yahoo = next((p for p in providers if isinstance(p, YahooProvider)), None)
    if settings.offline or (alpaca is None and yahoo is None):
        return store, None

    def symbols() -> list[SymbolInfo]:
        lists = watchlists.list_watchlists(universe, watchlists_store).watchlists
        names = {s for w in lists for c in w.sections for s in c.symbols}
        return [i for s in names if (i := universe.resolve(s)) is not None]

    refresher = CalendarRefresher(
        cache,
        symbols,
        alpaca=None if alpaca is None else alpaca.corporate_actions,
        yahoo=None if yahoo is None else yahoo.fetch_earnings,
        background=nullcontext if alpaca is None else alpaca.background,
    )
    refresher.start()
    return store, refresher


def build_backfill(
    settings: Settings,
    providers: list[DataProvider],
    service: BarService,
    universe: Universe,
    actions: CorporateActions | None,
    news_service: NewsService,
    back_to: Callable[[Interval], date],
    research: ResearchUniverse | None = None,
    research_since: Callable[[], date] = lambda: date(2016, 1, 1),
) -> BackfillQueue:
    """The backfill queue (E1), working unless OFFLINE=1 (fixtures need no queue: every reader
    loads them itself). Its Alpaca calls are background calls behind the chart's. The order flow
    of the marked symbols (E10) is one service: the queue downloads it, the bars read it; so are the
    official auctions of every US stock and ETF (E7); ``news_service`` downloads their headlines
    (E9)."""
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    bars_db = settings.chartlab_data_dir / "bars.db"
    service.flow = flow = FlowService(providers, FlowCache(bars_db))
    service.auctions = auctions = AuctionService(providers, AuctionCache(bars_db))
    queue = BackfillQueue(
        service,
        universe,
        DocumentStore(settings.chartlab_data_dir / "app.db", "backfill", ChartLabError),
        FileLock(settings.chartlab_data_dir / "backfill.lock"),
        actions=actions,
        flow=flow,
        auctions=auctions,
        news=news_service,
        background=nullcontext if alpaca is None else alpaca.background,
        back_to=back_to,
        research=research,
        research_since=research_since,
        research_fallback=None if alpaca is None else alpaca.fetch_daily_adjusted,
    )
    if not settings.offline:
        queue.open()
    return queue


def research_feed(
    research: ResearchUniverse | None, queue: BackfillQueue, service: BarService
) -> ResearchFeed | None:
    """The research universe for the nightly watchers (NT2): its members on a session, less those
    stored as missing, and their cached daily bars (the queue refreshes them after each close)."""
    if research is None:
        return None
    infos = {m.info.symbol: m.info for m in research.members}

    def members(day: date) -> list[SymbolInfo]:
        missing = queue.research_missing()
        return [infos[s] for s in research.on(day) if s in infos and s not in missing]

    def daily(info: SymbolInfo, tail: int) -> BarFrame | None:
        cached = service.cached(info, Interval.D1, tail)
        return None if cached is None else cached.frame

    return ResearchFeed(lambda: queue.research_loading, members, daily, infos.get)


def build_news_poll(
    providers: list[DataProvider],
    universe: Universe,
    news_service: NewsService,
    every_s: Callable[[], float],
) -> NewsPoller | None:
    """Every five minutes, the new headlines of the universe's US stocks and ETFs (E9), when
    Alpaca is among ``providers``; started here."""
    if not any(isinstance(p, AlpacaProvider) for p in providers):
        return None
    poll = NewsPoller(news_service, [i for i in universe.symbols if serves(i)], every_s)
    poll.start()
    return poll


class OutOfRangeError(ValueError):
    pass


def _in_range(text: str) -> float | int:
    """A JSON number within ``LARGEST`` (``json.loads``'s hook); NaN and infinities fail too."""
    value = int(text) if text.lstrip("-").isdigit() else float(text)
    if not abs(value) <= LARGEST:
        raise OutOfRangeError(text[:24])
    return value


Next = Callable[[Request], Awaitable[Response]]


async def _numbers_in_range(request: Request, call_next: Next) -> Response:
    """Refuse a JSON body with a number beyond ``LARGEST`` or not finite: it would overflow into
    infinities, ``NaN`` and 500s deep in a computation (V4-6)."""
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind == "application/json" or (kind.startswith("application/") and kind.endswith("+json")):
        try:
            json.loads(
                await request.body(),
                parse_float=_in_range,
                parse_int=_in_range,
                parse_constant=_in_range,
            )
        except OutOfRangeError as exc:
            detail = f"{exc}: every number must be finite and within ±1e15"
            status = HTTPStatus.UNPROCESSABLE_ENTITY
            return problem(request, status, detail, "validation_error", errors=[])
        except (ValueError, RecursionError):
            pass  # not JSON, or nested past the parser: the route's parsing says so
    return await call_next(request)


#: What a page may do (DH1, ADR 0291): run and load only what this server gives, and speak to it
#: alone, so text that found its way into a page (a CSV, a headline) runs nothing and sends nothing
#: out. Pictures are drawn in the page too (a PNG export, a background), and a formula's small fonts
#: are inside the style sheet: ``data:`` and ``blob:``, which reach no other host. A formula places
#: its letters by ``style`` attributes; those are allowed, a style sheet or a script in it is not.
_PAGE_POLICY = (
    "default-src 'self'; style-src-attr 'unsafe-inline'; img-src 'self' data: blob:; "
    "font-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'"
)
#: Swagger's page (``/api/docs``) is an inline script and its library from one host.
_DOCS_POLICY = (
    "default-src 'self'; script-src 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src data: https://fastapi.tiangolo.com; frame-ancestors 'none'"
)


async def _guarded(request: Request, call_next: Next) -> Response:
    """The browser's protections on every answer (DH1): the policy above, no page of another site
    around this one, no guessed types, and no address given to a site a link opens."""
    response = await call_next(request)
    docs = request.url.path == f"{API_PREFIX}/docs"
    response.headers["Content-Security-Policy"] = _DOCS_POLICY if docs else _PAGE_POLICY
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


async def _let_in(request: Request, call_next: Next) -> Response:
    """The phone's port has its own rules (PH1, ADR 0320); every other one is this machine's."""
    door: Door = request.app.state.door
    if door.at(request):
        return await door.answer(request, call_next)
    return await _local_only(request, call_next)


async def _local_only(request: Request, call_next: Next) -> Response:
    """Answer this machine only (ADR 0056): another Host name is a page whose DNS name was pointed
    at 127.0.0.1 (rebinding); a change with another Origin is another site's page (CSRF: a POST
    without a body needs no CORS preflight). Tools that send no Origin pass."""
    hosts: list[str] = request.app.state.allowed_hosts
    try:  # the raw header: Starlette reads one it cannot parse as the server's own address
        host = urlsplit(f"//{request.headers.get('host', '')}").hostname
    except ValueError:  # an unclosed "[" of an IPv6 address
        host = None
    if host not in hosts:
        return problem(request, HTTPStatus.BAD_REQUEST, "Invalid host header", "invalid_host")
    origin = request.headers.get("origin")
    unsafe = request.method not in ("GET", "HEAD", "OPTIONS")
    if unsafe and origin is not None and not _own_page(request, origin):
        detail = f"A change from {origin} is refused: open the app from this machine"
        return problem(request, HTTPStatus.FORBIDDEN, detail, "foreign_origin")
    return await call_next(request)


def _own_page(request: Request, origin: str) -> bool:
    """A page of the app's own frontend (an allowed host on a port of ``CHARTLAB_CORS_ORIGINS``)
    or of this backend (``/api/docs``); another local server's page is not."""
    try:
        page = urlsplit(origin)
        port = page.port
    except ValueError:  # an unclosed "[" or a port past 65535
        return False
    if page.netloc == request.headers.get("host"):
        return True
    return page.hostname in request.app.state.allowed_hosts and port in request.app.state.ports


def close_stores(app: FastAPI) -> None:
    """Close the connections to ``app.db`` an app opened (a throw-away app, before its data
    directory is deleted)."""
    app.state.status.stop()  # first: its thread reads every service below
    app.state.relations.stop()  # its thread starts planner jobs
    app.state.research_agent.stop()  # and this one
    app.state.ranking.stop()  # and this one
    app.state.leaderboard_jobs.stop_all()  # its thread writes to the stores
    app.state.planner_jobs.stop_all()  # its thread reads the bar cache
    app.state.guard.stop()  # and this one, which writes to the notifier, the inbox and the ledger
    app.state.backfill.stop()  # and this one to both databases; it closes its own store
    app.state.spread_profiles.stop()  # and this one to bars.db
    app.state.alerts.stop()  # its thread writes to its store, then closes it
    app.state.notifier.stop()  # after the alerts, which hand it their firings
    app.state.follow_ups.close()  # after the alerts' thread, which plays them
    app.state.board.close()  # and this one, which writes its rows
    app.state.agent_service.stop()  # and this one to the journal and its stores
    app.state.records.stop()  # and this one to its store, which it closes
    app.state.filters.stop()  # and this one to its store and the trials
    app.state.backups.stop()  # and this one reads both databases
    app.state.inbox.close()  # after every thread that writes it
    app.state.ledger.close()
    app.state.demo_day.stop()
    app.state.marks.close()
    feeds = (app.state.live_feed, app.state.halt_feed, app.state.news_poll)
    for feed in (*feeds, app.state.calendar_refresher):
        if feed is not None:
            feed.stop()
    stores = (
        "drawings",
        "layouts",
        "templates",
        "screens",
        "screen_results",
        "field_values",
        "expressions",
        "settings_store",
        "watchlists",
        "scenarios",
        "strategies",
        "research",
        "ideas",
        "trials",
        "backtest_runs",
        "etf_lab",
        "relations_store",
        "ranking_store",
        "day_entries",
        "journal_days",
        "earnings",
        "news_seen",
        "practice",
        "leaderboard",
        "agents",
        "agent_journal",
        "decisions",
        "journal_tags",
        "meter",
        "agent_notes",
        "agent_boards",
        "explanations",
        "reviews",
        "synthetic",
        "added_symbols",
        "event_studies",
        "agent_runs",
        "conversations",
        "symbol_notes",
        "tracked_plans",
    )
    for name in stores:
        getattr(app.state, name).close()


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """On shutdown: stop the background jobs and close ``app.db`` and the Claude client."""
    yield
    tasks = list(app.state.chat_live.values())  # answers still streaming (XY8)
    for task in tasks:
        task.cancel()
    if tasks:  # each saves what it has before app.db closes
        await asyncio.wait(tasks, timeout=5)
    close_stores(app)
    if app.state.claude is not None:
        app.state.claude.close()
    if app.state.claude_async is not None:
        await app.state.claude_async.close()


def create_app(settings: Settings | None = None) -> FastAPI:  # noqa: PLR0915 - a service a line
    """Build the ASGI app. Tests pass their own ``settings``; production uses the environment."""
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    app = FastAPI(
        title="ChartLab API",
        version=__version__,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        lifespan=_lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.chartlab_cors_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["*"],
    )

    app.state.allowed_hosts = settings.chartlab_allowed_hosts
    app.state.ports = {urlsplit(o).port for o in settings.chartlab_cors_origins}
    app.middleware("http")(_numbers_in_range)
    app.middleware("http")(_let_in)
    app.middleware("http")(_guarded)  # after the two above: runs before them, for a refusal too
    app.add_middleware(Zipped)
    register_error_handlers(app)

    app_db = settings.chartlab_data_dir / "app.db"
    # AB3: before any store opens it, app.db at the code's schema version (backed up and
    # migrated if older), or refused if newer (ADR 0176).
    opened = schema.ensure(app_db)
    # DEF0's one settings document; DEF5: read by revision whenever a value is needed (live),
    # and the start-up values (providers, Offline) taken from it once, here (ADR 0129).
    app.state.settings_store = settings_store(app_db, settings_api.SettingsNotFoundError)
    app.state.live = live_settings = LiveSettings(app.state.settings_store, settings)
    schema.finish(opened, live_settings.backup_policy())
    settings = settings.model_copy(
        update={"offline": live_settings.offline(), "data_providers": live_settings.providers()}
    )  # as ``app.settings_live.started`` (the scripts' side)
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.synthetic = synthetic_symbols = SyntheticSymbols(app_db)
    app.state.added_symbols = added_store = AddedSymbols(app_db)
    universe = Universe.load(settings.universe_file).with_extra(synthetic_symbols, added_store)
    app.state.universe = universe
    synthetic.fill_pair_calendars(synthetic_symbols, universe)
    app.state.research_universe = ResearchUniverse.load(settings.research_dir, universe)
    app.state.macro_service = macro_service = MacroService(
        MacroCache(settings.chartlab_data_dir / "bars.db"),
        [MacroFixtureSource(settings.fixtures_dir)] if settings.offline else [BoiSource()],
        ttl_s=live_settings.macro_ttl_s,
    )

    def source_daily(symbol: str) -> tuple[BarFrame, bool, tuple[str, ...]]:
        """A shuffled copy's source: a market symbol's daily history (resolved again each time)."""
        info = universe.resolve(symbol)
        if info is None or is_synthetic(info):
            raise ProviderError(f"{symbol} is not a market symbol in the universe")
        cached = cast("BarService", app.state.bar_service).daily(info)
        return cached.frame, cached.stale, cached.warnings

    providers = build_providers(settings)  # one rate limit and one priority gate for both
    app.state.live_feed = live_feed = build_live_feed(settings, providers, universe)
    bar_cache = BarCache(settings.chartlab_data_dir / "bars.db")
    bar_cache.drop_cleared()  # the last run's Clear the bars cache can no longer be undone
    yahoo = next((p for p in providers if isinstance(p, YahooProvider)), None)
    recorded = RecordedTase(settings.fixtures_dir)
    app.state.tase_finder = (
        TaseFinder(recorded.search, recorded.details, providers[0].fetch_daily)
        if settings.offline
        else None
        if yahoo is None
        else TaseFinder(yahoo.search, yahoo.details, yahoo.fetch_daily)
    )
    app.state.bar_service = BarService(
        universe,
        bar_cache,
        providers,
        refresh_ttl_s=live_settings.refresh_ttl_s,
        minute_ttl_s=live_settings.minute_ttl_s,
        provider_limits=not settings.offline,
        synthetic=SyntheticProvider(synthetic_symbols.definition, macro_service.get, source_daily),
        live=live_feed,
    )

    def pair_rate() -> Rate:
        """Shekels per dollar for a pair of a shekel and a dollar leg (LP7): the one rate (DEF5)."""
        source = live_settings.get().market_data.fx_source
        fx = usd_ils(cast("BarService", app.state.bar_service), macro_service, universe, source)
        return Rate(fx.days, fx.values)

    app.state.bar_service.usd_ils = pair_rate
    app.state.halt_cache = app.state.bar_service.halts = halt_cache = HaltCache(
        settings.chartlab_data_dir / "bars.db"
    )
    app.state.halt_feed = build_halt_feed(settings, providers, universe, halt_cache)
    app.state.corporate_actions = build_corporate_actions(providers, app.state.bar_service)
    app.state.news = app.state.bar_service.news = news_service = NewsService(
        providers, NewsCache(settings.chartlab_data_dir / "bars.db")
    )
    app.state.backfill = build_backfill(
        settings,
        providers,
        app.state.bar_service,
        universe,
        app.state.corporate_actions,
        news_service,
        live_settings.back_to,
        app.state.research_universe,
        live_settings.research_since,
    )
    app.state.news_poll = build_news_poll(
        providers, universe, news_service, live_settings.news_poll_s
    )
    spread_cache = SpreadCache(settings.chartlab_data_dir / "bars.db")
    app.state.spread_service = spread_service = SpreadService(providers, spread_cache)
    app.state.spread_profiles = SpreadProfiles(spread_service.source, spread_cache)
    app.state.drawings = DrawingsRepository(app_db)
    app.state.layouts = DocumentStore(
        app_db, "layouts", layouts.LayoutNotFoundError, steps=(layout_v1_to_v2,)
    )
    app.state.watchlists = DocumentStore(app_db, "watchlists", watchlists.WatchlistNotFoundError)
    app.state.templates = DocumentStore(app_db, "templates", templates.TemplateNotFoundError)
    app.state.screens = DocumentStore(app_db, "screens", screens.ScreenNotFoundError)
    app.state.expressions = DocumentStore(
        app_db, "expressions", expressions.ExpressionNotFoundError
    )
    app.state.screen_results = DocumentStore(app_db, "screen_results", screens.ScreenNotFoundError)
    app.state.field_values = screens.FieldValuesCache(  # XY4's watchlist columns
        lambda symbol: screens.values_of(symbol, app.state.bar_service, universe)
    )
    display.use_settings(live_settings.get())  # the backend's text (DEF1)
    apply_log_level(live_settings.get(), settings)  # Settings' log level over LOG_LEVEL (DEF11)
    seeds = DocumentStore(app_db, "seeds", ChartLabError)  # what was saved once (E0)
    watchlists.seed_sectors(app.state.watchlists, seeds, universe)
    watchlists.seed_funds(app.state.watchlists, seeds, universe)
    seeds.close()
    app.state.scenarios = DocumentStore(app_db, "scenarios", scenarios.ScenarioNotFoundError)
    app.state.strategies = DocumentStore(app_db, "strategies", strategies.StrategyNotFoundError)
    app.state.research = DocumentStore(app_db, "research", research.ResearchNotFoundError)
    app.state.ideas = DocumentStore(app_db, "ideas", ideas.IdeaNotFoundError)
    app.state.trials = DocumentStore(app_db, "trials", ChartLabError)
    app.state.backtest_runs = BacktestRuns(app_db)  # XY2
    app.state.etf_lab = DocumentStore(app_db, "etf_lab", ChartLabError)  # QB2b's Every setting
    app.state.day_entries = DocumentStore(app_db, "day_entries", ChartLabError)  # DT5
    app.state.journal_days = DocumentStore(  # XY4's daily notes
        app_db, "journal_days", journal_days.JournalDayNotFoundError
    )
    app.state.earnings = DocumentStore(app_db, "earnings", ChartLabError)  # DT8
    app.state.news_seen = DocumentStore(app_db, "news_seen", ChartLabError)  # DT8
    app.state.calendar, app.state.calendar_refresher = build_calendar(  # LP1
        settings, providers, universe, app.state.watchlists, app.state.earnings
    )
    app.state.practice = DocumentStore(app_db, "practice", practice.PracticeNotFoundError)
    app.state.leaderboard = DocumentStore(app_db, "leaderboard", leaderboard.RowNotFoundError)
    app.state.agents = DocumentStore(app_db, "agents", agents.AgentNotFoundError)
    app.state.agent_journal = Journal(app_db)  # after "agents": its triggers name it
    app.state.decisions = Decisions(app_db)  # DT13: the user's decision journal
    app.state.journal_tags = JournalTags(app_db)  # LP3: its tags, beside it
    app.state.meter = Ledger(app_db, live_settings.get)  # DEF7: what Claude cost, the budget
    app.state.leaderboard_jobs = leaderboard.Jobs()
    app.state.planner_jobs = jobs.Jobs()
    # QB3: each leaderboard row's out-of-sample excess returns, for its family tests.
    app.state.family_returns = FamilyReturns(settings.chartlab_data_dir / "leaderboard-returns")
    app.state.leaderboard_jobs.resume = partial(
        leaderboard.resume_run,
        store=app.state.leaderboard,
        jobs=app.state.leaderboard_jobs,
        trials=app.state.trials,
        service=app.state.bar_service,
        profiles=app.state.spread_profiles,
        returns=app.state.family_returns,
    )
    # AG7 (ADR 0098): Claude's explanations of tickets, and its reviews.
    app.state.explanations = DocumentStore(app_db, "explanations", ChartLabError)
    app.state.reviews = DocumentStore(app_db, "reviews", ChartLabError)
    app.state.relations_store = DocumentStore(app_db, "relations", ChartLabError)  # QB5
    app.state.relations = Relations(
        app.state.relations_store,
        settings.chartlab_data_dir / "relations",
        app.state.bar_service,
        app.state.backfill,
        app.state.research_universe,
        universe,
        app.state.planner_jobs,
        live_settings.get,
        live_settings.memory,
        thread=settings.relations_thread,
    )
    app.state.ranking_store = DocumentStore(app_db, "ranking", ChartLabError)  # QB8
    app.state.ranking = Ranking(
        app.state.ranking_store,
        app.state.bar_service,
        app.state.backfill,
        app.state.research_universe,
        universe,
        app.state.planner_jobs,
        app.state.trials,
        app.state.day_entries,
        live_settings.get,
        live_settings.memory,
        thread=settings.ranking_thread,
        spreads=app.state.spread_profiles.daily,
    )
    # NT5 (ADR 0168): the event studies, their saved results beside the trials.
    app.state.event_studies = DocumentStore(
        app_db, "event_studies", event_research.StudyNotFoundError
    )
    app.state.event_research = event_research.EventResearch(
        app.state.event_studies,
        app.state.bar_service,
        universe,
        app.state.watchlists,
        app.state.research_universe,
        app.state.backfill,
        app.state.calendar,
        app.state.calendar_refresher,
        app.state.spread_profiles,
        app.state.trials,
        app.state.planner_jobs,
        live_settings.get,
        live_settings.memory,
    )
    # UT4 (ADR 0189): the notification centre, written beside the outbox, never instead of it.
    app.state.inbox = inbox = Inbox(
        app_db, days=lambda: live_settings.get().notifications.inbox_days
    )
    # XY12 (ADR 0190): the real portfolio's ledger, typed or imported (Claude: XY16's switch).
    app.state.ledger = LedgerStore(app_db)
    app.state.marks = Marks(app_db)  # DC1 (ADR 0276)
    # PH1 (ADR 0320): the phones, and the one port they may use.
    phone_dir = settings.chartlab_data_dir / "phone"

    def phone_said(event: pairing.Event, key: str, name: str) -> None:
        inbox_feed.keep(inbox, inbox_feed.phone(event, key, name))

    app.state.door = Door(
        pairing.address(phone_dir),
        settings.chartlab_phone_port,
        pairing.Phones(phone_dir, phone_said),
    )
    app.state.demo_day = DemoDay(settings.chartlab_data_dir / "demo-day.txt")

    def rang(firings: Sequence[tuple[Fired, Alert]]) -> None:
        notifier.enqueue(firings)
        inbox_feed.keep(inbox, inbox_feed.firings(firings))

    # NT1 (ADR 0162): the Telegram outbox, handed each check's firings by the alerts.
    app.state.notifier = notifier = Notifier(
        Outbox(app_db),
        None if settings.offline else telegram.configured(settings),
        settings=live_settings.get,
        offline=live_settings.offline,
        active=lambda: sum(a.active for a in app.state.alerts.snapshot().alerts),
        decimals=lambda symbol: getattr(app.state.universe.resolve(symbol), "decimals", None),
        name=lambda symbol: getattr(app.state.universe.resolve(symbol), "display", symbol),
    )
    app.state.python_strategies = PythonStrategies(settings.strategies_dir)
    feed = research_feed(app.state.research_universe, app.state.backfill, app.state.bar_service)
    # NT4 (ADR 0167): each firing's paper shadow trade, played in the alerts' thread.
    app.state.follow_ups = FollowUpService(
        FollowUps(app_db),
        app.state.bar_service,
        live=live_feed,
        settings=live_settings.get,
        spreads=app.state.spread_profiles,
        research=feed,
        send=notifier.enqueue_follow_ups,
        kept=lambda lines: inbox_feed.keep(inbox, inbox_feed.follow_ups(lines)),
    )

    # NT6 (ADR 0169): the live board, written by the alerts' thread at the end of each check.
    def telegram_state() -> TelegramState:
        status = notifier.status()
        cap = live_settings.get().notifications.daily_cap
        return TelegramState(state=status.state, capped=status.sent_today >= cap)

    app.state.board = BoardService(
        BoardStore(app_db),
        live_feed,
        resolve=universe.resolve,
        telegram=telegram_state,
        price_s=lambda: live_settings.get().notifications.board_price_s,
    )
    app.state.alerts = AlertService(
        DocumentStore(app_db, "alerts", AlertNotFoundError),
        app.state.bar_service,
        live_feed,
        settings=lambda: live_settings.get().day_trading.alerts,
        breaks=lambda name: relations.watchlist_breaks(
            app.state.relations, app.state.watchlists, name
        ),
        drawings=lambda symbol: app.state.drawings.get(symbol).drawings,  # LP5
        notify=rang,
        notifications=lambda: live_settings.get().notifications,  # NT2's watchers
        scope=lambda scope: screens.scope_symbols(scope, universe, app.state.watchlists),
        sector=screens.sector_index(universe),
        sectors=screens.SECTORS,
        research=feed,
        zone=lambda: zone_of(live_settings.get().dates),
        strategies=app.state.python_strategies,  # NT3's strategy watchers
        follow=app.state.follow_ups,
        board=app.state.board,
    )
    held = app.state.alerts.snapshot()
    notifier.reconcile(held.log, {a.id: a for a in held.alerts})
    if settings.notify_thread:
        notifier.start()
    app.state.agent_notes = DocumentStore(app_db, "agent_notes", ChartLabError)
    app.state.agent_boards = DocumentStore(app_db, "agent_boards", ChartLabError)
    alpaca = next((p for p in providers if isinstance(p, AlpacaProvider)), None)
    app.state.tape = None if alpaca is None else AlpacaTape(alpaca)  # AG3's quotes and trades
    app.state.records = Records(  # AG5's model records, walked again in the background
        DocumentStore(app_db, "model_records", ChartLabError),
        app.state.strategies,
        app.state.leaderboard,
        app.state.bar_service,
        app.state.spread_profiles,
        thread=settings.agent_thread,
    )
    app.state.filters = Filters(  # AG6's meta-label filters, walked again in the background
        DocumentStore(app_db, "meta_filters", ChartLabError),
        app.state.strategies,
        app.state.leaderboard,
        app.state.bar_service,
        app.state.spread_profiles,
        app.state.trials,
        minimums=lambda: live_settings.get().agents.minimums(),  # noqa: PLW0108 - read each time
        thread=settings.agent_thread,
    )
    desk = agents.Desk(
        app.state.agents,
        app.state.agent_journal,
        app.state.strategies,
        app.state.bar_service,
        app.state.python_strategies,
        app.state.spread_profiles,
        app.state.tape,
        app.state.records,
    )
    app.state.agent_service = AgentService(
        desk,
        app.state.agent_notes,
        app.state.agent_boards,
        agents=lambda: live_settings.get().agents,
        thread=settings.agent_thread,
        noted=lambda made: inbox_feed.keep(inbox, inbox_feed.notes(made)),
    )

    def crossed(messages: Sequence[Said]) -> None:
        inbox.add(inbox_feed.portfolio(messages))
        if live_settings.get().portfolio.guard_telegram:
            notifier.enqueue_text(messages[0].key, telegram_text(len(messages)))

    # RM4 (ADR 0228): the real portfolio's rules, once a New York session after its close.
    held = (app.state.ledger, universe, app.state.bar_service)
    app.state.guard = GuardService(
        app.state.ledger.guard_state,
        app.state.ledger.save_guard_state,
        partial(ledger_guard_api.refresh, *held),
        lambda session, splits: ledger_guard_api.read(
            *held, macro_service, live_settings.get(), session, splits
        ),
        crossed,
        thread=settings.guard_thread,
    )
    app.state.backups = BackupService(
        settings.chartlab_data_dir,
        settings.backup_dir,
        thread=settings.backup_thread,
        policy=live_settings.backup_policy,
        failed=lambda text: inbox_feed.keep(
            inbox, inbox_feed.backup(text, date.today().isoformat())
        ),
    )
    app.state.secrets = tuple(
        v.get_secret_value()
        for v in vars(settings).values()
        if isinstance(v, SecretStr) and v.get_secret_value()
    )
    app.state.claude = None
    app.state.claude_async = None  # the chat's (XY8): the same key and host, streamed
    if settings.anthropic_api_key is not None:
        import anthropic  # noqa: PLC0415 - only with a key: the SDK adds ~1 s to the start

        app.state.claude = anthropic.Anthropic(
            api_key=settings.anthropic_api_key.get_secret_value(),
            base_url=ANTHROPIC_URL,  # Keys & privacy's host, whatever the environment says
        )
        app.state.claude_async = anthropic.AsyncAnthropic(
            api_key=settings.anthropic_api_key.get_secret_value(), base_url=ANTHROPIC_URL
        )
    app.state.conversations = Conversations(app_db)  # XY8
    app.state.chat_live = {}  # conversation id -> the task of its answer now streaming
    app.state.symbol_notes = DocumentStore(app_db, "symbol_notes", ChartLabError)  # SA1
    app.state.tracked_plans = DocumentStore(app_db, "tracked_plans", TrackedNotFoundError)  # TY10

    # NT7 (ADR 0170): the research agent's runs, proposals and holdout ledgers.
    app.state.agent_runs = DocumentStore(app_db, "agent_runs", ChartLabError)
    app.state.research_agent = agent_research.ResearchAgent(
        app.state.agent_runs,
        app.state.event_research,
        universe,
        app.state.trials,
        app.state.planner_jobs,
        live_settings.get,
        live_settings.memory,
        claude=lambda: app.state.claude,
        meter=app.state.meter,
        secrets=lambda: app.state.secrets,
        notifier=notifier,
        market=agent_research.market_bars(app.state.bar_service, universe),
        thread=settings.research_agent_thread,
    )

    def runs() -> list[str]:
        """The long runs going on, by name."""
        names = {
            "relations": "Relations",
            "ranking": "Ranking",
            "agent": "Research agent",
            "events": "Events",
            "screen": "Screener",
            "machine": "State machine",
        }
        going = [
            names.get(kind, "Planner")
            for kind, job in list(app.state.planner_jobs.last.items())
            if job.ended is None
        ]
        board = app.state.leaderboard_jobs.running()
        return [*dict.fromkeys(going), *([] if board is None else ["Strategy boards"])]

    # DH8 (ADR 0298): the background services' state, for the Status page and the dot.
    parts = status.Parts(
        settings=live_settings,
        offline=settings.offline,
        history=app.state.backfill,
        news=app.state.news_poll,
        calendar=app.state.calendar_refresher,
        halts=app.state.halt_feed,
        alerts=app.state.alerts,
        telegram=notifier,
        accounts=app.state.agent_service,
        guard=app.state.guard,
        backups=app.state.backups,
        prices=live_feed,
        board=app.state.board,
        spreads=app.state.spread_profiles,
        runs=runs,
    )
    app.state.status = status.Monitor(
        parts,
        settings.chartlab_data_dir / "status.json",
        lambda messages: inbox_feed.keep(inbox, messages),
        secrets=lambda: app.state.secrets,
        thread=settings.status_thread,
    )

    for router in (
        health.router,
        symbols.router,
        added_symbols.router,
        synthetic.router,
        bars.router,
        backfill.router,
        quotes.router,
        wall.router,
        spread.router,
        live.router,
        indicators.router,
        learn.router,
        drawings.router,
        layouts.router,
        templates.router,
        screens.router,
        watchlists.router,
        analysis.router,
        forecast.router,
        volatility.router,
        trade_exits.router,
        trade_plan.router,
        setup_history.router,
        scan.router,
        trade_size.router,
        journal.router,
        journal_days.router,
        odds_api.router,
        risk.router,
        regime.router,
        seasonality.router,
        macro.router,
        planner.router,
        market_goal.router,
        hindsight.router,
        hindsight_compare.router,
        hindsight_fund.router,
        hindsight_known.router,
        hindsight_periods.router,
        home.router,
        income_tax.router,
        equity_compare.router,
        equity_plan.router,
        equity_sweep.router,
        equity_worlds.router,
        scenario.router,
        mortgage.router,
        mortgage_history.router,
        mortgage_refinance.router,
        scenario_constant.router,
        scenario_map.router,
        scenarios.router,
        strategies.router,
        assistant.router,
        backtest_runs.router,
        chat.router,
        backtest.router,
        research.router,
        event_research.router,
        agent_research.router,
        research_universe.router,
        relations.router,
        ranking.router,
        quality.router,
        sectors.router,
        optimal.router,
        etf_lab.router,
        markets.router,
        ideas.router,
        evaluate.router,
        watchlist_runs.router,
        agents.router,
        accounts.router,
        lifecycle.router,
        evaluation.router,
        backups.router,
        recommendations.router,
        why.router,
        reviews.router,
        halts.router,
        calendar.router,
        symbol_notes.router,
        tracked.router,
        withdraw_risk.router,
        inbox_api.router,
        demo.router,
        today_api.router,
        day_api.router,
        symbol_page_api.router,
        ledger_api.router,
        ledger_performance_api.router,
        ledger_allocation_api.router,
        ledger_costs_api.router,
        ledger_decisions_api.router,
        ledger_guard_api.router,
        ledger_month_api.router,
        ledger_mortgage_api.router,
        ledger_one_day_api.router,
        ledger_overview_api.router,
        ledger_explain_api.router,
        ledger_papers_api.router,
        ledger_sale_api.router,
        ledger_employer_api.router,
        ledger_goals_api.router,
        ledger_rules_api.router,
        ledger_sales_api.router,
        ledger_stress_api.router,
        ledger_var_api.router,
        ledger_tax_year_api.router,
        ledger_wait_api.router,
        ledger_year_end_api.router,
        ledger_worth_api.router,
        alerts.router,
        board.router,
        phone.router,
        expressions.router,
        lanes.router,
        machines.router,
        plane.router,
        schematic.router,
        notify.router,
        follow_ups_api.router,
        news.router,
        practice.router,
        leaderboard.router,
        trend_portfolio.router,
        passport.router,
        jobs.router,
        simulate.router,
        withdraw.router,
        withdraw_study.router,
        withdraw_retire.router,
        settings_api.router,
        data_settings.router,
        privacy_settings.router,
    ):
        app.include_router(router, prefix=API_PREFIX)
    ui.mount(app, settings.chartlab_ui_dir)  # last: every API route first
    return app


def __getattr__(name: str) -> FastAPI:
    """Lazy ``app.main:app`` for launchers that predate ``--factory`` (e.g. a ``dev.ps1`` still in
    memory while it pulls this version). Importing the module stays side-effect free."""
    if name == "app":
        return create_app()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
