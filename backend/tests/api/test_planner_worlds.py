"""TY6's ways to draw the Planner's worlds over the API (ADR 0204): Compare's, Withdraw's and the
retirement's methods, what each says it assumes, the crises a plan can play, and the refusals.
The engine's arithmetic is ``tests/unit/planner/test_paths_ty6.py``'s; today's methods read as
before (``test_ty6_unchanged.py``)."""

from __future__ import annotations

import math
from statistics import median
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api import withdraw_retire
from tests.api.test_planner_scenario import HOME, MARKET
from tests.api.test_planner_withdraw_retire import LATE
from tests.api.test_planner_withdraw_study import MIX

COMPARE: dict[str, Any] = {
    "x": {"home": HOME},
    "y": {"market": MARKET},
    "end": "2020-01-15",
    "runs": 20,
}
#: AAPL from 12/2001, NVDA from 05/2015 (the e2e data).
TWO: dict[str, Any] = {
    "assets": [{"symbol": "AAPL"}, {"symbol": "NVDA", "weight": 3}],
    "use_fx": False,
}
CRASH = {"start": "2007-10-01", "months": 17}
#: A typed window: the e2e AAPL's worst year (-44%, 03/2020 to 03/2021).
DROP = {"start": "2020-03-01", "months": 12}


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _post(client: TestClient, path: str, body: dict[str, Any]) -> Any:
    response = client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _refused(client: TestClient, path: str, body: dict[str, Any]) -> str:
    response = client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 422, response.text
    return str(response.json()["detail"])


def _notes(out: dict[str, Any]) -> str:
    return " ".join(out["warnings"] + out["assumptions"])


# ---------------------------------------------------------------- history's months


@pytest.mark.parametrize(
    ("method", "said"),
    [("stationary", "blocks of a random length, 12 months on average"), ("iid", "one by one")],
)
def test_history_drawn_another_way_says_so_and_differs(
    client: TestClient, method: str, said: str
) -> None:
    plain = _post(client, "simulate", COMPARE)
    other = _post(client, "simulate", {**COMPARE, "method": method})
    assert other["method"] == method
    assert said in " ".join(other["assumptions"])
    assert not any("random length" in n or "one by one" in n for n in plain["assumptions"])
    assert other["history"] == plain["history"]  # the same months, drawn otherwise
    assert other["samples"]["y_wealth"] != plain["samples"]["y_wealth"]


def test_the_rescale_moves_historys_months_to_the_typed_mean(client: TestClient) -> None:
    body = {**COMPARE, "runs": 40, "rescale_vol_pct": 15}
    low = _post(client, "simulate", {**body, "rescale_mean_pct": 0})
    high = _post(client, "simulate", {**body, "rescale_mean_pct": 20})
    assert "a yearly mean of 20.00% and a volatility of 15.00%" in " ".join(high["assumptions"])
    assert median(high["samples"]["y_wealth"]) > median(low["samples"]["y_wealth"])
    assert "Give both" in _refused(client, "simulate", {**COMPARE, "rescale_mean_pct": 5})
    assert "not with a modelled market" in _refused(
        client,
        "simulate",
        {**body, "rescale_mean_pct": 5, "method": "monte_carlo"},
    )


# ---------------------------------------------------------------- modelled markets


def test_k2s_family_on_each_asset_measures_each_and_keeps_the_mix(client: TestClient) -> None:
    family = {"distribution": "student_t", "df": 5, "memory": 0.1}
    out = _post(
        client,
        "simulate",
        {**COMPARE, "y": {"market": TWO}, "method": "families", "family": family},
    )
    assert out["method"] == "families"
    assert out["market"] is None  # each asset, not one market
    notes = _notes(out)
    assert "Each asset follows K2's Student-t family with memory at its own yearly mean" in notes
    assert "AAPL " in notes
    assert "NVDA " in notes
    assert "replaces both with one asset" not in notes


def test_k2s_family_at_a_typed_mean_is_one_market(client: TestClient) -> None:
    body = {**COMPARE, "method": "families", "family": {"distribution": "laplace"}}
    out = _post(client, "simulate", {**body, "market_mean_pct": 6, "market_sd_pct": 15})
    assert out["market"] == {"mean": 0.06, "sd": 0.15, "estimated": False}
    assert "The market follows K2's Laplace family at the typed yearly mean of 6.00%" in (
        " ".join(out["assumptions"])
    )
    assert "Give both" in _refused(client, "simulate", {**body, "market_mean_pct": 6})


def test_a_family_that_cannot_reach_a_volatility_is_refused_by_name(client: TestClient) -> None:
    jumps = {"jumps_per_year": 10, "jump_mean_pct": -20, "jump_sd_pct": 10}
    said = _refused(
        client,
        "simulate",
        {**COMPARE, "method": "families", "family": jumps, "market_mean_pct": 6,
         "market_sd_pct": 15},
    )  # fmt: skip
    assert said.startswith("The market: a yearly mean of 6.00% and a volatility of 15.00%")


def test_two_regimes_say_their_typed_values(client: TestClient) -> None:
    out = _post(client, "simulate", {**COMPARE, "method": "regimes"})
    assert out["method"] == "regimes"
    assert out["market"] is None
    notes = " ".join(out["assumptions"])
    assert "bull state (a yearly mean of 14.00%, a volatility of 14.00%" in notes
    assert "bear one (\u221220.00%, 25.00%, 92.00%)" in notes
    calm = {"bull": {"mean_pct": 8, "sd_pct": 10, "stay_pct": 99}, "bear": {
        "mean_pct": 8, "sd_pct": 10, "stay_pct": 99}}  # fmt: skip
    other = _post(client, "simulate", {**COMPARE, "method": "regimes", "regimes": calm})
    assert other["samples"]["y_wealth"] != out["samples"]["y_wealth"]


# ---------------------------------------------------------------- a crisis first


def test_a_crisis_first_lowers_the_worlds_and_says_so(client: TestClient) -> None:
    named = _post(client, "simulate", {**COMPARE, "stress": CRASH})
    said = " ".join(named["assumptions"])
    assert "Every world starts with history's 10/2007–03/2009" in said  # noqa: RUF001
    assert "The apartment's value is assumed: it grows at its median through the crisis" in said
    indexed = {**COMPARE, "x": {"home": {**HOME, "value": {"mode": "historical"}}}}
    assert "apartment's value is assumed" not in _notes(
        _post(client, "simulate", {**indexed, "stress": CRASH})
    )
    for method in ("bootstrap", "monte_carlo", "families", "regimes"):
        body = {**COMPARE, "method": method}
        plain = _post(client, "simulate", body)["samples"]["y_wealth"]
        crash = _post(client, "simulate", {**body, "stress": DROP})["samples"]["y_wealth"]
        assert median(crash) < median(plain), method


def test_compares_crisis_list_greys_what_the_plan_cannot_play(client: TestClient) -> None:
    listed = {c["id"]: c for c in _post(client, "simulate/crises", COMPARE)}
    assert len(listed) == 10
    assert listed["us-2007"]["reason"] is None
    assert listed["us-2020"]["reason"] is None
    assert listed["us-2000"]["reason"] == "AAPL starts 12/2001: the crisis needs it from 04/2000"
    # The e2e data's CPI starts in 1994.
    assert listed["us-1973"]["reason"].startswith("AAPL starts 12/2001")
    assert (listed["us-2007"]["start"], listed["us-2007"]["months"]) == ("2007-10-01", 17)
    said = _refused(
        client, "simulate", {**COMPARE, "stress": {"start": "2000-04-01", "months": 30}}
    )
    assert said == listed["us-2000"]["reason"]


def test_a_crisis_is_refused_with_a_rate_and_inflation_scenario(client: TestClient) -> None:
    scenario = {"scenario": {"steps": [{"month": 0, "rate_pct": 4, "inflation_pct": 3}]}}
    body = {**COMPARE, "inflation": scenario}
    listed = _post(client, "simulate/crises", body)
    assert all(c["reason"].startswith("A crisis plays history's CPI") for c in listed)


# ---------------------------------------------------------------- Withdraw


def test_withdraws_methods_draw_their_worlds(client: TestClient) -> None:
    base = {**MIX, "runs": 20}
    families = _post(client, "withdraw/simulate", {**base, "method": "families"})
    assert families["method"] == "families"
    assert families["market"] is None
    assert families["evidence"]["history_months"] is None  # modelled, not resampled
    assert "Each asset follows K2's normal family" in " ".join(families["assumptions"])
    regimes = _post(client, "withdraw/simulate", {**base, "method": "regimes"})
    assert "bull state" in " ".join(regimes["assumptions"])
    iid = _post(client, "withdraw/simulate", {**base, "method": "iid"})
    assert iid["evidence"]["history_months"] is not None
    crash = _post(client, "withdraw/simulate", {**base, "stress": DROP})
    plain = _post(client, "withdraw/simulate", base)
    assert median(r["left_real"] for r in crash["realizations"]) < median(
        r["left_real"] for r in plain["realizations"]
    )


def test_withdraws_crisis_list_and_an_assumed_return(client: TestClient) -> None:
    listed = {c["id"]: c for c in _post(client, "withdraw/simulate/crises", {**MIX, "runs": 20})}
    assert listed["us-2007"]["reason"] is None
    assumed = {
        **MIX,
        "runs": 20,
        "returns": {"mode": "assumed", "yearly_pct": 5},
        "method": "monte_carlo",
        "market_sd_pct": 15,
    }
    for crisis in _post(client, "withdraw/simulate/crises", assumed):
        assert crisis["reason"] == "A crisis plays the mix's history: an assumed return has none"
    # Two regimes would leave the assumed return unused: refused, with what takes it.
    said = _refused(client, "withdraw/simulate", {**assumed, "method": "regimes"})
    assert said.startswith("Two regimes type their own means: an assumed return")
    assert "Give both" not in str(
        _post(client, "withdraw/simulate", {**assumed, "method": "families"})
    )


# ---------------------------------------------------------------- the retirement


def test_a_retirement_draws_past_its_data_by_k2s_family(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(withdraw_retire, "SLOW", math.inf)
    out = _post(client, "withdraw/retire/simulate", {**LATE, "runs": 20, "method": "families"})
    assert out["method"] == "families"
    assert "Each asset follows K2's normal family" in " ".join(out["assumptions"])
    assert out["drawn"]["method"] == "estimated"
    stationary = _post(
        client, "withdraw/retire/simulate", {**LATE, "runs": 20, "method": "stationary"}
    )
    assert "by stationary blocks" in stationary["drawn"]["note"]


def test_a_retirement_plays_no_crisis_and_no_uncertain_regimes(client: TestClient) -> None:
    said = _refused(client, "withdraw/retire/simulate", {**LATE, "runs": 20, "stress": CRASH})
    assert said.startswith("Two phases play no crisis first")
    said = _refused(
        client,
        "withdraw/retire/simulate",
        {**LATE, "runs": 20, "method": "regimes", "uncertain_mean": True},
    )
    assert said.startswith("The mean's uncertainty is that of a mean measured on history")
    rescaled = {**LATE, "runs": 20, "rescale_mean_pct": 5, "rescale_vol_pct": 15}
    said = _refused(client, "withdraw/retire/simulate", {**rescaled, "uncertain_mean": True})
    assert said.startswith("The mean's uncertainty is that of a mean measured on history")
