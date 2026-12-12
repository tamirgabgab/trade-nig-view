"""The journal's lessons (LP4, ADR 0153) through ``GET /api/journal``, on the e2e universe."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.api.test_journal import MORNING, NOW, api, at, journal, record, tag_id

__all__ = ["api"]

BEFORE = Path(__file__).parents[1] / "fixtures" / "lp4_journal_before.json"


def seed_journal(api: TestClient) -> None:
    """Entered, skipped, tagged, void and open decisions on the e2e data's last day."""
    breakout, fomo = tag_id(api, "Breakout"), tag_id(api, "FOMO")
    for minute, body in [
        (0, {"tags": [breakout]}),
        (5, {"tags": [breakout, fomo], "size": {"target": 23.3, "stop": 22.9}}),
        (10, {"entered": False, "confidence": 30, "tags": [fomo]}),
        (15, {"size": {"target": 23.2, "stop": 22.95}}),
        (20, {"tags": [fomo], "note": "void me"}),
    ]:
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
