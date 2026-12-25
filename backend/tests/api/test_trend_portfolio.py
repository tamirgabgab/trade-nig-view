"""``/api/trend-portfolio`` (BT2, ADR 0261): the run in the background, its three rows, the gate,
what is left out and why, the top row's holdout, one run at a time."""

from __future__ import annotations

import time
from datetime import date
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import trend_portfolio as api_module
from app.api.leaderboard import LeaderboardError
from app.backtest.leaderboard import Listing
from tests.api.test_leaderboard import synthetic
from tests.unit.test_trend_portfolio import frames, info

URL = "/api/trend-portfolio"
CALC = {"risk_free_pct": 2, "cash_interest": True}


def config(symbols: list[str], **changes: Any) -> dict[str, Any]:
    return {
        "symbols": symbols,
        "times": [21, 126],
        "together": 2,
        "rhythms": ["month", "quarter"],
        "in_sample_years": 2,
        "calc": CALC,
        **changes,
    }


def finish(client: TestClient, url: str = URL, timeout: float = 120) -> dict[str, Any]:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        board = client.get(url).json()
        if board["run"]["status"] != "running" and board["running"] is None:
            return board
        time.sleep(0.05)
    raise AssertionError("the run did not finish")


def ran(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    answer = client.post(f"{URL}/run", json=body)
    assert answer.status_code == 200, answer.text
    return finish(client)["run"]


@pytest.fixture
def assets(api: TestClient) -> list[str]:
    """Three walks of 2,500 weekdays from 1980."""
    return [synthetic(api, f"T{k}", "random_walk", k) for k in range(3)]


def test_defaults_and_no_run(client: TestClient) -> None:
    board = client.get(URL).json()
    assert board["run"] is None
    assert board["running"] is None
    defaults = board["defaults"]
    assert len(defaults["symbols"]) == 20
    assert defaults["times"] == [5, 10, 21, 42, 63, 126, 189, 252]
    assert defaults["rhythms"] == ["week", "two_weeks", "month", "quarter"]
    assert (defaults["together"], defaults["role"]) == (4, "risk")
    assert (defaults["in_sample_years"], defaults["out_of_sample_years"]) == (5, 1)


def test_a_run_has_the_three_rows_and_the_top_one_on_the_holdout(
    api: TestClient, assets: list[str]
) -> None:
    run = ran(api, config(assets))
    assert (run["status"], run["error"], run["skipped"]) == ("done", None, {})
    assert run["done"] == run["total"] == 2 + 6
    assert run["points"] == 6  # {21}, {126}, {21, 126} on two rhythms
    rows = {r["way"]: r for r in run["rows"]}
    assert set(rows) == {"fixed", "search", "average"}
    assert [r["rank"] for r in run["rows"]] == [1, 2, 3]
    assert [r["holdout"] is not None for r in run["rows"]] == [True, False, False]
    assert run["rows"][0]["holdout"]["first"] == run["holdout"]
    # The first out-of-sample day: a year of bars, then two in sample.
    assert run["first"].startswith("1982-12")
    assert run["last"] < run["holdout"]
    assert rows["fixed"]["model"] == [{"times": [21, 63, 126, 252], "rhythm": "month"}]
    assert rows["average"]["model"] == [
        {"times": [21, 126], "rhythm": "month"},
        {"times": [21, 126], "rhythm": "quarter"},
    ]
    windows = rows["search"]["windows"]
    assert windows[0]["first"] == run["first"]
    assert windows[-1]["last"] == run["last"]
    assert rows["search"]["model"] == [windows[-1]["choice"]]
    assert rows["fixed"]["windows"] == rows["average"]["windows"] == []
    # What was tried: every choice in every window; one list for the two that chose nothing.
    assert rows["search"]["trials"] == 6 * len(windows)
    assert rows["fixed"]["trials"] == rows["average"]["trials"] == 1
    for row in rows.values():
        held = row["account"]["buy_and_hold"]
        assert held == rows["fixed"]["account"]["buy_and_hold"]
        assert 0 < row["invested"] < 1
        assert row["turnover"] > 0
        assert {s["symbol"] for s in row["shares"]} == set(assets)
        assert sum(s["base"] for s in row["shares"]) == pytest.approx(1)
        for s in row["shares"]:
            assert s["share"] == pytest.approx(s["score"] * s["base"])
    assert run["sixty_forty"] is None  # no SPY and IEF of those years


def test_other_lists_add_to_the_trials_and_the_same_list_does_not(
    api: TestClient, assets: list[str]
) -> None:
    ran(api, config(assets))
    again = {r["way"]: r["trials"] for r in ran(api, config(assets))["rows"]}
    assert again["fixed"] == again["average"] == 1
    other = {r["way"]: r["trials"] for r in ran(api, config(assets[:2]))["rows"]}
    assert other == {"fixed": 2, "average": 2, "search": 2 * again["search"]}


def test_what_cannot_share_the_account_is_left_out(api: TestClient, assets: list[str]) -> None:
    short = synthetic(api, "ENDED", "random_walk", 9, bars=600)
    run = ran(api, config([*assets, short, "NOSUCH"]))
    assert run["status"] == "done"
    assert run["symbols"] == assets
    assert run["skipped"][short].startswith("Its bars end on 198")
    assert "NOSUCH" in run["skipped"]


def test_too_short_says_why(api: TestClient, assets: list[str]) -> None:
    run = ran(api, config(assets, in_sample_years=30))
    assert run["status"] == "failed"
    assert run["error"].startswith("Too short: no window of 30 years in sample from 1980-12")
    alone = ran(api, config([assets[0], "NOSUCH"]))
    assert alone["error"] == "A portfolio needs two assets that trade together"


def test_one_run_at_a_time_and_stop(
    api: TestClient, assets: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def slow(*_: object) -> None:
        time.sleep(1)

    monkeypatch.setattr(api_module, "sixty_forty", slow)
    assert api.post(f"{URL}/run", json=config(assets)).status_code == 200
    assert api.post(f"{URL}/run", json=config(assets)).status_code == 409
    board = api.get("/api/leaderboard/position").json()
    assert board["running"] == "portfolio"
    walk = {**board["defaults"], "symbols": assets}
    assert api.post("/api/leaderboard/position/run", json=walk).status_code == 409
    assert api.post(f"{URL}/stop").status_code == 204
    board = finish(api)
    assert board["run"]["status"] == "stopped"
    assert board["run"]["rows"] == []


def test_a_run_the_app_left_reads_as_stopped(api: TestClient, assets: list[str]) -> None:
    ran(api, config(assets))
    store = cast("FastAPI", api.app).state.leaderboard
    revision, document = store.get("portfolio")[:2]
    store.put("portfolio", revision, {**document, "status": "running"})
    assert api.get(URL).json()["run"]["status"] == "stopped"


def test_a_symbol_of_other_days_or_money(monkeypatch: pytest.MonkeyPatch) -> None:
    """The first asset sets the money and the calendar."""
    made = frames(1, 2_600, [0, 0, 0, 0])
    infos = [info("A"), info("B"), info("C"), info("D")]
    infos[1] = infos[1].model_copy(update={"currency": "ILS"})
    infos[2] = infos[2].model_copy(update={"exchange": "Xetra"})

    class Source:
        def __init__(self, frame: Any) -> None:
            self.frame = frame

    listed = [Listing(i, cast("Any", Source(f))) for i, f in zip(infos, made, strict=True)]

    def loaded(*_: object) -> tuple[list[Listing], dict[str, str]]:
        return listed, {}

    monkeypatch.setattr(api_module, "listings_of", loaded)
    body = config(["A", "B", "C", "D"])
    x, skipped = api_module.load(
        {"config": body, "until": date(2020, 1, 1).isoformat()},
        cast("Any", None),
    )
    assert [i.symbol for i in x.assets.infos] == ["A", "D"]
    assert skipped == {
        "B": "In ILS, not in USD as the first",
        "C": "Trades on other days than A",
    }


def test_a_longer_time_does_not_move_when_holding_buys(monkeypatch: pytest.MonkeyPatch) -> None:
    """An asset that joins later is bought when Fixed can score it, whatever the search reads; the
    rows start when every time can be read."""
    made = frames(2, 3_500, [0, 0, 0, 1_600])
    listed = [
        Listing(info(f"L{k}"), cast("Any", SimpleNamespace(frame=f))) for k, f in enumerate(made)
    ]

    def loaded(*_: object) -> tuple[list[Listing], dict[str, str]]:
        return listed, {}

    monkeypatch.setattr(api_module, "listings_of", loaded)

    def at(times: list[int]) -> api_module.Loaded:
        body = config([x.info.symbol for x in listed], times=times)
        until = date(2024, 1, 1).isoformat()
        return api_module.load({"config": body, "until": until}, cast("Any", None))[0]

    short, long = at([21, 126]), at([21, 504])
    assert np.argmax(short.ready, axis=0).tolist() == [252, 252, 252, 1_852]
    np.testing.assert_array_equal(short.ready, long.ready)
    assert (short.start, long.start) == (253, 505)


def test_a_run_is_read_again_on_its_own_days_whatever_bars_came_since(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A replay or an account opened on a row (BT6) reads the run's holdout and windows: not the
    ones a longer history, or a bar that came late, would give a new run."""
    made = frames(3, 3_000, [0, 400, 400])
    now: list[Any] = []

    def loaded(*_: object) -> tuple[list[Listing], dict[str, str]]:
        parts = zip("ABC", now, strict=True)
        return [Listing(info(k), cast("Any", SimpleNamespace(frame=f))) for k, f in parts], {}

    monkeypatch.setattr(api_module, "listings_of", loaded)
    document = {"config": config(["A", "B", "C"]), "until": "2030-01-01"}

    def read(stored: dict[str, Any]) -> list[Any]:
        x = api_module.load({**document, **stored}, cast("Any", None))[0]
        return [x.dates(k) for k in (*x.starts, x.end)]

    now = [made[0].take(slice(300, 2_999)), *(f.take(slice(0, -1)) for f in made[1:])]
    then = read({})
    stored = {"first": then[0].isoformat(), "holdout": then[-1].isoformat(), "loaded": list("ABC")}
    assert read(stored) == then
    now = made  # a year more of A's, and everyone's last bar
    assert read({}) != then
    assert read(stored) == then
    now = [made[0], made[0], made[0]]  # half of them can be read earlier: other windows
    with pytest.raises(LeaderboardError, match="run the board again"):
        read(stored)
