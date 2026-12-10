"""DEF10 (ADR 0139): my indicators and drawings are a layer above the registry, so nothing moves.

Each ``fixtures/def10_<name>_before.json`` was recorded on the code before DEF10
(``DEF10_RECORD=1``, commit ``50395968``): the registry as listed, every indicator computed with
its defaults, a saved layout with indicators, and a v3 settings document holding a default chart.
After DEF10 they read the same; the only additions allowed are the new optional fields.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.storage.documents import DocumentStore

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: Fields DEF10 added to a response: the new section, my defaults' new entries, a style's new
#: optional fields (``test_settings`` and the layout tests check them).
NEW = {"tools", "indicators", "drawings", "line_style", "visible"}

LAYOUT: dict[str, Any] = {
    "revision": 0,
    "charts": [
        {
            "symbol": "AAPL",
            "interval": "1D",
            "chart_type": "candles",
            "scale_mode": "normal",
            "indicators": [
                {"uid": "rsi-1", "id": "rsi", "params": {"length": 9}},
                {
                    "uid": "macd-2",
                    "id": "macd",
                    "styles": {"macd": {"color": "#ff0000", "line_width": 3}},
                    "visible": False,
                },
            ],
        }
    ],
}

DEFAULT_CHART: dict[str, Any] = {
    "interval": "1h",
    "chart_type": "line",
    "line_source": "high",
    "scale_mode": "log",
    "indicators": [
        {"uid": "ema-1", "id": "ema", "params": {"length": 50}},
        {"uid": "bb-2", "id": "bb", "styles": {"upper": {"color": "#00ff00", "line_width": 1}}},
    ],
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _close(got: Any, want: Any, at: str = "") -> None:
    if isinstance(want, dict):
        added = set(got) - set(want)  # pyright: ignore[reportUnknownArgumentType]
        assert added <= NEW, f"{at}: {added}"
        assert set(want) <= set(got), at  # pyright: ignore[reportUnknownArgumentType]
        for k, w in want.items():  # pyright: ignore[reportUnknownVariableType]
            _close(got[k], w, f"{at}.{k}")
    elif isinstance(want, list):
        assert len(got) == len(want), at  # pyright: ignore[reportUnknownArgumentType]
        for i, (g, w) in enumerate(zip(got, want, strict=True)):  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            _close(g, w, f"{at}[{i}]")
    elif isinstance(want, float) and isinstance(got, float):
        assert got == pytest.approx(want, rel=1e-9, abs=1e-12), at
    else:
        assert got == want, at


def _before(name: str, got: Any) -> Any:
    """The recorded response (``DEF10_RECORD=1`` writes it, once, on the code before DEF10)."""
    path = FIXTURES / f"def10_{name}_before.json"
    if os.environ.get("DEF10_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, separators=(",", ":")))
    return json.loads(path.read_text())


def test_the_registry_reads_as_before(client: TestClient) -> None:
    got = client.get("/api/indicators").json()
    _close(got, _before("registry", got))


def test_every_indicator_at_its_defaults_computes_as_before(client: TestClient) -> None:
    ids = [spec["id"] for spec in client.get("/api/indicators").json()]
    got: dict[str, Any] = {}
    for indicator in ids:
        response = client.post(
            "/api/indicators/compute",
            json={"symbol": "AAPL", "id": indicator, "start": 1_745_000_000},
        )
        assert response.status_code == 200, f"{indicator}: {response.text}"
        got[indicator] = response.json()
    _close(got, _before("indicators", got))


def test_a_saved_layout_reads_as_before(client: TestClient) -> None:
    saved = client.put("/api/layouts/def10", json=LAYOUT)
    assert saved.status_code == 200, saved.text
    got = client.get("/api/layouts/def10").json()
    got = {k: v for k, v in got.items() if k not in {"updated_at"}}
    _close(got, _before("layout", got))


def test_a_v3_document_with_a_default_chart_reads_as_before(client: TestClient) -> None:
    store = cast("DocumentStore", client.app.state.settings_store)  # type: ignore[attr-defined]
    store.put("app", 0, {"schema_version": 3, "chart": {"default_chart": DEFAULT_CHART}})
    got = client.get("/api/settings").json()["settings"]
    _close(got, _before("settings", got))
