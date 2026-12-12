"""LP6 (named templates) adds a document store of its own: a saved layout, the settings document
with my defaults, and a settings file exported before LP6 read exactly as before.

Each ``fixtures/lp6_<name>_before.json`` was recorded on the code before LP6 (``LP6_RECORD=1``,
commit ``62b3d4a2``). ``lp6_export_before.json`` is the Settings > Export file of that document
(``{app, schema_version, settings}``): the frontend's import test loads it as it is.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.settings import AppSettings

FIXTURES = Path(__file__).parents[1] / "fixtures"

LAYOUT: dict[str, Any] = {
    "revision": 0,
    "grid": "1x2",
    "active": 1,
    "charts": [
        {
            "symbol": "AAPL",
            "interval": "1D",
            "chart_type": "candles",
            "scale_mode": "normal",
            "indicators": [
                {"uid": "rsi-1", "id": "rsi", "params": {"length": 9}, "pane_stretch": 2.5},
                {
                    "uid": "ema-2",
                    "id": "ema",
                    "params": {"length": 50},
                    "styles": {
                        "ma": {
                            "color": "#ff0000",
                            "line_width": 3,
                            "line_style": "dashed",
                            "visible": True,
                        }
                    },
                    "visible": False,
                },
            ],
        },
        {"symbol": "SPY", "interval": "1h", "chart_type": "line", "scale_mode": "log"},
    ],
}

MINE: dict[str, Any] = {
    "rsi": {
        "params": {"length": 9},
        "styles": {"rsi": {"color": "#ff00ff", "line_width": 2, "line_style": "dashed"}},
    },
    "sma": {"params": {"length": 50}},
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _before(name: str, got: Any) -> Any:
    """The recorded response (``LP6_RECORD=1`` writes it, once, on the code before LP6)."""
    path = FIXTURES / f"lp6_{name}_before.json"
    if os.environ.get("LP6_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_a_saved_layout_reads_as_before(client: TestClient) -> None:
    saved = client.put("/api/layouts/lp6", json=LAYOUT)
    assert saved.status_code == 200, saved.text
    got = {k: v for k, v in client.get("/api/layouts/lp6").json().items() if k != "updated_at"}
    assert got == _before("layout", got)


def test_my_defaults_read_as_before(client: TestClient) -> None:
    doc = AppSettings().model_dump(mode="json")
    doc["my_defaults"]["indicators"] = MINE
    saved = client.put("/api/settings", json={"revision": 0, "settings": doc})
    assert saved.status_code == 200, saved.text
    got = {k: v for k, v in client.get("/api/settings").json().items() if k != "updated_at"}
    assert got == _before("settings", got)
    export = {"app": "ChartLab settings", "schema_version": 3, "settings": got["settings"]}
    assert export == _before("export", export)
