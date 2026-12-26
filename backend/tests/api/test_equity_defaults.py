"""DEF9 (ADR 0137): with every Equity default, the numbers are the ones before DEF9.

Each ``fixtures/def9_<name>_before.json`` was recorded on the code before DEF9 (``DEF9_RECORD=1``,
commit ``6c9949b3``): the Equity plan (both plans, and the ESPP alone), the Worlds (simulated with
the worlds, seed and block left out and sent, every start of history, the model), the chart's
Equity compare and its Sweep, the tax table of a year after the known ones, and the Market plan
with the Equity tab's sales. Each request names only what it must, so each takes its defaults.
Floats within the golden tolerance (numpy's SIMD differs in the last bits between CPUs), the rest
exactly.

They were recorded with capital income as the top slice of the year's surtax. The default is the Tax
Authority's wording since 2026-12-22 (the user's decision, ADR 0106), so the recordings are read
under the reading they were made with; ``test_income_tax`` holds both.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.models.bars import date_to_ts
from app.planner.income_tax import added_tax, year_tax
from tests.api.es7_notes import before_es7
from tests.api.ut7_notes import as_recorded

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: Set by the wall clock, not by the defaults.
WALL = {"seconds", "elapsed_s", "took_s"}
#: Fields DEF9 added to a response (what a run took): ``test_equity_settings`` checks them.
#: TY4 added ``deposit_rule`` to the Market response: null without a rule; UI1 the path's ``real``.
NEW = {"used", "assumed_cpi_pct", "deposit_rule", "real"}

PLANS: dict[str, Any] = {
    "salary": 40_000,
    "year": 2026,
    "espp": {"symbol": "AAPL", "start": "2021-01-01"},
    "rsu": {"symbol": "AAPL", "start": "2021-01-01"},
}
T0 = date_to_ts(date(2024, 3, 1))
MARKET: dict[str, Any] = {
    "assets": [{"symbol": "SPY"}],
    "deposits": [{"date": "2021-03-01", "amount": 100_000}],
    "end": "2025-06-02",
    "equity": PLANS,
}


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    for tax in (year_tax, added_tax):
        defaults = tax.__kwdefaults__
        assert defaults is not None
        monkeypatch.setitem(defaults, "capital_on_top", True)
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
    """The recorded response (``DEF9_RECORD=1`` writes it, once, on the code before DEF9)."""
    path = FIXTURES / f"def9_{name}_before.json"
    if os.environ.get("DEF9_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, separators=(",", ":")))
    return json.loads(path.read_text())


def _post(client: TestClient, path: str, body: dict[str, Any]) -> Any:
    response = client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


CASES: dict[str, tuple[str, dict[str, Any]]] = {
    "plan": ("equity-plan", PLANS),
    "plan_espp": ("equity-plan", {**PLANS, "rsu": None}),
    "worlds": ("equity-worlds", PLANS),
    "worlds_sent": ("equity-worlds", {**PLANS, "runs": 1000, "seed": 1, "block_months": 12}),
    "worlds_history": ("equity-worlds", {**PLANS, "mode": "history", "years": 3}),
    "worlds_model": ("equity-worlds", {**PLANS, "method": "model", "runs": 50}),
    "compare": ("equity-compare", {"symbol": "AAPL", "time": T0}),
    "sweep": ("equity-sweep", {"symbol": "AAPL"}),
    "tax_table": ("income-tax", {"salary": 500_000, "year": 2031}),
    "market": ("market", MARKET),
    "market_fx": ("market", {**MARKET, "fx_source": "boi"}),
}


@pytest.mark.parametrize("name", list(CASES))
def test_reads_as_before(client: TestClient, name: str) -> None:
    path, body = CASES[name]
    got = _post(client, path, body)
    _close(got, _before(name, got))
