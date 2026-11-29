"""``/api/leaderboard`` (B7a): the job in the background, a planted edge ranked first and nothing
confident on random walks, the holdout of the top, Save as vN, stop and resume, the refusals."""

from __future__ import annotations

import time
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from app.api import leaderboard as api
from app.api.evaluate import CONFIDENT
from app.backtest.families import Axis, Family
from app.backtest.profiles import ProfileId
from app.backtest.strategy import RulesStrategy
from app.storage.documents import DocumentStore

URL = "/api/leaderboard"
_SMA = {"indicator": 0, "output": "ma"}
_lt = {"left": {"price": "close"}, "op": "lt", "right": _SMA}
_gt = {"left": {"price": "close"}, "op": "gt", "right": _SMA}


def synthetic(client: TestClient, name: str, scenario: str, seed: int, bars: int = 2500) -> str:
    definition = {
        "kind": "scenario",
        "name": name,
        "full_name": f"{scenario} {seed}",
        "scenario": scenario,
        "seed": seed,
        "first_date": "1980-01-01",
        "first_price": 100.0,
        "bars": bars,
        "currency": "USD",
    }
    symbol = f"SYN:{name.upper()}"
    answer = client.put(f"/api/synthetic/{symbol}", json={"revision": 0, "definition": definition})
    assert answer.status_code == 200, answer.text
    return symbol


def config(symbols: list[str], **changes: Any) -> dict[str, Any]:
    base = api.DEFAULTS[ProfileId.POSITION].model_dump(mode="json")
    return {**base, "symbols": symbols, **changes}


def finish(client: TestClient, profile: str = "position", timeout: float = 240) -> dict[str, Any]:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        board = client.get(f"{URL}/{profile}").json()
        if board["run"]["status"] != "running":
            return board
        time.sleep(0.2)
    raise AssertionError("the run did not finish")


def test_families_defaults_and_no_run(client: TestClient) -> None:
    board = client.get(f"{URL}/position").json()
    assert [f["id"] for f in board["families"]] == [
        "ma_trend",
        "channel_breakout",
        "rsi_pullback",
        "forecast_position",
    ]
    assert [f["points"] for f in board["families"]] == [50, 66, 42, 20]
    assert board["defaults"]["symbols"][:4] == ["SPY", "QQQ", "IWM", "DIA"]
    assert board["defaults"]["settings"]["slippage_bps"] == 1
    assert board["defaults"]["settings"]["borrow_pct"] == 1
    assert (board["defaults"]["in_sample_years"], board["defaults"]["out_of_sample_years"]) == (
        4,
        1,
    )
    assert board["run"] is None
    assert board["saved"] == []
    board = client.get(f"{URL}/long_term").json()
    assert len(board["families"]) == 5
    assert board["defaults"]["in_sample_years"] == 10
    day = client.get(f"{URL}/day").json()
    assert [f["id"] for f in day["families"]] == [
        "opening_range_breakout",
        "vwap_reversion",
        "momentum_burst",
        "forecast_day",
    ]
    assert day["defaults"]["settings"]["slippage_bps"] == 3


#: A family with the opposite of the planted edge: long below the weekly SMA, short above.
AGAINST = Family(
    "against_trend",
    ProfileId.LONG_TERM,
    "Against the weekly trend",
    RulesStrategy.model_validate(
        {
            "description": "Long while the close is below the weekly SMA, short while above.",
            "profile": "long_term",
            "indicators": [{"id": "sma", "params": {"length": 40}}],
            "long": {"entry": [[_lt]], "exit": [[_gt]]},
            "short": {"entry": [[_gt]], "exit": [[_lt]]},
        }
    ),
    (Axis("SMA, weeks", ("indicators", 0, "params", "length"), (20.0, 30.0, 40.0)),),
)


@pytest.fixture
def with_against(monkeypatch: pytest.MonkeyPatch) -> None:
    real = api.families_of

    def families(p: ProfileId) -> list[Family]:
        return real(p) + ([AGAINST] if p == ProfileId.LONG_TERM else [])

    monkeypatch.setattr(api, "families_of", families)


def long_term(symbols: list[str]) -> dict[str, Any]:
    return {**api.DEFAULTS[ProfileId.LONG_TERM].model_dump(mode="json"), "symbols": symbols}


def test_a_planted_edge_is_found_and_saves_as_v1_then_v2(client: TestClient) -> None:
    # The reversal scenario's drift persists for years: the trend families have an edge.
    # 10,000 days: 6 windows of 10 years in sample and 3 out before the holdout.
    symbols = [synthetic(client, f"rev{k}", "reversal", k, bars=10_000) for k in (1, 2, 3)]
    started = client.post(f"{URL}/long_term/run", json=long_term(symbols))
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "running"
    run = finish(client, "long_term")["run"]
    assert run["status"] == "done", run["error"]
    assert run["done"] == run["total"] == 6 * 10  # windows x (5 families x 2 sides)
    assert run["holdout"] == "2006-10-30"
    assert run["skipped"] == {}
    rows = run["rows"]
    assert len(rows) == 10
    top = rows[0]
    assert top["rank"] == 1
    assert top["median_dsr"] >= CONFIDENT
    assert top["beat"] == top["scored"] == 3
    # Every row is deflated by the same final count: all the profile's trials on each symbol.
    assert len({s["trials"] for r in rows for s in r["symbols"]}) == 1
    assert top["holdout"] is not None
    assert top["holdout"]["first"] == run["holdout"]
    assert all(r["holdout"] is None for r in rows[1:])  # only the chosen model sees it
    assert [s["symbol"] for s in top["symbols"]] == symbols
    assert top["values"] == top["windows"][-1]["values"]
    ranks = [r["rank"] for r in rows if r["rank"] is not None]
    assert ranks == list(range(1, len(ranks) + 1))
    dsrs = [r["median_dsr"] for r in rows if r["rank"] is not None]
    assert dsrs == sorted(dsrs, reverse=True)
    assert all(r["note"].startswith("Not enough trades") for r in rows if r["rank"] is None)

    saved = client.post(
        f"{URL}/long_term/save", json={"family": top["family"], "side": top["side"]}
    )
    assert saved.status_code == 200, saved.text
    name = saved.json()["name"]
    assert name == "Long-term — v1"  # it beats buy-and-hold: no mark
    strategy = client.get(f"/api/strategies/{name}").json()["strategy"]
    lengths = [ind["params"]["length"] for ind in strategy["indicators"]]
    assert lengths[: len(top["values"])] == top["values"]
    assert "Out of sample: median Deflated Sharpe" in strategy["description"]
    again = client.post(
        f"{URL}/long_term/save", json={"family": top["family"], "side": top["side"]}
    )
    assert again.json()["name"] == "Long-term — v2"
    assert client.get(f"{URL}/long_term").json()["saved"][0] == "Long-term — v2"
    # A row saved later gets its own holdout.
    later = client.post(
        f"{URL}/long_term/save", json={"family": rows[1]["family"], "side": rows[1]["side"]}
    )
    assert later.json()["row"]["holdout"] is not None


@pytest.mark.usefixtures("with_against")
def test_the_planted_edge_ranks_above_a_family_against_it(client: TestClient) -> None:
    symbols = [synthetic(client, f"vs{k}", "reversal", k, bars=10_000) for k in (1, 2, 3)]
    client.post(f"{URL}/long_term/run", json=long_term(symbols))
    run = finish(client, "long_term")["run"]
    assert run["status"] == "done", run["error"]
    rows = run["rows"]
    top = rows[0]
    assert top["family"] != "against_trend"
    against = [r for r in rows if r["family"] == "against_trend"]
    assert len(against) == 2
    for r in against:
        assert r["beat"] == 0
        assert r["median_dsr"] is None or r["median_dsr"] < top["median_dsr"]
        assert r["rank"] is None or r["rank"] > top["rank"]


def test_random_walks_give_nothing_confident(client: TestClient) -> None:
    symbols = [synthetic(client, f"walk{k}", "random_walk", k, bars=10_000) for k in (1, 2, 3)]
    assert client.post(f"{URL}/long_term/run", json=long_term(symbols)).status_code == 200
    run = finish(client, "long_term")["run"]
    assert run["status"] == "done", run["error"]
    assert run["rows"]
    assert all(r["median_dsr"] is None or r["median_dsr"] < CONFIDENT for r in run["rows"])
    assert all(r["beat"] * 2 <= r["scored"] for r in run["rows"])  # none beats buy-and-hold
    top = run["rows"][0]
    saved = client.post(
        f"{URL}/long_term/save", json={"family": top["family"], "side": top["side"]}
    )
    assert saved.json()["name"] == "Long-term — v1 (does not beat buy-and-hold)"
    description = client.get(f"/api/strategies/{saved.json()['name']}").json()["strategy"]
    assert description["description"].endswith("It does not beat buy-and-hold after costs.")


def test_resume_walks_only_what_is_missing(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    symbols = [synthetic(client, f"res{k}", "reversal", k, bars=1800) for k in (1, 2)]
    body = config(symbols)
    client.post(f"{URL}/position/run", json=body)
    first = finish(client)["run"]
    assert first["status"] == "done"
    store = cast("DocumentStore", client.app.state.leaderboard)  # type: ignore[attr-defined]
    found = store.get("position")
    assert found is not None
    revision, document, _ = found
    rows = cast("dict[str, Any]", document["rows"])
    gone = next(iter(rows))
    del rows[gone]
    store.put("position", revision, {**document, "rows": rows, "status": "stopped"})
    walked: list[int] = []
    real = api.lb.walk

    def spy(*args: Any, **kwargs: Any) -> Any:
        walked.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(api.lb, "walk", spy)
    client.post(f"{URL}/position/run", json=body)
    again = finish(client)["run"]
    assert again["status"] == "done"
    assert len(walked) == 1  # only the missing family and side
    assert again["until"] == first["until"]
    assert again["holdout"] == first["holdout"]
    assert {(r["family"], r["side"]) for r in again["rows"]} == {
        (r["family"], r["side"]) for r in first["rows"]
    }
    # Other choices start a new run.
    walked.clear()
    client.post(f"{URL}/position/run", json={**body, "in_sample_years": 3})
    assert finish(client)["run"]["status"] == "done"
    assert len(walked) == 8  # 4 families x 2 sides


def test_stop_then_busy_refusals(client: TestClient) -> None:
    symbols = [synthetic(client, f"stp{k}", "reversal", k) for k in (1, 2, 3)]
    body = config(symbols)
    assert client.post(f"{URL}/position/run", json=body).status_code == 200
    assert client.post(f"{URL}/position/run", json=body).status_code == 409
    assert client.post(f"{URL}/long_term/run", json=body).status_code == 409  # one at a time
    busy = client.post(f"{URL}/position/save", json={"family": "ma_trend", "side": "long"})
    assert busy.status_code == 409
    assert client.post(f"{URL}/position/stop").status_code == 204
    run = finish(client)["run"]
    assert run["status"] == "stopped"
    assert len(run["rows"]) < 8
    assert 0 < run["done"] < run["total"]  # its real progress
    # Ranked as it stands: every row deflated by the same, final count.
    assert len({s["trials"] for r in run["rows"] for s in r["symbols"]}) <= 1
    missing = client.post(f"{URL}/position/save", json={"family": "nope", "side": "long"})
    assert missing.status_code == 404


def test_symbols_that_cannot_load_are_skipped(client: TestClient) -> None:
    good = synthetic(client, "ok1", "reversal", 1, bars=1800)
    assert client.post(f"{URL}/position/run", json=config([good, "NOPE123"])).status_code == 200
    run = finish(client)["run"]
    assert run["status"] == "done"
    assert list(run["skipped"]) == ["NOPE123"]
    assert run["config"]["symbols"] == [good, "NOPE123"]
    # Resumed, it walks the symbols that loaded when it started, and only them.
    store = cast("DocumentStore", client.app.state.leaderboard)  # type: ignore[attr-defined]
    found = store.get("position")
    assert found is not None
    revision, document, _ = found
    assert document["loaded"] == [good]
    rows = cast("dict[str, Any]", document["rows"])
    del rows[next(iter(rows))]
    store.put("position", revision, {**document, "rows": rows, "status": "stopped"})
    assert client.delete(f"/api/synthetic/{good}", params={"revision": 1}).status_code == 204
    client.post(f"{URL}/position/run", json=config([good, "NOPE123"]))
    gone = finish(client)["run"]
    assert gone["status"] == "failed"
    assert "loaded when this run started but not now" in gone["error"]
    nothing = client.post(f"{URL}/position/run", json=config(["NOPE123"]))
    assert nothing.status_code == 200
    failed = finish(client)["run"]
    assert failed["status"] == "failed"
    assert "No symbol could be loaded" in failed["error"]


def test_a_symbol_twice_runs_once(client: TestClient) -> None:
    good = synthetic(client, "twice1", "reversal", 1, bars=1800)
    started = client.post(f"{URL}/position/run", json=config([good, good.lower()]))
    assert started.json()["config"]["symbols"] == [good]
    run = finish(client)["run"]
    assert all(len(r["symbols"]) == 1 for r in run["rows"])


@pytest.mark.parametrize(
    "change",
    [{"symbols": []}, {"in_sample_years": 0.1}, {"out_of_sample_years": 0.01}],
)
def test_bad_choices_are_422(client: TestClient, change: dict[str, Any]) -> None:
    assert client.post(f"{URL}/position/run", json={**config(["SPY"]), **change}).status_code == 422
