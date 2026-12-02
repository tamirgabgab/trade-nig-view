"""``/api/practice`` - trading by hand in a replay (P4 B6, ADR 0049).

The user's orders, each placed on the bar the replay shows, fill at the next bar's open, as the
backtester's signals do: ``buy`` goes long (from a short: a reversal), ``sell`` goes short (from a
long: a reversal), ``close`` goes flat; an order may carry its own stop, % from its fill. The run
goes through the same engine at the tab's capital, costs and position size, from the practice's
first bar to the replay's cursor (a position still open closes at the cursor's close). Asked to
compare, the strategy in the tab and buy-and-hold run over the same bars. A practice is not a
configuration of rules: it is not counted among the trials. Ended sessions are kept
(``DocumentStore("practice")``).
"""

from __future__ import annotations

import itertools
import uuid
from datetime import UTC, date, datetime
from http import HTTPStatus
from typing import Annotated, Literal, Self

import numpy as np
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field, ValidationError, model_validator

from app.api.backtest import (
    BacktestSettings,
    TradeOut,
    engine_settings,
    halt_note,
    require_forecast,
    trades_out,
)
from app.api.deps import get_bar_service, get_practice, get_python_strategies, get_spread_profiles
from app.api.strategies import Times, bar_index, bar_times, signals_of, source_of
from app.backtest.metrics import Metrics
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.backtest.runs import TooFewBarsError, hold, trade
from app.backtest.signals import SIGNAL_NAMES, Signals
from app.backtest.strategy import Exits, PythonStrategy, Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.errors import ChartLabError
from app.models.bars import Interval
from app.models.layouts import DocumentName
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

router = APIRouter(tags=["practice"])

Time = str | int  # as /api/bars gives times
At = date | int  # a bar asked for: its day, or its epoch seconds


class PracticeNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "practice_not_found"


class Order(BaseModel):
    time: At = Field(description="The bar it was placed on (as /api/bars): it fills at the next")
    action: Literal["buy", "sell", "close"]
    stop_pct: float | None = Field(default=None, gt=0, le=100, description="% from the fill")


class PracticeRequest(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    strategy: Strategy = Field(description="The tab's: its profile and size; compared at the end")
    interval: Interval | None = None
    settings: BacktestSettings = Field(default_factory=BacktestSettings)
    start: At = Field(description="The practice's first bar")
    cursor: At = Field(description="The last bar shown")
    orders: list[Order] = Field(
        default_factory=list[Order], max_length=10_000, description="In the order placed, forward"
    )
    compare: bool = Field(default=False, description="The strategy and buy-and-hold too")

    @model_validator(mode="after")
    def _forward(self) -> Self:
        """A replay moves forward: an order on a bar before an earlier order's was placed with
        hindsight."""
        keys = [_key(o.time) for o in self.orders]
        if any(b < a for a, b in itertools.pairwise(keys)):
            raise ValueError("orders: each on the bar of the one before it or later")
        return self


def _key(t: At) -> int:
    return t if isinstance(t, int) else (t - date(1970, 1, 1)).days * 86_400


class PracticeResult(BaseModel):
    symbol: str
    interval: Interval
    bars: int
    you: Metrics
    trades: list[TradeOut] = Field(description="Yours; one still open closes at the cursor")
    open_at_end: bool
    unsized: int = Field(
        description="Entries with no size: a fixed risk without a stop %, or a volatility target "
        "or a VaR cap before its history"
    )
    halt_note: str | None = Field(
        default=None, description="Your fills a trading halt moved, as in /backtest"
    )
    time: Times
    equity: list[float]
    buy_and_hold: Metrics = Field(description="Over the same bars: no strategy in it")
    buy_and_hold_equity: list[float]
    strategy: Metrics | None = Field(default=None, description="Only once compared")
    strategy_equity: list[float] | None = None


def run_practice(
    body: PracticeRequest, service: BarService, files: PythonStrategies, profiles: SpreadProfiles
) -> PracticeResult:
    """The user's orders through the engine (module docstring)."""
    profile = PROFILES[body.strategy.profile]
    bars, source = source_of(body.symbol, profile, body.interval, None, service)
    interval, info = source.interval, bars.symbol
    end = bar_index(bars.frame.time, body.cursor) + 1  # nothing after the cursor is known
    first = bar_index(bars.frame.time, body.start)
    if not 0 <= first < end - 1:  # a return needs two bars
        raise TooFewBarsError(
            "Step forward: a practice needs two bars, from its first to the cursor"
        )
    frame = bars.frame.take(slice(0, end))
    n = len(frame)
    flags = {name: np.zeros(n, dtype=np.bool_) for name in SIGNAL_NAMES}
    stops = np.full(n, np.nan)
    for order in body.orders:  # in the order placed: a later one on the same bar wins
        t = bar_index(frame.time, order.time)
        if t < first or t >= n - 1:
            continue  # before the practice, or no bar after it to fill at yet
        for column in flags.values():
            column[t] = False
        long_, short = order.action == "buy", order.action == "sell"
        flags["long_entry"][t], flags["short_exit"][t] = long_, not short
        flags["short_entry"][t], flags["long_exit"][t] = short, not long_
        stops[t + 1] = order.stop_pct or np.nan  # the entry fills at the next bar
    # By hand: the tab's size, no exits but each order's stop, no cap on the trades.
    by_hand = PythonStrategy.model_construct(
        profile=body.strategy.profile,
        module="practice",
        params={},
        description="",
        sizing=body.strategy.sizing,
        exits=Exits(on_opposite=False),
        max_trades=10_000,
    )
    settings = engine_settings(body.settings, profile, profiles, service)
    require_forecast(settings, by_hand, info, frame, interval)
    you = trade(
        frame,
        interval,
        profile,
        info,
        Signals(*(flags[name] for name in SIGNAL_NAMES)),
        by_hand,
        settings,
        first,
        stops=stops,
    )
    times = bar_times(frame.time, interval)
    held_equity, held = hold(frame, first, settings, info)
    result = PracticeResult(
        symbol=info.symbol,
        interval=interval,
        bars=n - first,
        you=you.metrics,
        trades=trades_out(you.result.trades, times),
        open_at_end=you.result.open_at_end,
        unsized=you.result.decisions.unsized,
        halt_note=halt_note(you.result.decisions.halted),
        time=times[first:],
        equity=you.result.equity.tolist(),
        buy_and_hold=held,
        buy_and_hold_equity=held_equity.tolist(),
    )
    if not body.compare:
        return result
    signals = signals_of(body.strategy, source, files).head(n)
    rival = trade(frame, interval, profile, info, signals, body.strategy, settings, first)
    return result.model_copy(
        update={"strategy": rival.metrics, "strategy_equity": rival.result.equity.tolist()}
    )


@router.post("/practice/run", response_model=PracticeResult)
def practice_run(
    body: PracticeRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
) -> PracticeResult:
    """The practice so far (``compare``: against the strategy and buy-and-hold)."""
    return run_practice(body, service, files, profiles)


# --- Sessions -------------------------------------------------------------------------------------


class Session(BaseModel):
    request: PracticeRequest
    saved_at: str
    you: Metrics
    strategy: Metrics
    buy_and_hold: Metrics
    first: Time
    last: Time


class SessionOut(BaseModel):
    id: str
    revision: int
    session: Session


@router.post("/practice/sessions", response_model=SessionOut)
def save_session(
    body: PracticeRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    store: Annotated[DocumentStore, Depends(get_practice)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
) -> SessionOut:
    """End a practice: compare it, and keep it."""
    request = body.model_copy(update={"compare": True})
    r = run_practice(request, service, files, profiles)
    assert r.strategy is not None  # noqa: S101 - compare
    now = datetime.now(UTC)
    session = Session(
        request=request,
        saved_at=now.isoformat(timespec="seconds"),
        you=r.you,
        strategy=r.strategy,
        buy_and_hold=r.buy_and_hold,
        first=r.time[0],
        last=r.time[-1],
    )
    name = f"{now.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    document: Document = {
        "schema_version": SCHEMA_VERSION,
        "session": session.model_dump(mode="json"),
    }
    revision, _ = store.put(name, 0, document)
    return SessionOut(id=name, revision=revision, session=session)


@router.get("/practice/sessions", response_model=list[SessionOut])
def list_sessions(store: Annotated[DocumentStore, Depends(get_practice)]) -> list[SessionOut]:
    """The kept sessions, newest first."""
    out: list[SessionOut] = []
    for name, revision, _, document in sorted(store.list(), key=lambda row: row[0], reverse=True):
        try:
            out.append(
                SessionOut(
                    id=name, revision=revision, session=Session.model_validate(document["session"])
                )
            )
        except (KeyError, ValidationError):
            continue  # a document this version cannot read hides no other
    return out


@router.delete(
    "/practice/sessions/{session_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={404: {"description": "No session with this id (problem+json)"}},
)
def delete_session(
    session_id: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_practice)],
) -> None:
    store.delete(session_id, revision)
