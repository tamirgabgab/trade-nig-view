"""DEF6 (ADR 0131): with every calculation default, the numbers are the ones computed before DEF6.

Each digest is the SHA-256 of a response's numbers, taken on the code before DEF6 (commit
``eea167b3``) on the offline e2e universe: a request without the new fields must read exactly as
it did, to the last bit, and its result names the values it used.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.backtest import BacktestSettings
from app.api.leaderboard import LeaderboardConfig
from app.assistant.ideas import system as ideas_system
from app.backtest.holdout import split
from app.backtest.leaderboard import holdout_start
from app.models.calc import Calc
from app.models.settings import SCHEMA_VERSION, AppSettings
from tests.api.test_research import CROSS
from tests.api.test_strategies import SMA_CROSS

FIXTURES = Path(__file__).parents[1] / "fixtures"

#: The fields DEF6 adds to a response (left out of the digest: they did not exist before).
NEW = {"calc", "draws", "seed", "holdout_pct", "min_trades", "levels"}


def digest(value: Any) -> str:
    def strip(v: Any) -> Any:
        if isinstance(v, dict):
            return {k: strip(x) for k, x in v.items() if k not in NEW}  # pyright: ignore[reportUnknownVariableType]
        if isinstance(v, list):
            return [strip(x) for x in v]  # pyright: ignore[reportUnknownVariableType]
        return v

    text = json.dumps(strip(value), sort_keys=True, default=repr)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _ok(r: Any) -> Any:
    assert r.status_code == 200, r.text
    return r.json()


def test_a_backtest_reads_as_before(api: TestClient) -> None:
    body = _ok(api.post("/api/backtest", json={"symbol": "AAPL", "strategy": SMA_CROSS}))
    assert digest(body) == BEFORE["backtest"]


def test_a_research_reads_as_before(api: TestClient) -> None:
    body = _ok(api.post("/api/research/run", json={"symbol": "AAPL", "strategy": CROSS}))
    assert digest(body) == BEFORE["research"]


def test_the_luck_check_reads_as_before(api: TestClient) -> None:
    body = _ok(api.post("/api/evaluate/luck", json={"symbol": "AAPL", "strategy": SMA_CROSS}))
    assert digest(body) == BEFORE["luck"]


def _close(got: Any, want: Any, at: str = "") -> None:
    """Floats within the golden tolerance, everything else exact."""
    if isinstance(want, dict):
        assert set(got) - NEW == set(want), at  # pyright: ignore[reportUnknownArgumentType]
        for k, w in want.items():  # pyright: ignore[reportUnknownVariableType]
            _close(got[k], w, f"{at}.{k}")
    elif isinstance(want, list):
        assert len(got) == len(want), at  # pyright: ignore[reportUnknownArgumentType]
        for i, (g, w) in enumerate(zip(got, want, strict=True)):  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            _close(g, w, f"{at}[{i}]")
    elif isinstance(want, float):
        assert got == pytest.approx(want, rel=1e-9, abs=1e-12), at
    else:
        assert got == want, at


def test_the_risk_card_reads_as_before(e2e_client: TestClient) -> None:
    """The VaR's numpy exp and log differ in the last bits between CPUs (SIMD), so the card is
    compared with the golden tolerance to its numbers before DEF6, recorded where they matched
    ``eea167b3``'s digest ``bc8695abe2eb95fe`` to the last bit."""
    body = _ok(e2e_client.get("/api/risk", params={"symbol": "AAPL"}))
    _close(body, json.loads((FIXTURES / "def6_risk_before.json").read_text()))


def test_the_two_holdouts_split_as_before() -> None:
    days = np.arange(1_000) // 3
    assert split(days, 10) == BEFORE["ideas_split"]
    spans = [SimpleNamespace(frame=SimpleNamespace(time=np.array(t))) for t in SPANS]
    assert holdout_start(spans) == BEFORE["leaderboard_holdout"]  # pyright: ignore[reportArgumentType]


#: Two symbols' first and last bars (epoch seconds).
SPANS = ((1_000_000_000, 1_500_000_000), (1_100_000_000, 1_700_000_123))


BEFORE: dict[str, Any] = {
    "backtest": "db92c6f0364d5972",
    "research": "acfe74854ab3d851",
    "luck": "b3751faed6df1c21",
    "ideas_split": 705,
    "leaderboard_holdout": 1489968000,
}


# --- Each value: recorded, applied, validated ---------------------------------------------------

RUN = {"symbol": "AAPL", "strategy": SMA_CROSS}


def _settings(**calc: Any) -> dict[str, Any]:
    return {"settings": {"calc": calc}}


def test_a_run_records_the_calc_it_used(api: TestClient) -> None:
    plain = _ok(api.post("/api/backtest", json=RUN))
    assert plain["calc"] == {"annualisation": "measured", "risk_free_pct": 0, "sigma": "sample"}
    other = {"annualisation": "trading_252", "risk_free_pct": 4.0, "sigma": "population"}
    body = _ok(api.post("/api/backtest", json=RUN | _settings(**other)))
    assert body["calc"] == other
    # Only the metrics move: the trades and the equity are the same run's.
    assert body["equity"] == plain["equity"]
    assert body["trades"] == plain["trades"]
    assert body["strategy"]["net_profit"] == plain["strategy"]["net_profit"]
    assert body["strategy"]["cagr"] == plain["strategy"]["cagr"]
    assert body["strategy"]["sharpe"] != plain["strategy"]["sharpe"]
    # Buy-and-hold is measured the same way as the strategy beside it.
    assert body["buy_and_hold"]["sharpe"] != plain["buy_and_hold"]["sharpe"]


def test_a_risk_free_rate_lowers_the_sharpe_and_the_sortino(api: TestClient) -> None:
    plain = _ok(api.post("/api/backtest", json=RUN))["strategy"]
    rf = _ok(api.post("/api/backtest", json=RUN | _settings(risk_free_pct=5)))["strategy"]
    assert rf["sharpe"] < plain["sharpe"]
    assert rf["sortino"] < plain["sortino"]
    assert rf["volatility"] == pytest.approx(plain["volatility"], rel=1e-12)


def test_the_trials_keep_today_s_sharpe(api: TestClient) -> None:
    """A run with another sigma counts in the trials as today's would: the DSR compares them."""
    other = _ok(api.post("/api/backtest", json=RUN | _settings(sigma="population")))
    plain = _ok(api.post("/api/backtest", json=RUN))
    luck = _ok(api.post("/api/evaluate/luck", json=RUN))
    assert luck["trials"] == 1  # the same configuration, counted once with one Sharpe
    assert other["strategy"]["sharpe"] != plain["strategy"]["sharpe"]


def test_research_counts_today_s_sharpe_in_the_trials(api: TestClient) -> None:
    """Research records its variations' plain Sharpe (as Ideas and the watchlist run): the DSR
    after it is the same whatever Settings' calc (only a configuration's latest Sharpe is kept)."""
    dsr: list[float | None] = []
    for calc in ({}, {"risk_free_pct": 5, "annualisation": "trading_252"}):
        _ok(api.post("/api/research/run", json=RUN | (_settings(**calc) if calc else {})))
        dsr.append(_ok(api.post("/api/evaluate/luck", json=RUN))["deflated_sharpe"])
    assert dsr[0] == dsr[1]


def test_research_and_the_evaluations_record_the_calc(api: TestClient) -> None:
    calc = {"annualisation": "calendar_365", "risk_free_pct": 0, "sigma": "sample"}
    body = _ok(
        api.post(
            "/api/research/run", json={"symbol": "AAPL", "strategy": CROSS} | _settings(**calc)
        )
    )
    assert body["calc"] == calc


def test_the_luck_check_s_draws_and_seed(api: TestClient) -> None:
    first = _ok(api.post("/api/evaluate/luck", json=RUN | {"seed": 7, "draws": 200}))
    again = _ok(api.post("/api/evaluate/luck", json=RUN | {"seed": 7, "draws": 200}))
    other = _ok(api.post("/api/evaluate/luck", json=RUN | {"seed": 8, "draws": 200}))
    assert first["seed"] == 7
    assert first["by_bar"]["draws"] == 200
    assert first["by_bar"] == again["by_bar"]  # the same seed, the same draws
    assert first["by_bar"] != other["by_bar"]
    assert _ok(api.post("/api/evaluate/luck", json=RUN))["seed"] == 0


def test_the_risk_card_s_levels(e2e_client: TestClient) -> None:
    body = _ok(e2e_client.get("/api/risk", params={"symbol": "AAPL", "level": [0.8, 0.975]}))
    assert {e["level"] for e in body["estimates"]} == {0.8, 0.975}
    assert {b["level"] for b in body["backtests"]} == {0.8, 0.975}
    full = _ok(e2e_client.get("/api/risk", params={"symbol": "AAPL"}))
    # A level asked alone reads as it does among today's three.
    alone = _ok(e2e_client.get("/api/risk", params={"symbol": "AAPL", "level": [0.99]}))
    at_99 = [e for e in full["estimates"] if e["level"] == 0.99]
    assert alone["estimates"] == at_99


@pytest.mark.parametrize("levels", [[0.85], [0.8, 0.9, 0.95, 0.99], [0.9, 0.9], [1.5]])
def test_bad_levels_are_422(e2e_client: TestClient, levels: list[float]) -> None:
    r = e2e_client.get("/api/risk", params={"symbol": "AAPL", "level": levels})
    assert r.status_code == 422, r.text


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/backtest", _settings(risk_free_pct=21)),
        ("/api/backtest", _settings(risk_free_pct=-1)),
        ("/api/backtest", _settings(annualisation="360")),
        ("/api/backtest", _settings(sigma="median")),
        ("/api/evaluate/luck", {"draws": 300}),
        ("/api/evaluate/luck", {"seed": -1}),
        ("/api/evaluate/luck", {"seed": 2**31}),
    ],
)
def test_out_of_range_values_are_422(api: TestClient, path: str, body: dict[str, Any]) -> None:
    assert api.post(path, json=RUN | body).status_code == 422


def test_the_settings_document_validates_the_new_sections(client: TestClient) -> None:
    good = AppSettings().model_dump(mode="json")
    cases: tuple[tuple[str, dict[str, Any]], ...] = (
        ("calculations", {"holdout_pct": 60}),
        ("calculations", {"min_trades": 5}),
        ("calculations", {"draws": 999}),
        ("calculations", {"var_levels": []}),
        ("backtests", {"capital": 0}),
        ("backtests", {"cost_pct": 6}),
        ("backtests", {"slippage_bps": 1001}),
        ("backtests", {"profile": "scalper"}),
        ("backtests", {"sizing": {"kind": "equity", "value": 150}}),
    )
    for section, bad in cases:
        doc: dict[str, Any] = {**good, section: {**good[section], **bad}}
        r = client.put("/api/settings", json={"revision": 0, "settings": doc})
        assert r.status_code == 422, (section, bad)


def test_a_document_from_before_def6_reads_whole_with_today_s_values(client: TestClient) -> None:
    """No structural change (SCHEMA_VERSION stays 3): a document saved before DEF6, with a Risk
    card default, reads with every DEF6 default."""
    old = AppSettings().model_dump(mode="json")
    del old["calculations"], old["backtests"]
    del old["my_defaults"]["trade_plan"]
    old["my_defaults"]["risk"] = {"position": 10_000, "side": "long", "level": 0.99}
    assert SCHEMA_VERSION == 3
    saved = client.put("/api/settings", json={"revision": 0, "settings": old})
    assert saved.status_code == 200, saved.text
    got = client.get("/api/settings").json()["settings"]
    defaults = AppSettings().model_dump(mode="json")
    assert got["calculations"] == defaults["calculations"]
    assert got["backtests"] == defaults["backtests"]
    assert got["calculations"]["var_levels"] == [0.9, 0.95, 0.99]
    assert got["backtests"]["capital"] == 100_000
    assert got["my_defaults"]["risk"]["level"] == 0.99


def test_a_saved_research_from_before_def6_reads_today_s_calc() -> None:
    from app.backtest.research import ResearchResult  # noqa: PLC0415 - only here

    fields = ResearchResult.model_fields
    assert fields["calc"].default == Calc()


def test_ideas_hold_out_the_share_asked_for() -> None:
    days = np.arange(1_000) // 3
    for pct in (10, 30, 50):
        cut = split(days, 10, pct)
        n = len(days) - 10
        assert cut - 10 >= n * (100 - pct) // 100  # in sample: at least the share asked
        assert days[cut] != days[cut - 1]  # whole days on each side
    assert ideas_system(30) == ideas_system()
    assert "first 80% of one market" in ideas_system(20)
    assert "last 20%" in ideas_system(20)


def test_the_leaderboard_s_holdout_and_minimum() -> None:
    spans = [SimpleNamespace(frame=SimpleNamespace(time=np.array(t))) for t in SPANS]
    later = holdout_start(spans, 10)  # pyright: ignore[reportArgumentType]
    assert later > holdout_start(spans)  # pyright: ignore[reportArgumentType]
    config = LeaderboardConfig(
        symbols=["SPY"], settings=BacktestSettings(), in_sample_years=1, out_of_sample_years=1
    )
    assert (config.holdout_pct, config.min_trades) == (30, 30)
    with pytest.raises(ValidationError):
        LeaderboardConfig(**(config.model_dump() | {"min_trades": 201}))  # pyright: ignore[reportArgumentType]
