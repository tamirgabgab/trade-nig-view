"""XY5 and XY6 (seven classic indicators) only add: every indicator there before computes the same
values with the same response, and the registry lists it as before but for the added fields.

Each ``fixtures/xy5_<name>_before.json`` was recorded on the code before XY5 (``XY5_RECORD=1``,
commit ``cb245ac4``).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.snapshots import near, without_xy5

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: What XY5 adds to a computed response.
ADDED_RESPONSE = ("offsets", "note")
TAIL = 30  # the last bars of each output compared (the whole history is thousands of bars)


def _before(name: str, got: Any) -> Any:
    """The recorded value (``XY5_RECORD=1`` writes it, once, on the code before XY5)."""
    path = FIXTURES / f"xy5_{name}_before.json"
    if os.environ.get("XY5_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def test_the_registry_lists_as_before(api: TestClient) -> None:
    got = without_xy5(api.get("/api/indicators").json())  # AB4's funds left out too
    assert got == _before("indicators", got)


def test_every_indicator_computes_as_before(api: TestClient) -> None:
    got: dict[str, Any] = {}
    for info in without_xy5(api.get("/api/indicators").json()):
        for symbol in ("AAPL", "^GSPC"):  # with and without volume
            response = api.post(
                "/api/indicators/compute", json={"symbol": symbol, "id": info["id"]}
            )
            assert response.status_code == 200, (info["id"], response.text)
            body = {k: v for k, v in response.json().items() if k not in ADDED_RESPONSE}
            body["count"] = len(body.pop("time"))
            body["outputs"] = {k: v[-TAIL:] for k, v in body["outputs"].items()}
            got[f"{info['id']}@{symbol}"] = body
    assert got == near(_before("compute", got))
