"""Indicator templates (LP6, ADR 0156): a named set of indicators, applied to the active chart.

Each item keeps the indicator's id, the registry version it was saved with, **every** param (so a
param added later, or a changed default, is a difference and not a silent value), the styles of
its outputs, its visibility and its pane's height. A template applies only when every item is
exactly what the registry takes today (the user's answers 4 and 9 before LP6); otherwise its
``problems`` say why, and nothing is applied.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.layouts import (
    INTERVAL_DESCRIPTION,
    MAX_INDICATORS,
    DocumentName,
    HigherInterval,
    LayoutStyle,
    omit_null,
)

SCHEMA_VERSION = 1


class TemplateItem(BaseModel):
    """One indicator of a template."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Indicator id from GET /api/indicators")
    version: int = Field(ge=0, description="The indicator's registry version when saved")
    params: dict[str, bool | int | float | str] = Field(
        description="Every param of the indicator, as saved"
    )
    styles: dict[str, LayoutStyle] = Field(
        default_factory=dict[str, LayoutStyle],
        description="Style per output name; an output without one: the registry's",
    )
    visible: bool = True
    pane_stretch: float | None = Field(default=None, gt=0, le=100)
    interval: HigherInterval | None = Field(
        default=None, description=INTERVAL_DESCRIPTION, exclude_if=omit_null
    )


class TemplateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[TemplateItem] = Field(min_length=1, max_length=MAX_INDICATORS)


class TemplateUpdate(TemplateBody):
    """``PUT`` body: the items, and the revision they were based on (optimistic locking)."""

    revision: int = Field(ge=0, description="Revision the client last read; 0 = create")


class TemplateDocument(TemplateBody):
    name: str
    revision: int = Field(ge=1, description="Bumped by every save")
    updated_at: str = Field(description="UTC ISO time of the last save")
    problems: list[str] = Field(
        description="Why the template cannot be applied today (empty: it can)"
    )


class TemplateList(BaseModel):
    templates: list[TemplateDocument] = Field(description="By name")


class TemplateRename(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: DocumentName = Field(description="The new name")
    revision: int = Field(ge=1, description="Revision the client last read")


class NamedTemplate(TemplateBody):
    """A template in an import (Settings' file, or an Undo putting one back)."""

    name: DocumentName


class TemplateImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    templates: list[NamedTemplate]
