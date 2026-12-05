"""Claude reviews a profile's paper records (AG7, ADR 0098): what happened, and what to test next.

**What is sent** (``app.api.reviews``): for one profile, its forward records (the live account, the
portfolios that hold its models and its forward paper agents) since the previous review and in
all, what each measured forward (AG5: the band's state, the forward Deflated Sharpe, the rolling
Sharpe, its own MinTRL, the trades and the forecast's calibration), what the reconciliation found
(AG3: the differences by reason and the slippage measured against the assumed), and the board's
tickets with their regime; then the previous reviews' hypotheses (their names and rules).
**Never sent**: a symbol (each is a letter), a record's name, a date, the holdout (ADR 0043), a
model's Sharpe or the band's percentiles.

The text follows ``app.assistant.why``'s rule: every number a ``{fact}`` the app fills in. The
hypotheses are rules (C1's), walked forward on the leaderboard and counted as its trials: a
hypothesis is a trial like any other, so the profile's Deflated Sharpe moves with it.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.display import fmt

from .prompt import rules
from .translate import DraftRules
from .why import PLACEHOLDER, Fact

INTRO = """\
You review the paper trading records of one trader profile of ChartLab, a personal app whose \
saved models recommend orders and trade them on paper accounts (nothing here trades real money).

You get the facts as JSON:
- `facts`: numbers and labels by name. `rec_<letter>_...` is one record: the profile's live \
account (kind account), a portfolio holding its models (portfolio) or a forward paper agent \
(agent). `sym_<letter>_...` is one symbol; `rec_<letter>_sym_<letter>_...` a record's trades on \
it. A name ending `_pct` is a %, `_bps` basis points, `_dsr` a Deflated Sharpe (a probability, \
the chance its Sharpe is above zero after the trials), `period_` since the previous review. \
`band` is where the record's equity is against the band its models' backtests drew: inside, \
below or above. `brier` is the forecast's Brier score, `brier_base` the base rate's (lower is \
better). `diff_<reason>` counts what the reconciliation of the final bars found different, by \
reason; `unexplained` the differences no reason explains. `regime` is trend, random (a random \
walk) or reversion (mean reversion). A fact missing is not known.
- `previous_hypotheses`: what earlier reviews proposed to test (their names and rules).

Answer with the JSON object of the schema:
- summary: at most 150 words. What happened, and where the records differ from what was \
expected: the band, the forward statistics, the calibration, the reconciliation and the costs. \
Say plainly when a sample is too short to tell.
- observations: up to five short sentences about what the facts show but no rule can test.
- hypotheses: one to three new strategy families worth walking forward, each a hypothesis the \
facts suggest (not one of the previous ones): a name (at most 40 characters), why (at most 60 \
words: which facts suggest it) and rules (below), on the given profile, with the numbers worth \
tuning first. The app walks each forward on the leaderboard; every configuration it tries is \
counted as a trial against the profile, so propose only what the facts give a reason to.

Write every number in summary, observations and why as its fact's name in braces, e.g. \
{rec_a_forward_dsr}: the app fills in the value. Never write a digit there or in a name, not \
even in a word ("two" is fine, "2" is not). In rules, numbers are written as numbers. Use only \
these facts: no outside knowledge of any market. Explain; do not predict, promise or advise. \
Write in English.

"""


class DraftHypothesis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    why: str
    rules: DraftRules


class DraftReview(BaseModel):
    """Claude's answer, as the schema it must follow."""

    model_config = ConfigDict(extra="forbid")

    summary: str
    observations: list[str] = Field(max_length=5)
    hypotheses: list[DraftHypothesis] = Field(min_length=1, max_length=3)


def shown(key: str, value: Fact) -> str:
    """A fact as the Reviews tab shows it: by its name's unit."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, str):
        return value
    if key.endswith("_pct"):
        return fmt(value, "percent", signed="return" in key or "net" in key)
    if key.endswith("_bps"):
        return fmt(value, "bps")
    if "brier" in key:
        return fmt(value, "stat")
    return fmt(value, "count" if value == int(value) else "number")


def render(text: str, facts: Mapping[str, Fact]) -> str:
    """``text`` with each ``{fact}`` filled in (``check_placeholders`` passed: all are known)."""
    return PLACEHOLDER.sub(lambda m: shown(m.group(1), facts[m.group(1)]), text)


@cache
def system() -> str:
    """The cached block: the same for every request of this version of the app."""
    return INTRO + rules()


@cache
def review_schema() -> dict[str, Any]:
    """``DraftReview`` as structured output takes it."""
    from anthropic import transform_schema  # noqa: PLC0415 - the SDK adds ~1 s to the app's start

    return transform_schema(DraftReview)
