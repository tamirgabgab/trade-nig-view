"""TY6 (ADR 0204): the worlds that were there before TY6 are the same worlds after it.

Each ``fixtures/ty6_<name>_before.json`` was recorded on the code before TY6 (``TY6_RECORD=1``,
commit ``75910d7a``): a fingerprint of the engine's worlds (``make_world``) for every kind of
world it made (resampled blocks, a modelled market, history then drawn, the uncertainty of the
mean, a historical or modelled CPI, the dwellings and the rate), and the simulations of Compare,
Withdraw and a retirement that DEF8's fixtures do not cover (a modelled market, the mean's
uncertainty, an apartment). Floats within the golden tolerance (numpy's SIMD differs in the last
bits between CPUs), the rest exactly; fields TY6 adds to a response are not compared.
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import withdraw_retire
from app.planner.data import InflationSpec
from app.planner.paths import World, WorldSpec, make_world
from tests.api.test_planner_scenario import HOME, MARKET
from tests.api.test_planner_withdraw_retire import LATE
from tests.api.test_planner_withdraw_study import HOME as WITHDRAW_HOME
from tests.api.test_planner_withdraw_study import MIX
from tests.unit.planner.test_paths import spec, spliced

FIXTURES = Path(__file__).parents[1] / "fixtures"
WALL = {"seconds", "elapsed_s", "took_s"}


def _close(got: Any, want: Any, at: str = "") -> None:
    if isinstance(want, dict):
        assert set(want) <= set(got), at  # pyright: ignore[reportUnknownArgumentType]
        for k, w in want.items():  # pyright: ignore[reportUnknownVariableType]
            if k not in WALL:
                _close(got[k], w, f"{at}.{k}")
    elif isinstance(want, list):
        assert len(got) == len(want), at  # pyright: ignore[reportUnknownArgumentType]
        for i, (g, w) in enumerate(zip(got, want, strict=True)):  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            _close(g, w, f"{at}[{i}]")
    elif isinstance(want, float):
        assert got == pytest.approx(want, rel=1e-9, abs=1e-12), at
    else:
        assert got == want, at


def _before(name: str, got: Any) -> Any:
    """The recorded result (``TY6_RECORD=1`` writes it, once, on the code before TY6)."""
    path = FIXTURES / f"ty6_{name}_before.json"
    if os.environ.get("TY6_RECORD") == "1" and not path.exists():
        path.write_text(json.dumps(got, sort_keys=True, separators=(",", ":")))
    return json.loads(path.read_text())


# ---------------------------------------------------------------- the engine's worlds


def _print(values: Any) -> list[float]:
    """An array's length, sum, cosine-weighted sum, first and last value: a change anywhere in
    it moves one of them."""
    x = np.asarray(values, dtype=np.float64).ravel()
    weighted = float((x * np.cos(np.arange(len(x)))).sum())
    return [float(len(x)), float(x.sum()), weighted, float(x[0]), float(x[-1])]


def _world(world: World) -> dict[str, list[float]]:
    out = {
        "days": _print(world.days),
        "cpi_days": _print(world.cpi.days),
        "cpi": _print(world.cpi.values),
        "market_shocks": _print(world.market_shocks),
        # Rows 0 and 1 (options A and B): TY7 added a row per option after them.
        "home_shocks": _print(world.home_shocks[:2]),
    }
    every = dict(world.assets) | ({} if world.market is None else {"MARKET": world.market})
    for key, a in every.items():
        for name in ("days", "close", "factor", "fx"):
            out[f"{key}/{name}"] = _print(getattr(a, name))
    for key, levels in world.dwellings.items():
        out[f"dwelling/{key}"] = _print(levels)
    if world.rate is not None:
        out["rate"] = _print(world.rate)
    return out


SPECS: dict[str, WorldSpec] = {
    "bootstrap": spec(),
    "bootstrap_uncertain": spec(uncertainty=120),
    "model": spec(
        market=(0.06, 0.2),
        inflation=InflationSpec(mean=0.02, sd=0.01, persistence=0.5),
        correlation=0.4,
    ),
    "model_uncertain": spec(market=(0.06, 0.2), uncertainty=120),
    "long": spec(months=600, seed=9, block=24),
    "spliced": spliced(),
    "spliced_model": spliced(market=(0.07, 0.15)),
    "spliced_uncertain": spliced(uncertainty=120),
    "spliced_assumed": spliced(inflation=InflationSpec(mean=0.02, sd=0.01, persistence=0.3)),
}


def test_the_engines_worlds_are_the_ones_before_ty6() -> None:
    got = {name: [_world(make_world(s, i)) for i in (0, 7)] for name, s in SPECS.items()}
    _close(got, _before("engine", got))


# ---------------------------------------------------------------- the simulations


@pytest.fixture
def client(e2e_client: TestClient) -> TestClient:
    return e2e_client


def _post(client: TestClient, path: str, body: dict[str, Any]) -> Any:
    response = client.post(f"/api/planner/{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


COMPARE: dict[str, Any] = {
    "x": {"home": HOME},
    "y": {"market": MARKET},
    "end": "2020-01-15",
    "runs": 20,
}


def test_compares_modelled_markets_read_as_before(client: TestClient) -> None:
    got = {
        "tied": _post(client, "simulate", {**COMPARE, "method": "monte_carlo", "correlation": 0.5}),
        "typed": _post(
            client,
            "simulate",
            {**COMPARE, "method": "monte_carlo", "market_mean_pct": 6, "market_sd_pct": 15},
        ),
    }
    _close(got, _before("compare", got))


def test_withdraws_simulations_read_as_before(client: TestClient) -> None:
    got = {
        "model": _post(client, "withdraw/simulate", {**MIX, "runs": 20, "method": "monte_carlo"}),
        "home": _post(client, "withdraw/simulate", {**MIX, "runs": 20, "home": WITHDRAW_HOME}),
    }
    _close(got, _before("withdraw", got))


def test_retirements_past_the_data_read_as_before(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(withdraw_retire, "SLOW", math.inf)  # "This run took" is the wall clock's
    got = {
        "model": _post(
            client, "withdraw/retire/simulate", {**LATE, "runs": 20, "method": "monte_carlo"}
        ),
        "uncertain": _post(
            client, "withdraw/retire/simulate", {**LATE, "runs": 20, "uncertain_mean": True}
        ),
    }
    _close(got, _before("retire", got))
