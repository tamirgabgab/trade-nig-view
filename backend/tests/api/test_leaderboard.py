"""``/api/leaderboard`` (B7a): the job in the background, a planted edge ranked first and nothing
confident on random walks, the holdout of the top, Save as vN, stop and resume, the refusals."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from datetime import date
from typing import Any, cast

import anthropic
import httpx2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent.meta_filter import Filters
from app.agent.record import Records, compute
from app.api import leaderboard as api
from app.api.evaluate import CONFIDENT
from app.api.sectors import NO_SECTOR
from app.backtest.families import Axis, Family
from app.backtest.family_returns import FamilyReturns
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.strategy import RulesStrategy
from app.config import REPO_ROOT
from app.data.universe import Universe
from app.storage.documents import Document, DocumentStore
from tests.api.test_assistant import KEY, Claude, message
from tests.conftest import Budget

URL = "/api/leaderboard"
_SMA = {"indicator": 0, "output": "ma"}
WHY = {"reason": "not worth its place"}
_lt = {"left": {"price": "close"}, "op": "lt", "right": _SMA}
_gt = {"left": {"price": "close"}, "op": "gt", "right": _SMA}


@pytest.fixture
def api_client(api: TestClient) -> TestClient:
    """The e2e universe's client (``api`` here names the leaderboard's module)."""
    return api


def synthetic(
    client: TestClient,
    name: str,
    scenario: str,
    seed: int,
    bars: int = 2500,
    first: str = "1980-01-01",
) -> str:
    definition = {
        "kind": "scenario",
        "name": name,
        "full_name": f"{scenario} {seed}",
        "scenario": scenario,
        "seed": seed,
        "first_date": first,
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
        "rsi_pullback_limit",  # AG1a: a limit order, its distance an axis (0: the market order)
        "residual_reversion",  # QB1: the s-score against SPY and the sector ETF
        "channel_breakout_stop",  # AG1a: a stop order at the channel
        "forecast_position",
    ]
    assert [f["points"] for f in board["families"]] == [50, 66, 42, 28, 16, 66, 20]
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
    assert len(board["families"]) == 7
    assert board["defaults"]["in_sample_years"] == 10
    day = client.get(f"{URL}/day").json()
    assert [f["id"] for f in day["families"]] == [
        "opening_range_breakout",
        "vwap_reversion",
        "momentum_burst",
        "vwap_reversion_limit",
        "opening_range_stop",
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


def test_a_saved_name_fits_a_document_name() -> None:
    for profile in PROFILES.values():
        for side in api.NAME_SIDES.values():
            for end in (*api.NO_EDGE, api.CUTS_RISK):
                assert len(f"{profile.label} — v1000 · {side}{end}") <= 60


def test_a_planted_edge_is_found_and_saves_as_v1_then_v2(  # noqa: PLR0915 - one run, read whole
    budget: Budget,
    client: TestClient,
) -> None:
    # The reversal scenario's drift persists for years: the trend families have an edge.
    # 10,000 days: 6 windows of 10 years in sample and 3 out before the holdout.
    symbols = [synthetic(client, f"rev{k}", "reversal", k, bars=10_000) for k in (1, 2, 3)]
    started = client.post(f"{URL}/long_term/run", json=long_term(symbols))
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "running"
    run = finish(client, "long_term")["run"]
    assert run["status"] == "done", run["error"]
    assert run["done"] == run["total"] == 6 * 14  # windows x (7 families x 2 sides)
    assert run["holdout"] == "2006-10-30"
    assert run["skipped"] == {}
    rows = run["rows"]
    assert len(rows) == 14
    top = rows[0]
    assert top["rank"] == 1
    assert top["median_dsr"] >= CONFIDENT
    assert top["beat"] == top["scored"] == 3
    # Every row is deflated by the same final count: all the profile's trials on each symbol.
    assert len({s["trials"] for r in rows for s in r["symbols"]}) == 1
    assert top["holdout"] is not None
    assert top["holdout"]["first"] == run["holdout"]
    # BT1: its three symbols on one account, judged by the default role, "beat".
    assert run["config"]["role"] == "beat"
    for part in (top, top["holdout"]):
        account = part["account"]
        assert part["passes"] is True
        assert account["strategy"]["cagr"] > account["buy_and_hold"]["cagr"]
        assert account["after_tax"] < account["strategy"]["cagr"]
        held, taxed = account["buy_and_hold"]["cagr"], account["hold_after_tax"]
        # A loss pays no tax: the same return, over the same years (ADR 0271).
        assert taxed < held if held > 0 else taxed == pytest.approx(held)
    assert all(r["holdout"] is None for r in rows[1:])  # only the chosen model sees it
    assert [s["symbol"] for s in top["symbols"]] == symbols
    assert top["values"] == top["windows"][-1]["values"]
    # QB3: on each symbol the 14 rows are one family against buy-and-hold.
    assert set(run["family"]) == set(symbols)
    assert all(f["benchmark"] == "buy_and_hold" for f in run["family"].values())
    assert top["tested"] == 3
    assert top["survives"] >= 2
    # The screen reads the stored result: no bootstrap in the request (QB3, 200 ms).
    started_at = time.perf_counter()
    assert client.get(f"{URL}/long_term").json()["run"]["family"] == run["family"]
    budget(time.perf_counter() - started_at, 0.2)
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
    side = api.NAME_SIDES[top["side"]]
    assert name == f"Long-term — v1 · {side}"  # it beats buy-and-hold: no mark
    document = client.get(f"/api/strategies/{name}").json()
    strategy = document["strategy"]
    # UX6: the catalog tells a model from a strategy written by hand.
    assert {s["name"]: s["model"] for s in client.get("/api/strategies").json()["saved"]} == {
        name: True
    }
    # AG0: the data it was chosen on, as a field, not only in its description.
    model = document["model"]
    assert (model["data_until"], model["symbols"], model["holdout_from"]) == (
        run["until"],
        symbols,
        run["holdout"],
    )
    # AG1b: the row's evidence stays with the model, each symbol's MinTRL with it.
    evidence = model["evidence"]
    held = saved.json()["row"]["holdout"]
    assert (evidence["family"], evidence["side"]) == (top["name"], top["side"])
    assert (evidence["median_dsr"], evidence["beat"], evidence["scored"]) == (
        top["median_dsr"],
        3,
        3,
    )
    assert (evidence["holdout_beat"], evidence["holdout_symbols"]) == (held["beat"], 3)
    for s, row, h in zip(evidence["symbols"], top["symbols"], held["symbols"], strict=True):
        assert (s["symbol"], s["deflated_sharpe"], s["trials"]) == (
            row["symbol"],
            row["deflated_sharpe"],
            row["trials"],
        )
        assert s["track_bars"] == row["returns"]["count"]
        assert s["survives"] == row["family"]["survives"]  # QB3: marked on the model's ticket
        # A Deflated Sharpe above 95 % is a record longer than its MinTRL, and the reverse.
        assert s["min_track_bars"] is not None
        assert (s["min_track_bars"] <= s["track_bars"]) == (s["deflated_sharpe"] >= 0.95)
        assert (s["holdout_return"] > s["holdout_hold_return"]) == h["beat"]
    assert (evidence["role"], evidence["account"]) == ("beat", top["account"])
    assert evidence["holdout_account"] == held["account"]
    assert "On one account (beats the index): out of sample" in strategy["description"]
    lengths = [ind["params"]["length"] for ind in strategy["indicators"]]
    assert lengths[: len(top["values"])] == top["values"]
    # AG5: how the family was walked stays with the model, and its record walks it again: the
    # out-of-sample days, then the holdout's, the planted edge's returns above zero.
    assert model["walk"]["family"] == top["family"]
    assert model["walk"]["symbols"] == symbols
    app = cast(FastAPI, client.app).state
    state = cast(Records, app.records).get(name)
    assert state.status == "ready", state.note
    record = state.record
    assert record is not None
    assert record.exact
    assert record.holdout_from.isoformat() == run["holdout"]
    assert record.days == sorted(set(record.days))
    first = (record.holdout_from - date(1970, 1, 1)).days
    assert any(d >= first for d in record.days)
    assert any(d < first for d in record.days)
    assert float(np.mean(record.returns)) > 0
    # AG6: the filter reads the same walk: its curve without is the record, every trade logged.
    shown = cast(Filters, app.filters).get(name)
    assert shown.status == "ready", shown.note
    meta = shown.filter
    assert meta is not None
    assert (meta.days, meta.without, meta.exact) == (record.days, record.returns, True)
    assert meta.total == meta.taken + meta.blocked > 0
    assert len(meta.refits) == len(top["windows"]) + 1  # each window's, then the holdout's
    # Too few events in every refit: no filter, every trade taken, the same curve.
    assert {r.why.split(" (")[0] for r in meta.refits if r.why} == {"Not enough yet"}
    assert (meta.blocked, meta.filtered, meta.null.enough.ok) == (0, meta.without, False)
    board = client.get("/api/recommendations/long_term", params={"model": name}).json()
    lines = [t["filter"] for t in board["tickets"] if t["filter"] is not None]
    assert lines
    for line in lines:  # the current refit's: not enough yet either
        assert (line["status"], line["model"], line["p"]) == ("ready", "none", None)
        assert line["note"].startswith("Not enough yet")
    # A model saved before AG5 (no walk) finds its run by its last day and holdout: the same.
    strategies = cast(DocumentStore, app.strategies)
    stored = cast(Document, document)
    old = {**stored, "model": {k: v for k, v in model.items() if k != "walk"}}
    strategies.put("Saved before AG5", 0, {"schema_version": 1, **old})
    walked = compute(
        "Saved before AG5",
        strategies,
        app.leaderboard,
        app.bar_service,
        app.spread_profiles,
    )
    assert walked == record
    assert "Out of sample: median Deflated Sharpe" in strategy["description"]
    again = client.post(
        f"{URL}/long_term/save", json={"family": top["family"], "side": top["side"]}
    )
    assert again.json()["name"] == f"Long-term — v2 · {side}"
    assert client.get(f"{URL}/long_term").json()["saved"][0] == f"Long-term — v2 · {side}"
    # A row saved later gets its own holdout.
    later = client.post(
        f"{URL}/long_term/save", json={"family": rows[1]["family"], "side": rows[1]["side"]}
    )
    assert later.json()["row"]["holdout"] is not None

    # E4: the rows read on a sector's symbols. Synthetic symbols have no sector: read on all of
    # their own symbols, every row is the stored row to the last digit (no aggregate missed).
    whole = client.get(f"{URL}/long_term").json()
    assert whole["sectors"] == [{"sector": NO_SECTOR, "stocks": [], "on_board": 3}]
    assert client.get(f"{URL}/long_term", params={"sector": NO_SECTOR}).json() == whole
    assert client.get(f"{URL}/long_term", params={"sector": "Nope"}).status_code == 422
    assert client.get(f"{URL}/long_term").json() == whole  # nothing stored changed
    saved_whole = client.post(
        f"{URL}/long_term/save", json={"family": top["family"], "side": top["side"]}
    ).json()["row"]
    assert saved_whole["scored"] == 3


def test_a_row_narrowed_to_some_symbols_reads_only_them(client: TestClient) -> None:
    symbols = [synthetic(client, f"rev{k}", "reversal", k, bars=10_000) for k in (1, 2, 3)]
    client.post(f"{URL}/long_term/run", json=long_term(symbols))
    rows = finish(client, "long_term")["run"]["rows"]
    row = api.RowOut.model_validate(rows[0])
    part = api.narrowed(row, lambda s: s != symbols[1])
    kept = [s for s in row.symbols if s.symbol != symbols[1]]
    assert part.symbols == kept
    assert (part.scored, part.beat) == (2, sum(1 for s in kept if s.beat))
    assert part.trades == sum(s.trades or 0 for s in kept)
    dsrs = sorted(s.deflated_sharpe for s in kept if s.deflated_sharpe is not None)
    assert part.median_dsr == pytest.approx(sum(dsrs) / 2)
    assert part.worst_drawdown == min(s.strategy.max_drawdown for s in kept if s.strategy)
    assert part.holdout is not None
    assert row.holdout is not None
    assert [h.symbol for h in part.holdout.symbols] == [symbols[0], symbols[2]]
    assert part.holdout.trades == sum(h.strategy.trades for h in part.holdout.symbols)
    # What the model is stays: its numbers were chosen on all the symbols.
    assert (part.values, part.windows, part.note) == (row.values, row.windows, row.note)
    assert api.narrowed(row, lambda _s: True) == row
    # A sector none of the run's symbols is in: an empty row, and it is not ranked.
    empty = api.narrowed(row, lambda _s: False)
    assert (empty.scored, empty.median_dsr, empty.symbols) == (0, None, [])
    assert empty.holdout is not None
    assert empty.holdout.symbols == []
    assert api.ranked([empty])[0].rank is None


def test_the_universe_s_sectors_are_offered_with_their_stocks(api_client: TestClient) -> None:
    board = api_client.get(f"{URL}/position").json()
    assert [(s["sector"], s["stocks"], s["on_board"]) for s in board["sectors"]] == [
        ("Information Technology", ["AAPL", "NVDA", "MSFT"], 0),
        ("Financials", ["JPM"], 0),
        ("Tel Aviv 35", ["TEVA.TA"], 0),
        (NO_SECTOR, [], 0),
    ]
    assert api_client.get(f"{URL}/position", params={"sector": "Financials"}).json() == board
    # BT1: the ready list holds what the universe has of it (here a small test universe).
    known = {s["symbol"] for s in api_client.get("/api/symbols").json()}
    assert board["diversified"] == [s for s in api.DIVERSIFIED_ETFS if s in known] != []


def test_the_diversified_list_is_whole_in_the_real_universe() -> None:
    universe = Universe.load(REPO_ROOT / "backend" / "config" / "universe.toml")
    assert len(set(api.DIVERSIFIED_ETFS)) == len(api.DIVERSIFIED_ETFS) == 20
    for symbol in api.DIVERSIFIED_ETFS:
        info = universe.resolve(symbol)
        assert info is not None
        assert info.type == "etf"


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
    assert all(r["tested"] == 3 for r in run["rows"])
    assert all(r["survives"] == 0 for r in run["rows"])  # QB3: none survives its family
    top = run["rows"][0]
    saved = client.post(
        f"{URL}/long_term/save", json={"family": top["family"], "side": top["side"]}
    )
    side = api.NAME_SIDES[top["side"]]
    assert saved.json()["name"] == f"Long-term — v1 · {side} (does not beat buy-and-hold)"
    description = client.get(f"/api/strategies/{saved.json()['name']}").json()["strategy"]
    assert description["description"].endswith("It does not beat buy-and-hold after costs.")


def test_short_only_is_a_third_side_when_asked(client: TestClient) -> None:
    symbols = [synthetic(client, f"sho{k}", "reversal", k, bars=1800) for k in (1, 2)]
    assert client.post(f"{URL}/position/run", json=config(symbols, short_only=True)).is_success
    run = finish(client)["run"]
    assert run["status"] == "done", run["error"]
    rows = run["rows"]
    assert len(rows) == 7 * 3  # 7 families x 3 sides, each with a short side
    short = next(r for r in rows if r["side"] == "short")
    assert short["name"].endswith(", short only")
    saved = client.post(f"{URL}/position/save", json={"family": short["family"], "side": "short"})
    name = saved.json()["name"]
    assert name.startswith("Position — v1 · short only")
    strategy = client.get(f"/api/strategies/{name}").json()["strategy"]
    assert strategy["short"]["entry"]
    assert not strategy["long"]["entry"]
    # The same choices without it: a new run, two sides.
    client.post(f"{URL}/position/run", json=config(symbols))
    assert {r["side"] for r in finish(client)["run"]["rows"]} == {"long", "both"}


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
    # QB3: the rows walked before the stop kept their returns: every row is tested at the end.
    assert set(again["family"]) == set(symbols)
    assert all(r["tested"] == 2 for r in again["rows"])
    assert again["family"] == first["family"]
    # Other family settings test the done run again from its kept returns: nothing walked.
    walked.clear()
    strict = {**body, "family": {**body["family"], "alpha": 0.001}}
    client.post(f"{URL}/position/run", json=strict)
    tested = finish(client)["run"]
    assert (tested["status"], walked) == ("done", [])
    assert all(f["params"]["alpha"] == 0.001 for f in tested["family"].values())
    assert sum(r["survives"] for r in tested["rows"]) <= sum(r["survives"] for r in again["rows"])
    # A row whose returns were not kept (walked before QB3): no family is tested, not a part.
    returns = cast("FamilyReturns", client.app.state.family_returns)  # type: ignore[attr-defined]
    returns.file("position", gone).unlink()
    client.post(f"{URL}/position/run", json=body)
    assert finish(client)["run"]["family"] == {}
    assert walked == []
    # Other choices start a new run.
    client.post(f"{URL}/position/run", json={**body, "in_sample_years": 3})
    assert finish(client)["run"]["status"] == "done"
    assert len(walked) == 14  # 7 families x 2 sides


def test_stop_then_busy_refusals(client: TestClient) -> None:
    symbols = [synthetic(client, f"stp{k}", "reversal", k) for k in (1, 2, 3)]
    body = config(symbols)
    assert client.post(f"{URL}/position/run", json=body).status_code == 200
    assert client.post(f"{URL}/position/run", json=body).status_code == 409
    assert client.post(f"{URL}/long_term/run", json=body).status_code == 409  # one at a time
    assert client.get(f"{URL}/long_term").json()["running"] == "position"  # so its buttons wait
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


# --- Claude's families (B7b) ---------------------------------------------------------------------


def family(name: str, profile: str = "long_term", length: int = 30) -> dict[str, Any]:
    """Long while the close is above the EMA(length)."""
    ema = {"indicator": 0, "output": "ma"}
    close = {"price": "close"}
    return {
        "name": name,
        "summary": f"Long while the close is above the EMA {length}.",
        "rules": {
            "profile": profile,
            "indicators": [{"id": "ema", "params": [{"name": "length", "value": length}]}],
            "long": {
                "entry": [[{"left": close, "op": "gt", "right": ema}]],
                "exit": [[{"left": close, "op": "lt", "right": ema}]],
            },
        },
    }


@pytest.fixture
def claude(client: TestClient) -> Claude:
    mock = Claude()
    client.app.state.claude = anthropic.Anthropic(  # type: ignore[attr-defined]
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(mock)),
    )
    return mock


def test_claude_proposes_a_family_that_a_resumed_run_walks(
    client: TestClient, claude: Claude, monkeypatch: pytest.MonkeyPatch
) -> None:
    symbols = [synthetic(client, f"cl{k}", "reversal", k, bars=10_000) for k in (1, 2)]
    client.post(f"{URL}/long_term/run", json=long_term(symbols))
    assert finish(client, "long_term")["run"]["status"] == "done"

    claude.answer(message({"families": [family("Above the EMA")]}))
    r = client.post(f"{URL}/long_term/propose", json={"count": 1, "goal": "a calm trend"})
    assert r.status_code == 200, r.text
    [proposed] = r.json()["families"]
    assert proposed["claude"] is True
    assert proposed["name"] == "Above the EMA"
    assert proposed["axes"][0]["values"] == [15, 22, 30, 38, 45]  # B4's steps: -50 % to +50 %
    assert r.json()["usage"]["calls"] == 1
    # Claude saw the profile and the families on it, no symbol and no result.
    sent = json.dumps(claude.body())
    assert "Weekly trend" in sent
    assert "a calm trend" in sent
    assert "SYN:" not in sent
    listed = [x for x in sent.split("\\n") if x.startswith("- rolling_sharpe (")]
    assert len(listed) == 1  # the registry's own line (LK4), the one place the word may be
    assert "sharpe" not in sent.replace(listed[0], "").lower()
    board = client.get(f"{URL}/long_term").json()
    assert [f["claude"] for f in board["families"]].count(True) == 1
    assert board["run"]["status"] == "stopped"  # Run resumes with the new family only

    walked: list[int] = []
    real = api.lb.walk

    def spy(*args: Any, **kwargs: Any) -> Any:
        walked.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(api.lb, "walk", spy)
    client.post(f"{URL}/long_term/run", json=long_term(symbols))
    run = finish(client, "long_term")["run"]
    assert run["status"] == "done"
    assert len(walked) == 2  # the new family, long only and long and short
    assert {r["family"] for r in run["rows"]} >= {proposed["id"]}

    # Removed: off the families and the run, its trials still counted.
    path = f"{URL}/long_term/families/{proposed['id']}"
    for nothing in ({}, {"reason": " "}):  # why is asked (BT4)
        assert client.delete(path, params=nothing).status_code == 422
    assert client.delete(path, params={"reason": "too close to the first"}).status_code == 204
    fell = client.get("/api/lifecycle").json()["failures"]
    mine = [f for f in fell if f["name"] == "Above the EMA"]
    assert sorted((f["side"], f["stage"], f["why"], f["tries"]) for f in mine) == [
        (side, "dismissed", "too close to the first", 1) for side in ("both", "long")
    ]
    board = client.get(f"{URL}/long_term").json()
    assert all(not f["claude"] for f in board["families"])
    assert all(r["family"] != proposed["id"] for r in board["run"]["rows"])
    assert client.delete(f"{URL}/long_term/families/weekly_trend", params=WHY).status_code == 404


def test_a_family_sized_by_the_har_rv_forecast_is_sent_back(
    client: TestClient, claude: Claude
) -> None:
    """The leaderboard reads no 5m bars (ADR 0071): such a family would open nothing, silently."""
    realized = family("Realized")
    realized["rules"]["sizing"] = {"kind": "volatility", "value": 15, "forecast": "har_rv"}
    claude.answer(message({"families": [realized]}), message({"families": [realized]}))
    r = client.post(f"{URL}/long_term/propose", json={"count": 1})
    assert r.status_code == 422
    assert "sizing.forecast must stay har" in json.dumps(claude.body(1))


def test_a_bad_answer_is_sent_back_once_then_refused(client: TestClient, claude: Claude) -> None:
    wrong = family("Wrong profile", profile="position")
    claude.answer(
        message({"families": [wrong]}),  # the rules are on another profile
        message({"families": [family("Above the EMA"), family("Twice", length=50)]}),  # 2, not 1
    )
    r = client.post(f"{URL}/long_term/propose", json={"count": 1})
    assert r.status_code == 422
    assert "failed the app's checks twice" in r.json()["detail"]
    assert "long_term profile" in json.dumps(claude.body(1))  # the repair says what was wrong
    assert client.get(f"{URL}/long_term").json()["families"][-1]["claude"] is False
    repaired = Claude()
    client.app.state.claude = anthropic.Anthropic(  # type: ignore[attr-defined]
        api_key=KEY,
        max_retries=0,
        http_client=httpx2.Client(transport=httpx2.MockTransport(repaired)),
    )
    repaired.answer(
        message({"families": [family("Weekly trend")]}),  # the name is taken
        message({"families": [family("Above the EMA")]}),
    )
    fixed = client.post(f"{URL}/long_term/propose", json={"count": 1})
    assert fixed.status_code == 200, fixed.text
    assert fixed.json()["usage"]["calls"] == 2


def test_a_family_added_while_it_ran_leaves_the_run_to_resume(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    symbols = [synthetic(client, f"add{k}", "reversal", k, bars=1800) for k in (1, 2)]
    first = api.families_of(ProfileId.POSITION)[0]
    late = Family("late_one", ProfileId.POSITION, "Added late", first.strategy, first.axes)
    real_families, real_walk = api.families, api.lb.walk
    walking: list[int] = []

    def families(store: DocumentStore, profile: ProfileId) -> list[Family]:
        # Claude's family arrives once the run is walking: its parts were fixed before.
        return real_families(store, profile) + ([late] if walking else [])

    def walk(*args: Any, **kwargs: Any) -> Any:
        walking.append(1)
        return real_walk(*args, **kwargs)

    monkeypatch.setattr(api, "families", families)
    monkeypatch.setattr(api.lb, "walk", walk)
    client.post(f"{URL}/position/run", json=config(symbols))
    run = finish(client)["run"]
    assert run["status"] == "stopped"  # Run resumes: the late family only
    assert all(r["family"] != "late_one" for r in run["rows"])


# --- A Run, a removal and another Run at the same moment (V4) ----------------------------------


@pytest.fixture
def day_running(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> Iterator[api.Jobs]:
    """A day run is alive, but a request checked before it started (the race window)."""
    jobs = cast("api.Jobs", client.app.state.leaderboard_jobs)  # type: ignore[attr-defined]

    def wait(job: api.Job) -> None:
        job.stop.wait(10)

    def checked_before(_: api.Jobs) -> None:
        return None

    with jobs.idle():
        jobs.start(ProfileId.DAY, wait)
    monkeypatch.setattr(api.Jobs, "running", checked_before)
    yield jobs
    jobs.stop(ProfileId.DAY)


def test_a_run_refused_as_busy_leaves_the_last_run_as_it_was(
    client: TestClient, day_running: api.Jobs
) -> None:
    store = cast("DocumentStore", client.app.state.leaderboard)  # type: ignore[attr-defined]
    done: Document = {
        "schema_version": 1,
        "status": "done",
        "config": {},
        "until": "2026-01-02",
        "rows": {},
    }
    api.write_run(store, ProfileId.POSITION, 0, done)
    r = client.post(f"{URL}/position/run", json=config(["SYN:X"]))
    assert r.status_code == 409
    assert api.read_run(store, ProfileId.POSITION)[1] == done  # before: overwritten, then 409


def test_a_family_is_not_removed_while_a_run_may_use_it(
    client: TestClient, day_running: api.Jobs
) -> None:
    store = cast("DocumentStore", client.app.state.leaderboard)  # type: ignore[attr-defined]
    kept: Document = {"schema_version": 1, "families": [{"id": "claude_1"}]}
    store.put("day:claude", 0, kept)
    r = client.delete(f"{URL}/day/families/claude_1", params=WHY)
    assert r.status_code == 409
    assert r.json()["detail"] == "A leaderboard run is using this family; stop it first"
    assert store.get("day:claude")[:2] == (1, kept)  # pyright: ignore[reportOptionalSubscript]


def test_a_run_reads_as_running_until_its_thread_ends(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its end is saved a moment before its thread ends: the board says "done" only once nothing
    runs, so a Delete right after it is not refused as busy (the flake of AB2, docs/FLAKES.md)."""
    real = api.write_run

    def slow(store: DocumentStore, profile: ProfileId, revision: int, document: Document) -> int:
        out = real(store, profile, revision, document)
        if document.get("status") != "running":
            time.sleep(0.5)  # the gap between the last save and the thread's end, made wide
        return out

    monkeypatch.setattr(api, "write_run", slow)
    symbols = [synthetic(client, "gap1", "reversal", 1)]
    client.post(f"{URL}/long_term/run", json=long_term(symbols))
    assert finish(client, "long_term")["run"]["status"] != "running"
    # Not 409 (busy): the run is over, and there is no such family.
    assert client.delete(f"{URL}/long_term/families/weekly_trend", params=WHY).status_code == 404
