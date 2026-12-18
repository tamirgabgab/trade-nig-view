"""DEF12: the background threads (Relations, Ranking, the research agent's nightly run) wait
Settings > Market data's background minutes between their looks, read at each look."""

from __future__ import annotations

from typing import Any

import pytest

from app.api.agent import ResearchAgent
from app.api.ranking_run import Ranking
from app.api.relations_run import Relations
from app.models.settings import AppSettings, MarketData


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
