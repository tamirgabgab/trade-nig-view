"""Claude narrows the research agent's space toward a goal in words (NT7, ADR 0170).

One call (and one repair round, ``claude.checked``): the system prompt (this intro and the
catalogue of templates and groups, cached by the API) and one user turn with the goal. Claude
answers with templates and groups taken from the catalogue only; the app builds the space from
them with the same budget. Sent: the goal, as the user wrote it, and the catalogue. Never sent: a
symbol, a set, a date, a bar, a result or anything of the holdout.
"""

from __future__ import annotations

import json
from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.analysis.agent_space import ATOMS, GROUPS, TEMPLATES, Template

INTRO = """\
You narrow the search space of ChartLab's research agent, a personal app that tests conditions \
on past daily bars. It is paper research: nothing here trades real money.

The agent searches conditions made of one to three atoms joined by AND. Each atom comes from a \
template and belongs to a group (its indicator family). The app tests every candidate on bars \
you never see and keeps only those that survive strict multiple-testing gates, so a narrower \
space that fits the goal loses less to the count of tries.

The user gives a goal in words. Answer with the JSON object of the schema:
- templates: the templates worth searching for this goal (at least one), from the list below.
- groups: the groups worth searching (at least two), from the list below.
- reason: one sentence on why, in English.
Use only the names listed. Do not invent indicators, numbers or rules.

"""


class DraftSpace(BaseModel):
    """Claude's answer, as the schema it must follow."""

    model_config = ConfigDict(extra="forbid")

    templates: list[Template] = Field(min_length=1, max_length=len(TEMPLATES))
    groups: list[str] = Field(min_length=2, max_length=len(GROUPS))  # the catalogue's
    reason: str = Field(max_length=300)


def catalogue() -> dict[str, Any]:
    """The templates and the groups (each with its template and an example), as sent; QB8's
    features are not Claude's to choose (a run's switch adds them)."""
    of = {a.group: a.template for a in ATOMS}
    groups = {g: {"template": of[g], "example": w} for g, w in GROUPS.items() if of[g] != "qb8"}
    return {"templates": list(TEMPLATES), "groups": groups}


@cache
def system() -> str:
    """The cached block: the same for every request of this version of the app."""
    return INTRO + json.dumps(catalogue(), indent=1)


def accept(text: str) -> DraftSpace:
    """Claude's answer checked against the catalogue (a ``ValueError`` names what is wrong)."""
    draft = DraftSpace.model_validate_json(text)
    known = catalogue()["groups"]
    unknown = [g for g in draft.groups if g not in known]
    if unknown:
        raise ValueError(f"groups: {', '.join(unknown)} are not in the catalogue")
    if not any(a.group in draft.groups and a.template in draft.templates for a in ATOMS):
        raise ValueError("no atom has both one of these templates and one of these groups")
    return draft


@cache
def space_schema() -> dict[str, Any]:
    """``DraftSpace`` as structured output takes it."""
    from anthropic import transform_schema  # noqa: PLC0415 - the SDK adds ~1 s to the app's start

    return transform_schema(DraftSpace)
