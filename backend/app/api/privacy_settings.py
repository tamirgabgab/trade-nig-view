"""Settings > Keys & privacy and About's diagnostics (DEF11, ADR 0141).

``GET /api/settings/privacy``: each key set or not (never a key) with its command, and where the
backend sends what (:mod:`app.privacy`). ``GET /api/diagnostics``: the facts About copies (the
versions, the data folder, the keys as yes or no, the settings that differ from the defaults).
"""

from __future__ import annotations

import platform
import sys
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ValidationError

from app import __version__, privacy
from app.api.data_settings import get_live
from app.api.settings import get_settings_store
from app.models.settings import SCHEMA_VERSION, AppSettings
from app.settings_live import NAME, LiveSettings, read_settings
from app.storage.documents import DocumentStore
from app.storage.schema import code_commit, file_version

router = APIRouter(tags=["settings"])


class KeyOut(BaseModel):
    id: privacy.KeyId
    name: str
    #: Only whether it is in ``.env``: never the key.
    set: bool
    env: list[str]
    command: str
    used_for: str


class DestinationOut(BaseModel):
    name: str
    host: str
    sends: str
    when: str
    key: privacy.KeyId | None


class PrivacyOut(BaseModel):
    keys: list[KeyOut]
    destinations: list[DestinationOut]
    #: ``LOG_LEVEL`` of ``.env``: the level when Settings chose none.
    env_log_level: str


@router.get("/settings/privacy", response_model=PrivacyOut)
def privacy_status(live: Annotated[LiveSettings, Depends(get_live)]) -> PrivacyOut:
    """The keys' state and what leaves the machine; never a key."""
    keys = privacy.keys_set(live.env)
    return PrivacyOut(
        keys=[KeyOut(**vars(k), set=keys[k.id]) for k in privacy.KEYS],
        destinations=[DestinationOut(**vars(d)) for d in privacy.DESTINATIONS],
        env_log_level=live.env.log_level.upper(),
    )


class DiagnosticsOut(BaseModel):
    app: str
    python: str
    os: str
    data_dir: str
    keys: dict[str, bool]
    offline: bool
    providers: list[str]
    log_level: str
    revision: int
    #: False: the saved document could not be read, and the defaults are in use.
    settings_readable: bool
    schema_version: int
    #: The commit of the running code, and the schema version of ``app.db`` (AB3).
    commit: str
    app_db_version: int
    #: Each setting that differs from its default, by its path (``chart.grid``).
    changed: dict[str, Any]


def _leaves(value: object, path: str = "") -> dict[str, object]:
    """A dumped document's values by path; a list is one value."""
    if not isinstance(value, dict):
        return {path: value}
    out: dict[str, object] = {}
    for key, inner in cast("dict[str, object]", value).items():
        out |= _leaves(inner, f"{path}.{key}" if path else key)
    return out


@router.get("/diagnostics", response_model=DiagnosticsOut)
def diagnostics(
    live: Annotated[LiveSettings, Depends(get_live)],
    store: Annotated[DocumentStore, Depends(get_settings_store)],
) -> DiagnosticsOut:
    """What About's Copy diagnostics copies; the keys as yes or no only."""
    env = live.env
    try:  # a broken document is when a bug report needs this most
        settings, readable = read_settings(store).settings, True
    except (ValidationError, ValueError):
        settings, readable = AppSettings(), False
    now = _leaves(settings.model_dump(mode="json"))
    default = _leaves(AppSettings().model_dump(mode="json"))
    return DiagnosticsOut(
        app=__version__,
        python=sys.version.split()[0],
        os=platform.platform(),
        data_dir=str(env.chartlab_data_dir.resolve()),
        keys=privacy.keys_set(env),
        offline=live.offline(),
        providers=live.providers(),
        log_level=privacy.log_level(settings, env),
        revision=store.revision(NAME),
        settings_readable=readable,
        schema_version=SCHEMA_VERSION,
        commit=code_commit(),
        app_db_version=file_version(env.chartlab_data_dir / "app.db"),
        changed={path: v for path, v in now.items() if default.get(path, ...) != v},
    )
