"""Recorded snapshots (``tests/**/fixtures/*_before.json``) and the float rule (AB2, ADR 0174).

A float the code computes goes through the platform's libm (``exp``, ``log``, ``pow``), whose last
bit differs between Linux, where the snapshots were recorded, and Windows (LP7's lesson). So a
snapshot with computed floats is compared through ``near`` (``rtol = atol = 1e-12``); a stored
document (typed values, settings, specs) and bars read from fixtures stay exact.
``tests/unit/test_snapshot_rule.py`` holds the documents compared exactly.
"""

from __future__ import annotations

from typing import Any

import pytest

RTOL = ATOL = 1e-12


def near(expected: Any) -> Any:
    """``expected`` with every float compared to ``RTOL`` and ``ATOL``."""
    if isinstance(expected, float):
        return pytest.approx(expected, rel=RTOL, abs=ATOL)
    if isinstance(expected, dict):
        return {k: near(v) for k, v in expected.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(expected, list):
        return [near(v) for v in expected]  # pyright: ignore[reportUnknownVariableType]
    return expected


#: XY5's and XY6's indicators (ADR 0176) and what they added to a listing and to a computed
#: response; an earlier round's snapshot reads the registry without them.
XY5_IDS = frozenset({"ichimoku", "psar", "aroon", "cci", "mfi", "willr", "roc"})
XY5_OUTPUT_KEYS = ("readable",)
XY5_RESPONSE_KEYS = ("offsets", "note")


def without_xy5(listing: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """``GET /api/indicators`` without XY5's indicators and its outputs' added key."""
    return [
        {
            **spec,
            "outputs": [
                {k: v for k, v in o.items() if k not in XY5_OUTPUT_KEYS} for o in spec["outputs"]
            ],
        }
        for spec in listing
        if spec["id"] not in XY5_IDS
    ]
