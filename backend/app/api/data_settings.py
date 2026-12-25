"""Settings > Market data and Storage's read-only facts and actions (DEF5, ADR 0129).

``GET /api/settings/status``: each provider and whether its key is set (never the key), the chain
that runs now and the one the app started with, the values ``.env`` gives where the document has
none, the files' sizes and the dollar rate now. ``POST /api/bars-cache/clear`` and ``/undo``:
Clear the bars cache (what can be downloaded again) and put it back.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app import privacy
from app.api.deps import get_agents, get_backups, get_bar_service, get_macro_service, get_universe
from app.config import Settings, get_settings
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.errors import ChartLabError
from app.macro.service import MacroService
from app.models.settings import ProviderId
from app.planner.data import FxSource, usd_ils
from app.settings_live import LiveSettings
from app.storage.backup import BackupService
from app.storage.documents import DocumentStore

router = APIRouter(tags=["settings"])

#: What each provider's key needs (Settings > Keys & privacy's list); Yahoo has none.
KEYS: dict[ProviderId, str | None] = {
    "yahoo": None,
    "alpaca": privacy.KEY["alpaca"].command,
    "tiingo": privacy.KEY["tiingo"].command,
}


class ProviderOut(BaseModel):
    id: ProviderId
    #: "none": it needs no key. Only whether a key is there: never the key.
    key: Literal["set", "not set", "none"]
    #: How to set the key (null: none needed).
    command: str | None
    #: In the chain that runs now.
    active: bool


class DefaultsOut(BaseModel):
    """``.env``'s values: what a field the document leaves empty means."""

    providers: list[str]
    refresh_s: float
    macro_s: float
    backup_dir: str | None


class SizesOut(BaseModel):
    """Bytes on disk."""

    app_db: int
    bars_db: int
    backups: int


class RateOut(BaseModel):
    day: dt.date
    rate: float
    source: Literal["boi", "yahoo"]


class StatusOut(BaseModel):
    providers: list[ProviderOut]
    #: The provider order and Offline the app started with: a document that differs waits for a
    #: restart (the screen compares at once).
    started_providers: list[str]
    offline: bool
    #: ``OFFLINE=1`` in the environment: Offline is on whatever Settings says.
    offline_forced: bool
    defaults: DefaultsOut
    sizes: SizesOut
    usd_ils: RateOut | None
    can_undo_clear: bool


class ClearOut(BaseModel):
    bars: int = Field(description="The bars moved aside (or back, after an undo)")
    can_undo: bool


def get_live(request: Request) -> LiveSettings:
    return cast("LiveSettings", request.app.state.live)


def _size(path: Path) -> int:
    """A SQLite file with its write-ahead log."""
    return sum(p.stat().st_size for p in (path, Path(f"{path}-wal")) if p.exists())


def _rate(
    source: FxSource, service: BarService, macro: MacroService, universe: Universe
) -> RateOut | None:
    """The dollar now, from ``source``, with its day and where that day came from."""
    try:
        fx = usd_ils(service.cache_only(), macro, universe, source)
    except ChartLabError:
        return None
    day = int(fx.days[-1])
    yahoo = fx.market_from is not None and day >= fx.market_from
    return RateOut(
        day=dt.date(1970, 1, 1) + dt.timedelta(days=day),
        rate=float(fx.values[-1]),
        source="yahoo" if yahoo else "boi",
    )


@router.get("/settings/status", response_model=StatusOut)
def settings_status(
    live: Annotated[LiveSettings, Depends(get_live)],
    started: Annotated[Settings, Depends(get_settings)],
    service: Annotated[BarService, Depends(get_bar_service)],
    backups: Annotated[BackupService, Depends(get_backups)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    fx_source: Annotated[
        Literal["boi", "yahoo"] | None,
        Query(description="The rate's source (the screen's, before it is saved); null: Settings'"),
    ] = None,
) -> StatusOut:
    """What Settings shows beside the fields; read-only, and never a key."""
    env = live.env
    keys = privacy.keys_set(env)
    active = set(service.provider_ids)
    data = env.chartlab_data_dir
    status = backups.status()
    return StatusOut(
        providers=[
            ProviderOut(
                id=pid,
                key="none" if command is None else "set" if keys[pid] else "not set",
                command=command,
                active=pid in active,
            )
            for pid, command in KEYS.items()
        ],
        started_providers=list(started.data_providers),
        offline=started.offline,
        offline_forced=env.offline,
        defaults=DefaultsOut(
            providers=list(env.data_providers),
            refresh_s=env.refresh_ttl_s,
            macro_s=env.macro_ttl_s,
            backup_dir=None if env.backup_dir is None else str(env.backup_dir),
        ),
        sizes=SizesOut(
            app_db=_size(data / "app.db"),
            bars_db=_size(data / "bars.db"),
            backups=sum(b.size for b in status.found),
        ),
        usd_ils=_rate(fx_source or live.get().market_data.fx_source, service, macro, universe),
        can_undo_clear=service.can_undo_clear(),
    )


@router.post("/bars-cache/clear", response_model=ClearOut)
def clear_bars_cache(
    service: Annotated[BarService, Depends(get_bar_service)],
    agents: Annotated[DocumentStore, Depends(get_agents)],
) -> ClearOut:
    """Move every series that can be downloaded again aside (Yahoo's intraday bars older than
    Yahoo serves and a stopped symbol's daily ones stay); strategies, accounts, settings and every
    other table are untouched."""
    used: set[str] = set()
    for *_, document in agents.list():
        definition = cast("dict[str, dict[str, list[str]] | None]", document["definition"])
        used |= set((definition.get("trend") or {}).get("symbols", []))
    return ClearOut(bars=service.clear_cache(used), can_undo=True)


@router.post("/bars-cache/undo", response_model=ClearOut)
def undo_clear_bars_cache(
    service: Annotated[BarService, Depends(get_bar_service)],
) -> ClearOut:
    """Put the last clear's bars back (nothing after a restart: ``bars`` is 0)."""
    return ClearOut(bars=service.undo_clear(), can_undo=False)
