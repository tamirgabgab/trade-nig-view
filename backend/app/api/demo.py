"""``/api/demo`` - the demo centre (DC1, ADR 0276): the pending demo's steps as ``HANDOFF.md`` has
them, and the demo day run from the app; ``/api/marks`` - what the user marked as checked."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request, Response

from app.config import Settings, get_settings
from app.demo.day import DemoDay, DemoDayState
from app.demo.steps import DemoStep, read
from app.serve import UI_PORT
from app.storage.marks import Mark, MarkChange, Marks
from app.tools.http import BASE

router = APIRouter(tags=["demo"])


def get_day(request: Request) -> DemoDay:
    return cast("DemoDay", request.app.state.demo_day)


def get_marks(request: Request) -> Marks:
    return cast("Marks", request.app.state.marks)


Day = Annotated[DemoDay, Depends(get_day)]
Store = Annotated[Marks, Depends(get_marks)]


@router.get("/demo/steps", response_model=list[DemoStep])
def demo_steps(settings: Annotated[Settings, Depends(get_settings)]) -> list[DemoStep]:
    return read(settings.handoff_file)


@router.get("/demo/day", response_model=DemoDayState)
def demo_day(day: Day) -> DemoDayState:
    return day.state()


@router.post("/demo/day", response_model=DemoDayState)
def run_demo_day(request: Request, day: Day) -> DemoDayState:
    # The address this server listens on, not the request's Host: in development the page is on
    # Vite's port, and the tests' server is not on 8000. ``app.serve`` answers on the page's port
    # too, where the browser asks: there it is the app on 8000, the one the Planner's skill asks.
    port = request.scope["server"][1]
    day.start(BASE if port == UI_PORT else f"http://127.0.0.1:{port}/api")
    return day.state()


@router.delete("/demo/day", response_model=DemoDayState)
def stop_demo_day(day: Day) -> DemoDayState:
    day.stop()
    return day.state()


@router.get("/marks", response_model=list[Mark])
def list_marks(store: Store) -> list[Mark]:
    return store.list()


@router.patch("/marks", status_code=HTTPStatus.NO_CONTENT)
def change_mark(body: MarkChange, store: Store) -> Response:
    store.change(body)
    return Response(status_code=HTTPStatus.NO_CONTENT)
