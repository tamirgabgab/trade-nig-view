"""Expressions (NT3, ADR 0166): the live check and the saved ones (``$name``)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.analysis.expr import MAX_LENGTH, MAX_STRING
from app.models.bars import Interval

SCHEMA_VERSION = 1

#: A saved expression's name, as ``$name`` writes it.
ExpressionName = Annotated[
    str, StringConstraints(pattern=rf"^[A-Za-z_][A-Za-z0-9_]{{0,{MAX_STRING - 1}}}$")
]
ExpressionText = Annotated[str, StringConstraints(min_length=1, max_length=MAX_LENGTH)]


class ExpressionCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(max_length=10 * MAX_LENGTH, description="As typed (the limit is checked)")
    interval: Interval = Interval.D1


class ExpressionCheck(BaseModel):
    """The check of a text: either ``ok`` with its meaning, or where and what is wrong."""

    ok: bool
    text: str | None = Field(
        default=None, description="Its saved expressions written out: what a rule stores"
    )
    kind: Literal["number", "bool"] | None = None
    lookback: int | None = Field(default=None, description="Bars a value reads, its own included")
    price: bool | None = Field(default=None, description="Its values are prices")
    column: int | None = Field(default=None, description="1-based, where the error is")
    message: str | None = None


class ExpressionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: ExpressionText
    revision: int = Field(ge=0, description="Revision the client last read; 0 = create")


class ExpressionDocument(BaseModel):
    name: str
    text: str
    revision: int = Field(ge=1)
    updated_at: str


class ExpressionList(BaseModel):
    expressions: list[ExpressionDocument] = Field(description="By name")
    functions: list[str] = Field(description="The language's functions (an editor's completion)")
    names: list[str] = Field(description="Its prices, sources, time words and days_to calls")
