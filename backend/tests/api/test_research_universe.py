"""``/api/research-universe`` (QB4, ADR 0148) on the end-to-end data: the counts from the cache
and the queue's stored intent, within the screen's 200 ms; Load kept across a restart."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from tests.conftest import Budget


def test_the_research_universe_before_and_after_load(
    budget: Budget, e2e_client: TestClient
) -> None:
    e2e_client.get("/api/research-universe")  # the first request's imports and cache open
    started_at = time.perf_counter()
    body = e2e_client.get("/api/research-universe").json()
    budget(time.perf_counter() - started_at, 0.2)  # read from the cache: nothing downloads
    assert (body["as_of"], body["since"]) == ("2026-08-18", "2016-01-01")
    assert (body["members"], body["current"], body["past"]) == (5, 4, 1)
    assert body["loading"] is False
    assert body["missing"] == 0
    assert body["missing_members"] == []
    assert body["queued"] == body["members"] - body["loaded"]
    assert body["past_missing_share"] is None  # some are still queued
    assert body["etfs"] == 3  # SPY, XLK, XLF: the US ETFs of the trading universe
    assert body["unknown_sector"] == 1
    assert {s["sector"]: s["members"] for s in body["sectors"]} == {
        "Financials": 1,
        "Information Technology": 3,
    }
    assert e2e_client.post("/api/research-universe/load").status_code == 204
    assert e2e_client.get("/api/research-universe").json()["loading"] is True


def test_the_first_year_follows_settings_quant(e2e_client: TestClient) -> None:
    got = e2e_client.get("/api/settings").json()
    settings = got["settings"]
    settings["quant"]["research_from"] = 2020
    saved = e2e_client.put(
        "/api/settings", json={"revision": got["revision"], "settings": settings}
    )
    assert saved.status_code == 200, saved.text
    assert e2e_client.get("/api/research-universe").json()["since"] == "2020-01-01"
