"""``/api/ranking`` (QB8, ADR 0155) on the end-to-end data: nothing before a run, the run as a
Planner job (in a process of its own), the screen's read from the stored result within 200 ms, the
stale flag, the board's path (DT11, DT4, DT5) when the features pass, and the forward record."""

from __future__ import annotations

import time
from datetime import date
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.agent import ranking_board as rb
from app.analysis import calibration as cb
from app.api import ranking_run, trials
from app.api.ranking_run import BOARD_PREFIX, Ranking
from app.models.symbols import SymbolInfo
from app.storage.documents import SCHEMA_VERSION, DocumentStore
from tests.conftest import Budget


def ran(client: TestClient) -> dict[str, Any]:
    job = client.post("/api/ranking/run").json()
    assert client.post("/api/ranking/run").json()["id"] == job["id"]  # one run at a time
    for _ in range(2400):
        state = client.get(f"/api/planner/jobs/{job['id']}").json()["state"]
        if state not in ("queued", "running"):
            break
        time.sleep(0.05)
    response = client.get(f"/api/ranking/jobs/{job['id']}")
    assert response.status_code == 200, response.text
    return response.json()


def test_the_board_before_and_after_a_run(budget: Budget, e2e_client: TestClient) -> None:
    empty = e2e_client.get("/api/ranking").json()
    assert (empty["result"], empty["job"], empty["stale"]) == (None, None, False)

    result = ran(e2e_client)
    assert result["stocks"] == 4
    assert result["horizons"] == [1, 5, 10, 21]
    assert len(result["tests"]) == 16  # four features at four horizons
    # Four stocks: under the 30 a day the IC needs, nothing is tested, nothing is used.
    assert all(t["days"] == 0 and not t["passed"] for t in result["tests"])
    assert all(not f["used"] and "not tested" in f["why"] for f in result["features"])
    assert [f["sign"] for f in result["features"]] == [-1, 1, 1, -1]  # set before the data
    assert [t["h"] for t in result["composite"]] == [1, 5, 10, 21]  # the gate's own family
    assert all(not t["passed"] for t in result["composite"])
    assert result["gate"] is False
    assert result["board"] == []
    assert result["board_note"].startswith("No candidate")
    assert "survivorship" in result["survivorship"]

    e2e_client.get("/api/ranking")
    started_at = time.perf_counter()
    board = e2e_client.get("/api/ranking")
    budget(time.perf_counter() - started_at, 0.2)  # from the stored run
    assert board.json()["result"]["computed_at"] == result["computed_at"]
    assert board.json()["stale"] is False


def test_a_settings_change_marks_the_run_stale(e2e_client: TestClient) -> None:
    ran(e2e_client)
    got = e2e_client.get("/api/settings").json()
    settings = got["settings"]
    settings["quant"]["ranking_cost_bps"] = 20
    saved = e2e_client.put(
        "/api/settings", json={"revision": got["revision"], "settings": settings}
    )
    assert saved.status_code == 200, saved.text
    assert e2e_client.get("/api/ranking").json()["stale"] is True


def test_the_board_when_features_pass(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every q-value 0 (the four stocks cannot pass an honest test): the composite ranks them,
    each gets DT11's odds, DT4's size and DT5's check, and the board is stored for the record."""
    app = cast(FastAPI, e2e_client.app)
    ranking = cast(Ranking, app.state.ranking)
    base = ranking._settings  # pyright: ignore[reportPrivateUsage]
    quant = base().quant.model_copy(
        update={"ic_min_stocks": 3, "ranking_candidates": 2, "ranking_quantiles": 2}
    )
    monkeypatch.setattr(ranking, "_settings", lambda: base().model_copy(update={"quant": quant}))
    monkeypatch.setattr(ranking_run, "fdr", lambda p, _m: np.zeros_like(p))  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    result = ran(e2e_client)
    assert all(f["used"] for f in result["features"])
    assert result["gate"] is True
    assert result["candidates"] == 4
    assert 1 <= len(result["board"]) <= 2
    for row in result["board"]:
        assert row["stop"] < row["entry"] < row["target"]
        assert row["check"]["passed"] in (True, False)
        assert not {r["code"] for r in row["check"]["reasons"]} & ranking_run.LATER
        assert [s["id"] for s in row["sources"]][-4:] == ["curve", "credit", "dollar", "breadth"]
        if row["e_r"] is not None:
            assert row["e_r_low"] <= row["e_r"] <= row["e_r_high"]
    assert len(result["board"]) + len(result["skipped"]) == 4
    # Each (composite or feature, horizon) is a trial under the test's settings: one more cost,
    # one more set of trials (not the same four overwritten).
    store = cast(DocumentStore, app.state.trials)
    assert trials.counted(store, "qb8:composite", "research universe").count == 4
    quant = quant.model_copy(update={"ranking_cost_bps": 2.0})
    ran(e2e_client)
    assert trials.counted(store, "qb8:composite", "research universe").count == 8
    stored = cast(DocumentStore, app.state.ranking_store)
    found = stored.get(f"{BOARD_PREFIX}{result['as_of']}")
    assert found is not None
    assert found[1]["symbols"] == [r["symbol"] for r in result["board"]]


def test_the_forward_record_reads_an_old_board(e2e_client: TestClient) -> None:
    """A board stored a month before the panel's end: its realised h-day return, net of costs,
    beside the trading stocks' mean."""
    app = cast(FastAPI, e2e_client.app)
    first = ran(e2e_client)
    end = date.fromisoformat(first["as_of"])
    old = date.fromordinal(end.toordinal() - 45)
    stored = cast(DocumentStore, app.state.ranking_store)
    days = list(range(old.toordinal(), old.toordinal() + 7))
    for d in days:  # one of them is a session
        day = date.fromordinal(d).isoformat()
        stored.put(f"{BOARD_PREFIX}{day}", 0, {"schema_version": SCHEMA_VERSION, "as_of": day,
                                               "h": 10, "symbols": ["AAPL", "MSFT"]})  # fmt: skip
    result = ran(e2e_client)
    rows = [r for r in result["forward"] if r["as_of"] < first["as_of"]]
    assert rows
    for r in rows:
        assert r["stocks"] == 2
        assert r["board"] is not None
        assert r["universe"] is not None


def test_a_run_past_the_memory_limit_is_refused(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ranking = cast(Ranking, cast(FastAPI, e2e_client.app).state.ranking)
    monkeypatch.setattr(ranking, "_memory", lambda: 1000.0)
    job = e2e_client.post("/api/ranking/run").json()
    for _ in range(400):
        if e2e_client.get(f"/api/planner/jobs/{job['id']}").json()["state"] != "running":
            break
        time.sleep(0.05)
    response = e2e_client.get(f"/api/ranking/jobs/{job['id']}")
    assert response.status_code == 422
    assert response.json()["code"] == "ranking_unavailable"
    assert "Settings > Storage" in response.json()["detail"]


def test_a_candidate_without_its_sector_etf_still_gets_odds(e2e_client: TestClient) -> None:
    """The s-score is left out (as DT11 does) when the sector ETF has no bars; nothing raises."""
    app = cast(FastAPI, e2e_client.app)
    ranking = cast(Ranking, app.state.ranking)
    info = ranking._universe.resolve("AAPL")  # pyright: ignore[reportPrivateUsage]
    assert info is not None
    frames = ranking._frames(info, 1 << 30)  # pyright: ignore[reportPrivateUsage]
    frames.pop("XLK", None)
    s = ranking._settings()  # pyright: ignore[reportPrivateUsage]
    odds = rb.candidate(info, frames, 10, s.quant, s.day_trading.probabilities, 0.002)
    assert odds.entry == pytest.approx(float(frames["AAPL"].close[-1]))


def test_the_regime_is_judged_on_rows_its_choice_never_saw(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """QB-D26: the sources are chosen on the earlier half of the out-of-sample rows (labels known
    before the later half starts) and the stack is judged on the later half alone."""
    seen: dict[str, Any] = {}
    half, bound = rb.later_half, cb.skill_lower_bound

    def spy_half(start: np.ndarray, scored: np.ndarray) -> int:
        seen["start"], seen["scored"] = start, scored
        seen["split"] = half(start, scored)
        return seen["split"]

    def spy_bound(a: np.ndarray, c: np.ndarray, y: np.ndarray, *rest: Any) -> float:
        seen["judged"] = len(y)
        return bound(a, c, y, *rest)

    monkeypatch.setattr(rb, "later_half", spy_half)
    monkeypatch.setattr(rb.cb, "skill_lower_bound", spy_bound)
    app = cast(FastAPI, e2e_client.app)
    ranking = cast(Ranking, app.state.ranking)
    info = ranking._universe.resolve("AAPL")  # pyright: ignore[reportPrivateUsage]
    assert info is not None
    frames = ranking._frames(info, 1 << 30)  # pyright: ignore[reportPrivateUsage]
    s = ranking._settings()  # pyright: ignore[reportPrivateUsage]
    out = rb.candidate(info, frames, 10, s.quant, s.day_trading.probabilities, 0.002)
    # The second walk's rows need not be the first's: the verdict's count, against the first's.
    assert (seen["scored"] & (seen["start"] >= seen["split"])).any()
    assert 0 < seen["judged"] == out.labelled < seen["scored"].sum()


def test_later_half_starts_at_the_middle_scored_row() -> None:
    start = np.array([1, 2, 3, 4, 5, 6])
    assert rb.later_half(start, np.array([0, 1, 1, 1, 1, 0], dtype=bool)) == 4
    assert rb.later_half(start, np.zeros(6, dtype=bool)) == np.iinfo(np.int64).max


def test_the_board_reads_finished_bars_only(e2e_client: TestClient) -> None:
    """QB-D25: the candidate's frames end at the panel's last closed session, so a bar still
    forming that day is never its entry."""
    ranking = cast(Ranking, cast(FastAPI, e2e_client.app).state.ranking)
    info = ranking._universe.resolve("AAPL")  # pyright: ignore[reportPrivateUsage]
    assert info is not None
    whole = ranking._frames(info, 1 << 30)  # pyright: ignore[reportPrivateUsage]
    last = int(whole["AAPL"].time[-1] // 86400) - 1  # as if the newest bar were today's, forming
    cut = ranking._frames(info, last)  # pyright: ignore[reportPrivateUsage]
    for name, frame in cut.items():
        assert int(frame.time[-1] // 86400) <= last, name
    assert len(cut["AAPL"]) == len(whole["AAPL"]) - 1


def test_each_stock_pays_its_measured_spread(
    e2e_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """QB-D2: AAPL's sampled spread (50 bps) is its round trip; the others pay the flat cost."""
    ranking = cast(Ranking, cast(FastAPI, e2e_client.app).state.ranking)
    measured = (np.array([20000]), np.array([50.0]))
    none = (np.zeros(0, dtype=np.int64), np.zeros(0))

    def spreads(info: SymbolInfo) -> tuple[np.ndarray, np.ndarray]:
        return measured if info.symbol == "AAPL" else none

    monkeypatch.setattr(ranking, "_spreads", spreads)
    p = ranking_run.Params(ranking._settings())  # pyright: ignore[reportPrivateUsage]
    panel = ranking._panel(p, lambda _x: None)  # pyright: ignore[reportPrivateUsage]
    cost = dict(zip(panel.symbols, panel.cost, strict=True))
    assert cost["AAPL"] == pytest.approx(0.005)
    assert all(c == pytest.approx(p.cost) for s, c in cost.items() if s != "AAPL")


def test_the_forward_record_pays_each_boards_own_cost(e2e_client: TestClient) -> None:
    """QB-D5: the cost stored with a board is what its record pays, whatever the setting now."""
    app = cast(FastAPI, e2e_client.app)
    first = ran(e2e_client)
    old = date.fromordinal(date.fromisoformat(first["as_of"]).toordinal() - 45)
    stored = cast(DocumentStore, app.state.ranking_store)

    def boards(cost: float) -> dict[str, float]:
        for d in range(old.toordinal(), old.toordinal() + 7):
            day = date.fromordinal(d).isoformat()
            found = stored.get(f"{BOARD_PREFIX}{day}")
            stored.put(f"{BOARD_PREFIX}{day}", 0 if found is None else found[0], {
                "schema_version": SCHEMA_VERSION, "as_of": day, "h": 10,
                "symbols": ["AAPL", "MSFT"], "cost": cost})  # fmt: skip
        rows = ran(e2e_client)["forward"]
        return {r["as_of"]: r["board"] for r in rows if r["as_of"] < first["as_of"]}

    free, paid = boards(0.0), boards(0.05)
    assert free
    for day, value in free.items():
        assert value - paid[day] == pytest.approx(0.05)
