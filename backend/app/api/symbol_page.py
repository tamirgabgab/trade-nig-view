"""``GET /api/symbol-page`` - what a page for a symbol (WV7, ADR 0272) needs from the server beside
the answers its parts already read: how the ledger and the theses spell the symbol, what fired on
it, and where the watchers that cover it stand.

**One symbol, several spellings.** The ledger keeps a symbol as the user typed it (``SPX`` or
``^GSPC``) and joins nothing. A spelling is of the page's symbol when the holdings would give both
one ``chart_symbol``, so the page and the Portfolio never disagree on what is one symbol.

Read from the stores: nothing is computed, written or downloaded here. Not a Claude tool: it reads
the ledger's symbols and the theses' (ADR 0190, ADR 0242).
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.board import get_board
from app.api.deps import get_universe
from app.api.inbox import get_inbox
from app.api.ledger import get_ledger
from app.api.today import FIRED_KINDS
from app.data.board import BoardService, WatchRow
from app.data.universe import Universe
from app.storage.inbox import Inbox, Message
from app.storage.ledger import LedgerStore

router = APIRouter(tags=["symbol page"])


class SymbolPage(BaseModel):
    symbol: str = Field(description="As the chart names it; the asked one when it has no bars")
    names: list[str] = Field(description="Its spellings in the ledger and the theses")
    fired: list[Message] = Field(description="Newest first, at most 200")
    fired_count: int = Field(description="All that are kept")
    kept_from: float | None = Field(
        description="When the oldest message still kept was written (UTC s); null: none is"
    )
    watched: list[WatchRow] = Field(
        description="Each active watcher that covers it, as its last check left it"
    )


@router.get("/symbol-page", response_model=SymbolPage)
def get_symbol_page(
    universe: Annotated[Universe, Depends(get_universe)],
    ledger: Annotated[LedgerStore, Depends(get_ledger)],
    inbox: Annotated[Inbox, Depends(get_inbox)],
    board: Annotated[BoardService, Depends(get_board)],
    symbol: Annotated[str, Query(min_length=1, max_length=64)],
) -> SymbolPage:
    """What the stores hold of ``symbol`` (module docstring)."""

    def charted(typed: str) -> str:
        known = universe.resolve(typed)
        return typed.strip().upper() if known is None else known.symbol

    name = charted(symbol)
    typed = {t.symbol for t in ledger.transactions() if t.symbol} | ledger.theses().keys()
    fired, count = inbox.of_symbol(name, FIRED_KINDS)
    return SymbolPage(
        symbol=name,
        names=sorted(s for s in typed if charted(s) == name),
        fired=fired,
        fired_count=count,
        kept_from=inbox.oldest(),
        watched=[r for r in board.snapshot().rows if r.symbol == name],
    )
