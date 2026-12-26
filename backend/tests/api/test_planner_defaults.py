"""DEF8 (ADR 0138): with every Planner default, the numbers are the ones before DEF8.

Each ``fixtures/def8_<name>_before.json`` was recorded on the code before DEF8 (``DEF8_RECORD=1``,
commit ``22c97197``): Compare's simulation, Withdraw's simulation, both phases of a retirement and
the Market plan, each sent with no worlds, seed, block, inflation, taxes or funds' terms, so each
takes its defaults (but the study fund's nominal gain, the default until ES7). Floats within the
golden tolerance (numpy's SIMD differs in the last bits between CPUs), the rest exactly.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.api import withdraw_retire
from tests.api.es7_notes import NOMINAL, before_es7
from tests.api.test_planner_scenario import HISTORICAL, HOME, MARKET
from tests.api.test_planner_withdraw_retire import RETIRE
from tests.api.test_planner_withdraw_study import MIX
from tests.api.ut7_notes import as_recorded

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: Set by the wall clock, not by the defaults.
WALL = {"seconds", "elapsed_s", "took_s"}
#: Fields DEF8 added to a response (what a run took): ``test_planner_settings`` checks them;
#: TY0's objective, which ``test_planner_objective`` checks at its default; and TY1's target
#: rule's outputs (``test_planner_withdraw_target``), empty under the rules recorded here, and
#: TY2/TY3's horizon, capital and needs (``test_planner_withdraw_dynamic``), and TY4's deposit
#: rule, null without one (``test_planner_deposit_rules``), and TY8's fan and each world's colours
#: (``test_planner_fan``), and UI1's real value on the path (``test_planner``).
NEW = {
    *("used", "objective", "x_objective", "y_objective", "injected_real", "targets"),
    *("injections", "horizon", "capital", "spent", "deposit_rule"),
    *("options", "ranking", "objectives", "all", "best"),  # TY7
    *("fan", "market_return", "inflation"),  # TY8
    "real",  # UI1
}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _close(got: Any, want: Any, at: str = "") -> None:
    if isinstance(want, dict):
        got = as_recorded(before_es7(got, want), want)  # pyright: ignore[reportUnknownArgumentType]
        added = set(got) - set(want)  # pyright: ignore[reportUnknownArgumentType]
        assert added <= NEW, f"{at}: {added}"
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


def plain(body: dict[str, Any]) -> dict[str, Any]:
    """The body without its inflation, here and in the plan or market it holds: the default."""
    return {
        k: plain(cast("dict[str, Any]", v)) if k in {"plan", "market"} else v
        for k, v in body.items()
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
    got = _post(client, "withdraw/simulate", plain(MIX))
    _close(got, _before("withdraw", got))


RETIREMENT: dict[str, Any] = {
    **plain(RETIRE),
    "plan": {**plain(RETIRE["plan"]), "vehicles": NOMINAL},
}


def test_a_retirement_reads_as_before(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(withdraw_retire, "SLOW", math.inf)  # "This run took" is the wall clock's
    got = _post(client, "withdraw/retire/simulate", RETIREMENT)
    _close(got, _before("retire", got))


def test_the_market_plan_reads_as_before(client: TestClient) -> None:
    got = _post(client, "market", {**plain(RETIRE["plan"]), "vehicles": NOMINAL})
    _close(got, _before("market", got))
