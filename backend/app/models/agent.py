"""The research agent's request, its proposals and its runs (NT7, ADR 0170)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.analysis.agent_space import TEMPLATES, Template
from app.models.event_research import GroupStats, Side, StudySet
from app.models.follow_ups import Bounds
from app.models.screens import ScreenFilters

ProposalState = Literal["proposed", "approved", "dismissed"]
#: The most proposals and runs the log keeps (the oldest leave first; every one stays counted
#: in the trial registry and the holdout's ledger).
MAX_PROPOSALS = 500
MAX_RUNS = 200
#: Why a rule is dismissed or an account retired, in the user's words: always asked (BT4).
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class AgentRequest(BaseModel):
    """One run: the set, the side and the horizon; the budget (null: Settings > Quant's); a goal
    in words for Claude to narrow the space (empty: the plain space); QB8's features as
    conditions."""

    model_config = ConfigDict(extra="forbid")

    set: StudySet
    side: Side = "long"
    horizon: int | None = Field(default=None, ge=1, le=252, description="Null: Settings > Quant's")
    budget: int | None = Field(default=None, ge=50, le=10_000)
    goal: str = Field(default="", max_length=500)
    qb8: bool = False
    templates: list[Template] = Field(default_factory=lambda: list(TEMPLATES))


class Sample(BaseModel):
    """A candidate's numbers on one period (the counted occurrences: episodes, NT5's rule)."""

    n: int
    mean_net: float | None = None
    mean_gross: float | None = None
    median_net: float | None = None
    hit_rate: float | None = None
    hit_ci: Bounds | None = None
    edge: float | None = Field(default=None, description="Mean net less its symbol's baseline")
    t: float | None = Field(default=None, description="Discovery: Newey-West; holdout: StepM's")
    mean_ci: Bounds | None = None
    edge_ci: Bounds | None = None
    p: float | None = Field(default=None, description="Holdout: one-sided, against no rule")
    dates: int = 0


class FollowUpView(BaseModel):
    """What NT4's follow-up would have recorded over the holdout: one trade at a time per
    symbol, in at the next open, out after the horizon, no stop and no target."""

    trades: int
    wins: int
    mean_net: float | None = None
    best: float | None = None
    worst: float | None = None
    total: float | None = Field(default=None, description="The sum of the trades' net returns")


class ProposalEvidence(BaseModel):
    discovery: Sample
    holdout: Sample
    double_cost_net: float | None = Field(description="Holdout mean net at double costs")
    folds: int
    folds_positive: int = Field(description="Discovery folds with a positive edge (purged)")
    years: list[GroupStats] = Field(description="The holdout's edge by year (mean_net: the edge)")
    regimes: list[GroupStats] = Field(description="The holdout by G1's regime")
    symbols: int = Field(description="Symbols with a holdout occurrence")
    symbols_positive: float | None = Field(description="Their share with a positive edge")
    q: float | None = Field(description="Benjamini-Hochberg over every candidate this holdout saw")
    stepm: bool = Field(description="Romano-Wolf's StepM keeps it against no rule")
    spa_p: float | None = Field(description="Hansen's SPA of the run's finalists (consistent)")
    dsr: float | None = Field(description="Deflated Sharpe with the set's true N")
    follow_up: FollowUpView
    survived: bool
    why_not: str | None = None


class Family(BaseModel):
    candidates: int = Field(description="Candidates this run tried")
    finalists: int = Field(description="Sent to the holdout by this run")
    tried: int = Field(description="Candidates ever tried on this set, side and horizon (N)")
    holdout_family: int = Field(description="Candidates this holdout has ever judged")
    holdout_runs: int = Field(description="Runs that have looked at this holdout")


class Proposal(BaseModel):
    id: str
    run: str
    created: str
    title: str = Field(description="The rule in words")
    expression: str = Field(description="The rule as one NT3 expression")
    filters: ScreenFilters
    set: StudySet
    side: Side
    horizon: int
    holdout_from: int = Field(description="UTC s: the holdout's first day")
    evidence: ProposalEvidence
    family: Family
    luck: list[str] = Field(description="Why this may be luck")
    state: ProposalState = "proposed"
    decided: str | None = None
    reason: str | None = Field(default=None, description="Why the user dismissed it (BT4)")
    tested: str | None = Field(
        default=None, description="Its rule on the Position board (`Test as a strategy`, BT4)"
    )
    watcher: str | None = Field(default=None, description="The watcher Approve made")
    flagged: bool = Field(
        default=False,
        description="Approved, and its live record fell out of the holdout's interval",
    )


class Finalist(BaseModel):
    """A run's finalist that did not become a proposal, with the gate it failed."""

    title: str
    expression: str
    evidence: ProposalEvidence


class AgentRun(BaseModel):
    id: str
    started: str
    finished: str | None = None
    nightly: bool = False
    chat: bool = Field(
        default=False, description="Started from the chat (XY11): counted toward its daily limit"
    )
    request: AgentRequest
    horizon: int
    holdout_pct: int
    holdout_from: int | None = None
    seeded: str = Field(description="How the space was chosen, in words")
    family: Family | None = None
    proposals: list[str] = Field(default_factory=list[str], description="Their ids")
    finalists: list[Finalist] = Field(default_factory=list[Finalist])
    set_size: int = 0
    studied: int = 0
    notes: list[str] = Field(default_factory=list[str], description="A symbol's failure each")
    survivorship: str = ""
    error: str | None = None


class AgentLog(BaseModel):
    runs: list[AgentRun]
    proposals: list[Proposal]


class ProposalDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal["approved", "dismissed", "proposed"] = Field(
        description="proposed: an approved proposal back (its watcher deleted): Undo (XY11)"
    )
    reason: Reason | None = Field(default=None, description="Why it is dismissed: asked then")

    @model_validator(mode="after")
    def _says_why(self) -> ProposalDecision:
        if self.state == "dismissed" and self.reason is None:
            raise ValueError("A dismissed proposal says why")
        return self
