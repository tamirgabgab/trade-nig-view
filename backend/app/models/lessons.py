"""The journal's lessons (LP4, ADR 0153): the API's models, shared by ``/api/journal`` (the
decisions by tag) and ``/api/accounts/lessons`` (the paper trades by strategy)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.backtest.evaluation import FdrMethod
from app.models.calc import DRAWS, SEED, Draws, Seed


class FamilyQuery(BaseModel):
    """The Wilson intervals' confidence (the History tab's), Settings > Quant's FDR level and
    method, and Settings > Calculations' permutations and seed."""

    confidence: float = Field(default=0.95, ge=0.8, le=0.999999)
    q: float = Field(default=0.10, ge=0.001, le=0.5)
    method: FdrMethod = "bh"
    draws: Draws = DRAWS
    seed: Seed = SEED


class PaperLessonsQuery(FamilyQuery):
    min_tag: int = Field(default=5, ge=1, le=1000, description="Trades a strategy needs")


class LessonSummary(BaseModel):
    count: int
    hits: int = Field(description="Target first (a paper trade: a win)")
    sided: int = Field(description="Target or stop first (a paper trade: every one)")
    hit: float | None = Field(description="hits / sided; null: none sided")
    low: float | None
    high: float | None
    mean: float | None = Field(description="Mean R (a paper trade: mean return)")
    total: float = Field(description="Total R (a paper trade: the sum of the returns)")


class LessonComparison(BaseModel):
    count: int
    tagged: LessonSummary | None = Field(description="Null: under the minimum (too few)")
    other: LessonSummary | None = Field(description="The rest; null: under the minimum")
    p: float | None = Field(description="Two-sided permutation p; null: not tested")
    q: float | None = Field(description="Its FDR q-value in the family; null: not tested")
    flag: Literal["worse", "better"] | None = Field(description="Only when q <= the level")


class TagLesson(LessonComparison):
    tag: int


class StrategyLesson(LessonComparison):
    strategy: str


class LessonCell(BaseModel):
    weekday: int = Field(description="Monday 0, in the exchange's clock")
    hour: int
    count: int
    mean: float | None = Field(description="Mean R; null: under the minimum")


class LessonDay(BaseModel):
    day: str = Field(description="YYYY-MM-DD: the close of its outcome, in the exchange's clock")
    count: int
    total: float = Field(description="Total R")
    ids: list[str] = Field(description="Its decisions")


class JournalLessons(BaseModel):
    decisions: int = Field(description="Entered, not void, closed with an R")
    tags: list[TagLesson]
    hours: list[LessonCell]
    days: list[LessonDay]


class PaperLessons(BaseModel):
    trades: int = Field(description="Closed entry-exit pairs, one per strategy, symbol and bars")
    strategies: list[StrategyLesson]
