"""Long Planner runs in the background, with their progress and a way to stop them (M8, ADR 0102).

A run that takes seconds (both phases of a withdrawal plan, a comparison's simulated worlds) is
started as a job: the client polls its share done and the time left, reads its result once it
ends, or stops it. One job of each kind (Withdraw's, Compare's): a new one stops the one before,
at its next step, which bounds the memory runs may take and covers a closed page. The
synchronous endpoints stay, for scripts and tests.

The time left is the time so far scaled by what is left: :math:`t \\, (1 - f) / f` for the share
:math:`f` done, shown from :math:`f \\ge 3` %.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from app.errors import ChartLabError

router = APIRouter()

#: The share done from which the time left is estimated.
ESTIMATE_FROM = 0.03

#: Reports the share done, 0 to 1; raises :class:`Cancelled` once the job was stopped.
Tick = Callable[[float], None]


def no_tick(done: float) -> None:
    """A run nobody watches (the synchronous endpoints)."""


class Cancelled(Exception):  # noqa: N818 - a state, not an error
    """The job was stopped. Not a ``PlanError``: a loop that skips a failing world must not
    swallow it."""


class JobNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "job_not_found"


class JobRunningError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "job_running"


class JobCancelledError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "job_cancelled"


@dataclass
class Job:
    """One run, its share done and how it ended."""

    id: str
    started: float = field(default_factory=time.monotonic)
    done: float = 0.0
    ended: float | None = None
    result: BaseModel | None = None
    error: BaseException | None = None
    stop: threading.Event = field(default_factory=threading.Event)
    thread: threading.Thread | None = None

    def tick(self, done: float) -> None:
        if self.stop.is_set():
            raise Cancelled
        # Never back: a stage's estimate may overshoot the next one's start.
        self.done = max(self.done, min(done, 1.0))

    @property
    def state(self) -> Literal["running", "done", "failed", "cancelled"]:
        if self.ended is None:
            return "running"
        if self.result is not None:
            return "done"
        return "cancelled" if isinstance(self.error, Cancelled) else "failed"


@dataclass
class Jobs:
    """The Planner's last job of each kind, and the threads still running."""

    last: dict[str, Job] = field(default_factory=dict[str, Job])
    threads: list[threading.Thread] = field(default_factory=list[threading.Thread])
    lock: threading.Lock = field(default_factory=threading.Lock)

    def start(self, kind: str, work: Callable[[Tick], BaseModel]) -> Job:
        job = Job(uuid.uuid4().hex)

        def body() -> None:
            try:
                job.result = work(job.tick)
                job.done = 1.0
            except BaseException as exc:
                job.error = exc
            finally:
                job.ended = time.monotonic()

        job.thread = threading.Thread(target=body, name=f"planner-job-{job.id}", daemon=True)
        with self.lock:
            before = self.last.get(kind)
            if before is not None:
                before.stop.set()
            self.last[kind] = job
            self.threads = [t for t in self.threads if t.is_alive()] + [job.thread]
        job.thread.start()
        return job

    def get(self, job_id: str) -> Job:
        job = next((j for j in self.last.values() if j.id == job_id), None)
        if job is None:
            raise JobNotFoundError("This run is not the Planner's last one: run it again")
        return job

    def result[T: BaseModel](self, job_id: str, kind: type[T]) -> T:
        """The run's result, or its error raised as the synchronous endpoint would."""
        job = self.get(job_id)
        if job.ended is None:
            raise JobRunningError("The run has not ended: wait for it, or stop it")
        if isinstance(job.error, Cancelled):
            raise JobCancelledError("The run was stopped: run it again")
        if job.error is not None:
            raise job.error
        if not isinstance(job.result, kind):
            raise JobNotFoundError("This run is not the Planner's last one: run it again")
        return job.result

    def stop_all(self, timeout: float = 30) -> None:
        """Stop every job and wait for every thread, a replaced one's too."""
        for job in self.last.values():
            job.stop.set()
        for thread in self.threads:
            thread.join(timeout)


def get_planner_jobs(request: Request) -> Jobs:
    return cast("Jobs", request.app.state.planner_jobs)


class JobOut(BaseModel):
    """Where a background run is."""

    id: str
    state: Literal["running", "done", "failed", "cancelled"]
    done_pct: float = Field(description="The share done, 0 to 100")
    left_seconds: float | None = Field(description="An estimate, from 3 % done; None before")


def job_out(job: Job) -> JobOut:
    seconds = (job.ended or time.monotonic()) - job.started
    estimate = job.ended is None and job.done >= ESTIMATE_FROM
    return JobOut(
        id=job.id,
        state=job.state,
        done_pct=100 * job.done,
        left_seconds=seconds * (1 - job.done) / job.done if estimate else None,
    )


@router.get("/planner/jobs/{job_id}", response_model=JobOut)
def job_status(job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]) -> JobOut:
    """Where the run is."""
    return job_out(jobs.get(job_id))


@router.delete("/planner/jobs/{job_id}", status_code=204)
def stop_job(job_id: str, jobs: Annotated[Jobs, Depends(get_planner_jobs)]) -> Response:
    """Stop the run: it ends at its next step."""
    jobs.get(job_id).stop.set()
    return Response(status_code=204)
