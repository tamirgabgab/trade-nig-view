"""DEF7 (ADR 0134): with every agent and Claude default, the numbers are the ones before DEF7.

Each ``fixtures/def7_<name>_before.json`` was recorded on the code before DEF7 (commit
``e0ceda41``): a board, a new account and a new portfolio made with no new field read as they
did, floats within the golden tolerance (numpy's SIMD differs in the last bits between CPUs);
hashes and the meta-label's rule exactly.
"""

# pyright: reportPrivateUsage=false
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.agent.definition import AgentDefinition, digest
from app.agent.meta_filter import RULE, RULE_HASH
from tests.api.test_accounts import MODEL, clock, model  # noqa: F401  # pyright: ignore[reportUnusedImport] - fixtures
from tests.api.test_leaderboard import synthetic
from tests.api.test_recommendations import ALWAYS, LIMIT, _board, _drawn, _model

FIXTURES = Path(__file__).parents[1] / "fixtures"
#: Set by the wall clock (an id holds a uuid), not by the defaults.
WALL = {"cursor", "created_at", "updated_at", "made_at", "id"}
#: Fields added since, checked at their default instead (DEF7: the board's count of tickets;
#: QB5: a ticket's correlation with its sector, none on a past board or with no run; XY11: an
#: agent's origin, none unless the chat proposed it; BT1: the interest, off; BT4: the stop rule,
#: off, and a trend portfolio's plan, none; AG13: why a model has no edge, none with one).
NEW: dict[str, Any] = {
    "count": 5, "relation": None, "origin": None, "cash_interest": False,
    "stop_below_band": False, "trend": None, "no_edge": None,
}  # fmt: skip


def _close(got: Any, want: Any, at: str = "") -> None:
    """Floats within the golden tolerance, the rest exact; the wall clock's fields skipped."""
    if isinstance(want, dict):
        added = set(got) - set(want)  # pyright: ignore[reportUnknownArgumentType]
        assert added <= set(NEW), at
        for k in added:
            assert got[k] == NEW[k], f"{at}.{k}"
        assert set(want) <= set(got), at  # pyright: ignore[reportUnknownArgumentType]
        for k, w in want.items():  # pyright: ignore[reportUnknownVariableType]
            if k == "cut":  # one limit's name or null, before AG13: every limit that cut it
                _close(got[k], [] if w is None else [w], f"{at}.{k}")
            elif k not in WALL:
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
    """The recorded response (``DEF7_RECORD=1`` writes it, once, on the code before DEF7)."""
    path = FIXTURES / f"def7_{name}_before.json"
    if os.environ.get("DEF7_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, separators=(",", ":")))
    return json.loads(path.read_text())


def test_a_board_reads_as_before(client: TestClient) -> None:
    up = _drawn(client, "up", 100, 1)
    walks = [_drawn(client, f"walk{k}", 0, k) for k in (2, 3, 4)]
    _model(client, "Position — v1", ALWAYS, [*walks, up])
    board = _board(client)
    _close(board, _before("board", board))


def test_a_board_with_an_order_reads_as_before(client: TestClient) -> None:
    up = synthetic(client, "up", "uptrend", 1)
    _model(client, "Position — v1", LIMIT, [up])
    board = _board(client, capital=50_000)
    _close(board, _before("board_order", board))


@pytest.mark.usefixtures("clock", "model")
def test_a_new_account_and_portfolio_read_as_before(api: TestClient) -> None:
    # BT1's interest on idle cash is Settings', on at first: off here, as it was.
    off = {"calculations": {"risk_free_pct": 0, "cash_interest": False}}
    assert api.put("/api/settings", json={"revision": 0, "settings": off}).status_code == 200
    # BT4's stop rule is on at first: off too.
    no_rule = {"stop_below_band": False}
    account = api.post("/api/accounts", json={"profile": "position", "model": MODEL} | no_rule)
    assert account.status_code == 200, account.text
    got = account.json()
    definition = api.get(f"/api/agents/{got['id']}").json()
    _close(definition, _before("account", definition))
    body = {"name": "Both", "models": [{"profile": "position", "model": MODEL}]}
    portfolio = api.post("/api/accounts/portfolio", json=body | no_rule)
    assert portfolio.status_code == 200, portfolio.text
    got = api.get(f"/api/agents/{portfolio.json()['id']}").json()
    _close(got, _before("portfolio", got))
    limits = api.get("/api/accounts/limits", params={"profile": "day"}).json()
    assert limits == _before("limits_day", limits)


def test_a_definition_from_before_keeps_its_hash_and_the_rule_its_text() -> None:
    definition = AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [{"strategy": MODEL, "symbols": ["AAPL", "SPY"]}],
            "start": "2026-11-02",
            "mode": "forward",
            "target_volatility_pct": 10,
            "weighting": "equal",
        }
    )
    got = {"digest": digest(definition, []), "rule": RULE, "rule_hash": RULE_HASH}
    assert got == _before("digest", got)
