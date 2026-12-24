"""An agent's weights and limits (AG4, ADR 0094) on real bars: the hash of a definition from before
AG4 does not move, the kill switch leaves the account flat for good (and given back from the
journal, the same run), a limit's block is journaled beside the fill it left at 0 units, a daily
loss stop blocks only later entries of its session, fixed and risk parity weights size the first
entry, and the definition refuses weights that do not add up."""

# pyright: reportPrivateUsage=false
from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.agent.definition import AgentDefinition, Frozen, digest
from app.agent.runner import AgentRun, cursor_of, run_agent
from app.analysis import constrained, covariance
from app.api.agents import started_of
from app.backtest.portfolio import AGENT_CAP, Limits, erc_weights, hrp_weights
from app.backtest.strategy import PythonStrategy, RulesStrategy
from app.data.trading_calendar import nyse_hours
from tests.api.test_agents import (
    SWING,
    _agent,
    _journal,
    _run,
    _save,
    _single,
    _state,
)
from tests.api.test_strategies import SMA_CROSS


@pytest.fixture
def saved(api: TestClient) -> TestClient:
    _save(api, "cross", SMA_CROSS)
    _save(api, "swing", SWING)
    return api


def _ran(api: TestClient, agent: str, killed: int | None = None) -> AgentRun:
    """The agent's run to its replay's end, as ``advance`` makes it (``killed``: given)."""
    state = _state(api)
    if started_of(state.agents.get(agent)[1]) is None:  # frozen by its first run
        _run(api, agent)
    found = state.agents.get(agent)
    started = started_of(found[1])
    assert started is not None
    definition = AgentDefinition.model_validate(found[1]["definition"])
    assert definition.end is not None
    cursor = cursor_of(definition.end)
    deps = state.bar_service, state.python_strategies, state.spread_profiles
    return run_agent(definition, started.strategies, cursor, False, *deps, None, killed)


def _first_amount(ran: AgentRun) -> tuple[int, float]:
    """The account's first allocation: its sleeve and its dollars (the equity then: the capital)."""
    firsts: list[tuple[int, int, float]] = []
    for i, r in enumerate(ran.sleeves):
        scale = ran.account.scale[i]
        taken = np.flatnonzero(scale > 0)
        if len(taken):
            k = int(taken[0])
            sleeve = r.sleeve()
            base = float(sleeve.equity[k - 1]) if k > 0 else ran.capital
            firsts.append((int(sleeve.times[k]), i, float(scale[k]) * base))
    _, i, amount = min(firsts)
    return i, amount


def test_a_definition_from_before_hashes_as_it_did() -> None:
    """Hashes computed by the code before AG4 (787cb9b): each AG4 field at its default is out."""
    frozen = [
        Frozen(
            name="cross",
            strategy=RulesStrategy.model_validate(SMA_CROSS),
            data_until=date(2026, 6, 1),
        )
    ]
    plain = AgentDefinition.model_validate(_single(["AAPL", "SPY"]) | {"start": "2020-01-02"})
    live = AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [{"strategy": "cross", "symbols": ["AAPL"]}],
            "start": "2026-11-02",
            "mode": "forward",
            "account": {"capital": 100000, "rate": 3.7, "rate_day": "2026-10-30"},
        }
    )
    assert (
        digest(plain, frozen) == "d83c1f4f2cfeb6a4f3203410d00ed81f1fff3a7df02afff6531d2b2344effe23"
    )
    assert (
        digest(live, frozen) == "2cafd580a7a4045727eba59594652af3bf0effb7f2d49678ee0b172409f1bfc2"
    )
    # A calc of its own, before BT1's interest on idle cash (computed at ed0c0ff7).
    calc: dict[str, Any] = {"risk_free_pct": 4, "sigma": "population"}
    own = {"settings": {"calc": calc}}
    measured = AgentDefinition.model_validate(live.model_dump(mode="json") | own)
    assert (
        digest(measured, frozen)
        == "2571a24f4a178fccbc218a18f62e0b98929da0209103196421de29f2ba425517"
    )
    calc["cash_interest"] = True
    paid = AgentDefinition.model_validate(live.model_dump(mode="json") | own)
    assert digest(paid, frozen) != digest(measured, frozen)
    limited = plain.model_copy(update={"limits": Limits(max_positions=1)})
    assert digest(limited, frozen) != digest(plain, frozen)
    # A Python strategy's copy (its file's hash), the spread on: computed at 897e505, before
    # 3727f9c froze the spread curves; an agent started before them has none.
    python = [
        Frozen(
            name="breakout",
            strategy=PythonStrategy.model_validate(
                {
                    "kind": "python",
                    "profile": "position",
                    "module": "breakout_weekly_trend",
                    "params": {"lookback": 20},
                }
            ),
            data_until=date(2026, 6, 1),
            source_sha256="ab" * 32,
        )
    ]
    quoted = AgentDefinition.model_validate(
        {
            "profile": "position",
            "strategies": [{"strategy": "breakout", "symbols": ["AAPL"]}],
            "start": "2026-07-01",
            "mode": "forward",
            "settings": {"spread": "quoted"},
        }
    )
    assert (
        digest(quoted, python) == "da56d153b1d08918408b14cddc69627fe349fbad79612dc94d2b231ce2101d16"
    )
    assert digest(quoted, python, None) == digest(quoted, python)
    assert digest(quoted, python, {}) != digest(quoted, python)  # frozen curves: in the hash


def test_the_kill_switch_leaves_the_account_flat_for_good(saved: TestClient) -> None:
    definition = _single(["AAPL", "SPY"]) | {"limits": {"kill_drawdown_pct": 1}}
    agent = _agent(saved, definition)
    out = _run(saved, agent)
    kills = [r for r in out["appended"] if r["kind"] == "kill"]
    assert len(kills) == 1
    killed = kills[0]["known_at"]
    assert kills[0]["detail"]["drawdown_pct"] <= -1
    assert out["risk"]["killed"] == killed
    # No entry from its close: the orders after it are exits only, and nothing is held at the end.
    after = [r for r in out["appended"] if (r["known_at"] or 0) > killed]
    assert not [r for r in after if r["kind"] == "order" and r["action"] in ("open", "reverse")]
    assert not [r for r in after if r["kind"] == "fill" and r["action"] == "entry" and r["units"]]
    assert out["positions"] == []
    assert out["pending"] == []
    # Given back from the journal, the run is the same; a second run writes nothing new.
    found = _ran(saved, agent)
    given = _ran(saved, agent, killed)
    assert [e.model_dump() for e in given.events] == [e.model_dump() for e in found.events]
    np.testing.assert_array_equal(given.account.equity, found.account.equity)
    assert [r for r in _run(saved, agent)["appended"] if r["kind"] != "run"] == []
    # Without it, the same bars do enter after that close.
    free = _ran(saved, _agent(saved, _single(["AAPL", "SPY"]), "free"))
    assert any(
        e.kind == "fill" and e.action == "entry" and (e.known_at or 0) > killed for e in free.events
    )


def test_a_block_is_journaled_beside_the_fill_it_left_at_nothing(saved: TestClient) -> None:
    definition = _single(["AAPL", "SPY", "MSFT"]) | {"limits": {"max_positions": 1}}
    agent = _agent(saved, definition)
    out = _run(saved, agent)
    blocks = [r for r in out["appended"] if r["kind"] == "block"]
    assert blocks
    assert {(r["action"], r["reason"]) for r in blocks} == {("blocked", "max_positions")}
    fills = {
        (r["known_at"], r["symbol"]): r["units"]
        for r in out["appended"]
        if r["kind"] == "fill" and r["action"] == "entry"
    }
    assert all(fills[(b["known_at"], b["symbol"])] == 0 for b in blocks)
    assert out["risk"]["blocked"] == {"max_positions": len(blocks)}
    assert out["risk"]["positions"] <= 1
    rows = _journal(saved, agent)
    assert [r["seq"] for r in rows if r["kind"] == "block"]  # journaled, in order
    assert [r for r in _run(saved, agent)["appended"] if r["kind"] != "run"] == []


def test_a_symbol_s_cap_trims_its_entries(saved: TestClient) -> None:
    agent = _agent(saved, _single(["AAPL", "SPY"]) | {"limits": {"max_symbol_pct": 25}})
    ran = _ran(saved, agent)
    trimmed = [g for g in ran.account.gates if g.reason == "max_symbol"]
    assert trimmed
    assert all(0 < g.given < g.asked for g in trimmed)
    _, amount = _first_amount(ran)
    assert amount == pytest.approx(0.25 * ran.capital, rel=1e-12)


def test_a_daily_loss_stop_blocks_only_its_session_s_later_entries(saved: TestClient) -> None:
    definition = {
        "profile": "swing",
        "strategies": [{"strategy": "swing", "symbols": ["AAPL", "BTC-USD"]}],
        "start": "2026-10-01",
        "mode": "replay",
        "end": "2026-11-20",
        "limits": {"daily_loss_pct": 0.2},
    }
    out = _run(saved, _agent(saved, definition))
    stops = [r for r in out["appended"] if r["action"] == "stop"]
    assert stops
    assert all(r["reason"] == "daily_loss" and r["detail"]["change_pct"] <= -0.2 for r in stops)
    opens = nyse_hours()[1]

    def session(t: int) -> int:
        return int(np.searchsorted(opens, t, side="right")) - 1

    blocked = [
        r for r in out["appended"] if r["action"] == "blocked" and r["reason"] == "daily_loss"
    ]
    assert blocked
    for b in blocked:  # its bar opened at or after a stop of the same session
        assert any(
            session(b["bar_time"]) == session(s["known_at"] - 1) and b["bar_time"] >= s["known_at"]
            for s in stops
        )
    assert out["risk"]["stops"] == len(stops)


def test_fixed_weights_size_a_strategy_s_symbols_by_its_share(saved: TestClient) -> None:
    definition = _single(["AAPL", "SPY"]) | {
        "weighting": "fixed",
        "strategies": [{"strategy": "cross", "symbols": ["AAPL", "SPY"], "weight": 30}],
    }
    _, amount = _first_amount(_ran(saved, _agent(saved, definition)))
    assert amount == pytest.approx(0.15 * 100_000, rel=1e-12)


def test_risk_parity_sizes_by_the_volatility_forecast(saved: TestClient) -> None:
    definition = _single(["AAPL", "SPY"]) | {"weighting": "risk_parity", "target_volatility_pct": 8}
    ran = _ran(saved, _agent(saved, definition))
    i, amount = _first_amount(ran)
    r = ran.sleeves[i]
    k = int(np.flatnonzero(ran.account.scale[i] > 0)[0])
    sigma = float(r.volatility()[r.start + k - 1])
    assert amount == pytest.approx(min(0.08 / (2 * sigma) * ran.capital, ran.capital), rel=1e-12)


@pytest.mark.parametrize(
    "change",
    [
        {"weighting": "fixed"},  # no weight
        {"strategies": [{"strategy": "cross", "symbols": ["AAPL"], "weight": 20}]},  # not fixed
        {
            "weighting": "fixed",
            "strategies": [
                {"strategy": "cross", "symbols": ["AAPL"], "weight": 70},
                {"strategy": "swing", "symbols": ["SPY"], "weight": 40},
            ],
        },  # 110 %
        {"limits": {"max_exposure_pct": 120}},  # leverage
    ],
)
def test_weights_that_do_not_add_up_are_refused(saved: TestClient, change: dict[str, Any]) -> None:
    body = {"name": "x", "definition": _single(["AAPL"]) | change}
    assert saved.post("/api/agents", json=body).status_code == 422


def test_a_definition_with_a_calc_hashes_apart_and_at_the_default_as_before() -> None:
    """DEF6: ``settings.calc`` at today's values is left out of the hash."""
    frozen = [
        Frozen(
            name="cross",
            strategy=RulesStrategy.model_validate(SMA_CROSS),
            data_until=date(2026, 6, 1),
        )
    ]
    base = _single(["AAPL", "SPY"]) | {"start": "2020-01-02"}
    plain = AgentDefinition.model_validate(base)
    named = AgentDefinition.model_validate(
        base | {"settings": {"calc": {"annualisation": "measured", "sigma": "sample"}}}
    )
    other = AgentDefinition.model_validate(base | {"settings": {"calc": {"risk_free_pct": 4}}})
    assert digest(named, frozen) == digest(plain, frozen)
    assert digest(other, frozen) != digest(plain, frozen)


@pytest.mark.parametrize("spread", ["erc", "hrp", "capped"])
def test_erc_and_hrp_size_by_the_covariance_before_the_entry_day(
    saved: TestClient, spread: str
) -> None:
    """QB2a (ADR 0143): the first entry takes its symbol's ERC (HRP; QB2b, ADR 0145: capped
    minimum variance) share of the Ledoit-Wolf covariance of the two symbols' daily returns up to
    the close before the entry's day."""
    ran = _ran(saved, _agent(saved, _single(["AAPL", "SPY"]) | {"weighting": spread}))
    i, amount = _first_amount(ran)
    r = ran.sleeves[i]
    k = int(np.flatnonzero(ran.account.scale[i] > 0)[0])
    day = int(r.frame.time[r.start + k]) // 86_400
    rows: list[dict[int, float]] = []
    for s in ran.sleeves:
        days = s.frame.time // 86_400
        rows.append(dict(zip(days.tolist(), s.frame.adj_close.tolist(), strict=True)))
    common = sorted(set(rows[0]) & set(rows[1]))
    before = [d for d in common if d < day][-(covariance.WINDOW + 1) :]
    prices = np.array([[row[d] for row in rows] for d in before])
    cov = covariance.ledoit_wolf(prices[1:] / prices[:-1] - 1)[0]
    names = [s.info.symbol for s in ran.sleeves]
    w = (
        erc_weights(cov)
        if spread == "erc"
        else hrp_weights(cov, names)
        if spread == "hrp"
        else constrained.capped(cov, cap=AGENT_CAP).w
    )
    assert amount == pytest.approx(float(w[i]) * ran.capital, rel=1e-9)
    assert 0 < amount < ran.capital
