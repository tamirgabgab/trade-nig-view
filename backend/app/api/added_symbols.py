"""Find a Tel Aviv security by Yahoo's search and add it to the universe (XY11b, ADR 0187).

``GET /api/symbols/tase`` searches, ``GET /api/symbols/tase/{symbol}`` previews one result (its
first and last bar, its unit and its unpriced days), ``POST /api/symbols/added`` adds it (read from
Yahoo again: the stored symbol is the one the server checked, never the client's copy) and
``DELETE /api/symbols/added/{symbol}`` removes it, refused while anything uses it.

An added symbol resolves wherever a symbol is typed, as a synthetic one does, and the backfill
downloads it; no whole-universe run reads it (``Universe.symbols`` stays the curated list).
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Path, Query, Request, Response
from pydantic import BaseModel, Field

from app.api.deps import (
    get_agents,
    get_alerts,
    get_drawings,
    get_synthetic,
    get_universe,
    get_watchlists,
)
from app.data.alerts import AlertService
from app.data.tase_search import TaseFinder
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError, RevisionConflictError
from app.models.symbols import SymbolInfo, TaseFound, TasePreview
from app.models.synthetic import PairDefinition, ShuffleDefinition
from app.storage.added_symbols import AddedSymbols
from app.storage.documents import DocumentStore
from app.storage.drawings import DrawingsRepository
from app.storage.synthetic import SyntheticSymbols

router = APIRouter(tags=["symbols"])

TasePath = Annotated[str, Path(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9.\-]+$")]


class InUseError(ChartLabError):
    """An added symbol still used somewhere: removing it would leave that pointing at nothing."""

    status = HTTPStatus.CONFLICT
    code = "symbol_in_use"


class AddIn(BaseModel):
    symbol: str = Field(
        min_length=1, max_length=20, pattern=r"^[A-Za-z0-9.\-]+$", description="e.g. 'ESLT.TA'"
    )


def get_added(request: Request) -> AddedSymbols:
    return cast("AddedSymbols", request.app.state.added_symbols)


def get_finder(request: Request) -> TaseFinder:
    finder = cast("TaseFinder | None", request.app.state.tase_finder)
    if finder is None:
        raise DataUnavailableError("Yahoo is not among the data providers (Settings > Data)")
    return finder


@router.get("/symbols/tase", response_model=list[TaseFound])
def search_tase(
    finder: Annotated[TaseFinder, Depends(get_finder)],
    universe: Annotated[Universe, Depends(get_universe)],
    query: Annotated[
        str, Query(min_length=2, max_length=50, description="An English name or ticker")
    ],
) -> list[TaseFound]:
    """The Tel Aviv shares and ETFs of Yahoo's search (one request to Yahoo); a TASE security
    number or Hebrew finds nothing there."""
    return finder.search(query, lambda s: universe.resolve(s) is not None)


@router.get("/symbols/tase/{symbol}", response_model=TasePreview)
def preview_tase(
    symbol: TasePath, finder: Annotated[TaseFinder, Depends(get_finder)]
) -> TasePreview:
    """What adding ``symbol`` would give: its daily history read from Yahoo (not cached), with
    the bars the checks drop and the open days with no bar; 422 when it may not be added."""
    return finder.preview(symbol)


@router.post("/symbols/added", response_model=SymbolInfo, status_code=HTTPStatus.CREATED)
def add_symbol(
    body: AddIn,
    finder: Annotated[TaseFinder, Depends(get_finder)],
    added: Annotated[AddedSymbols, Depends(get_added)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> SymbolInfo:
    """Add a Tel Aviv share or ETF to the universe, as the server reads it from Yahoo now; 409
    when the symbol is already in the universe."""
    key = body.symbol.strip().upper()
    if universe.resolve(key) is not None:
        raise RevisionConflictError(f"{key} is already in the universe")
    info = finder.preview(key).info
    added.add(info)
    return info


@router.delete(
    "/symbols/added/{symbol}", status_code=HTTPStatus.NO_CONTENT, response_class=Response
)
def remove_symbol(
    symbol: TasePath,
    added: Annotated[AddedSymbols, Depends(get_added)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    alerts: Annotated[AlertService, Depends(get_alerts)],
    drawings: Annotated[DrawingsRepository, Depends(get_drawings)],
    agents: Annotated[DocumentStore, Depends(get_agents)],
    synthetic: Annotated[SyntheticSymbols, Depends(get_synthetic)],
) -> None:
    """Remove an added symbol (its bars stay in the cache); 409 while a watchlist, an alert,
    its drawings, a paper agent, a pair or a shuffled copy uses it (the detail names them)."""

    def refuse_if_used(key: str) -> None:
        uses = [
            f"the watchlist “{name}”"
            for name, _, _, document in watchlists.list()
            if any(
                key in cast("list[str]", section.get("symbols", []))
                for section in cast("list[dict[str, object]]", document.get("sections", []))
            )
        ]
        count = sum(1 for a in alerts.snapshot().alerts if a.symbol.upper() == key)
        if count:
            uses.append(f"{count} alert{'s' if count > 1 else ''}")
        if drawings.get(key).drawings:
            uses.append("its drawings")
        for _, _, _, document in agents.list():
            definition = cast("dict[str, object]", document.get("definition", {}))
            parts = list(cast("list[dict[str, object]]", definition.get("strategies", [])))
            parts.append(cast("dict[str, object]", definition.get("trend") or {}))
            if any(key in cast("list[str]", x.get("symbols", [])) for x in parts):
                uses.append(f"the paper agent “{document.get('name', '')}”")
        for _, d in synthetic.all():
            if isinstance(d, PairDefinition) and key in (d.a.upper(), d.b.upper()):
                uses.append(f"the pair {d.symbol}")
            elif isinstance(d, ShuffleDefinition) and d.source.upper() == key:
                uses.append(f"the shuffled copy {d.symbol}")
        if uses:
            raise InUseError(f"{key} is used by {', '.join(uses)}: remove it from them first")

    added.remove(symbol, refuse_if_used)
