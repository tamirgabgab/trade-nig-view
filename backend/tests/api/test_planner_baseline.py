"""The Planner's answers as they were before the rate and inflation scenario (M3, ADR 0093).

Every Planner endpoint runs a request that reads the CPI and the Bank of Israel rate in every way
it can (assumed, historical, CPI-linked and prime tracks, indexed deposits and withdrawals, the
real-gain tax, windows of history and simulated worlds), and its whole answer must equal the
one recorded in ``tests/fixtures/planner_baseline.json``: without a scenario, no number may move.
Record again (``PLANNER_BASELINE=record``) only for a change the user decided.

Numbers are equal within ``REL`` (and ``ABS`` near zero), the rest exactly: numpy's vectorised
``exp``, ``log`` and ``power`` differ by an ulp between CPUs (AVX-512 or not), and a runner without
AVX-512 moved seven numbers of ``market/drawn`` by 1e-16 of themselves (the user's decision,
2026-12-03). A real change, a cent on a million, is still a failure.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from tests.api.ut7_notes import as_recorded

BASELINE = Path(__file__).resolve().parents[1] / "fixtures" / "planner_baseline.json"
TODAY = dt.date(2026, 12, 3)
#: The tolerance of a recorded number: an ulp is 2.2e-16 of it.
REL = 1e-12
ABS = 1e-9

TRACKS: list[dict[str, Any]] = [
    {"months": 240, "kind": "prime", "rate_pct": -0.5},
    {"months": 180, "rate_pct": 3, "linked": True},
    {"months": 300, "kind": "variable", "rate_pct": 4, "reset_years": 5},
]
HOME: dict[str, Any] = {
    "start": "2010-01-15",
    "price": 1_500_000,
    "equity": 600_000,
    "tracks": TRACKS,
    "rent": {"mode": "live", "monthly": 4_000},
    "owner": {"maintenance_pct": 0.5, "insurance": 1_200},
}
HISTORICAL: dict[str, Any] = {"value": {"mode": "historical"}, "rates": {"mode": "historical"}}
MARKET: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}],
    "use_fx": False,
    "recurring": [{"start": "2010-02-01", "amount": 2_000, "every_months": 1, "indexed": True}],
    "taxes": {"base": "real"},
}
SCENARIO: dict[str, Any] = {
    "x": {"home": {**HOME, **HISTORICAL}},
    "y": {"market": MARKET},
    "end": "2020-01-15",
}
WITHDRAW: dict[str, Any] = {
    "start": "2010-01-15",
    "months": 120,
    "capital": 1_000_000,
    "cost_share_pct": 50,
    "rule": {"kind": "fixed", "amount": 6_000, "indexed": True},
    "returns": {"mode": "mix"},
    "market": {**MARKET, "taxes": {"base": "real"}},
    "home": {"value": 2_000_000, "growth": "index", "selling_pct": 2, "loan": 500_000,
             "loan_months": 240, "loan_rate_pct": 4, "loan_linked": True, "use": "rent_out",
             "rent": 5_000, "cost": 1_200_000, "bought": "2005-01-01"},
}  # fmt: skip
INFLATIONS: dict[str, dict[str, Any]] = {
    "assumed": {"mean_pct": 3},
    "drawn": {"mean_pct": 2.5, "sd_pct": 1.5, "persistence": 0.5, "seed": 7},
    "historical": {"mode": "historical"},
}

#: (name, path, body): each runs under every inflation above.
CASES: list[tuple[str, str, dict[str, Any]]] = [
    (
        "market",
        "market",
        {**MARKET, "deposits": [{"date": "2009-05-01", "amount": 50_000}], "end": "2020-01-15"},
    ),
    ("home", "home", {**HOME, **HISTORICAL, "end": "2020-01-15"}),
    ("home-assumed", "home", {**HOME, "end": "2020-01-15",
                              "rates": {"base_pct": 3, "shock_pct": 2, "shock_after_months": 24}}),
    ("run", "run", SCENARIO),
    ("study", "study", {**SCENARIO, "step_months": 12}),
    ("simulate", "simulate", {**SCENARIO, "runs": 10}),
    ("withdraw", "withdraw", WITHDRAW),
    ("withdraw-study", "withdraw/study", WITHDRAW),
    ("withdraw-simulate", "withdraw/simulate", {**WITHDRAW, "runs": 10}),
    ("withdraw-plan", "withdraw", {**WITHDRAW, "capital": 0, "home": None, "plan": {
        **MARKET, "deposits": [{"date": "2005-03-01", "amount": 100_000}], "end": "2010-01-15"}}),
]  # fmt: skip


class FrozenDatetime(dt.datetime):
    @classmethod
    def now(cls, tz: dt.tzinfo | None = None) -> FrozenDatetime:
        return cls(TODAY.year, TODAY.month, TODAY.day, 12, tzinfo=tz)


class FrozenDt:
    """The ``datetime`` module as the Planner's API modules see it, with today pinned."""

    datetime = FrozenDatetime

    def __getattr__(self, name: str) -> Any:
        return getattr(dt, name)


def _answers(client: TestClient) -> dict[str, Any]:
    answers: dict[str, Any] = {}
    for name, path, body in CASES:
        for inflation, spec in INFLATIONS.items():
            sent = {**body, "inflation": spec}
            if "plan" in body:  # the Market tab's plan has the same inflation
                sent["plan"] = {**body["plan"], "inflation": spec}
            response = client.post(f"/api/planner/{path}", json=sent)
            answers[f"{name}/{inflation}"] = {
                "status": response.status_code,
                "body": response.json(),
            }
    return answers


def differences(answer: Any, recorded: Any, where: str = "") -> list[str]:
    """Where ``answer`` differs from ``recorded``: numbers within ``REL`` / ``ABS``, booleans,
    strings, None and the shape of lists exactly. An object must keep every recorded key; a key
    the answer adds is a new output (a later round's), not a number that moved."""
    numbers = (int, float)
    if (
        isinstance(answer, numbers)
        and isinstance(recorded, numbers)
        and not isinstance(answer, bool)
        and not isinstance(recorded, bool)
    ):
        close = math.isclose(answer, recorded, rel_tol=REL, abs_tol=ABS)
        return [] if close else [f"{where}: {answer!r} != {recorded!r}"]
    if isinstance(answer, dict) and isinstance(recorded, dict):
        a, r = cast(dict[str, Any], answer), cast(dict[str, Any], recorded)
        a = as_recorded(a, r)
        if missing := r.keys() - a.keys():
            return [f"{where}: no {sorted(missing)}"]
        return [d for k in r for d in differences(a[k], r[k], f"{where}.{k}")]
    if isinstance(answer, list) and isinstance(recorded, list):
        a_list, r_list = cast(list[Any], answer), cast(list[Any], recorded)
        if len(a_list) != len(r_list):
            return [f"{where}: {len(a_list)} items != {len(r_list)}"]
        return [
            d for i, (x, y) in enumerate(zip(a_list, r_list, strict=True))
            for d in differences(x, y, f"{where}[{i}]")
        ]  # fmt: skip
    same = isinstance(answer, bool) == isinstance(recorded, bool) and answer == recorded
    return [] if same else [f"{where}: {answer!r} != {recorded!r}"]


def test_differences_holds_numbers_to_an_ulp_not_to_a_cent() -> None:
    assert differences({"a": [1.0, "x"]}, {"a": [1.0 + 2.2e-16, "x"]}) == []
    assert differences({"v": 1e6 + 0.01}, {"v": 1e6}) != []
    assert differences({"v": 0.0}, {"v": 1e-10}) == []
    assert differences({"v": True}, {"v": 1}) != []
    assert differences({"v": None}, {"v": 0.0}) != []
    assert differences([1.0], [1.0, 2.0]) != []
    assert differences({"v": 1.0, "new": 2.0}, {"v": 1.0}) == []
    assert differences({"new": 2.0}, {"v": 1.0}) != []


def test_no_scenario_moves_no_number(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.api import scenario, withdraw_study  # noqa: PLC0415

    for module in (scenario, withdraw_study):
        monkeypatch.setattr(module, "dt", FrozenDt())
    answers = _answers(e2e_client)
    # Every case must run, or the baseline guards nothing.
    failed = {k: v["body"] for k, v in answers.items() if v["status"] != 200}
    assert not failed, failed
    if os.environ.get("PLANNER_BASELINE") == "record":
        BASELINE.write_text(json.dumps(answers, sort_keys=True) + "\n", encoding="utf-8")
    recorded = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert answers.keys() == recorded.keys()
    for key, answer in answers.items():
        assert not differences(answer, recorded[key], key)
