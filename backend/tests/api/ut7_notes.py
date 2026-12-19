"""UT7 (ADR 0194) split a Planner response's notes into ``warnings`` and ``assumptions``."""

from typing import Any


def as_recorded(got: dict[str, Any], want: dict[str, Any]) -> dict[str, Any]:
    """``got`` with its two lists as the one recorded before UT7: together the same notes."""
    if "assumptions" not in got or "assumptions" in want:
        return got
    notes = [*got["assumptions"], *got["warnings"]]
    assert sorted(notes) == sorted(want["warnings"])
    return {k: v for k, v in got.items() if k != "assumptions"} | {"warnings": want["warnings"]}
