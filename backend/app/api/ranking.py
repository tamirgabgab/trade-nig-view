"""The ranking across stocks (QB8, ADR 0154): the stored run, read from ``app.db`` (no math on a
request), and the job that recomputes it (``app.api.ranking_run``)."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from app.api.jobs import JobOut, Jobs, get_planner_jobs, job_out
from app.api.ranking_run import Ranking, RankingSummary

router = APIRouter(tags=["ranking"])


def get_ranking(request: Request) -> Ranking:
    return cast("Ranking", request.app.state.ranking)


Board = Annotated[Ranking, Depends(get_ranking)]


class RankingOut(BaseModel):
    result: RankingSummary | None
    stale: bool
    job: JobOut | None


@router.get("/ranking", response_model=RankingOut)
def get_board(board: Board) -> RankingOut:
    """The stored run (or none), whether the settings moved since, and a run in progress."""
    summary = board.summary()
    job = board.running()
    return RankingOut(
        result=summary,
        stale=summary is not None and board.stale(summary),
        job=None if job is None else job_out(job),
    )


@router.post("/ranking/run", response_model=JobOut)
def run(board: Board) -> JobOut:
    """Compute now (a job in a worker process: ``/planner/jobs`` has its progress and Cancel)."""
    return job_out(board.start())


@router.get("/ranking/jobs/{job_id}", response_model=RankingSummary)
def run_result(job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]) -> RankingSummary:
    """A run's result, or its error."""
    return jobs.result(job_id, RankingSummary)
