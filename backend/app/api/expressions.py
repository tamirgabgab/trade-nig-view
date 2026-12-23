"""``/api/expressions`` - the expression language (NT3, ADR 0166): a live check of a text (where
an error is and what is allowed, or its kind and look-back) and the saved expressions, used as
``$name`` in another one. A saved expression may read others; a rule that is saved stores the
text written out (``ExpressionCheck.text``), so editing a saved expression later never changes a
watcher or a screen quietly."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Query, Request, Response

from app.analysis.expr import ExpressionError, Saved
from app.analysis.expr_eval import DAYS_TO, FUNCTIONS, NAMES, compile_expression
from app.errors import ChartLabError
from app.models.bars import Interval
from app.models.expressions import (
    SCHEMA_VERSION,
    ExpressionCheck,
    ExpressionCheckRequest,
    ExpressionDocument,
    ExpressionList,
    ExpressionName,
    ExpressionUpdate,
)
from app.storage.documents import DocumentStore

router = APIRouter(tags=["expressions"])

_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere (problem+json)"}
}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No saved expression with this name (problem+json)"}
}


class ExpressionNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "expression_not_found"


def get_expressions(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.expressions)


Store = Annotated[DocumentStore, Depends(get_expressions)]


def saved_in(store: DocumentStore) -> Saved:
    """A saved expression's text by name (None: there is none)."""

    def text(name: str) -> str | None:
        got = store.get(name)
        return None if got is None else str(got[1]["text"])

    return text


def _document(name: str, revision: int, updated_at: str, text: str) -> ExpressionDocument:
    return ExpressionDocument(name=name, text=text, revision=revision, updated_at=updated_at)


@router.post("/expressions/check", response_model=ExpressionCheck)
def check_expression(body: ExpressionCheckRequest, store: Store) -> ExpressionCheck:
    """Check ``text`` for ``interval``'s bars: an error is a 200 with ``ok`` false, its column
    and message (the editor checks as the user types)."""
    try:
        names = dict.fromkeys(body.remembered, True)
        c = compile_expression(body.text, body.interval, saved_in(store), names)
    except ExpressionError as e:
        return ExpressionCheck(ok=False, column=e.column, message=e.message)
    return ExpressionCheck(ok=True, text=c.text, kind=c.kind, lookback=c.lookback, price=c.price)


@router.get("/expressions", response_model=ExpressionList)
def list_expressions(store: Store) -> ExpressionList:
    """Every saved expression, by name, and the language's own names (to complete them)."""
    rows = sorted(store.list(), key=lambda row: row[0].casefold())
    return ExpressionList(
        expressions=[_document(n, r, u, str(d["text"])) for n, r, u, d in rows],
        functions=list(FUNCTIONS),
        names=[*NAMES, *(f'days_to("{d}")' for d in DAYS_TO)],
    )


@router.put("/expressions/{name}", response_model=ExpressionDocument, responses=_CONFLICT)
def put_expression(
    name: ExpressionName, body: ExpressionUpdate, store: Store
) -> ExpressionDocument:
    """Create (``revision`` 0) or replace a saved expression; it must check (on 1m bars, so
    ``hour`` is allowed: a rule on daily bars refuses it there), and may not read itself."""
    stored = saved_in(store)
    compile_expression(body.text, Interval.MIN1, lambda n: body.text if n == name else stored(n))
    revision, updated_at = store.put(
        name, body.revision, {"schema_version": SCHEMA_VERSION, "text": body.text}
    )
    return _document(name, revision, updated_at, body.text)


@router.delete(
    "/expressions/{name}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_expression(
    name: ExpressionName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Store,
) -> None:
    """Delete a saved expression (the rules that used it keep their written-out text)."""
    store.delete(name, revision)
