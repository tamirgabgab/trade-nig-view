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
