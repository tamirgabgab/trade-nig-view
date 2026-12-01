"""``GET /api/halts`` - the trading halts of the universe's US stocks and ETFs (E8, ADR 0078):
each one still halted, and each one resumed in the last minutes, for the badges of the watchlist
and of the chart's legend. Recorded from Alpaca's stream of statuses while the app runs
(``app.data.halt_feed``); without Alpaca's keys (or with ``OFFLINE=1``) nothing is recorded and
``state`` is ``off``.
"""

from __future__ import annotations

import math
import time
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_halt_cache, get_halt_feed
from app.data.cache.halt_cache import HaltCache
from app.data.halt_feed import DELAY_S, HaltFeed

router = APIRouter(tags=["halts"])

OPEN_S = 16 * 3600
"""A halt without a recorded resumption is shown this long after it began at most (the app may
have been closed when it resumed)."""
RESUMED_S = 5 * 60
"""A resumption is shown this long after it came."""


class HaltOut(BaseModel):
    symbol: str
    kind: Literal["halt", "luld"] = Field(description="A halt, or a LULD volatility pause")
    reason: str = Field(description="The exchange's reason, as it gave it")
    start: float = Field(description="UTC epoch seconds, the SIP's time")
    end: float | None = Field(description="Its resumption, the SIP's time (null: still halted)")


class HaltsOut(BaseModel):
    state: Literal["off", "connecting", "live", "error"] = Field(
        description="The recording: off without Alpaca's keys (or offline)"
    )
    detail: str
    delay_s: int = Field(description="How late the statuses come (the delayed feed's minutes)")
    halts: list[HaltOut]


@router.get("/halts", response_model=HaltsOut)
def get_halts(
    cache: Annotated[HaltCache, Depends(get_halt_cache)],
    feed: Annotated[HaltFeed | None, Depends(get_halt_feed)],
) -> HaltsOut:
    """Each symbol still halted (begun in the last 16 hours) and each resumed in the last 5
    minutes since its resumption came, in the order they began."""
    now = time.time()
    state, detail = ("off", "") if feed is None else feed.status
    return HaltsOut(
        state=state,
        detail=detail,
        delay_s=DELAY_S,
        halts=[
            HaltOut(
                symbol=symbol,
                kind="luld" if h.kind == "luld" else "halt",
                reason=h.reason,
                start=h.start,
                end=None if math.isnan(h.end) else h.end,
            )
            for symbol, h in cache.recent(now - OPEN_S, now - DELAY_S - RESUMED_S)
        ],
    )
