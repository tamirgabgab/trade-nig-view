"""The market account's answers as they were before the tax across the years (M4, M5).

``test_planner_baseline`` (M3) runs one fee-less plan on the real base. This one records what M4
and M5 touch: the account fees (each a sale before the end), the nominal, real and currency
bases, a mix of a dollar and a shekel asset with FX, an assumed dividend yield, a plan that ends in
a loss, and the market account inside Compare and handed over to Withdraw. Without a new choice no
number may move. Record again (``PLANNER_BASELINE=record``) only for a change the user decided.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_baseline import FrozenDt, differences

BASELINE = Path(__file__).resolve().parents[1] / "fixtures" / "planner_baseline_tax.json"

FEES: dict[str, Any] = {
    "deposit_pct": 0.5,
    "buy_pct": 0.1,
    "sell_pct": 0.1,
    "management_pct": 0.8,
    "monthly_fee": 10,
}
MIX: dict[str, Any] = {
    "assets": [{"symbol": "AAPL", "weight": 2}, {"symbol": "TEVA.TA", "weight": 1}],
    "use_fx": True,
    "deposits": [{"date": "2022-05-02", "amount": 100_000}],
    "recurring": [{"start": "2022-06-01", "amount": 3_000, "count": 40, "indexed": True}],
    "fees": FEES,
    "end": "2026-06-01",
}
#: A price index without dividends, with an assumed yield (taxed as a dividend).
YIELD: dict[str, Any] = {
    "assets": [{"symbol": "^GSPC", "dividend_yield_pct": 2}],
    "deposits": [{"date": "2015-06-01", "amount": 200_000}],
    "recurring": [{"start": "2015-07-01", "amount": 1_000, "count": 100}],
    "fees": {"management_pct": 0.5, "sell_pct": 0.2},
    "taxes": {"base": "real", "dividend_pct": 25},
    "end": "2025-01-15",
}
#: AAPL falls about 46 % from 2010 to 2012 in the E2E data: the account ends in a loss.
LOSS: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}],
    "use_fx": False,
    "deposits": [{"date": "2010-01-04", "amount": 100_000}],
    "fees": {"management_pct": 1, "monthly_fee": 5},
    "taxes": {"base": "real"},
    "end": "2012-01-16",
}
#: Compare's and Withdraw's market account: the M3 baseline's, with fees.
MARKET: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}],
    "use_fx": False,
    "recurring": [{"start": "2010-02-01", "amount": 2_000, "every_months": 1, "indexed": True}],
    "fees": FEES,
    "taxes": {"base": "nominal"},
}
HOME: dict[str, Any] = {
    "start": "2010-01-15",
    "price": 1_500_000,
    "equity": 600_000,
    "tracks": [{"months": 240, "kind": "prime", "rate_pct": -0.5}],
    "rent": {"mode": "live", "monthly": 4_000},
    "value": {"mode": "historical"},
    "rates": {"mode": "historical"},
}
SCENARIO: dict[str, Any] = {"x": {"home": HOME}, "y": {"market": MARKET}, "end": "2020-01-15"}
WITHDRAW: dict[str, Any] = {
    "start": "2015-01-15",
    "months": 60,
    "capital": 0,
    "rule": {"kind": "fixed", "amount": 3_000, "indexed": True},
    "market": {**MARKET, "taxes": {"base": "real"}},
    "plan": {
        **MARKET,
        "taxes": {"base": "real"},
        "deposits": [{"date": "2010-03-01", "amount": 300_000}],
        "end": "2015-01-15",
    },
}
INFLATIONS: dict[str, dict[str, Any]] = {
    "assumed": {"mean_pct": 3},
    "historical": {"mode": "historical"},
}

CASES: list[tuple[str, str, dict[str, Any]]] = [
    *((f"mix-{base}", "market", {**MIX, "taxes": {"base": base}})
      for base in ("nominal", "real", "currency")),
    ("yield", "market", YIELD),
    ("loss", "market", LOSS),
    ("run", "run", SCENARIO),
    ("study", "study", {**SCENARIO, "step_months": 12}),
    ("simulate", "simulate", {**SCENARIO, "runs": 10}),
    ("withdraw-plan", "withdraw", WITHDRAW),
]  # fmt: skip


def _answers(client: TestClient) -> dict[str, Any]:
    answers: dict[str, Any] = {}
    for name, path, body in CASES:
        for inflation, spec in INFLATIONS.items():
            sent = {**body, "inflation": spec}
            if "plan" in body:
                sent["plan"] = {**body["plan"], "inflation": spec}
            response = client.post(f"/api/planner/{path}", json=sent)
            answers[f"{name}/{inflation}"] = {
                "status": response.status_code,
                "body": response.json(),
            }
    return answers


def test_no_new_choice_moves_no_number(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.api import scenario, withdraw_study  # noqa: PLC0415

    for module in (scenario, withdraw_study):
        monkeypatch.setattr(module, "dt", FrozenDt())
    answers = _answers(e2e_client)
    failed = {k: v["body"] for k, v in answers.items() if v["status"] != 200}
    assert not failed, failed
    if os.environ.get("PLANNER_BASELINE") == "record":
        BASELINE.write_text(json.dumps(answers, sort_keys=True) + "\n", encoding="utf-8")
    recorded = json.loads(BASELINE.read_text(encoding="utf-8"))
    assert answers.keys() == recorded.keys()
    for key, answer in answers.items():
        assert not differences(answer, recorded[key], key)
