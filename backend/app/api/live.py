"""``GET /api/live`` - live prices as server-sent events (A3, ADR 0060).

One stream per page. Its events:

- ``status``: ``{"state", "detail", "streamed", "polled"}`` - ``connecting``, ``live`` or
  ``error``, and which symbols come trade by trade and which from the 5 s snapshot;
- ``ticks``: ``[{"symbol", "time", "price", "regular", "day"}]`` - the last price-setting IEX
  trade (a coin's: quote midpoint) of each symbol that moved since the last event, at most every
  ``FLUSH_S``; ``time`` is the trade's own (UTC epoch seconds), ``regular`` whether it lies in a
  regular session, ``day`` the session it is of (New York's date; a coin's: the UTC date).

IEX is one venue: these prices move the chart's forming bar and the watchlist, and are never
stored. Without Alpaca keys (or with ``OFFLINE=1``) the answer is 204, which tells the browser's
``EventSource`` not to try again.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator, Sequence
from contextlib import suppress
from dataclasses import asdict
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import StreamingResponse

from app.api.deps import get_live_feed, get_universe
from app.data.live import Live, Status, live_priced
from app.data.universe import Universe

router = APIRouter(tags=["live"])

MAX_SYMBOLS = 100
FLUSH_S = 0.25
HEARTBEAT_S = 15.0


def _event(name: str, data: object) -> str:
    return f"event: {name}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


async def events(
    feed: Live,
    symbols: Sequence[str],
    *,
    flush_s: float = FLUSH_S,
    heartbeat_s: float = HEARTBEAT_S,
) -> AsyncGenerator[str]:
    """The event stream of one subscriber, until it is closed."""
    loop = asyncio.get_running_loop()
    wake = asyncio.Event()

    def notify() -> None:  # called from the feed's threads
        with suppress(RuntimeError):  # the loop is closed: the server is shutting down
            loop.call_soon_threadsafe(wake.set)

    with feed.subscribe(symbols, notify):
        seq, status = 0, None
        while True:
            wake.clear()
            seq, ticks, now = feed.since(seq, symbols)
            if now != status:
                status: Status | None = now
                yield _event("status", asdict(now))
            if ticks:
                yield _event("ticks", [asdict(t) for t in ticks])
            try:
                await asyncio.wait_for(wake.wait(), heartbeat_s)
            except TimeoutError:
                yield ": keep-alive\n\n"
                continue
            await asyncio.sleep(flush_s)  # let a burst of trades become one event


def watched(universe: Universe, symbols: str) -> list[str]:
    """The symbols of a request that have live prices, in its order, each once."""
    found = (universe.resolve(s) for s in symbols.split(",")[:MAX_SYMBOLS] if s.strip())
    return list(dict.fromkeys(i.symbol for i in found if i is not None and live_priced(i)))


@router.get(
    "/live",
    response_model=None,
    responses={
        200: {
            "description": "Server-sent events: `status` and `ticks` (see the module's text)",
            "content": {"text/event-stream": {}},
        },
        204: {"description": "Live prices are off: no Alpaca keys, or OFFLINE=1"},
    },
)
async def get_live(
    universe: Annotated[Universe, Depends(get_universe)],
    feed: Annotated[Live | None, Depends(get_live_feed)],
    symbols: Annotated[
        str,
        Query(max_length=2000, description="Comma-separated, the most important first"),
    ],
) -> Response:
    """Live prices of ``symbols`` (US stocks and ETFs, and coins; the rest are left out): the
    first 30 stocks over all the open pages come trade by trade, the others every 5 s; a coin's
    price is its latest quote's midpoint."""
    if feed is None:
        return Response(status_code=HTTPStatus.NO_CONTENT)
    return StreamingResponse(
        events(feed, watched(universe, symbols)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
