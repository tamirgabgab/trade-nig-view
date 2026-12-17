"""``/api/watchlists`` - named watchlists; an unsaved ``Default`` one until the first save."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any, get_args

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import get_universe, get_watchlists
from app.data.universe import Universe
from app.errors import ChartLabError
from app.models.layouts import DocumentName
from app.models.symbols import Sector
from app.models.watchlists import (
    DEFAULT_WATCHLIST,
    MAX_SYMBOLS,
    SCHEMA_VERSION,
    WatchlistDocument,
    WatchlistList,
    WatchlistSection,
    WatchlistUpdate,
)
from app.storage.documents import Document, DocumentStore

router = APIRouter(tags=["watchlists"])

_CONFLICT: dict[int | str, dict[str, Any]] = {
    409: {"description": "Saved meanwhile elsewhere: reload (problem+json)"}
}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No watchlist with this name (problem+json)"}
}


class WatchlistNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "watchlist_not_found"


class InvalidWatchlistError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_watchlist"


def _document(name: str, revision: int, updated_at: str, document: Document) -> WatchlistDocument:
    return WatchlistDocument.model_validate(
        {**document, "name": name, "revision": revision, "updated_at": updated_at}
    )


SECTORS_WATCHLIST = "Sectors"
TEL_AVIV_GROUP = "Tel Aviv 35"
#: The Tel Aviv ETFs and bond funds (AB4): their group, and the watchlist saved once with them.
TEL_AVIV_FUNDS = "Tel Aviv funds"
_OWN_WATCHLIST_GROUPS = {*get_args(Sector), TEL_AVIV_GROUP, TEL_AVIV_FUNDS}


def default_watchlist(universe: Universe) -> WatchlistDocument:
    """The universe's groups as sections, in universe order (never saved until a ``PUT``), but
    for the sector and Tel Aviv groups: those are the Sectors watchlist's (E0) and the Tel Aviv
    funds' (AB4)."""
    groups: dict[str, list[str]] = {}
    for info in universe.symbols:
        if info.group not in _OWN_WATCHLIST_GROUPS:
            groups.setdefault(info.group, []).append(info.symbol)
    return WatchlistDocument(
        name=DEFAULT_WATCHLIST,
        revision=0,
        updated_at="",
        sections=[WatchlistSection(title=t, symbols=s) for t, s in groups.items()],
    )


def sectors_watchlist(universe: Universe) -> list[WatchlistSection]:
    """A section per GICS sector (its ETF, then its US stocks) and the Tel Aviv shares (E0);
    empty sections left out."""
    us = sorted(
        (s for s in universe.symbols if s.sector is not None and s.exchange != "TASE"),
        key=lambda s: s.type != "etf",  # stable: the ETF first, then the universe's order
    )
    sections = [
        WatchlistSection(title=sector, symbols=[s.symbol for s in us if s.sector == sector])
        for sector in get_args(Sector)
    ]
    tase = [s.symbol for s in universe.symbols if s.group == TEL_AVIV_GROUP]
    sections.append(WatchlistSection(title=TEL_AVIV_GROUP, symbols=tase))
    return [s for s in sections if s.symbols]


def seed_sectors(store: DocumentStore, seeds: DocumentStore, universe: Universe) -> None:
    """Save the Sectors watchlist once: deleted, it does not come back (``seeds`` remembers).
    With nothing saved yet, the unsaved Default is saved first, so it is not hidden. A universe
    without sectors seeds nothing."""
    _seed_once(store, seeds, universe, SECTORS_WATCHLIST, sectors_watchlist(universe))


def seed_funds(store: DocumentStore, seeds: DocumentStore, universe: Universe) -> None:
    """Save the Tel Aviv funds' watchlist once (AB4), as the Sectors one is."""
    funds = [s.symbol for s in universe.symbols if s.group == TEL_AVIV_FUNDS]
    sections = [WatchlistSection(title=TEL_AVIV_FUNDS, symbols=funds)] if funds else []
    _seed_once(store, seeds, universe, TEL_AVIV_FUNDS, sections)


def _seed_once(
    store: DocumentStore,
    seeds: DocumentStore,
    universe: Universe,
    name: str,
    sections: list[WatchlistSection],
) -> None:
    if not sections or seeds.get(name) is not None:
        return
    if not store.list():
        _save(store, DEFAULT_WATCHLIST, default_watchlist(universe).sections)
    if store.get(name) is None:
        _save(store, name, sections)
    seeds.put(name, 0, {})


def _save(store: DocumentStore, name: str, sections: list[WatchlistSection]) -> None:
    store.put(
        name,
        0,
        {
            "schema_version": SCHEMA_VERSION,
            "sections": [s.model_dump(mode="json") for s in sections],
        },
    )


def _canonical(universe: Universe, sections: list[WatchlistSection]) -> list[WatchlistSection]:
    """Sections with canonical symbols; unknown, repeated or too many symbols, or two sections
    with one title, are a 422."""
    titles = [s.title for s in sections]
    if len(set(titles)) != len(titles):
        raise InvalidWatchlistError("Two sections have the same title")
    seen: set[str] = set()
    result: list[WatchlistSection] = []
    for section in sections:
        symbols: list[str] = []
        for raw in section.symbols:
            info = universe.resolve(raw)
            if info is None:
                raise InvalidWatchlistError(f"Unknown symbol {raw!r}")
            if info.symbol in seen:
                raise InvalidWatchlistError(f"{info.symbol} is listed twice")
            seen.add(info.symbol)
            symbols.append(info.symbol)
        result.append(WatchlistSection(title=section.title, symbols=symbols))
    if len(seen) > MAX_SYMBOLS:
        raise InvalidWatchlistError(f"A watchlist holds at most {MAX_SYMBOLS} symbols")
    return result


@router.get("/watchlists", response_model=WatchlistList)
def list_watchlists(
    universe: Annotated[Universe, Depends(get_universe)],
    store: Annotated[DocumentStore, Depends(get_watchlists)],
) -> WatchlistList:
    """Every saved watchlist, newest first; just the unsaved ``Default`` when none is saved."""
    saved = [_document(*row) for row in store.list()]
    for section in (s for w in saved for s in w.sections):
        # Without a symbol deleted since (a save that raced the delete's clean-up): the list
        # reads, and saves back, as it can be saved.
        section.symbols = [s for s in section.symbols if universe.resolve(s) is not None]
    return WatchlistList(watchlists=saved or [default_watchlist(universe)])


@router.put("/watchlists/{name}", response_model=WatchlistDocument, responses=_CONFLICT)
def put_watchlist(
    name: DocumentName,
    body: WatchlistUpdate,
    universe: Annotated[Universe, Depends(get_universe)],
    store: Annotated[DocumentStore, Depends(get_watchlists)],
) -> WatchlistDocument:
    """Create (``revision`` 0) or replace a watchlist; a stale ``revision`` is a 409."""
    sections = _canonical(universe, body.sections)
    document: Document = {
        "schema_version": SCHEMA_VERSION,
        "sections": [s.model_dump(mode="json") for s in sections],
    }
    if body.view is not None:
        document["view"] = body.view.model_dump(mode="json")
    elif (stored := store.get(name)) is not None and "view" in stored[1]:
        document["view"] = stored[1]["view"]  # a save of the sections alone keeps the view
    revision, updated_at = store.put(name, body.revision, document)
    return _document(name, revision, updated_at, document)


@router.delete(
    "/watchlists/{name}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**_NOT_FOUND, **_CONFLICT},
)
def delete_watchlist(
    name: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_watchlists)],
) -> None:
    """Delete a watchlist; a stale ``revision`` is a 409."""
    store.delete(name, revision)
