"""ES7 (ADR 0275): what its check of the tax rules changed in a Planner answer besides a number.

The "reads as before" recordings are older. They are asked for the study fund's nominal gain
(``NOMINAL``, the strict choice, the only one then), so every number must be the recorded one; the
notes and ``verified``, whose words changed, are read here as they were."""

from __future__ import annotations

from typing import Any

from app.api.planner import EQUITY_TAXED, STUDY_GAIN

NOMINAL: dict[str, Any] = {"study_nominal": True}

EQUITY_WAS = (
    "Not verified: the Equity tab's deposits are taxed by section 102 rules copied from "
    "secondary sources, unchecked (ES7)"
)
MARKET_WAS = (
    "Chosen by the user (2026-12-04), not confirmed officially: the study fund's tax on the "
    "nominal gain above its ceiling"
)
RETIRE = {
    "then the tax on its part above the ceiling. A fund's": (
        "then the tax on the nominal gain of its part above the ceiling. A fund's"
    ),
    "Chosen by the user: the study fund's early rate on all both its parts give, more than the "
    "law, which leaves out your own deposits; the provident fund's gain taken pro rata": (
        "Chosen by the user, not confirmed officially: the study fund's rate on all both its parts "
        "give and its nominal (not real) gain; the provident fund's gain taken pro rata"
    ),
}


def _was(note: str) -> str:
    if note == EQUITY_TAXED:
        return EQUITY_WAS
    for now, then in RETIRE.items():
        note = note.replace(now, then)
    return note


def before_es7(got: dict[str, Any], want: dict[str, Any]) -> dict[str, Any]:
    """``got`` with its notes and ``verified`` as ``want`` was recorded with."""
    if want.get("verified") is False:
        assert got["verified"] is True
        got = got | {"verified": False}
    if "assumptions" not in got:
        return got
    notes = [_was(n) for n in got["assumptions"]]
    # The retirement's note on the nominal gain is new; the Market plan's took another's place.
    retired = any(n in RETIRE.values() for n in notes)
    notes = [MARKET_WAS if n == STUDY_GAIN[True] else n for n in notes]
    return got | {"assumptions": [n for n in notes if not (retired and n == MARKET_WAS)]}
