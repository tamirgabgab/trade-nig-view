"""DEF8 (ADR 0136): with every Planner default, the numbers are the ones before DEF8.

Each ``fixtures/def8_<name>_before.json`` was recorded on the code before DEF8 (``DEF8_RECORD=1``,
commit ``22c97197``): Compare's simulation, Withdraw's simulation, both phases of a retirement and
the Market plan, each sent with no worlds, seed, block, inflation, taxes or funds' terms, so each
takes its defaults. Floats within the golden tolerance (numpy's SIMD differs in the last bits
between CPUs), the rest exactly.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_scenario import HISTORICAL, HOME, MARKET
from tests.api.test_planner_withdraw_retire import RETIRE
from tests.api.test_planner_withdraw_study import MIX

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: Set by the wall clock, not by the defaults.
WALL = {"seconds", "elapsed_s", "took_s"}
#: Fields DEF8 added to a response, checked at their default instead.
NEW: dict[str, Any] = {}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _close(got: Any, want: Any, at: str = "") -> None:
    if isinstance(want, dict):
        added = set(got) - set(want)  # pyright: ignore[reportUnknownArgumentType]
        assert added <= set(NEW), f"{at}: {added}"
        for k in added:
            assert got[k] == NEW[k], f"{at}.{k}"
        assert set(want) <= set(got), at  # pyright: ignore[reportUnknownArgumentType]
        for k, w in want.items():  # pyright: ignore[reportUnknownVariableType]
            if k not in WALL:
                _close(got[k], w, f"{at}.{k}")
    elif isinstance(want, list):
        assert len(got) == len(want), at  # pyright: ignore[reportUnknownArgumentType]
        for i, (g, w) in enumerate(zip(got, want, strict=True)):  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            _close(g, w, f"{at}[{i}]")
    elif isinstance(want, float):
        assert got == pytest.approx(want, rel=1e-9, abs=1e-12), at
    else:
        assert got == want, at


def _before(name: str, got: Any) -> Any:
    """The recorded response (``DEF8_RECORD=1`` writes it, once, on the code before DEF8)."""
    path = FIXTURES / f"def8_{name}_before.json"
    if os.environ.get("DEF8_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, separators=(",", ":")))
    return json.loads(path.read_text())


def _post(client: TestClient, path: str, body: dict[str, Any]) -> Any:
    response = client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _plain(body: dict[str, Any]) -> dict[str, Any]:
    """The body without its inflation, here and in the plan or market it holds: the default."""
    return {
        k: _plain(v) if k in {"plan", "market"} and isinstance(v, dict) else v
        for k, v in body.items()  # pyright: ignore[reportUnknownVariableType]
        if k != "inflation"
    }


COMPARE: dict[str, Any] = {
    "x": {"home": {**HOME, **HISTORICAL}},
    "y": {"market": MARKET},
    "end": "2020-01-15",
}


def test_compares_simulation_reads_as_before(client: TestClient) -> None:
    got = _post(client, "simulate", COMPARE)
    _close(got, _before("compare", got))


def test_withdraws_simulation_reads_as_before(client: TestClient) -> None:
    got = _post(client, "withdraw/simulate", _plain(MIX))
    _close(got, _before("withdraw", got))


def test_a_retirement_reads_as_before(client: TestClient) -> None:
    got = _post(
        client,
        "withdraw/retire/simulate",
        {**_plain(RETIRE), "plan": {**_plain(RETIRE["plan"]), "vehicles": {}}},
    )
    _close(got, _before("retire", got))


def test_the_market_plan_reads_as_before(client: TestClient) -> None:
    got = _post(client, "market", {**_plain(RETIRE["plan"]), "vehicles": {}})
    _close(got, _before("market", got))
