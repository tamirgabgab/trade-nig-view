"""``scripts/bt_real_run.py`` (BT0, BT2, BT3): runs beside the board, their report without the
holdout."""

from __future__ import annotations

import importlib.util
import sys
from types import ModuleType
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.api import leaderboard as api
from app.api import trials as tr
from app.backtest.profiles import ProfileId
from app.config import REPO_ROOT
from app.models.calc import Calc
from app.models.settings import Calculations
from tests.api.test_leaderboard import AGAINST, URL, synthetic


def _module() -> ModuleType:
    path = REPO_ROOT / "scripts" / "bt_real_run.py"
    spec = importlib.util.spec_from_file_location("bt_real_run", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # the dataclasses look their module up
    spec.loader.exec_module(module)
    return module


bt: Any = _module()
CALC = Calc(risk_free_pct=2, cash_interest=True)


def _only_against(_: ProfileId) -> list[api.Family]:
    return [AGAINST]


@pytest.fixture
def sources(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(api, "families_of", _only_against)
    state = cast("Any", client.app).state
    return bt.Sources(state.bar_service, state.spread_profiles, state.trials)


def test_runs_beside_the_board_and_hides_the_holdout(client: TestClient, sources: Any) -> None:
    symbols = [synthetic(client, f"BT{k}", "random_walk", k, 9000) for k in (1, 2)]
    config = bt.configs(ProfileId.LONG_TERM, CALC, 40, symbols)["Diversified ETFs"]
    said: list[str] = []
    run = bt.walk(ProfileId.LONG_TERM, config, sources, said.append, poll=0.05)
    assert run.status == "done"
    assert (run.config.symbols, run.config.risk_fall_pct) == (symbols, 40)
    assert run.config.settings.calc == CALC
    assert said
    # Beside the board: the profile still has no run; the trials are counted.
    assert client.get(f"{URL}/long_term").json()["run"] is None
    assert tr.counted(sources.trials, "leaderboard:long_term", symbols[0]).count > 0
    top = run.rows[0]
    assert top.holdout is not None  # it ran, as on the board...
    text = "\n".join(bt.report(run))
    held = top.holdout.account
    assert held is not None
    assert bt.fmt(held.strategy.cagr, "fraction") not in text  # ...and is not in the report
    assert bt.fmt(held.buy_and_hold.cagr, "fraction") not in text
    out = top.account
    assert out is not None
    assert f"{bt.fmt(out.strategy.cagr, 'fraction')} / " in text
    assert "rows beat holding" in text


def test_says_why_a_list_was_left_out(sources: Any) -> None:
    config = bt.configs(ProfileId.LONG_TERM, CALC, 50, ["NOPE"])["Diversified ETFs"]
    run = bt.walk(ProfileId.LONG_TERM, config, sources, print, poll=0.05)
    lines = bt.report(run)
    assert any("not loaded: NOPE" in x for x in lines)
    assert lines[-1].strip().startswith("SKIP: ")


def test_the_portfolio_and_its_robustness_beside_the_board(client: TestClient) -> None:
    state = cast("Any", client.app).state
    sources = bt.Sources(state.bar_service, state.spread_profiles, state.trials)
    symbols = [synthetic(client, f"BTP{k}", "uptrend", k, 6000) for k in (1, 2, 3)]
    calc = Calculations(risk_free_pct=1, risk_fall_pct=40)
    config = bt.portfolio_config(calc, symbols).model_copy(update={"times": [21, 252]})
    assert (config.calc.risk_free_pct, config.risk_fall_pct, config.role) == (1, 40, "risk")
    run = bt.portfolio(config, 60, sources, print, poll=0.05)
    assert run.status == "done"
    assert [r.passport.keep_pct for r in run.rows] == [60] * 3
    assert client.get("/api/trend-portfolio").json()["run"] is None  # beside the board
    text = "\n".join(bt.portfolio_report(run))
    top = run.rows[0]
    assert top.holdout is not None  # it ran, as on the board, and is not in the report
    assert bt.fmt(top.holdout.account.strategy.cagr, "fraction") not in text
    assert f"{bt.fmt(top.account.strategy.cagr, 'fraction')} / " in text
    tests = top.passport.tests
    assert f"{sum(bool(t.passed) for t in tests)} of {len(tests)}" in text
    missed = [t.id for t in tests if t.passed is False]
    assert all(f"{top.way} did not pass: {t}" in text for t in missed)
    assert "60% SPY and 40% IEF, for information: " in text


def test_an_unknown_board_runs_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    assert bt.main(["weekly"]) == 2
    assert "Unknown board: weekly" in capsys.readouterr().out
