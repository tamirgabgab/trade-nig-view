"""``/api/backtest/runs`` - the saved backtest runs (XY2, ADR 0173).

``POST /backtest`` saves every finished run (``save``); these list them, reopen one exactly as it
was (its response as saved, never run again, so never a new trial), name and keep one outside the
Recent cap, and delete one with Undo.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from http import HTTPStatus
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, TypeAdapter

from app.api.deps import get_backtest_runs
from app.backtest.examples import EXAMPLES
from app.backtest.python_loader import PythonStrategies, PythonStrategyNotFoundError
from app.backtest.strategy import PythonStrategy, RulesStrategy, Strategy
from app.errors import ChartLabError
from app.storage.backtest_runs import BacktestRuns, Row
from app.storage.documents import DocumentStore

router = APIRouter(tags=["backtest"])

_STRATEGY: TypeAdapter[RulesStrategy | PythonStrategy] = TypeAdapter(Strategy)
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No saved run with this id (problem+json)"}
}


class SavedRunNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "saved_run_not_found"


class RunSummary(BaseModel):
    """What the list shows of a run, without opening it."""

    symbol: str
    interval: str
    strategy: str = Field(description="The saved strategy's name, a Python file's, or 'Unsaved'")
    profile: str
    first: str | int = Field(description="The first bar traded, as /api/bars gives times")
    last: str | int
    bars: int
    capital: float
    total_return: float
    buy_and_hold_return: float
    sharpe: float | None
    max_drawdown: float
    trades: int
    code: str | None = Field(description="A Python strategy's file hash (12 hex); null: rules")


class SavedRunRow(BaseModel):
    id: int
    ran_at: datetime
    name: str | None = Field(description="Given with Keep; null: a Recent run")
    kept: bool = Field(description="Kept outside the Recent cap (50)")
    size: int = Field(description="Bytes the run takes, compressed")
    summary: RunSummary


class SavedRun(SavedRunRow):
    request: dict[str, Any] = Field(description="The POST /backtest body it ran with")
    response: dict[str, Any] = Field(
        description="The BacktestResponse as it was then (a field added later may be missing)"
    )


class SavedRunPatch(BaseModel):
    name: str | None = Field(default=None, max_length=80)
    kept: bool


def _out(row: Row) -> SavedRunRow:
    return SavedRunRow(
        id=row.id,
        ran_at=datetime.fromtimestamp(row.ran_at).astimezone(),
        name=row.name,
        kept=row.kept,
        size=row.size,
        summary=RunSummary.model_validate(row.summary),
    )


def strategy_name(strategy: Strategy, strategies: DocumentStore) -> str:
    """The saved strategy or the example with these very rules (a draft edited since: none),
    else a Python strategy's file, else 'Unsaved'."""
    for name, example in EXAMPLES.items():
        if example == strategy:
            return name
    for name, _, _, doc in strategies.list():
        try:
            if _STRATEGY.validate_python(doc.get("strategy")) == strategy:
                return name
        except ValueError:
            continue
    return strategy.module if isinstance(strategy, PythonStrategy) else "Unsaved"


def code_hash(strategy: Strategy, files: PythonStrategies) -> str | None:
    if not isinstance(strategy, PythonStrategy):
        return None
    try:
        return hashlib.sha256(files.load(strategy.module).path.read_bytes()).hexdigest()[:12]
    except PythonStrategyNotFoundError:
        return None


def save(
    runs: BacktestRuns,
    request: dict[str, Any],
    response: BaseModel,
    strategy: Strategy,
    strategies: DocumentStore,
    files: PythonStrategies,
) -> int:
    """Save a finished run (``POST /backtest``'s request and response)."""
    body = response.model_dump_json()
    r = json.loads(body)
    key = hashlib.sha256(json.dumps(request, sort_keys=True).encode() + body.encode()).hexdigest()
    times = r["time"]
    summary = RunSummary(
        symbol=r["symbol"],
        interval=r["interval"],
        strategy=strategy_name(strategy, strategies),
        profile=strategy.profile,
        first=times[0],
        last=times[-1],
        bars=r["bars"],
        capital=request["settings"]["capital"],
        total_return=r["strategy"]["total_return"],
        buy_and_hold_return=r["buy_and_hold"]["total_return"],
        sharpe=r["strategy"]["sharpe"],
        max_drawdown=r["strategy"]["max_drawdown"],
        trades=r["strategy"]["trades"],
        code=code_hash(strategy, files),
    )
    return runs.add(key, request, summary.model_dump(mode="json"), body)


Runs = Annotated[BacktestRuns, Depends(get_backtest_runs)]


@router.get("/backtest/runs", response_model=list[SavedRunRow])
def list_runs(runs: Runs) -> list[SavedRunRow]:
    """Kept and Recent runs, newest first."""
    return [_out(row) for row in runs.list()]


@router.get("/backtest/runs/{run_id}", response_model=SavedRun, responses=_NOT_FOUND)
def get_run(run_id: int, runs: Runs) -> Response:
    """A run as it was: its request and its response as saved (not validated again, so a run
    saved before a field was added still opens)."""
    found = runs.get(run_id)
    if found is None:
        raise SavedRunNotFoundError(f"No saved run {run_id}")
    row, request, response = found
    head = _out(row).model_dump_json()[:-1]  # without its closing brace
    body = f'{head},"request":{json.dumps(request)},"response":{response}}}'
    return Response(content=body, media_type="application/json")


@router.patch("/backtest/runs/{run_id}", response_model=SavedRunRow, responses=_NOT_FOUND)
def patch_run(run_id: int, body: SavedRunPatch, runs: Runs) -> SavedRunRow:
    """Keep a run under a name (outside the cap), rename it, or let it go back to Recent."""
    name = (body.name or "").strip() or None
    row = runs.update(run_id, name if body.kept else None, body.kept)
    if row is None:
        raise SavedRunNotFoundError(f"No saved run {run_id}")
    return _out(row)


@router.delete(
    "/backtest/runs/{run_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses=_NOT_FOUND,
)
def delete_run(run_id: int, runs: Runs) -> None:
    """Delete a run; ``restore`` puts it back within the hour."""
    if not runs.delete(run_id):
        raise SavedRunNotFoundError(f"No saved run {run_id}")


@router.post("/backtest/runs/{run_id}/restore", response_model=SavedRunRow, responses=_NOT_FOUND)
def restore_run(run_id: int, runs: Runs) -> SavedRunRow:
    """Undo a delete."""
    row = runs.restore(run_id)
    if row is None:
        raise SavedRunNotFoundError(f"No saved run {run_id} to put back")
    return _out(row)
