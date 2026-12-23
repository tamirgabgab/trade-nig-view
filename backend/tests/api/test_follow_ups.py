"""NT4's follow-ups through the app (ADR 0167): a watcher's firing opens a shadow trade that
plays on its bars and shows in ``GET /api/follow-ups`` with its record; the plan an alert may
carry and the ones refused; 'I took it' links a DT13 decision; a follow-up's fault never costs
the alerts their firing or its message."""

from __future__ import annotations

import itertools
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data.alerts import AlertService
from app.data.bar_service import BarService
from app.data.follow_ups import FollowUpService, against
from app.models.follow_ups import Bounds, FollowUpRecord, ResearchLink
from tests.api.test_journal import LATE, MORNING, at
from tests.api.test_watchers import (
    ABOVE,
    Revealed,
    _after_close,  # pyright: ignore[reportPrivateUsage]
    _check,  # pyright: ignore[reportPrivateUsage]
    _daily,  # pyright: ignore[reportPrivateUsage]
    _verdicts,  # pyright: ignore[reportPrivateUsage]
    clock,  # noqa: F401  # pyright: ignore[reportUnusedImport] - the fixture
    service,  # noqa: F401  # pyright: ignore[reportUnusedImport] - the fixture
)


class RevealedDaily(Revealed):
    """With the daily bars the dividends are read from (the whole series: only the days between
    a trade's entry and exit are summed)."""

    def daily(self, info: Any) -> Any:
        return self.real.daily(info)


@pytest.fixture
def follow(e2e_client: TestClient, service: AlertService, clock: list[float]) -> FollowUpService:  # noqa: F811
    f = cast(FollowUpService, cast(FastAPI, e2e_client.app).state.follow_ups)
    real = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service)
    f._bars = cast(BarService, RevealedDaily(real, clock))  # pyright: ignore[reportPrivateUsage]
    f._clock = lambda: clock[0]  # pyright: ignore[reportPrivateUsage]
    return f


def _watcher(client: TestClient, status: int = 201, **body: Any) -> dict[str, Any]:
    made = client.post(
        "/api/alerts",
        json={
            "symbol": "AAPL",
            "title": "Above SMA 20",
            "trigger": "every",
            "rule": {"kind": "watcher", "filters": ABOVE},
            **body,
        },
    )
    assert made.status_code == status, made.text
    return made.json()


def _edge(e2e_client: TestClient) -> tuple[Any, int]:
    """AAPL's daily bars and a bar whose close turned the watcher true, well inside them."""
    result = _daily(e2e_client)
    v = _verdicts(result)
    n = len(result.frame)
    k = next(i for i in range(n - 200, n - 20) if v[i] == 1 and v[i - 1] == 0)
    return result, k


def test_a_watchers_firing_is_followed_on_its_bars(
    e2e_client: TestClient,
    service: AlertService,  # noqa: F811
    follow: FollowUpService,
    clock: list[float],  # noqa: F811
) -> None:
    result, k = _edge(e2e_client)
    clock[0] = _after_close(result, k - 1)
    alert = _watcher(e2e_client, follow_up={"horizon": 3, "stop": {"kind": "atr", "value": 2}})
    assert alert["follow_up"]["horizon"] == 3
    _check(service)  # takes the state
    clock[0] = _after_close(result, k)
    assert len(_check(service)) == 1
    (t,) = e2e_client.get("/api/follow-ups").json()["trades"]
    assert (t["state"], t["alert_id"], t["fired_bar"]) == (
        "waiting",
        alert["id"],
        int(result.frame.time[k]),
    )
    for i in range(k + 1, k + 4):
        clock[0] = _after_close(result, i)
        _check(service)
    got = e2e_client.get("/api/follow-ups").json()
    (t,) = got["trades"]
    raw = cast(BarService, cast(FastAPI, e2e_client.app).state.bar_service).get_bars(
        "AAPL", result.interval, adjusted=False, limit=10**9
    )
    j = int(np.searchsorted(raw.frame.time, int(result.frame.time[k + 1])))
    assert t["entry"] == pytest.approx(float(raw.frame.open[j]))
    assert t["state"] == "closed"
    assert t["stop_price"] is not None
    assert t["r_net"] is not None
    (rec,) = got["records"]
    assert (rec["alert_id"], rec["n"], rec["too_few"], rec["mean_net"]) == (
        alert["id"],
        1,
        True,
        None,
    )
    assert rec["research"] is None  # NT5's slot


def test_a_watcher_without_a_plan_follows_settings_and_off_takes_none(
    e2e_client: TestClient,
    service: AlertService,  # noqa: F811
    follow: FollowUpService,
    clock: list[float],  # noqa: F811
) -> None:
    result, k = _edge(e2e_client)
    clock[0] = _after_close(result, k - 1)
    mine = _watcher(e2e_client)
    assert "follow_up" not in mine  # the stored alert reads as before NT4
    _watcher(e2e_client, title="Off", follow_up={"on": False})
    _check(service)
    clock[0] = _after_close(result, k)
    assert len(_check(service)) == 2
    (t,) = follow.trades()
    assert t.alert_id == mine["id"]
    assert t.plan.horizon == 10  # Settings' default plan


@pytest.mark.parametrize(
    ("rule", "plan", "why"),
    [
        ({"kind": "time", "at": "10:00"}, {}, "watchers, price and indicator alerts"),
        (
            {"kind": "price", "direction": "crossing_up", "level": 200},
            {"exit": "rule_false"},
            "needs a watcher with rows or a state machine",
        ),
        (
            {"kind": "watcher", "filters": ABOVE},
            {"exit": "expression", "exit_expr": "close >"},
            "follow_up.exit_expr",
        ),
        ({"kind": "watcher", "filters": ABOVE}, {"exit_expr": "close > 1"}, "exit_expr"),
    ],
)
def test_the_plans_an_alert_refuses(
    e2e_client: TestClient, rule: dict[str, Any], plan: dict[str, Any], why: str
) -> None:
    body = {"symbol": "AAPL", "title": "t", "trigger": "every", "rule": rule, "follow_up": plan}
    if rule["kind"] != "watcher":
        body["trigger"] = "once"
    r = e2e_client.post("/api/alerts", json=body)
    assert r.status_code == 422, r.text
    assert why in r.text


def test_an_exit_expression_and_a_price_alerts_plan_are_kept(e2e_client: TestClient) -> None:
    plan = {"exit": "expression", "exit_expr": "close < sma(20)", "benchmark": "QQQ"}
    made = _watcher(e2e_client, follow_up=plan)
    assert made["follow_up"]["exit_expr"] == "close < sma(20)"
    price = e2e_client.post(
        "/api/alerts",
        json={
            "symbol": "AAPL",
            "title": "AAPL above 200",
            "rule": {"kind": "price", "direction": "crossing_up", "level": 200},
            "follow_up": {"side": "short", "target": {"kind": "percent", "value": 3}},
        },
    )
    assert price.status_code == 201, price.text
    assert price.json()["follow_up"]["side"] == "short"


def test_i_took_it_links_a_journal_decision(
    e2e_client: TestClient,
    service: AlertService,  # noqa: F811
    follow: FollowUpService,
    clock: list[float],  # noqa: F811
) -> None:
    result, k = _edge(e2e_client)
    clock[0] = _after_close(result, k - 1)
    _watcher(e2e_client)
    _check(service)
    clock[0] = _after_close(result, k)
    _check(service)
    (t,) = follow.trades()
    at(e2e_client, MORNING)
    size = {"symbol": "AAPL", "entry": 23.0, "stop": 22.5, "target": 24.0, "immediate": True}
    decision = {"size": {**size, "check": LATE}, "interval": "1m", "h": 60, "entered": True}
    r = e2e_client.post(
        f"/api/follow-ups/{t.id}/decision", json={**decision, "confidence": 60, "note": "mine"}
    )
    assert r.status_code == 200, r.text
    (entry,) = e2e_client.get("/api/journal").json()["entries"]
    assert entry["decision"]["note"] == "mine"
    assert r.json()["decision_id"] == entry["id"]
    assert follow.trades()[0].decision_id == entry["id"]
    gone = e2e_client.post("/api/follow-ups/nope/decision", json={**decision, "confidence": 60})
    assert gone.status_code == 404
    assert len(e2e_client.get("/api/journal").json()["entries"]) == 1  # nothing recorded


class Faulty:
    """Follow-ups that fail at every call."""

    def fired(self, *_: Any) -> None:
        raise RuntimeError("fired")

    def exits(self, *_: Any) -> None:
        raise RuntimeError("exits")

    def step(self, *_: Any) -> bool:
        raise RuntimeError("step")

    def has_live(self) -> bool:
        return False

    def delete_alert(self, _: str) -> None:
        raise RuntimeError("delete")


def test_a_failing_follow_up_never_costs_the_alerts_a_firing_or_its_message(
    e2e_client: TestClient,
    service: AlertService,  # noqa: F811
    clock: list[float],  # noqa: F811
) -> None:
    told: list[Any] = []
    service._follow = cast(Any, Faulty())  # pyright: ignore[reportPrivateUsage]
    service._notify = told.extend  # pyright: ignore[reportPrivateUsage]
    result, k = _edge(e2e_client)
    clock[0] = _after_close(result, k - 1)
    made = _watcher(e2e_client, follow_up={"exit": "rule_false"})
    _check(service)
    clock[0] = _after_close(result, k)
    assert len(_check(service)) == 1
    assert len(told) == 1
    assert e2e_client.delete(f"/api/alerts/{made['id']}").status_code == 204


def test_a_firing_on_the_bar_the_last_trade_ends_opens_the_next(
    e2e_client: TestClient,
    service: AlertService,  # noqa: F811
    follow: FollowUpService,
    clock: list[float],  # noqa: F811
) -> None:
    result = _daily(e2e_client)
    v = _verdicts(result)
    n = len(result.frame)
    edges = [i for i in range(n - 400, n - 5) if v[i] == 1 and v[i - 1] == 0]
    k1, k2 = next((a, b) for a, b in itertools.pairwise(edges) if b - a <= 60)
    clock[0] = _after_close(result, k1 - 1)
    _watcher(e2e_client, follow_up={"horizon": k2 - k1})  # the first trade's last bar is k2
    _check(service)
    for i in range(k1, k2 + 1):
        clock[0] = _after_close(result, i)
        _check(service)
    old, new = sorted(follow.trades(), key=lambda t: t.seq)
    assert (old.state, old.exit_time, old.fired_while_open) == (
        "closed",
        int(result.frame.time[k2]),
        0,
    )
    assert new.fired_bar == int(result.frame.time[k2])


def test_a_bad_exit_expression_in_settings_plan_never_stops_the_watchers(
    e2e_client: TestClient,
    service: AlertService,  # noqa: F811
    follow: FollowUpService,
    clock: list[float],  # noqa: F811
) -> None:
    got = e2e_client.get("/api/settings").json()
    settings = got["settings"]
    settings["notifications"]["follow_up"]["plan"] |= {
        "exit": "expression",
        "exit_expr": "close < nosuch(3)",
    }
    body = {"revision": got["revision"], "settings": settings}
    saved = e2e_client.put("/api/settings", json=body)
    assert saved.status_code == 200, saved.text
    result, k = _edge(e2e_client)
    clock[0] = _after_close(result, k - 1)
    _watcher(e2e_client)  # on Settings' plan
    _check(service)
    clock[0] = _after_close(result, k)
    assert len(_check(service)) == 1  # the watcher still fires
    (t,) = follow.trades()
    assert t.signal_time is None


LINK = {
    "study": "Above SMA 20 on AAPL",
    "horizon": 3,
    "side": "long",
    "n": 40,
    "mean_net": 0.01,
    "low": 0.002,
    "high": 0.018,
}


def test_a_watcher_from_a_study_is_compared_with_it(
    e2e_client: TestClient,
    service: AlertService,  # noqa: F811
    follow: FollowUpService,
    clock: list[float],  # noqa: F811
) -> None:
    result, k = _edge(e2e_client)
    clock[0] = _after_close(result, k - 1)
    alert = _watcher(e2e_client, follow_up={"horizon": 3}, research=LINK)
    assert alert["research"] == LINK
    _check(service)
    clock[0] = _after_close(result, k)
    _check(service)
    (rec,) = e2e_client.get("/api/follow-ups").json()["records"]
    assert rec["research"] == {**LINK, "decayed": False}  # too few: never decayed
    _watcher(
        e2e_client,
        422,
        rule={"kind": "price", "direction": "crossing_up", "level": 200},
        research=LINK,
    )
    stop = {"kind": "atr", "value": 2}
    for plan in ({"horizon": 5}, {"horizon": 3, "side": "short"}, {"horizon": 3, "stop": stop}):
        _watcher(e2e_client, 422, follow_up=plan, research=LINK)  # not the study's trade
    _watcher(e2e_client, 422, research=LINK)  # Settings' plan may be anything


@pytest.mark.parametrize(
    ("too_few", "low", "high", "decayed"),
    [
        (False, -0.02, 0.001, True),  # wholly below the study's interval
        (False, 0.019, 0.03, True),  # wholly above
        (False, -0.01, 0.002, False),  # touches it
        (True, -0.02, 0.001, False),  # under the minimum
    ],
)
def test_decayed_is_a_full_record_whose_interval_misses_the_studys(
    too_few: bool, low: float, high: float, decayed: bool
) -> None:
    record = FollowUpRecord(
        alert_id="a",
        title="t",
        kind="watcher",
        n=30,
        live=0,
        fired_while_open=0,
        too_few=too_few,
        minimum=20,
        mean_ci=None if too_few else Bounds(low=low, high=high),
    )
    got = against(record, ResearchLink.model_validate(LINK))
    assert got.decayed is decayed
