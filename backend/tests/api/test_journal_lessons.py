"""The journal's lessons (LP4, ADR 0153) through ``GET /api/journal``, on the e2e universe."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.data.bar_service import BarService
from app.errors import SymbolNotFoundError
from app.models.symbols import SymbolInfo
from tests.api.test_journal import MORNING, NOW, api, at, journal, record, tag_id, tags

__all__ = ["api"]

BEFORE = Path(__file__).parents[1] / "fixtures" / "lp4_journal_before.json"


def seed_journal(api: TestClient) -> None:
    """Entered, skipped, tagged, void and open decisions on the e2e data's last day."""
    breakout, fomo = tag_id(api, "Breakout"), tag_id(api, "FOMO")
    plan: list[tuple[int, dict[str, Any]]] = [
        (0, {"tags": [breakout]}),
        (5, {"tags": [breakout, fomo], "size": {"target": 23.3, "stop": 22.9}}),
        (10, {"entered": False, "confidence": 30, "tags": [fomo]}),
        (15, {"size": {"target": 23.2, "stop": 22.95}}),
        (20, {"tags": [fomo], "note": "void me"}),
    ]
    for minute, body in plan:
        at(api, MORNING.replace(minute=minute))
        record(api, **body)
    at(api, MORNING.replace(hour=20, minute=50))
    record(api, h=200)  # still open at NOW
    at(api, NOW)
    voided = next(e for e in journal(api)["entries"] if e["decision"]["note"] == "void me")
    api.post(f"/api/journal/{voided['id']}/void", json={"text": "typo"})


def normalised(body: dict[str, Any]) -> dict[str, Any]:
    """The response without the random decision ids (each replaced by its place)."""
    ids = {e["id"]: i for i, e in enumerate(body["entries"])}
    text = json.dumps(body, sort_keys=True)
    for decision, i in ids.items():
        text = text.replace(decision, f"decision-{i}")
    return cast(dict[str, Any], json.loads(text))


def test_the_existing_fields_are_the_same_as_before_lp4(api: TestClient) -> None:
    seed_journal(api)
    got = normalised(journal(api))
    got.pop("lessons", None)
    if os.environ.get("LP4_WRITE_BEFORE"):  # once, on the commit before LP4
        BEFORE.write_text(json.dumps(got, indent=1, sort_keys=True) + "\n")
    assert got == json.loads(BEFORE.read_text())
    assert len(cast(FastAPI, api.app).state.decisions.rows()) > 6


def test_the_lessons_count_entered_decisions_with_an_r_only(api: TestClient) -> None:
    seed_journal(api)
    got = journal(api, min_tag=1)
    lessons, entries = got["lessons"], got["entries"]
    counted = [
        e for e in entries
        if e["decision"]["entered"] and e["void"] is None and e["outcome"] is not None
        and e["outcome"]["r"] is not None
    ]  # fmt: skip
    # out: the open one, the void one, the skipped one and the gap through the stop (no R)
    assert lessons["decisions"] == len(counted) == 2
    rs = sorted(e["outcome"]["r"] for e in counted)
    breakout = next(t for t in lessons["tags"] if t["tag"] == tag_id(api, "Breakout"))
    assert breakout["count"] == 2
    assert breakout["tagged"]["mean"] == pytest.approx(sum(rs) / 2, rel=1e-12)
    assert breakout["tagged"]["total"] == pytest.approx(sum(rs), rel=1e-12)
    assert breakout["other"] is None  # nothing without it
    assert (breakout["p"], breakout["q"], breakout["flag"]) == (None, None, None)
    fomo = next(t for t in lessons["tags"] if t["tag"] == tag_id(api, "FOMO"))
    assert fomo["count"] == 1
    assert fomo["tagged"]["mean"] == rs[0]
    assert (fomo["tagged"]["hits"], fomo["tagged"]["sided"]) == (0, 1)  # the stop
    assert fomo["other"]["mean"] == rs[1]
    assert (fomo["other"]["hits"], fomo["other"]["sided"]) == (0, 0)  # the neither
    assert fomo["q"] == fomo["p"]  # alone in the family
    assert {t["tag"] for t in lessons["tags"]} == {t["id"] for t in tags(api)}


def test_under_the_minimum_a_tag_is_too_few(api: TestClient) -> None:
    seed_journal(api)
    lessons = journal(api)["lessons"]  # the default: 5
    assert all(t["tagged"] is None and t["p"] is None for t in lessons["tags"])
    assert [c["mean"] for c in lessons["hours"]] == [None]


def test_the_hour_and_the_day_are_the_exchanges(api: TestClient) -> None:
    seed_journal(api)
    lessons = journal(api, min_tag=1)["lessons"]
    (cell,) = lessons["hours"]  # 10:05 and 10:15 in New York on a Friday
    assert (cell["weekday"], cell["hour"], cell["count"]) == (4, 10, 2)
    (day,) = lessons["days"]
    assert (day["day"], day["count"]) == ("2026-11-20", 2)
    entries = journal(api)["entries"]
    counted = {e["id"] for e in entries if e["outcome"] and e["outcome"]["r"] is not None
               and e["decision"]["entered"] and e["void"] is None}  # fmt: skip
    assert set(day["ids"]) == counted
    assert cell["mean"] == pytest.approx(day["total"] / 2, rel=1e-12)


def test_a_symbol_gone_from_the_universe_reads_new_yorks_clock(api: TestClient) -> None:
    seed_journal(api)
    service = cast(BarService, cast(FastAPI, api.app).state.bar_service)

    def gone(symbol: str) -> SymbolInfo:
        raise SymbolNotFoundError(symbol)

    service.resolve = gone
    assert journal(api, min_tag=1)["lessons"]["hours"][0]["hour"] == 10


def test_the_lessons_never_join_an_outcome(api: TestClient) -> None:
    at(api, MORNING)
    record(api)
    at(api, NOW)
    first = journal(api)
    assert first["lessons"]["decisions"] == int(first["entries"][0]["outcome"]["r"] is not None)
    rows = len(cast(FastAPI, api.app).state.decisions.rows())
    journal(api, min_tag=1, draws=200, seed=3)
    assert len(cast(FastAPI, api.app).state.decisions.rows()) == rows


def test_the_same_journal_gives_the_same_p(api: TestClient) -> None:
    seed_journal(api)
    one = journal(api, min_tag=1, seed=11)["lessons"]
    assert journal(api, min_tag=1, seed=11)["lessons"] == one
