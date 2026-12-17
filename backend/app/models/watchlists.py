"""Watchlist document: named, ordered sections of symbols.

Symbols are checked against the universe (and stored canonical) by the endpoint
(``app.api.watchlists``), which also rejects a symbol listed twice.
"""

from __future__ import annotations

from typing import Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA_VERSION = 1
MAX_SECTIONS = 30
MAX_SYMBOLS = 200
DEFAULT_WATCHLIST = "Default"


class WatchlistSection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=40)
    symbols: list[str] = Field(max_length=MAX_SYMBOLS)


#: A watchlist's columns (XY4): the quotes' (sparkline, last, change, change %) and the screener's
#: fields but ``price`` and ``change_pct``, which repeat the quotes' on the last closed bar.
WatchColumn = Literal[
    "spark",
    "last",
    "chg",
    "chg_pct",
    "age_days",
    "gap_pct",
    "volume",
    "volume_ratio",
    "from_high_52w_pct",
    "from_low_52w_pct",
    "atr_pct",
    "volatility_percentile",
    "regime",
    "sector",
]
QUOTE_COLUMNS: tuple[WatchColumn, ...] = ("spark", "last", "chg", "chg_pct")


class WatchSort(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: WatchColumn | Literal["symbol"]
    descending: bool


class WatchlistView(BaseModel):
    """How a watchlist shows (XY4): its columns in order and its sort, within each section (None:
    the list's own order)."""

    model_config = ConfigDict(extra="forbid")

    columns: list[WatchColumn] = Field(
        default_factory=lambda: list(QUOTE_COLUMNS), max_length=len(get_args(WatchColumn))
    )
    sort: WatchSort | None = None

    @model_validator(mode="after")
    def _once(self) -> Self:
        if len(set(self.columns)) != len(self.columns):
            raise ValueError("A column is listed twice")
        return self


class WatchlistUpdate(BaseModel):
    """``PUT`` body: every section, and the revision it was based on (optimistic locking)."""

    model_config = ConfigDict(extra="forbid")

    revision: int = Field(ge=0, description="Revision the client last read; 0 = create")
    sections: list[WatchlistSection] = Field(max_length=MAX_SECTIONS)
    view: WatchlistView | None = Field(default=None, description="Left out: the stored one kept")


class WatchlistDocument(BaseModel):
    schema_version: int = SCHEMA_VERSION
    name: str
    revision: int = Field(ge=0, description="Bumped by every save; 0 = the unsaved default")
    updated_at: str = Field(description="UTC ISO time of the last save; '' when never saved")
    sections: list[WatchlistSection]
    view: WatchlistView = Field(default_factory=WatchlistView)


class WatchlistList(BaseModel):
    watchlists: list[WatchlistDocument] = Field(
        description=f"Newest first; one unsaved '{DEFAULT_WATCHLIST}' list when none is saved"
    )
