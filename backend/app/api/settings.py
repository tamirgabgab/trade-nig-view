"""``/api/settings`` - the app's one settings document (DEF0, ADR 0119): the display settings and
the user's own defaults, stored in ``app.db`` (so they are in the daily backup and survive a
cleared browser)."""

from __future__ import annotations

from contextlib import suppress
from http import HTTPStatus
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Query, Request, Response

from app import display
from app.errors import ChartLabError
from app.models.settings import SCHEMA_VERSION, AppSettings, SettingsDocument, SettingsUpdate
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["settings"])

#: The one document's name in its table.
NAME = "app"

_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile in another window: read it again (problem+json)"}
}


class SettingsNotFoundError(ChartLabError):
    """Never saved (or deleted meanwhile): only ``DELETE`` meets it, and ignores it."""

    status = HTTPStatus.NOT_FOUND
    code = "settings_not_found"


def get_settings_store(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.settings_store)


def read_settings(store: DocumentStore) -> SettingsDocument:
    """The saved document, or revision 0 and every default when never saved."""
    found = store.get(NAME)
    if found is None:
        return SettingsDocument(revision=0, settings=AppSettings())
    revision, document, updated_at = found
    stored = {k: v for k, v in document.items() if k != "schema_version"}
    return SettingsDocument(
        revision=revision, updated_at=updated_at, settings=AppSettings.model_validate(stored)
    )


@router.get("/settings", response_model=SettingsDocument)
def get_settings(store: Annotated[DocumentStore, Depends(get_settings_store)]) -> SettingsDocument:
    """The settings; never saved yet: revision 0 and every default."""
    return read_settings(store)


@router.put("/settings", response_model=SettingsDocument, responses=_CONFLICT)
def put_settings(
    body: SettingsUpdate, store: Annotated[DocumentStore, Depends(get_settings_store)]
) -> SettingsDocument:
    """Save the whole document on top of ``revision`` (0 the first time); a stale one is a 409."""
    document: Document = {"schema_version": SCHEMA_VERSION, **body.settings.model_dump(mode="json")}
    revision, updated_at = store.put(NAME, body.revision, document)
    display.use_numbers(body.settings.numbers)  # the backend's text follows at once (DEF1)
    return SettingsDocument(revision=revision, updated_at=updated_at, settings=body.settings)


@router.delete(
    "/settings", status_code=HTTPStatus.NO_CONTENT, response_class=Response, responses=_CONFLICT
)
def delete_settings(
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_settings_store)],
) -> None:
    """Forget the saved document: the app reads every default again, as a new install (the E2E's
    clean start). Never saved, or deleted meanwhile: nothing to do."""
    with suppress(SettingsNotFoundError):
        store.delete(NAME, revision)
    display.use_numbers(AppSettings().numbers)
