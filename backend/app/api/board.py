"""``/api/board`` - the live board (NT6, ADR 0169): every active watcher x symbol, its state and
its distance to firing (``app.data.board``).

* ``GET /api/board``: the snapshot, from the rows the last checks stored (no check runs).
* ``GET /api/board/events``: server-sent events. The first is ``snapshot`` (the same body); then
  ``changes``, each with only the rows written, the keys removed, the prices and Telegram's state
  that changed. Every event's ``id`` is ``<boot>:<seq>``: a page reconnecting with
  ``Last-Event-ID`` from this process and not behind the removals kept goes on with ``changes``
  after its number (an empty one, so it knows it is current); any other takes a new ``snapshot``.
* ``PUT /api/board/{alert_id}/{symbol}``: pause or mute one row (a symbol inside a watcher).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from contextlib import suppress
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Header, Path, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict

from app.api.deps import get_alerts
from app.data.alerts import Alert, AlertService
from app.data.board import BoardChanges, BoardService, BoardSnapshot

router = APIRouter(tags=["board"])

HEARTBEAT_S = 15.0
FLUSH_S = 0.25

AlertId = Annotated[str, Path(min_length=1, max_length=64)]
Symbol = Annotated[str, Path(min_length=1, max_length=20)]


def get_board(request: Request) -> BoardService:
    return cast("BoardService", request.app.state.board)


class BoardRowIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paused: bool | None = None
    muted: bool | None = None


@router.get("/board", response_model=BoardSnapshot)
def get_board_snapshot(board: Annotated[BoardService, Depends(get_board)]) -> BoardSnapshot:
    """Every row as its last check left it, the symbols' prices and Telegram's state."""
    return board.snapshot()


def _event(name: str, boot: str, seq: int, body: BaseModel) -> str:
    data = json.dumps(body.model_dump(mode="json"), separators=(",", ":"))
    return f"event: {name}\nid: {boot}:{seq}\ndata: {data}\n\n"


def resume_from(board: BoardService, last_event_id: str | None) -> int | None:
    """The sequence number a reconnecting page goes on after (None: it takes a snapshot)."""
    if not last_event_id:
        return None
    boot, _, seq = last_event_id.partition(":")
    if boot != board.boot or not seq.isdigit():
        return None
    return int(seq)


async def events(
    board: BoardService,
    last_event_id: str | None,
    *,
    flush_s: float = FLUSH_S,
    heartbeat_s: float = HEARTBEAT_S,
) -> AsyncGenerator[str]:
    """One subscriber's events, until it is closed (module docstring)."""
    loop = asyncio.get_running_loop()
    wake = asyncio.Event()

    def notify() -> None:  # from the alerts' and the board's threads
        with suppress(RuntimeError):  # the loop is closed: the server is shutting down
            loop.call_soon_threadsafe(wake.set)

    with board.subscribe(notify):
        seq = resume_from(board, last_event_id)
        first = None if seq is None else board.since(seq)
        if first is None:
            snapshot = board.snapshot()
            seq = snapshot.seq
            yield _event("snapshot", board.boot, seq, snapshot)
        else:
            seq = first.seq
            yield _event("changes", board.boot, seq, first)
        while True:
            wake.clear()
            got: BoardChanges | None = board.since(seq)
            if got is None:  # fell behind the removals kept
                snapshot = board.snapshot()
                seq = snapshot.seq
                yield _event("snapshot", board.boot, seq, snapshot)
            elif got.seq > seq:
                seq = got.seq
                yield _event("changes", board.boot, seq, got)
            try:
                await asyncio.wait_for(wake.wait(), heartbeat_s)
            except TimeoutError:
                yield ": keep-alive\n\n"
                continue
            await asyncio.sleep(flush_s)  # a check's rows and a round's prices as one event


_EVENTS: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Server-sent events: `snapshot` and `changes` (see the module's text)",
        "content": {"text/event-stream": {}},
    }
}


@router.get("/board/events", response_model=None, responses=_EVENTS)
async def get_board_events(
    board: Annotated[BoardService, Depends(get_board)],
    last_event_id: Annotated[str | None, Header(max_length=80)] = None,
) -> StreamingResponse:
    """The board as a stream of changes (module docstring)."""
    return StreamingResponse(
        events(board, last_event_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.put(
    "/board/{alert_id}/{symbol}",
    response_model=Alert,
    responses={404: {"description": "No alert with this id (problem+json)"}},
)
def set_board_row(
    alert_id: AlertId,
    symbol: Symbol,
    body: BoardRowIn,
    service: Annotated[AlertService, Depends(get_alerts)],
) -> Alert:
    """Pause or mute one symbol of a watcher. Muted: Telegram only (the firing is still logged,
    toasted and followed); resumed: it takes its state afresh, nothing from the pause fires."""
    return service.set_symbol(alert_id, symbol, paused=body.paused, muted=body.muted)
