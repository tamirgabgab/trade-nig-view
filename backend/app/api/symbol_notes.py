"""``/api/symbol-notes`` - the user's note per symbol (SA1): all of them in one request (the
watchlist marks every noted row), a save that replaces, and a delete. Last write wins: a note
has no revision to resolve."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Path, Request, Response

from app.models.symbol_notes import SymbolNote, SymbolNoteList, SymbolNoteUpdate
from app.storage.documents import DocumentStore

router = APIRouter(tags=["symbol-notes"])

Symbol = Annotated[str, Path(min_length=1, max_length=120)]


def get_symbol_notes(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.symbol_notes)


Store = Annotated[DocumentStore, Depends(get_symbol_notes)]


@router.get("/symbol-notes", response_model=SymbolNoteList)
def list_symbol_notes(store: Store) -> SymbolNoteList:
    return SymbolNoteList(
        notes=[
            SymbolNote(symbol=name, note=str(doc["note"]), updated_at=updated)
            for name, _, updated, doc in store.list()
        ]
    )


@router.put("/symbol-notes/{symbol}", response_model=SymbolNote)
def put_symbol_note(symbol: Symbol, body: SymbolNoteUpdate, store: Store) -> SymbolNote:
    _, updated = store.put(symbol, store.revision(symbol), {"note": body.note})
    return SymbolNote(symbol=symbol, note=body.note, updated_at=updated)


@router.delete("/symbol-notes/{symbol}", status_code=HTTPStatus.NO_CONTENT)
def delete_symbol_note(symbol: Symbol, store: Store) -> Response:
    if revision := store.revision(symbol):  # deleting what is not there is not an error
        store.delete(symbol, revision)
    return Response(status_code=HTTPStatus.NO_CONTENT)
