"""LP9 (the free screener) only adds: B5's strategy screener, the indicator registry, the settings
document and a saved watchlist read exactly as before.

Each ``fixtures/lp9_<name>_before.json`` was recorded on the code before LP9 (``LP9_RECORD=1``,
commit ``4f7286da``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.settings import AppSettings
from tests.api.nt5_settings import without_nt5
from tests.api.nt7_settings import without_nt7

FIXTURES = Path(__file__).parents[1] / "fixtures"

WATCHLIST: dict[str, Any] = {
    "revision": 0,
    "sections": [
        {"title": "Tech", "symbols": ["AAPL", "MSFT"]},
        {"title": "Funds", "symbols": ["SPY"]},
    ],
}


def _before(name: str, got: Any) -> Any:
    """The recorded response (``LP9_RECORD=1`` writes it, once, on the code before LP9)."""
    path = FIXTURES / f"lp9_{name}_before.json"
    if os.environ.get("LP9_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def _near(expected: Any) -> Any:
    """``expected`` with every float compared to 1e-12: a computed value (an EMA, a percentile)
    goes through the platform's libm, whose last bit differs between Linux, where it was recorded,
    and Windows (LP7's lesson)."""
    if isinstance(expected, float):
        return pytest.approx(expected, rel=1e-12, abs=1e-12)
    if isinstance(expected, dict):
        return {k: _near(v) for k, v in expected.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(expected, list):
        return [_near(v) for v in expected]  # pyright: ignore[reportUnknownVariableType]
    return expected


def test_the_strategy_screener_reads_as_before(api: TestClient) -> None:
    examples = api.get("/api/strategies").json()["examples"]
    name = "Example: MA 20/50 cross with the weekly trend"
    strategy = next(e["strategy"] for e in examples if e["name"] == name)
    response = api.post(
        "/api/watchlist/screen",
        json={"symbols": ["AAPL", "MSFT", "SPY", "NOPE"], "strategy": strategy},
    )
    assert response.status_code == 200, response.text
    got = response.json()
    assert any(r["regime"] is not None for r in got["rows"])
    assert got == _near(_before("screen", got))


def test_the_indicator_registry_reads_as_before(api: TestClient) -> None:
    # NT3's two Expression indicators (ADR 0166) came after; the others read as before.
    got = [s for s in api.get("/api/indicators").json() if s["id"] not in ("expr", "expr_price")]
    assert got == _before("indicators", got)


def test_the_settings_document_reads_as_before(api: TestClient) -> None:
    saved = api.put(
        "/api/settings", json={"revision": 0, "settings": AppSettings().model_dump(mode="json")}
    )
    assert saved.status_code == 200, saved.text
    got = without_nt7(without_nt5(api.get("/api/settings").json()["settings"]))
    # NT1 (ADR 0162) added two fields with defaults, after LP9's record; the rest reads as before.
    assert got.pop("notifications") == AppSettings().notifications.model_dump(mode="json")
    assert got["agents"].pop("background_always") is True
    assert got == _before("settings", got)


def test_a_saved_watchlist_reads_as_before(api: TestClient) -> None:
    saved = api.put("/api/watchlists/LP9", json=WATCHLIST)
    assert saved.status_code == 200, saved.text
    got = sorted(  # by name: two lists saved in the same second have no newest
        (
            # XY4 adds a list's view (its columns and sort): the rest reads as before.
            {k: v for k, v in w.items() if k not in ("updated_at", "view")}
            for w in api.get("/api/watchlists").json()["watchlists"]
        ),
        key=lambda w: w["name"],
    )
    assert got == sorted(_before("watchlist", got), key=lambda w: w["name"])
