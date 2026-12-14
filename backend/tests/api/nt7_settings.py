"""NT7's settings fields (Settings > Quant's research agent): the snapshot tests take them out of
the document, checked at their defaults, then compare the rest as before."""

from __future__ import annotations

from typing import Any

DEFAULTS = {
    "agent_holdout_pct": 30,
    "agent_budget": 1000,
    "agent_finalists": 20,
    "agent_proposals": 5,
    "agent_horizon": 10,
    "agent_nightly": False,
    "agent_nightly_set": "research",
    "agent_telegram": True,
}


def without_nt7(settings: dict[str, Any]) -> dict[str, Any]:
    q = settings["quant"]
    assert {k: q.pop(k) for k in DEFAULTS} == DEFAULTS
    return settings
