"""FastAPI dependencies giving routers access to the services built in ``create_app``."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from fastapi import Request

from app.agent.journal import Journal
from app.assistant.claude import ClaudeNotConfiguredError
from app.backtest.family_returns import FamilyReturns
from app.backtest.python_loader import PythonStrategies
from app.data.alerts import AlertService
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.cache.halt_cache import HaltCache
from app.data.corporate_actions import CorporateActions
from app.data.halt_feed import HaltFeed
from app.data.live import Live
from app.data.news_service import NewsService
from app.data.spread_profile import SpreadProfiles
from app.data.spread_service import SpreadService
from app.data.universe import Universe
from app.macro.service import MacroService
from app.models.calc import Calc
from app.storage.backtest_runs import BacktestRuns
from app.storage.backup import BackupService
from app.storage.documents import DocumentStore
from app.storage.drawings import DrawingsRepository
from app.storage.synthetic import SyntheticSymbols

#: The largest number a request may carry: far above what a screen sends (1e12), far below an
#: overflow (ADR 0056).
LARGEST = 1e15

if TYPE_CHECKING:
    from collections.abc import Callable

    import anthropic

    from app.agent.meta_filter import Filters
    from app.agent.reconcile import Tape
    from app.agent.record import Records
    from app.agent.service import AgentService
    from app.api.agent import ResearchAgent
    from app.api.leaderboard import Jobs
    from app.assistant.meter import Ledger
    from app.models.settings import Agents, Equity, Planner
    from app.notify.service import Notifier
    from app.settings_live import LiveSettings


def get_universe(request: Request) -> Universe:
    return cast("Universe", request.app.state.universe)


def get_bar_service(request: Request) -> BarService:
    return cast("BarService", request.app.state.bar_service)


def get_spread_service(request: Request) -> SpreadService:
    return cast("SpreadService", request.app.state.spread_service)


def get_spread_profiles(request: Request) -> SpreadProfiles:
    return cast("SpreadProfiles", request.app.state.spread_profiles)


def get_live_feed(request: Request) -> Live | None:
    """None when live prices are off (no Alpaca keys, or OFFLINE=1)."""
    return cast("Live | None", request.app.state.live_feed)


def get_news_service(request: Request) -> NewsService:
    return cast("NewsService", request.app.state.news)


def get_earnings(request: Request) -> DocumentStore:
    """The user's earnings dates, one document a symbol (DT8)."""
    return cast("DocumentStore", request.app.state.earnings)


def get_news_seen(request: Request) -> DocumentStore:
    """The newest headline the News tab showed, one document a symbol (DT8)."""
    return cast("DocumentStore", request.app.state.news_seen)


def get_halt_cache(request: Request) -> HaltCache:
    return cast("HaltCache", request.app.state.halt_cache)


def get_alerts(request: Request) -> AlertService:
    return cast("AlertService", request.app.state.alerts)


def get_notifier(request: Request) -> Notifier:
    return cast("Notifier", request.app.state.notifier)


def get_halt_feed(request: Request) -> HaltFeed | None:
    """None when no halt is being recorded (no Alpaca keys, or OFFLINE=1)."""
    return cast("HaltFeed | None", request.app.state.halt_feed)


def get_corporate_actions(request: Request) -> CorporateActions | None:
    """None without both Alpaca and Yahoo among the providers (no keys, or OFFLINE=1)."""
    return cast("CorporateActions | None", request.app.state.corporate_actions)


def get_backfill(request: Request) -> BackfillQueue:
    return cast("BackfillQueue", request.app.state.backfill)


def get_drawings(request: Request) -> DrawingsRepository:
    return cast("DrawingsRepository", request.app.state.drawings)


def get_layouts(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.layouts)


def get_watchlists(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.watchlists)


def get_scenarios(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.scenarios)


def get_strategies(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.strategies)


def get_python_strategies(request: Request) -> PythonStrategies:
    return cast("PythonStrategies", request.app.state.python_strategies)


def get_macro_service(request: Request) -> MacroService:
    return cast("MacroService", request.app.state.macro_service)


def get_synthetic(request: Request) -> SyntheticSymbols:
    return cast("SyntheticSymbols", request.app.state.synthetic)


def get_claude(request: Request) -> anthropic.Anthropic:
    """The Claude client, built from ``ANTHROPIC_API_KEY`` in ``.env`` (none: Claude is off)."""
    client = cast("anthropic.Anthropic | None", request.app.state.claude)
    if client is None:
        raise ClaudeNotConfiguredError(
            "Claude is off: put ANTHROPIC_API_KEY=<your key> in the .env file at the repo root "
            "and restart the app"
        )
    return client


def get_meter(request: Request) -> Ledger:
    """What Claude cost this month, and the plan of a task's call (DEF7)."""
    return cast("Ledger", request.app.state.meter)


def get_secrets(request: Request) -> tuple[str, ...]:
    """Every key in ``.env`` (``Settings``' secrets): what a request to Claude must never carry."""
    return cast("tuple[str, ...]", request.app.state.secrets)


def get_memory(request: Request) -> float:
    """The most memory one request may take, in bytes (Settings > Storage, DEF5; ADR 0056)."""
    return cast("LiveSettings", request.app.state.live).memory()


def get_research(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.research)


def get_ideas(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.ideas)


def get_trials(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.trials)


def get_backtest_runs(request: Request) -> BacktestRuns:
    return cast("BacktestRuns", request.app.state.backtest_runs)


def get_etf_lab(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.etf_lab)


def get_agents(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.agents)


def get_agent_journal(request: Request) -> Journal:
    return cast("Journal", request.app.state.agent_journal)


def get_tape(request: Request) -> Tape | None:
    """SIP's quotes and trades for a reconciliation (AG3); None without Alpaca."""
    return cast("Tape | None", getattr(request.app.state, "tape", None))


def get_backups(request: Request) -> BackupService:
    return cast("BackupService", request.app.state.backups)


def get_agent_service(request: Request) -> AgentService:
    return cast("AgentService", request.app.state.agent_service)


def get_running(request: Request) -> Callable[[str], str | None]:
    """The accounts' ``running``, for the strategies, which they import."""
    return get_agent_service(request).running


def get_untest(request: Request) -> Callable[[str], None]:
    """The research agent's ``untest``, for the boards, which it imports."""
    return cast("ResearchAgent", request.app.state.research_agent).untest


def get_records(request: Request) -> Records:
    return cast("Records", request.app.state.records)


def get_agent_settings(request: Request) -> Agents:
    """Settings > Agents as saved now (DEF7)."""
    return cast("LiveSettings", request.app.state.live).get().agents


def get_interest(request: Request) -> Calc:
    """The interest a new live account's idle cash earns: Settings > Calculations' (BT1)."""
    return cast("LiveSettings", request.app.state.live).get().calculations.interest()


def get_planner_settings(request: Request) -> Planner:
    """Settings > Planner as saved now (DEF8)."""
    return cast("LiveSettings", request.app.state.live).get().planner


def get_equity_settings(request: Request) -> Equity:
    """Settings > Equity as saved now (DEF9)."""
    return cast("LiveSettings", request.app.state.live).get().equity


def get_filters(request: Request) -> Filters:
    return cast("Filters", request.app.state.filters)


def get_practice(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.practice)


def get_leaderboard(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.leaderboard)


def get_family_returns(request: Request) -> FamilyReturns:
    return cast("FamilyReturns", request.app.state.family_returns)


def get_leaderboard_jobs(request: Request) -> Jobs:
    return cast("Jobs", request.app.state.leaderboard_jobs)


def get_explanations(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.explanations)


def get_reviews(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.reviews)
