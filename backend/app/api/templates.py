"""``/api/templates`` - named indicator templates (LP6, ADR 0156): saved strictly (each item exactly
what the registry takes), listed with the problems of a template the registry has moved past,
renamed, deleted, and imported (Settings' file, an Undo) merged by name."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Query, Request, Response

from app.errors import ChartLabError
from app.indicators.catalog import CATALOG
from app.indicators.registry import InvalidParamsError, resolve_values
from app.models.layouts import DocumentName
from app.models.templates import (
    SCHEMA_VERSION,
    TemplateBody,
    TemplateDocument,
    TemplateImport,
    TemplateItem,
    TemplateList,
    TemplateRename,
    TemplateUpdate,
)
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["templates"])

_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere, or the new name is taken (problem+json)"}
}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No template with this name (problem+json)"}
}


class TemplateNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "template_not_found"


class InvalidTemplateError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_template"


def get_templates(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.templates)


Store = Annotated[DocumentStore, Depends(get_templates)]


def item_problems(item: TemplateItem) -> list[str]:
    """Why ``item`` is not exactly what the registry takes today (empty: it is)."""
    spec = CATALOG.get(item.id)
    if spec is None:
        return [f"{item.id}: not in the indicator list any more"]
    name = spec.short_name
    out: list[str] = []
    if item.version != spec.version:
        out.append(f"{name}: saved with version {item.version}, now version {spec.version}")
    known = {p.name: p for p in spec.params}
    out += [f"{name}: parameter {p} no longer exists" for p in sorted(item.params.keys() - known)]
    out += [f"{name}: new parameter {p}" for p in sorted(known.keys() - item.params.keys())]
    for p in [known[k] for k in item.params if k in known]:
        try:
            resolve_values(spec.id, [p], {p.name: item.params[p.name]})
        except InvalidParamsError as exc:
            out.append(f"{name}: {exc}")
    if item.interval is not None and not spec.higher_interval:
        out.append(f"{name}: cannot be computed on another interval")
    plots = {o.name: o.plot for o in spec.outputs}
    for output, style in item.styles.items():
        if output not in plots:
            out.append(f"{name}: output {output} no longer exists")
        elif style.line_style is not None and plots[output] != "line":
            out.append(f"{name}: {output} is not a line, it has no line style")
    return out


def _problems(body: TemplateBody) -> list[str]:
    return [problem for item in body.items for problem in item_problems(item)]


def _stored(body: TemplateBody) -> Document:
    return {"schema_version": SCHEMA_VERSION, **body.model_dump(mode="json", include={"items"})}


def _document(name: str, revision: int, updated_at: str, document: Document) -> TemplateDocument:
    body = TemplateBody.model_validate({"items": document["items"]})
    return TemplateDocument(
        name=name,
        revision=revision,
        updated_at=updated_at,
        items=body.items,
        problems=_problems(body),
    )


def _list(store: DocumentStore) -> TemplateList:
    rows = sorted(store.list(), key=lambda row: row[0].casefold())
    return TemplateList(templates=[_document(n, r, u, d) for n, r, u, d in rows])


@router.get("/templates", response_model=TemplateList)
def list_templates(store: Store) -> TemplateList:
    """Every template, by name, each with the problems that keep it from being applied."""
    return _list(store)


@router.put(
    "/templates/{name}",
    response_model=TemplateDocument,
    responses={**_CONFLICT, 422: {"description": "An item the registry does not take"}},
)
def put_template(name: DocumentName, body: TemplateUpdate, store: Store) -> TemplateDocument:
    """Create (``revision`` 0) or replace a template; a stale ``revision`` is a 409, an item that
    is not exactly what the registry takes (id, version, every param in its limits, outputs) a
    422."""
    problems = _problems(body)
    if problems:
        raise InvalidTemplateError("; ".join(problems))
    document = _stored(body)
    revision, updated_at = store.put(name, body.revision, document)
    return _document(name, revision, updated_at, document)


@router.post(
    "/templates/{name}/rename",
    response_model=TemplateDocument,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def rename_template(name: DocumentName, body: TemplateRename, store: Store) -> TemplateDocument:
    """Give a template another name (one step); a stale ``revision`` or a taken name is a 409."""
    revision, document, updated_at = store.rename(name, body.name, body.revision)
    return _document(body.name, revision, updated_at, document)


@router.delete(
    "/templates/{name}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_template(
    name: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Store,
) -> None:
    """Delete a template; a stale ``revision`` is a 409."""
    store.delete(name, revision)


@router.post("/templates/import", response_model=TemplateList)
def import_templates(body: TemplateImport, store: Store) -> TemplateList:
    """Put these templates in, merged by name (one of the same name is replaced, the others
    stay): Settings' import and an Undo. Only the shape is checked, so a template saved on an
    older registry comes back as it was, with its problems."""
    store.put_all({t.name: _stored(t) for t in body.templates})
    return _list(store)
