"""Claude proposes trading ideas toward a goal (P4 C3, ADR 0043).

One call (and one repair round, ``claude.checked``): the system prompt (this intro and the rules
part of C1's guide, cached by the API) and one user turn with the facts. Sent: the goal, the
profile and decision interval, how many ideas, the strategy in the tab if any, and its results and
buy-and-hold's on the **in-sample** bars (their count and years). Never sent: the symbol, a date,
a bar, or anything out-of-sample. Claude may know from its training how a market moved after a
date, so it is told neither the market nor the dates (the goal is the user's text, sent as written).
"""

from __future__ import annotations

from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.calc import HOLDOUT_PCT

from .prompt import rules
from .translate import DraftRules

INTRO = """\
You propose trading-strategy ideas for ChartLab, a personal app that backtests strategies on past \
data. It is paper research: nothing here trades real money.

The user gives a goal, a trader profile and maybe the strategy they have now, with its results and \
buy-and-hold's on the in-sample bars: the first {inside}% of one market's history. You are told \
neither the market nor the dates. The app tests each idea on those bars and on the last \
{outside}%, which you never see: an idea fitted to the in-sample numbers fails there. Prefer \
simple rules with few numbers, round values and the indicators' defaults; never tune a number \
to the results.

Answer with the JSON object of the schema: `ideas`, exactly as many as asked, each with
- name: a short name (at most 60 characters, no slashes).
- summary: the rules in plain words.
- why: why it may serve the goal.
- risks: what could make it fail, each one short.
- rules: the strategy as rules (below), on the given profile.
Write name, summary, why and risks in the language of the goal. An idea may change the strategy at \
hand or be a new one toward the goal; make the ideas differ from one another. Rules only: no \
Python files.

"""


class DraftIdea(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    summary: str
    why: str
    risks: list[str]
    rules: DraftRules


class DraftIdeas(BaseModel):
    """Claude's answer, as the schema it must follow."""

    model_config = ConfigDict(extra="forbid")

    ideas: list[DraftIdea] = Field(max_length=5, description="Exactly as many as asked")


@cache
def system(holdout_pct: int = HOLDOUT_PCT) -> str:
    """The cached block: the same for every request of this version of the app with the same
    holdout (DEF6)."""
    return INTRO.format(inside=100 - holdout_pct, outside=holdout_pct) + rules()


@cache
def ideas_schema() -> dict[str, Any]:
    """``DraftIdeas`` as structured output takes it."""
    from anthropic import transform_schema  # noqa: PLC0415 - the SDK adds ~1 s to the app's start

    return transform_schema(DraftIdeas)
