"""Every reader of the CPI and the Bank of Israel rate takes the scenario's path (M3, ADR 0093).

**The discriminating run.** Under history (the actual CPI, the apartments' historical rates) a
scenario of one step, no inflation and today's rate (0.25 % in the E2E data), must answer exactly
what an assumed index of 0 % and assumed rates at 0.25 % answer, on every Planner endpoint: a
reader still on history's CPI or rate, a simulation that still resamples either, or a quote that
follows anything but the scenario's rate would move a number. Only the warnings differ.

**A step.** A second step moves what comes after its month and nothing before it.

**Structure.** No code reads the CPI or the Bank of Israel rate but through the one seam,
``app.planner.data.cpi_path``, or in the few places that are meant to (the past, or history
itself, behind a check that there is no scenario): a new reader fails here.
"""

from __future__ import annotations

import ast
import copy
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.api.test_planner_baseline import CASES, HOME, TRACKS, FrozenDt

TODAY_RATE = 0.25
CASES_BY_NAME = {name: body for name, _, body in CASES}
FLAT: dict[str, Any] = {"mode": "assumed", "mean_pct": 0}
FLAT_RATES: dict[str, Any] = {"mode": "assumed", "base_pct": TODAY_RATE}
SCENARIO: dict[str, Any] = {
    "mode": "historical",
    "scenario": {"steps": [{"month": 0, "rate_pct": TODAY_RATE, "inflation_pct": 0}]},
}


def _set(body: Any, inflation: dict[str, Any], rates: dict[str, Any] | None) -> Any:
    """The body with ``inflation`` on it and on a handed-over plan, and every apartment with
    tracks on ``rates`` (None: as it is)."""
    if isinstance(body, list):
        return [_set(item, inflation, rates) for item in body]  # pyright: ignore[reportUnknownVariableType]
    if not isinstance(body, dict):
        return body
    out: dict[str, Any] = {k: _set(v, inflation, rates) for k, v in body.items()}  # pyright: ignore[reportUnknownVariableType]
    if "tracks" in out and rates is not None:
        out["rates"] = rates
    return out


#: Not the numbers: the warnings, and what the run was sent (DEF8's ``used`` echoes each request's
#: inflation, which these tests vary on purpose).
_NOT_NUMBERS = {"warnings", "assumptions", "used"}


def _without_warnings(answer: Any) -> Any:
    if isinstance(answer, list):
        return [_without_warnings(item) for item in answer]  # pyright: ignore[reportUnknownVariableType]
    if isinstance(answer, dict):
        return {k: _without_warnings(v) for k, v in answer.items() if k not in _NOT_NUMBERS}  # pyright: ignore[reportUnknownVariableType]
    return answer


def _post(client: TestClient, path: str, body: dict[str, Any], inflation: dict[str, Any]) -> Any:
    sent = {**copy.deepcopy(body), "inflation": inflation}
    if "plan" in sent:
        sent["plan"] = {**sent["plan"], "inflation": inflation}
    response = client.post(f"/api/planner/{path}", json=sent)
    assert response.status_code == 200, response.json()
    return response.json()


@pytest.fixture
def client(e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from app.api import scenario, withdraw_study  # noqa: PLC0415

    for module in (scenario, withdraw_study):
        monkeypatch.setattr(module, "dt", FrozenDt())
    return e2e_client


@pytest.mark.parametrize(("name", "path", "body"), CASES, ids=[c[0] for c in CASES])
def test_every_reader_takes_the_scenarios_path(
    client: TestClient, name: str, path: str, body: dict[str, Any]
) -> None:
    flat = _post(client, path, _set(body, FLAT, FLAT_RATES), FLAT)
    scenario = _post(client, path, body, SCENARIO)
    assert _without_warnings(scenario) == _without_warnings(flat), name
    # And history is not the flat path: without the scenario the answer moves.
    history = _post(client, path, body, {"mode": "historical"})
    assert _without_warnings(history) != _without_warnings(scenario), name


def test_a_step_moves_what_comes_after_its_month_only(client: TestClient) -> None:
    body = {**HOME, "end": "2020-01-15", "rates": {"mode": "historical"}}
    steps = [
        {"month": 0, "rate_pct": TODAY_RATE, "inflation_pct": 0},
        {"month": 24, "rate_pct": 3, "inflation_pct": 4},
    ]
    flat = _post(client, "home", body, SCENARIO)
    stepped = _post(client, "home", body, {**SCENARIO, "scenario": {"steps": steps}})
    # The schedule's row k is the payment at the end of month k.
    assert stepped["schedule"][:24] == flat["schedule"][:24]
    for before, after in zip(flat["schedule"][24:120], stepped["schedule"][24:120], strict=True):
        assert after["rate"] > before["rate"]
    # The prime track's rate is the scenario's plus its spread.
    prime = TRACKS[0]["rate_pct"] / 100
    assert stepped["tracks"][0]["first_rate"] == pytest.approx(TODAY_RATE / 100 + prime + 0.015)


def test_the_quotes_follow_a_scenario_that_starts_off_todays_rate(client: TestClient) -> None:
    body = {**HOME, "end": "2020-01-15", "tracks": [{"months": 240, "rate_pct": 4}]}
    high = {"steps": [{"month": 0, "rate_pct": 3, "inflation_pct": 0}]}
    answer = _post(client, "home", body, {**SCENARIO, "scenario": high})
    assert answer["tracks"][0]["first_rate"] == pytest.approx(0.04 + 0.03 - TODAY_RATE / 100)


@pytest.mark.parametrize(
    ("path", "extra"), [("run", {}), ("study", {"step_months": 12}), ("simulate", {"runs": 10})]
)
def test_compare_follows_the_quotes_as_the_apartment_tab_does(
    client: TestClient, path: str, extra: dict[str, Any]
) -> None:
    # A fixed track at 4 % under a scenario at 3 % is one at 6.75 % under today's 0.25 %.
    def answer(rate_pct: float, scenario_pct: float) -> Any:
        home = {**HOME, "tracks": [{"months": 240, "rate_pct": rate_pct}]}
        body = {**CASES_BY_NAME["run"], "x": {"home": home}, **extra}
        steps = {"steps": [{"month": 0, "rate_pct": scenario_pct, "inflation_pct": 2}]}
        return _without_warnings(_post(client, path, body, {**SCENARIO, "scenario": steps}))

    assert answer(4, 3) == answer(4 + 3 - TODAY_RATE, TODAY_RATE)
    assert answer(4, 3) != answer(4, TODAY_RATE)


def test_withdraw_continues_a_handed_over_plans_scenario_in_its_one_run_and_its_worlds(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.api import withdraw, withdraw_study  # noqa: PLC0415
    from app.planner import data  # noqa: PLC0415

    anchors: dict[str, int | None] = {}
    for name, module in (("run", withdraw), ("worlds", withdraw_study)):

        def spy(*args: Any, _name: str = name, **kwargs: Any) -> Any:
            anchors[_name] = kwargs.get("anchor")
            return data.cpi_path(*args, **kwargs)

        monkeypatch.setattr(module, "cpi_path", spy)
    body = next(b for n, _, b in CASES if n == "withdraw-plan")
    _post(client, "withdraw", body, SCENARIO)
    _post(client, "withdraw/simulate", {**body, "runs": 10}, SCENARIO)
    assert anchors["run"] is not None
    assert anchors["worlds"] == anchors["run"]


def test_a_period_that_ends_after_the_sale_says_the_schedule_holds_its_last_values(
    client: TestClient,
) -> None:
    body = {**HOME, "end": "2020-01-15"}
    answer = _post(client, "home", body, {**SCENARIO, "scenario": {"period": "2005-01-01"}})
    assert {
        "The schedule after the sale holds the CPI flat past the scenario's period",
        "The schedule after the sale holds the Bank of Israel rate flat past the scenario's period",
    } <= set(answer["warnings"])


def test_a_period_too_short_for_the_plan_is_refused(client: TestClient) -> None:
    body = {**HOME, "end": "2020-01-15"}
    period = {**SCENARIO, "scenario": {"period": "2020-01-01"}}
    response = client.post("/api/planner/home", json={**body, "inflation": period})
    assert response.status_code == 422
    assert "The period from 2020-01 covers" in response.json()["detail"]


def test_the_path_is_drawn_beside_history(client: TestClient) -> None:
    steps = [
        {"month": 0, "rate_pct": 3, "inflation_pct": 0},
        {"month": 12, "rate_pct": 5, "inflation_pct": 12},
    ]
    body = {"start": "2010-01-15", "end": "2012-01-15", "inflation": {"scenario": {"steps": steps}}}
    points = client.post("/api/planner/rates-path", json=body).json()
    assert [p["date"] for p in points[:2]] == ["2010-01-15", "2010-02-15"]
    assert points[-1]["date"] == "2012-01-15"
    assert [p["rate_pct"] for p in (points[11], points[12])] == [3, 5]
    assert points[12]["cpi"] == 100.0
    assert points[24]["cpi"] == pytest.approx(112.0)
    # The E2E data: 4 % from 2005, a CPI 0.2 % up every month.
    assert points[0]["history_rate_pct"] == 4.0
    assert points[0]["history_cpi"] == 100.0
    assert points[24]["history_cpi"] == pytest.approx(100 * 1.002**24, rel=1e-3)
    future = {**body, "start": "2030-01-01", "end": "2031-01-01"}
    later = client.post("/api/planner/rates-path", json=future).json()
    assert {p["history_rate_pct"] for p in later} == {None}
    assert {p["history_cpi"] for p in later} == {None}
    # An end off the month dates is the last point; history that cannot be read is left out.
    off = client.post("/api/planner/rates-path", json={**body, "end": "2012-02-01"}).json()
    assert [p["date"] for p in off[-2:]] == ["2012-01-15", "2012-02-01"]


def test_the_path_is_drawn_without_history_when_it_cannot_be_read() -> None:
    from app.api.planner import RatesPathRequest, _rates_path  # noqa: PLC0415  # pyright: ignore[reportPrivateUsage]
    from app.errors import DataUnavailableError  # noqa: PLC0415

    class NoHistory:
        def get(self, id_: str) -> Any:
            raise DataUnavailableError(f"No {id_}")

    steps = {"steps": [{"month": 0, "rate_pct": 3, "inflation_pct": 2}]}
    body = RatesPathRequest.model_validate(
        {"start": "2010-01-15", "end": "2011-01-15", "inflation": {"scenario": steps}}
    )
    points = _rates_path(body, NoHistory())  # pyright: ignore[reportArgumentType]
    assert len(points) == 13
    assert {(p.history_rate_pct, p.history_cpi) for p in points} == {(None, None)}


# --- Structure ---------------------------------------------------------------------------------

APP = Path(__file__).resolve().parents[2] / "app"
#: Where the CPI and the Bank of Israel rate may be read directly, and why.
ALLOWED = {
    # The seam itself, and history's path inside it.
    ("planner/data.py", "cpi_path"),
    ("planner/rates_path.py", "_period"),
    ("planner/rates_path.py", "today_rate"),
    # History's rate, only after the scenario's (home_series asks the path first).
    ("planner/home_data.py", "historical_anchor"),
    ("planner/home_data.py", "home_series"),
    # A window or a world without a scenario: history's rate and CPI, behind its check.
    ("planner/scenario_data.py", "_rate_move"),
    ("planner/scenario_data.py", "history_panel"),
    ("api/withdraw_study.py", "_worlds"),
    ("api/withdraw_retire.py", "_setup"),
    # A crisis played first (TY6): history's CPI and rate over its months, refused with a
    # scenario (``app.planner.paths.stress_refusal``).
    ("planner/crises.py", "series_of"),
    # The past: an apartment, or a capital (CR4), bought before the plan is indexed by what
    # happened.
    ("api/withdraw.py", "published_rise"),
    # History drawn beside the scenario, to see one against the other.
    ("api/planner.py", "_rates_path"),
    # Buy the dip's cash (TY4): the scenario's rate when one is on, else history's.
    ("api/planner.py", "boi_rates"),
    # The Equity tab's lots, linked to the CPI that was (ES7), and its worlds (ES5): history's CPI,
    # then each world's own drawn one.
    ("api/equity_plan.py", "actual_cpi"),
    # The real portfolio's tax (XY14, XY15): a sale's real gain is indexed by the CPI that was.
    ("api/ledger_allocation.py", "indexes"),
    # The plan against reality (TY10): the months that passed follow the CPI that was published.
    ("api/tracked.py", "from_today"),
    # The goals' worlds (RM10): blocks of the past, each with the CPI of its own months.
    ("api/ledger_goals.py", "__init__"),
    # A mortgage repaid early (MG1): the loan until the repayment is history's; after it, the
    # user's own rate or the past's blocks. The order's fee takes the twelve published changes.
    ("planner/prepay_data.py", "known_path"),
    ("planner/prepay_data.py", "drawn_paths"),
    ("planner/prepay_data.py", "index_change"),
    # A refinancing (MG4): the rate of a day that passed, by which the average prime loan's spread
    # is read and at which a start of the sweep then stays.
    ("planner/refinance_history.py", "boi_rate"),
}
READERS = {"historical_cpi", "historical_anchor"}


def _reads(tree: ast.AST) -> list[tuple[str, int]]:
    """(the function, the line) of each read of the CPI or the rate in a module."""
    found: list[tuple[str, int]] = []

    def visit(node: ast.AST, function: str) -> None:
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            function = node.name
        if isinstance(node, ast.Call):
            callee = node.func
            name = callee.attr if isinstance(callee, ast.Attribute) else getattr(callee, "id", "")
            series = [a.value for a in node.args if isinstance(a, ast.Constant)]
            if name in READERS or (name == "get" and series in (["cpi"], ["boi_rate"])):
                found.append((function, node.lineno))
        for child in ast.iter_child_nodes(node):
            visit(child, function)

    visit(tree, "<module>")
    return found


def test_only_the_seam_reads_the_cpi_and_the_rate() -> None:
    files = [*(APP / "planner").glob("*.py"), *(APP / "api").glob("*.py")]
    strays = [
        f"{path.relative_to(APP)}:{line} in {function}"
        for path in files
        if path.name not in {"markets.py", "macro.py"}  # Markets shows history itself
        for function, line in _reads(ast.parse(path.read_text(encoding="utf-8")))
        if (path.relative_to(APP).as_posix(), function) not in ALLOWED
    ]
    assert not strays, strays
