"""The free screener (LP9, ADR 0161): a screen's filters, its source and its result.

A screen is groups of rows ``left op right``; each group joins its rows with its own operator
(``and``, ``or``, ``xor``: an odd number of them true) and every group must pass. An operand is
one of the screen's fields (``FIELDS``), an output of one of its indicators, a number or a set of
numbers (the right side of ``in``), as the rule editor's (``app.analysis.conditions``), or an
expression (NT3, ``app.analysis.expr_eval``). A row may also be one true/false expression alone.
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.conditions import Op
from app.analysis.expr import MAX_LENGTH
from app.models.layouts import (
    INTERVAL_DESCRIPTION,
    DocumentName,
    HigherInterval,
    omit_null,
)

SCHEMA_VERSION = 1
MAX_INDICATORS = 20
MAX_GROUPS = 10
MAX_ROWS = 20

FieldId = Literal[
    "price",
    "age_days",
    "change_pct",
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
#: How a column's values are written (the frontend's ``format`` kind; ``label``: a name).
ValueKind = Literal["price", "pct", "ratio", "count", "volume", "days", "label"]
GroupOp = Literal["and", "or", "xor"]


class ScreenIndicator(BaseModel):
    """An indicator a row reads, computed on the daily bars (or a longer interval's, LP8)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Indicator id from GET /api/indicators")
    params: dict[str, bool | int | float | str] = Field(
        default_factory=dict[str, bool | int | float | str],
        description="Missing parameters use defaults",
    )
    interval: HigherInterval | None = Field(
        default=None,
        description=f"{INTERVAL_DESCRIPTION}; here 1W or 1M (the screen reads daily bars)",
        exclude_if=omit_null,
    )


class ScreenOperand(BaseModel):
    """Exactly one of ``{field}``, ``{indicator, output}``, ``{value}``, ``{values}`` or
    ``{expr}``."""

    model_config = ConfigDict(extra="forbid")

    field: FieldId | None = None
    indicator: int | None = Field(default=None, ge=0, description="Index into `indicators`")
    output: str | None = None
    value: float | None = Field(default=None, allow_inf_nan=False)
    values: list[Annotated[float, Field(allow_inf_nan=False)]] | None = Field(
        default=None,
        min_length=1,
        max_length=31,
        description="The set of `in` (a regime: -1 reversion, 0 random, 1 trend; a sector: its "
        "index in GET /api/screens/fields' sectors)",
    )
    expr: str | None = Field(
        default=None,
        min_length=1,
        max_length=MAX_LENGTH,
        description="An expression (NT3), its saved ones ($name) already written out: POST "
        "/api/expressions/check expands them",
        exclude_if=omit_null,
    )
    ago: int = Field(default=0, ge=0, le=500, description="Daily bars back")

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        series = self.indicator is not None or self.output is not None
        if series and (self.indicator is None or self.output is None):
            raise ValueError("an indicator operand needs both `indicator` and `output`")
        kinds = (
            self.field is not None,
            series,
            self.value is not None,
            self.values is not None,
            self.expr is not None,
        )
        if sum(kinds) != 1:
            raise ValueError(
                "give exactly one of {field}, {indicator, output}, {value}, {values}, {expr}"
            )
        if (self.value is not None or self.values is not None) and self.ago:
            raise ValueError("`ago` needs a field or an indicator output, not a value")
        if self.expr is not None and self.ago:
            raise ValueError("`ago` is not for an expression: write lag(x, k) in it")
        if self.expr is not None and "$" in self.expr:
            raise ValueError(
                "expr: a saved expression ($name) is written out when the rule is saved "
                "(POST /api/expressions/check gives the text)"
            )
        return self


class FilterRow(BaseModel):
    """``left op right``, or a true/false expression alone (``left`` an ``{expr}``, no ``op``
    nor ``right``)."""

    model_config = ConfigDict(extra="forbid")

    left: ScreenOperand
    op: Op | None = Field(default=None, exclude_if=omit_null)
    right: ScreenOperand | None = Field(default=None, exclude_if=omit_null)

    @property
    def sides(self) -> tuple[ScreenOperand, ...]:
        return (self.left,) if self.right is None else (self.left, self.right)

    @model_validator(mode="after")
    def _values_only_for_in(self) -> Self:
        if (self.op is None) != (self.right is None):
            raise ValueError("a row is `left op right`, or a true/false expression alone")
        if self.right is None:
            if self.left.expr is None:
                raise ValueError(
                    "a row without `op` is one true/false expression alone: give left {expr}"
                )
            return self
        if self.left.values is not None:
            raise ValueError("a set of values can only be the right side of `in`")
        if (self.op == "in") != (self.right.values is not None):
            raise ValueError("`in` takes a set of values on the right ({values}), and only `in`")
        return self


class FilterGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    op: GroupOp = Field(default="and", description="xor: an odd number of its rows true")
    rows: list[FilterRow] = Field(min_length=1, max_length=MAX_ROWS)


class ScreenFilters(BaseModel):
    """What a screen asks: its indicators and its groups (all of them must pass)."""

    model_config = ConfigDict(extra="forbid")

    indicators: list[ScreenIndicator] = Field(
        default_factory=list[ScreenIndicator], max_length=MAX_INDICATORS
    )
    groups: list[FilterGroup] = Field(default_factory=list[FilterGroup], max_length=MAX_GROUPS)

    @model_validator(mode="after")
    def _indicators_exist(self) -> Self:
        n = len(self.indicators)
        for group in self.groups:
            for row in group.rows:
                for side in row.sides:
                    if side.indicator is not None and side.indicator >= n:
                        raise ValueError(f"indicator {side.indicator} is not in `indicators`")
        return self


class ScreenSource(BaseModel):
    """A watchlist by name, or the trading universe (not the research universe, the user's
    answer of 2026-12-12)."""

    model_config = ConfigDict(extra="forbid")

    watchlist: DocumentName | None = None
    universe: Literal["trading"] | None = None

    @model_validator(mode="after")
    def _one(self) -> Self:
        if (self.watchlist is None) == (self.universe is None):
            raise ValueError("give exactly one of {watchlist} or {universe: 'trading'}")
        return self


class ScreenBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filters: ScreenFilters
    source: ScreenSource


class ScreenRunRequest(ScreenBody):
    name: DocumentName | None = Field(
        default=None, description="A saved screen: a whole run's result is stored with it"
    )


class Column(BaseModel):
    key: str = Field(description="A field id, or '<indicator index>:<output>'")
    label: str
    kind: ValueKind


class ScreenHit(BaseModel):
    symbol: str
    time: str = Field(description="Its last closed daily bar, 'YYYY-MM-DD'")
    decimals: int = Field(description="Its price's digits (a price column shows its tick)")
    values: dict[str, float | str | None] = Field(description="By column key")


class LeftOut(BaseModel):
    symbol: str
    reason: str


class ScreenResult(BaseModel):
    computed_at: str = Field(description="UTC ISO time the run ended")
    columns: list[Column]
    rows: list[ScreenHit] = Field(description="The symbols that pass, in the source's order")
    left_out: list[LeftOut] = Field(description="The symbols that could not be screened, and why")
    failed: int = Field(description="Symbols screened that do not pass")
    total: int = Field(description="The source's symbols, each once")
    partial: bool = Field(description="Stopped: only the symbols reached so far")


class ScreenUpdate(ScreenBody):
    revision: int = Field(ge=0, description="Revision the client last read; 0 = create")


class ScreenDocument(ScreenBody):
    name: str
    revision: int = Field(ge=1)
    updated_at: str
    result: ScreenResult | None = Field(
        description="The last whole run of these filters on this source; null: none yet"
    )


class ScreenList(BaseModel):
    screens: list[ScreenDocument] = Field(description="By name")


class ScreenRename(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: DocumentName
    revision: int = Field(ge=1)


class NamedScreen(ScreenBody):
    name: DocumentName


class ScreenImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    screens: list[NamedScreen]


class FieldInfo(BaseModel):
    id: FieldId
    label: str
    kind: ValueKind
    description: str


class ScreenFields(BaseModel):
    fields: list[FieldInfo]
    sectors: list[str] = Field(description="The sector field's names, by its value")
    regimes: list[str] = Field(description="The regime field's names, for -1, 0 and 1")


class FieldValues(BaseModel):
    """One symbol's fields on its last closed daily bar (XY4's watchlist columns)."""

    symbol: str
    time: str | None = Field(description="Its last closed daily bar, 'YYYY-MM-DD'; null with none")
    values: dict[str, float | str | None] = Field(description="By field id; null when not known")
    reason: str | None = Field(
        description="Why it has no values, or why they are old (a bar behind its calendar's)"
    )
    pending: bool = Field(description="Not computed yet: ask again soon")
