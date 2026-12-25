"""The robustness passport's API (BT3, ADR 0262) on a profile's row and on the portfolio's: the six
tests, kept with the row and the models saved from it, nothing read of the holdout, the refusals."""

from __future__ import annotations

import time
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import leaderboard as api_module
from app.api import passport as passport_api
from app.backtest.families import Family, families_of
from app.backtest.profiles import ProfileId
from app.data.bar_service import BarService, BarsResult
from tests.api.test_leaderboard import config as rules_config
from tests.api.test_leaderboard import finish as finish_rules
from tests.api.test_leaderboard import synthetic
from tests.api.test_trend_portfolio import config, finish, ran

BOARD = "/api/leaderboard/long_term"
PORTFOLIO = "/api/trend-portfolio"
TESTS = ["costs", "late", "numbers", "start", "best_part", "shuffled"]


def passports(client: TestClient, url: str, body: dict[str, Any]) -> dict[str, Any]:
    """The board once the passport asked for has ended."""
    answer = client.post(f"{url}/passport", json=body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["status"] == "running"
    end = time.monotonic() + 120
    while time.monotonic() < end:
        board = client.get(url).json()
        if board["running"] is None:
            return board
        assert board["running"] == "passport"
        assert board["run"]["status"] == "done"  # the board's own run is not running
        time.sleep(0.05)
    raise AssertionError("the passport did not finish")


@pytest.fixture
def one_family(monkeypatch: pytest.MonkeyPatch) -> None:
    def first(p: ProfileId) -> list[Family]:
        return families_of(p)[:1]

    monkeypatch.setattr(api_module, "families_of", first)


@pytest.fixture
def few_copies(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(passport_api, "SHUFFLES", passport_api.SHUFFLES[:4])


def holdout_moved(monkeypatch: pytest.MonkeyPatch, first: str) -> None:
    """From now on every bar from the day ``first`` has another price."""
    start = int(datetime.fromisoformat(first).replace(tzinfo=UTC).timestamp())
    real = BarService.get_bars

    def other(self: BarService, *a: Any, **k: Any) -> BarsResult:
        out = real(self, *a, **k)
        f = out.frame
        up = 1 + 0.5 * (f.time >= start)
        prices = {c: getattr(f, c) * up for c in ("open", "high", "low", "close", "adj_close")}
        return replace(out, frame=replace(f, **prices))

    monkeypatch.setattr(BarService, "get_bars", other)


@pytest.mark.usefixtures("one_family", "few_copies")
def test_a_rows_passport_stays_with_it_and_with_its_models(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    symbols = [synthetic(client, f"P{k}", "regimes", k, bars=4000) for k in range(3)]
    body = {**rules_config(symbols, in_sample_years=3, out_of_sample_years=1)}
    client.post(f"{BOARD}/run", json=body)
    row = finish_rules(client, "long_term")["run"]["rows"][0]
    assert row["passport"] is None
    choice = {"family": row["family"], "side": row["side"]}
    before = client.post(f"{BOARD}/save", json=choice).json()["name"]

    board = passports(client, BOARD, {**choice, "keep_pct": 60})
    key = f"{row['family']}:{row['side']}"
    done = board["passport"]
    assert (done["board"], done["row"], done["status"]) == ("long_term", key, "done")
    kept = {f"{r['family']}:{r['side']}": r["passport"] for r in board["run"]["rows"]}
    paper = kept.pop(key)
    assert set(kept.values()) == {None}
    # The replay is the row's own account.
    assert paper["sharpe"] == pytest.approx(row["account"]["strategy"]["sharpe"], rel=1e-12)
    assert (paper["keep_pct"], paper["made"]) == (60, date.today().isoformat())
    tests = {t["id"]: t for t in paper["tests"]}
    assert list(tests) == TESTS
    assert all(t["passed"] is not None for t in tests.values()), tests
    assert (tests["costs"]["runs"], tests["late"]["runs"], tests["start"]["runs"]) == (1, 1, 3)
    assert tests["numbers"]["runs"] == 6  # one axis, the weeks of its average
    assert (tests["shuffled"]["runs"], tests["shuffled"]["kept"]) == (4, None)
    assert done["done"] == done["total"] == 1 + 1 + 1 + 6 + 3 + 4
    for t in paper["tests"][:5]:
        assert t["passed"] == (t["kept"] >= 0.6)
        assert t["worst"] <= t["kept"]
        assert 0 <= t["roles"] <= t["runs"]

    # The model saved before it and one saved after it both carry it.
    after = client.post(f"{BOARD}/save", json=choice).json()["name"]
    for name in (before, after):
        saved = client.get(f"/api/strategies/{name}").json()["model"]
        assert saved["evidence"]["passport"] == paper

    # Where an account starts (the passport is beside the choice).
    offered = client.get("/api/accounts/models/long_term").json()
    assert {m["name"]: m["passport"] for m in offered} == {before: paper, after: paper}

    # Read on one sector, the account is not the row's: no passport either.
    sector = client.get(BOARD, params={"sector": "No sector"}).json()["run"]["rows"]
    assert len(sector) == len(board["run"]["rows"])

    # Other prices on the holdout change nothing.
    holdout_moved(monkeypatch, board["run"]["holdout"])
    again = passports(client, BOARD, {**choice, "keep_pct": 60})
    twin = next(r for r in again["run"]["rows"] if r["passport"] is not None)
    assert twin["passport"] == paper


@pytest.mark.usefixtures("few_copies")
@pytest.mark.parametrize("way", ["fixed", "search", "average"])
def test_the_portfolios_passport(
    api: TestClient, monkeypatch: pytest.MonkeyPatch, way: str
) -> None:
    symbols = [synthetic(api, f"Q{k}", "uptrend", k, bars=3000) for k in range(3)]
    run = ran(api, config(symbols))
    rows = {r["way"]: r for r in run["rows"]}
    board = passports(api, PORTFOLIO, {"way": way})
    kept = {r["way"]: r["passport"] for r in board["run"]["rows"]}
    paper = kept.pop(way)
    assert set(kept.values()) == {None}
    assert paper["sharpe"] == pytest.approx(rows[way]["account"]["strategy"]["sharpe"], rel=1e-12)
    assert [t["id"] for t in paper["tests"]] == TESTS
    assert [t["runs"] for t in paper["tests"]] == [1, 1, 12, 3, 1, 4]
    assert all(t["passed"] is not None for t in paper["tests"])
    assert board["passport"]["total"] == 22
    holdout_moved(monkeypatch, run["holdout"])
    again = passports(api, PORTFOLIO, {"way": way})
    assert next(r["passport"] for r in again["run"]["rows"] if r["way"] == way) == paper
    # Its progress line is the last run's: a new run of the board clears it (BT6).
    assert ran(api, config(symbols))["status"] == "done"
    assert api.get(PORTFOLIO).json()["passport"] is None


def test_refusals(api: TestClient) -> None:
    ask = {"family": "ma_trend", "side": "long"}
    assert api.post(f"{BOARD}/passport", json=ask).status_code == 404
    assert api.post(f"{PORTFOLIO}/passport", json={"way": "fixed"}).status_code == 404
    assert api.post(f"{BOARD}/passport", json={**ask, "keep_pct": 5}).status_code == 422
    ran(api, config([synthetic(api, f"R{k}", "uptrend", k) for k in range(2)]))
    store = cast("FastAPI", api.app).state.leaderboard
    revision, document = store.get("portfolio")[:2]
    document["rows"]["fixed"]["account"]["strategy"]["sharpe"] = -0.1
    store.put("portfolio", revision, document)
    answer = api.post(f"{PORTFOLIO}/passport", json={"way": "fixed"})
    assert answer.status_code == 422
    assert "not above zero" in answer.json()["detail"]


def test_one_at_a_time_stop_and_a_failure_is_told(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    symbols = [synthetic(api, f"U{k}", "uptrend", k, bars=2500) for k in range(2)]
    ran(api, config(symbols))
    store = cast("FastAPI", api.app).state.leaderboard
    before = store.get("portfolio")[1]
    real = passport_api.way_replays

    def slow(*a: Any) -> Any:
        replay, plan, capital = real(*a)

        def one(c: Any) -> Any:
            time.sleep(0.2)
            return replay(c)

        return one, plan, capital

    monkeypatch.setattr(passport_api, "way_replays", slow)

    def ask() -> Any:
        return api.post(f"{PORTFOLIO}/passport", json={"way": "fixed"})

    assert ask().status_code == 200
    assert ask().status_code == 409
    assert api.post(f"{PORTFOLIO}/run", json=config(symbols)).status_code == 409
    while (now := api.get(PORTFOLIO).json()["passport"])["total"] == 0:  # its bars are loading
        time.sleep(0.05)
    assert (now["status"], now["total"]) == ("running", 1 + 1 + 1 + 12 + 3 + 50)
    assert api.post("/api/passport/stop").status_code == 204
    board = finish(api, PORTFOLIO)
    assert board["passport"]["status"] == "stopped"
    assert store.get("portfolio")[1] == before

    def broken(*_: object) -> None:
        raise ValueError("no bars")

    monkeypatch.setattr(passport_api, "way_replays", broken)
    assert ask().status_code == 200
    ended = finish(api, PORTFOLIO)["passport"]
    assert (ended["status"], ended["error"]) == ("failed", "no bars")


def refused(client: TestClient, url: str, body: dict[str, Any]) -> str:
    """Why the passport asked for failed."""
    assert client.post(f"{url}/passport", json=body).status_code == 200
    ended = finish(client, url)["passport"]
    assert ended["status"] == "failed", ended
    return ended["error"]


def replays_with(client: TestClient, other: str) -> Any:
    """A board of two long histories and ``other``: its first row's replays and plan."""
    state = cast("FastAPI", client.app).state
    old = [synthetic(client, f"V{k}", "regimes", k, bars=4000) for k in range(2)]
    body = rules_config([*old, other], in_sample_years=3, out_of_sample_years=1)
    assert client.post(f"{BOARD}/run", json=body).status_code == 200
    run = finish_rules(client, "long_term")["run"]
    assert run["holdout"] < "1993"
    document = state.leaderboard.get("long_term")[1]
    row = api_module.RowOut.model_validate(run["rows"][0])
    family = next(f for f in families_of(ProfileId.LONG_TERM) if f.id == row.family)
    deps = document, state.bar_service, state.spread_profiles, lambda: False
    return passport_api.row_replays(ProfileId.LONG_TERM, row, family, *deps)[:2]


@pytest.mark.usefixtures("one_family")
def test_a_symbol_that_joins_after_the_holdout_has_nothing_to_copy(client: TestClient) -> None:
    young = synthetic(client, "VY", "regimes", 7, bars=600, first="1993-01-04")
    replay, plan = replays_with(client, young)
    assert len(plan["shuffled"]) == 50
    mine, copy = replay(passport_api.Change()), replay(passport_api.Change(seed=1))
    assert mine.times.tolist() == copy.times.tolist()
    assert mine.account.strategy.sharpe != copy.account.strategy.sharpe


@pytest.mark.usefixtures("one_family")
def test_a_symbol_that_stopped_trading_has_no_copies_as_long_as_the_account(
    client: TestClient,
) -> None:
    ended = synthetic(client, "VE", "regimes", 8, bars=2000)
    _, plan = replays_with(client, ended)
    assert str(plan["shuffled"]).startswith(f"{ended} stopped trading")


@pytest.mark.usefixtures("one_family")
def test_a_copy_in_the_same_order_is_the_row(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR 0270: the row's last week opens before the holdout and closes in it. A copy cut at the
    holdout's day ended days before the row, and was judged on other days."""

    def same(frames: Any, *_: Any) -> Any:
        return frames

    monkeypatch.setattr(passport_api, "shuffled_together", same)
    replay, _ = replays_with(client, synthetic(client, "V9", "regimes", 9, bars=4010))
    holdout = date.fromisoformat(cast(str, finish_rules(client, "long_term")["run"]["holdout"]))
    assert holdout.weekday() in (1, 2, 3)  # inside a week
    mine, copy = replay(passport_api.Change()), replay(passport_api.Change(seed=1))
    assert mine.times.tolist() == copy.times.tolist()
    assert copy.equity == pytest.approx(mine.equity)
    assert copy.account.strategy.sharpe == pytest.approx(mine.account.strategy.sharpe)


def a_row(client: TestClient) -> tuple[dict[str, Any], Any]:
    """The first row of a small board, as a passport asks for it, and the boards' store."""
    symbols = [synthetic(client, f"X{k}", "regimes", k, bars=3000) for k in range(2)]
    body = rules_config(symbols, in_sample_years=3, out_of_sample_years=1)
    client.post(f"{BOARD}/run", json=body)
    row = finish_rules(client, "long_term")["run"]["rows"][0]
    ask = {"family": row["family"], "side": row["side"]}
    return ask, cast("FastAPI", client.app).state.leaderboard


@pytest.mark.usefixtures("one_family")
def test_a_passport_is_kept_when_families_are_added_meanwhile(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ask, store = a_row(client)
    real = passport_api.row_replays

    def meanwhile(*a: Any) -> Any:
        replay, plan, capital = real(*a)
        extra = replace(families_of(ProfileId.LONG_TERM)[1], id="claude-1")
        api_module.add_families(store, ProfileId.LONG_TERM, [extra])
        return replay, {"costs": plan["costs"]}, capital

    monkeypatch.setattr(passport_api, "row_replays", meanwhile)
    assert client.post(f"{BOARD}/passport", json=ask).status_code == 200
    board = finish(client, BOARD)
    assert board["passport"]["status"] == "done", board["passport"]
    assert board["run"]["status"] == "stopped"  # the new family is still to walk
    assert board["run"]["rows"][0]["passport"]["tests"][0]["id"] == "costs"


@pytest.mark.usefixtures("one_family")
def test_older_bars_since_the_run_ask_for_a_new_one(client: TestClient) -> None:
    ask, store = a_row(client)
    revision, document = store.get("long_term")[:2]
    document["first_ts"] += 86_400
    revision = store.put("long_term", revision, document)[0]
    assert "run the board again" in refused(client, BOARD, ask)
    del document["first_ts"]  # a run from before it was kept: by its windows' days
    document["rows"][f"{ask['family']}:{ask['side']}"]["windows"][0]["first"] = "1984-06-01"
    store.put("long_term", revision, document)
    assert "run the board again" in refused(client, BOARD, ask)


def way_of(api: TestClient, way: Any) -> Any:
    """The replay of the last portfolio run's ``way``."""
    state = cast("FastAPI", api.app).state
    document = state.leaderboard.get("portfolio")[1]
    return passport_api.way_replays(way, document, state.bar_service, lambda: False)[0]


def test_an_asset_that_joins_after_the_holdout_stays_cash_in_every_replay(api: TestClient) -> None:
    symbols = [synthetic(api, f"W{k}", "uptrend", k, bars=3000) for k in range(3)]
    symbols.append(synthetic(api, "WY", "uptrend", 9, bars=388, first="1990-01-01"))
    run = ran(api, config(symbols))
    assert run["symbols"] == symbols
    assert run["holdout"] < "1990"
    want = next(r["account"] for r in run["rows"] if r["way"] == "fixed")
    replay = way_of(api, "fixed")
    same = replay(passport_api.Change()).account
    assert same.strategy.sharpe == pytest.approx(want["strategy"]["sharpe"], rel=1e-12)
    assert same.buy_and_hold.cagr == pytest.approx(want["buy_and_hold"]["cagr"], rel=1e-12)
    assert replay(passport_api.Change(seed=1)).account != same


def test_every_day_has_no_later_start_and_a_month_has(api: TestClient) -> None:
    symbols = [synthetic(api, f"W{k}", "uptrend", k, bars=2500) for k in range(2)]
    ran(api, config(symbols, rhythms=["day"]))
    later = [passport_api.Change(start=s) for s in (0.25, 0.5, 0.75)]
    for way in ("fixed", "average"):  # Fixed trades every month
        replay = way_of(api, way)
        assert [replay(c) is None for c in later] == [way == "average"] * 3


def test_older_bars_since_the_portfolios_run_ask_for_a_new_one(api: TestClient) -> None:
    ran(api, config([synthetic(api, f"W{k}", "uptrend", k, bars=2500) for k in range(2)]))
    store = cast("FastAPI", api.app).state.leaderboard
    revision, document = store.get("portfolio")[:2]
    document["first"] = "1984-01-02"
    store.put("portfolio", revision, document)
    assert "run the board again" in refused(api, PORTFOLIO, {"way": "fixed"})
