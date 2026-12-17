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

from tests.snapshots import near

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: The ids XY5 and XY6 add (left out of the comparison).
NEW = {"ichimoku", "psar", "aroon", "cci", "mfi", "willr", "roc"}
#: What XY5 adds to an indicator's listing, an output's and a computed response.
ADDED_INFO = ("needs_volume",)
ADDED_OUTPUT = ("readable",)
ADDED_RESPONSE = ("offsets", "note")
TAIL = 30  # the last bars of each output compared (the whole history is thousands of bars)


def _before(name: str, got: Any) -> Any:
    """The recorded value (``XY5_RECORD=1`` writes it, once, on the code before XY5)."""
    path = FIXTURES / f"xy5_{name}_before.json"
    if os.environ.get("XY5_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, indent=1) + "\n")
    return json.loads(path.read_text())


def _listing(api: TestClient) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for listed in api.get("/api/indicators").json():
        if listed["id"] in NEW:
            continue
        info = {k: v for k, v in listed.items() if k not in ADDED_INFO}
        info["outputs"] = [
            {k: v for k, v in o.items() if k not in ADDED_OUTPUT} for o in info["outputs"]
        ]
        out.append(info)
    return out


def test_the_registry_lists_as_before(api: TestClient) -> None:
    got = _listing(api)
    assert got == _before("registry", got)


def test_every_indicator_computes_as_before(api: TestClient) -> None:
    got: dict[str, Any] = {}
    for info in _listing(api):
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
