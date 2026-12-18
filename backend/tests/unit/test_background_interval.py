"""DEF12: the background threads (Relations, Ranking, the research agent's nightly run) wait
Settings > Market data's background minutes between their looks, read at each look."""

from __future__ import annotations

import sqlite3
from typing import Any

import pytest

from app.api.agent import ResearchAgent
from app.api.ranking_run import Ranking
from app.api.relations_run import Relations
from app.models.settings import AppSettings, MarketData
from app.settings_live import background_seconds


class _Stop:
    """Stops after two looks; records each wait."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    def wait(self, seconds: float) -> None:
        self.waits.append(seconds)

    def is_set(self) -> bool:
        return len(self.waits) > 2


@pytest.mark.parametrize("cls", [Relations, Ranking, ResearchAgent])
def test_each_look_waits_the_settings_minutes(cls: type[Any]) -> None:
    minutes = iter([5, 40])
    runner = object.__new__(cls)
    runner._stop = _Stop()
    runner._settings = lambda: AppSettings(market_data=MarketData(background_min=next(minutes)))
    runner.due = lambda: None
    runner.nightly = lambda: None
    runner._loop()
    assert runner._stop.waits[1:] == [300, 2400]


def test_a_failed_read_waits_fifteen_minutes_and_keeps_the_thread() -> None:
    """A locked app.db while the interval is read: the default wait, no exception."""

    def locked() -> AppSettings:
        raise sqlite3.OperationalError("database is locked")

    assert background_seconds(locked) == 900
    assert background_seconds(AppSettings) == 900
