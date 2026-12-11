"""``POST /api/odds`` on the synthetic e2e universe (offline, DT11): the e2e bars are a random
walk, so no source helps and the model is shown not to beat the constant. Its 5-minute bars are
too short for a month's volatility; the session clock's input is tested in ``test_odds``."""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import odds as api
from app.api.agents import clock
from app.models.bars import Interval
from tests.api.test_setup_history import bars


def run(client: TestClient, status: int = 200, **body: Any) -> Any:
    time, close = bars("daily", -1)
    request = {
        "symbol": "AAPL",
        "adjusted": False,
        "time": time,
        "entry": close,
        "target": close * 1.05,
        "stop": close * 0.975,
        "h": 20,
        "setup": {"kind": "level", "level": close},
        **body,
    }
    response = client.post("/api/odds", json=request)
    assert response.status_code == status, response.text
    return response.json()


def test_daily_odds_on_a_random_walk(e2e_client: TestClient) -> None:
    body = run(e2e_client)
    assert body["side"] == "long"
    assert body["break_even"] == pytest.approx(1 / 3)  # R = 2
    assert body["labelled"] > 5000
    assert body["fitted"] > 100
    assert body["calibration"] == "isotonic"
    assert 0 < body["p"] < 1
    assert body["beats_constant"] is False  # shown, never hidden
    assert body["skill"] < 0
    by_id = {s["id"]: s for s in body["sources"]}
    assert by_id["session"]["status"] == "left_out"
    assert by_id["session"]["why"] == "intraday bars only"
    assert by_id["meta_label"]["why"] == "no saved model chosen"
    assert by_id["forecast"]["status"] in ("kept", "zero")
    assert all(s["weights"] == [] for s in body["sources"] if s["status"] != "kept")
    assert sum(b["count"] for b in body["reliability"]) == body["scored"]
    assert len(body["ranges"]) == 8  # F1 and zero, split and normalised, 80 and 90 %
    for r in body["ranges"]:
        assert r["low"] < body["origin_close"] < r["high"]
        assert abs(r["measured"] - r["coverage"]) < 0.05


def test_each_source_against_the_constant_on_its_rows(e2e_client: TestClient) -> None:
    """DT17 (ADR 0144): D7, each source's Brier beside the constant's on the same rows; D12, the
    skill's lower bound at Settings' confidence (at 50% it is the skill itself, z = 0)."""
    body = run(e2e_client, settings={"beats_confidence": 0.5})
    assert body["skill_low"] == pytest.approx(body["skill"])
    for s in body["sources"]:
        if s["n"] > 0:
            assert s["skill"] == pytest.approx(1 - s["brier"] / s["brier_constant"])
    # QB3 (ADR 0147): each source's p against the constant, its q among the sources.
    tested = [s for s in body["sources"] if s["p_value"] is not None]
    assert tested
    for s in tested:
        assert 0 <= s["p_value"] <= s["q_value"] <= 1
        assert s["survives"] == (s["q_value"] <= 0.10)
    assert all(s["q_value"] is None for s in body["sources"] if s["p_value"] is None)
    strict = run(e2e_client, settings={"beats_confidence": 0.99})
    assert strict["skill_low"] < body["skill_low"]


def test_the_origin_says_whether_it_is_the_last_closed_bar(e2e_client: TestClient) -> None:
    """The combined review of DT16 and DT17: the frontend reads the journal's rule from here (the
    journal freezes p only from an origin on the last closed bar)."""
    assert run(e2e_client)["origin_last_closed"] is True  # the e2e bars end in the past
    time, close = bars("daily", -5)
    older = run(e2e_client, time=time, entry=close, target=close * 1.05, stop=close * 0.975,
                setup={"kind": "level", "level": close})  # fmt: skip
    assert older["origin_last_closed"] is False
    assert older["next_closes_at"] is not None
    assert older["origin_closes_at"] < older["next_closes_at"]


def test_the_origin_is_judged_on_the_clock_as_the_journal(e2e_client: TestClient) -> None:
    """The review of the combined fixes: the clock dependency, as ``POST /journal`` reads it, so a
    test (or a skill run at a set time) gets the journal's own answer."""
    last = run(e2e_client)
    assert last["next_closes_at"] is None
    app: Any = e2e_client.app
    app.dependency_overrides[clock] = lambda: datetime.fromtimestamp(
        last["origin_closes_at"] - 1, UTC
    )
    try:
        assert run(e2e_client)["origin_last_closed"] is False  # still forming then
    finally:
        del app.dependency_overrides[clock]


def test_too_few_events_or_residuals_give_no_number(e2e_client: TestClient) -> None:
    body = run(e2e_client, settings={"min_events": 10_000, "min_residuals": 100_000})
    assert body["p"] is None
    assert body["brier"] is None
    assert body["why"].startswith("Not enough yet (")
    assert all(r["low"] is None and r["why"].startswith("Not enough yet (") for r in body["ranges"])


def test_the_isotonic_end_block_setting_reaches_the_map(e2e_client: TestClient) -> None:
    """DT16's review (DT-D3, ADR 0140): Settings > Probabilities' least points in an end block
    reaches the isotonic map (one block of every point: the map is the rows' base rate)."""
    one = run(e2e_client, settings={"min_end_block": 1})
    pooled = run(e2e_client, settings={"min_end_block": 10_000})
    assert pooled["calibration"] == one["calibration"] == "isotonic"
    assert pooled["p"] != one["p"]
    filled = [sum(b["count"] > 0 for b in r["reliability"]) for r in (pooled, one)]
    assert filled[0] < filled[1]  # each window's map is one level: fewer bins hold forecasts


def test_without_a_setup_or_beyond_the_forecast_horizon(e2e_client: TestClient) -> None:
    body = run(e2e_client, setup=None, h=80)
    by_id = {s["id"]: s for s in body["sources"]}
    assert by_id["setup"]["why"] == "no setup in the History form"
    assert by_id["forecast"]["why"] == "the forecast's horizon is 60 bars at most"
    assert {r["centre"] for r in body["ranges"]} == {"zero"}


def test_a_saved_model_not_walked_yet(e2e_client: TestClient) -> None:
    body = run(e2e_client, meta_model="nothing-saved")
    by_id = {s["id"]: s for s in body["sources"]}
    assert by_id["meta_label"]["why"].startswith("not computed yet")


def test_the_platt_setting_and_an_invalid_plan(e2e_client: TestClient) -> None:
    body = run(e2e_client, settings={"calibration": "platt"})
    assert body["calibration"] == "platt"
    run(e2e_client, 422, settings={"coverage_low": 0.9, "coverage_high": 0.8})
    _, close = bars("daily", -1)
    run(e2e_client, 422, target=close * 0.9)  # the entry outside target and stop


def test_a_horizon_longer_than_the_history_gives_no_range(e2e_client: TestClient) -> None:
    """Some 30 bars before the origin and h = 40: no move is known, so no range (and no 500)."""
    time, close = bars("daily", 30)
    body = run(e2e_client, time=time, entry=close, target=close * 1.05, stop=close * 0.975, h=40)
    assert all(r["low"] is None for r in body["ranges"])


def test_the_meta_label_lands_on_the_bar_holding_its_day(monkeypatch: pytest.MonkeyPatch) -> None:
    """Daily: on its decision day only; weekly: on the week starting on or before it."""
    trades = [SimpleNamespace(symbol="X", side=1, p=0.7, day=date(1970, 1, 14))]  # day 13

    def model_validate(_: object) -> SimpleNamespace:
        return SimpleNamespace(trades=trades)

    def stored(_: str) -> dict[str, object]:
        return {"filter": {}}

    monkeypatch.setattr(api.MetaFilter, "model_validate", model_validate)
    filters = SimpleNamespace(stored=stored)

    class Past:
        def __init__(self, days: list[int]) -> None:
            self.time = np.array(days) * 86_400
            self.session = None

        def __len__(self) -> int:
            return len(self.time)

    def label(days: list[int], interval: Interval) -> list[float]:
        d = SimpleNamespace(past=Past(days), side="long", info=SimpleNamespace(symbol="X"))
        out, why = api._meta_label(d, interval, "m", filters)  # type: ignore[arg-type]
        assert why is None
        return np.nan_to_num(out, nan=-1).tolist()

    assert label([11, 12, 13, 14], Interval.D1) == [-1, -1, 0.7, -1]
    assert label([11, 12, 14], Interval.D1) == [-1, -1, -1]  # no bar that day: none
    assert label([4, 11, 18], Interval.W1) == [-1, 0.7, -1]
