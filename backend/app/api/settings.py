"""``/api/settings`` - the app's one settings document (DEF0, ADR 0119): the display settings and
the user's own defaults, stored in ``app.db`` (so they are in the daily backup and survive a
cleared browser)."""

from __future__ import annotations

from contextlib import suppress
from http import HTTPStatus
from pathlib import Path
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Query, Request, Response

from app import display
from app.config import Settings
from app.config import get_settings as get_env
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.indicators.registry import InvalidParamsError, UnknownIndicatorError, resolve_params
from app.models.settings import (
    SCHEMA_VERSION,
    AppSettings,
    IndicatorDefaults,
    SettingsDocument,
    SettingsUpdate,
)
from app.privacy import apply_log_level
from app.settings_live import NAME, read_settings
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["settings"])

_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile in another window: read it again (problem+json)"}
}


class SettingsNotFoundError(ChartLabError):
    """Never saved (or deleted meanwhile): only ``DELETE`` meets it, and ignores it."""

    status = HTTPStatus.NOT_FOUND
    code = "settings_not_found"


class BackupFolderError(ChartLabError):
    """Settings > Storage's second folder cannot take the backups (DEF5)."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "backup_folder"


def check_backup_dir(chosen: str | None, data_dir: Path) -> None:
    """A second folder must be absolute, exist, take a file, and lie outside the data folder
    (a copy beside the first one would go with it)."""
    if chosen is None:
        return
    folder = Path(chosen)
    if not folder.is_absolute():
        raise BackupFolderError(f"The second folder must be a full path: {chosen}")
    if not folder.is_dir():
        raise BackupFolderError(f"No such folder: {chosen}")
    if folder.resolve().is_relative_to(data_dir.resolve()):
        raise BackupFolderError("The second folder must be outside the data folder")
    probe = folder / ".chartlab-write-test"
    try:
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as exc:
        raise BackupFolderError(f"The folder cannot be written to: {chosen}") from exc


def check_indicator_defaults(
    chosen: dict[str, IndicatorDefaults], stored: dict[str, IndicatorDefaults]
) -> None:
    """Each indicator's my default this save changes must be one the registry takes: a known
    indicator, its params within their limits, its styles on its outputs (a dash on a line only).
    An unchanged entry is not checked, so a registry change never blocks another setting."""
    for indicator_id, mine in chosen.items():
        if stored.get(indicator_id) == mine:
            continue
        try:
            spec = get_spec(indicator_id)
        except UnknownIndicatorError as exc:
            raise InvalidParamsError(f"Unknown indicator: {indicator_id}") from exc
        resolve_params(spec, mine.params)
        if mine.interval is not None and not spec.higher_interval:
            raise InvalidParamsError(f"{spec.name} cannot be computed on another interval")
        plots = {o.name: o.plot for o in spec.outputs}
        for name, style in mine.styles.items():
            if name not in plots:
                raise InvalidParamsError(f"{spec.id} has no output {name}")
            if style.line_style is not None and plots[name] != "line":
                raise InvalidParamsError(f"{spec.id}.{name} is not a line: it has no line style")


def get_settings_store(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.settings_store)


@router.get("/settings", response_model=SettingsDocument)
def get_settings(store: Annotated[DocumentStore, Depends(get_settings_store)]) -> SettingsDocument:
    """The settings; never saved yet: revision 0 and every default."""
    return read_settings(store)


@router.put(
    "/settings",
    response_model=SettingsDocument,
    responses={
        **_CONFLICT,
        422: {
            "description": "The second backup folder cannot be used, or an indicator's my "
            "default is not one the registry takes"
        },
    },
)
def put_settings(
    body: SettingsUpdate,
    store: Annotated[DocumentStore, Depends(get_settings_store)],
    env: Annotated[Settings, Depends(get_env)],
) -> SettingsDocument:
    """Save the whole document on top of ``revision`` (0 the first time); a stale one is a 409, a
    second backup folder that cannot take the backups or an indicator's my default out of its
    limits a 422."""
    stored = read_settings(store).settings
    chosen = body.settings.storage.backup_dir
    if chosen != stored.storage.backup_dir:  # a drive unplugged later
        check_backup_dir(chosen, env.chartlab_data_dir)  # does not block every other change
    check_indicator_defaults(body.settings.my_defaults.indicators, stored.my_defaults.indicators)
    document: Document = {"schema_version": SCHEMA_VERSION, **body.settings.model_dump(mode="json")}
    revision, updated_at = store.put(NAME, body.revision, document)
    display.use_settings(body.settings)  # the backend's text follows at once (DEF1)
    apply_log_level(body.settings, env)  # and the log's level (DEF11)
    return SettingsDocument(revision=revision, updated_at=updated_at, settings=body.settings)


@router.delete(
    "/settings", status_code=HTTPStatus.NO_CONTENT, response_class=Response, responses=_CONFLICT
)
def delete_settings(
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_settings_store)],
    env: Annotated[Settings, Depends(get_env)],
) -> None:
    """Forget the saved document: the app reads every default again, as a new install (the E2E's
    clean start). Never saved, or deleted meanwhile: nothing to do."""
    with suppress(SettingsNotFoundError):
        store.delete(NAME, revision)
    display.use_settings(AppSettings())
    apply_log_level(AppSettings(), env)
