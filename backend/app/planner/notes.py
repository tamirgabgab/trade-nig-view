"""A Planner run's notes, split for the screen (UT7, ADR 0194).

A note is created as a plain ``str`` when it is about this run (data missing, a rate source
switched, a value held flat, an input dropped or without effect) and as an :class:`Assumption`
when it is a fixed simplification of the model, said on every run with the same choices. The
two travel in one ``warnings`` list through every merge (a note built from an assumption, with
an f-string or ``.replace``, is wrapped again); :class:`Noted` moves the assumptions
into their own field when a response is built, so the screen folds them and keeps the run's
warnings open.
"""

from __future__ import annotations

from typing import cast

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator


class Assumption(str):
    """A fixed simplification of the model: folded under "Assumptions" on screen."""

    __slots__ = ()


def _required(schema: dict[str, JsonValue]) -> None:
    """``assumptions`` is always sent, though it has a default to build a response without."""
    required = schema.setdefault("required", [])
    if isinstance(required, list) and "assumptions" not in required:
        required.append("assumptions")


class Noted(BaseModel):
    """A Planner response's notes: this run's ``warnings`` and the model's ``assumptions``."""

    # Every response carries both lists: the generated types read them without a fallback.
    model_config = ConfigDict(json_schema_extra=_required)

    warnings: list[str] = Field(description="About this run: data, rates, inputs, dates")
    assumptions: list[str] = Field(
        default_factory=list[str], description="The model's fixed simplifications (UT7)"
    )

    @model_validator(mode="before")
    @classmethod
    def _split(cls, data: object) -> object:
        """Move every :class:`Assumption` of ``warnings`` into ``assumptions``, in order."""
        if not isinstance(data, dict):
            return data
        fields = cast("dict[str, object]", data)
        notes = fields.get("warnings")
        if not isinstance(notes, list) or "assumptions" in fields:
            return fields  # read back from a job's store, already split
        items = cast("list[object]", notes)
        kept = [n for n in items if not isinstance(n, Assumption)]
        assumed = [str(n) for n in items if isinstance(n, Assumption)]
        return {**fields, "warnings": kept, "assumptions": assumed}
