"""The Tel Aviv securities added from Yahoo's search (``app.db`` table ``added_symbols``, XY11b,
ADR 0187), with an in-memory index.

Each document is the symbol's full ``SymbolInfo``, checked when it was added, so a start reads it
without a network call. ``Universe`` looks a symbol up here after the curated universe, as it does
the synthetic ones; a stored symbol that the universe file came to hold is served from the file.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from http import HTTPStatus
from pathlib import Path

from pydantic import ValidationError

from app.data.universe import Universe
from app.errors import ChartLabError, RevisionConflictError
from app.models.symbols import SymbolInfo
from app.storage.documents import Document, DocumentStore

SCHEMA_VERSION = 1
#: Enough for a portfolio's securities; a cap keeps a mistake from filling the universe.
MAX_ADDED = 100

logger = logging.getLogger(__name__)


class AddedNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "added_symbol_not_found"


class TooManyAddedError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "too_many_added_symbols"


class AddedSymbols:
    """Thread-safe store of the added symbols, keyed by their Yahoo symbol (``ESLT.TA``)."""

    def __init__(self, path: Path) -> None:
        self._store = DocumentStore(path, "added_symbols", AddedNotFoundError)
        self._lock = threading.Lock()
        self._saved: dict[str, tuple[int, SymbolInfo]] = {}
        for name, revision, _, document in self._store.list():
            body = {k: v for k, v in document.items() if k != "schema_version"}
            try:
                self._saved[name] = (revision, SymbolInfo.model_validate(body))
            except ValidationError as exc:  # saved before a rule refused it: kept, not served
                logger.warning("Added symbol %s skipped: %s", name, exc)

    def info(self, symbol: str) -> SymbolInfo | None:
        found = self._saved.get(symbol.strip().upper())
        return None if found is None else found[1]

    def infos(self) -> list[SymbolInfo]:
        """Every added symbol, by symbol."""
        with self._lock:
            return [self._saved[s][1] for s in sorted(self._saved)]

    def add(self, info: SymbolInfo) -> None:
        """Store ``info`` (409 when it is already added, 422 past ``MAX_ADDED``)."""
        key = info.symbol.upper()
        with self._lock:
            if key in self._saved:
                raise RevisionConflictError(f"{info.symbol} is already added")
            if len(self._saved) >= MAX_ADDED:
                raise TooManyAddedError(f"At most {MAX_ADDED} added symbols: remove one first")
            stored = self._store.get(key)  # skipped at start: replaced
            document: Document = {"schema_version": SCHEMA_VERSION, **info.model_dump(mode="json")}
            revision, _ = self._store.put(key, 0 if stored is None else stored[0], document)
            self._saved[key] = (revision, info)

    def remove(self, symbol: str, before: Callable[[str], None]) -> SymbolInfo:
        """Remove ``symbol`` (404 when it is not added), after ``before(symbol)``, which may refuse
        by raising; both under the lock, so nothing is added in between."""
        key = symbol.strip().upper()
        with self._lock:
            stored = self._saved.get(key)
            if stored is None:
                raise AddedNotFoundError(f"{key} is not an added symbol")
            before(key)
            self._store.delete(key, stored[0])
            del self._saved[key]
        return stored[1]

    def close(self) -> None:
        self._store.close()


def script_universe(universe_file: Path, app_db: Path) -> Universe:
    """The universe a script (the collector, the backfill) works on: the curated file and the
    symbols added from Yahoo, as the app's (the store stays open for the script's life)."""
    return Universe.load(universe_file).with_extra(None, AddedSymbols(app_db))
