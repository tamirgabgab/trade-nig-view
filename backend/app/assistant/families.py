"""Claude proposes strategy families for a profile's leaderboard (B7b, ADR 0051).

One call (and one repair round, ``claude.checked``): the system prompt (this intro and the rules
part of C1's guide, cached by the API) and one user turn with the facts. Sent: the profile, its
decision interval, how many families, the families already on the leaderboard (their names and
descriptions) and the user's goal if any. Never sent: a symbol, a date, a bar or a result: the
families are walked forward and checked on the holdout by the app, which Claude never sees.
"""

from __future__ import annotations

from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .prompt import rules
from .translate import DraftRules

INTRO = """\
You propose strategy families for the leaderboard of ChartLab, a personal app that backtests \
strategies on past data. It is paper research: nothing here trades real money.

A family is a strategy written as rules whose first one or two numbers (indicator parameters or \
thresholds, in the order the rules list them) the app tunes walk-forward: each moved by -50 % to \
+50 %, chosen on the years before each window and traded on the next, on several symbols. The \
best families are then checked on a holdout. You see no data and no results.

The user gives a trader profile and its decision interval, how many families to propose, the \
families already on the leaderboard and maybe a goal. Propose families that differ from those and \
from each other: another idea, not another number. Prefer simple rules with few numbers, round \
values and the indicators' defaults, and put the numbers worth tuning first.

Answer with the JSON object of the schema: `families`, exactly as many as asked, each with
- name: a short name (at most 40 characters, no slashes).
- summary: the rules in plain words.
- rules: the strategy as rules (below), on the given profile.
Write name and summary in English. Rules only: no Python files.

"""


class DraftFamily(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    summary: str
    rules: DraftRules


class DraftFamilies(BaseModel):
    """Claude's answer, as the schema it must follow."""

    model_config = ConfigDict(extra="forbid")

    families: list[DraftFamily] = Field(max_length=3, description="Exactly as many as asked")


@cache
def system() -> str:
    """The cached block: the same for every request of this version of the app."""
    return INTRO + rules()


@cache
def families_schema() -> dict[str, Any]:
    """``DraftFamilies`` as structured output takes it."""
    from anthropic import transform_schema  # noqa: PLC0415 - the SDK adds ~1 s to the app's start

    return transform_schema(DraftFamilies)
