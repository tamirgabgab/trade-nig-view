"""``/api/recommendations`` (AG1b): a planted edge ranks first, a random walk's model shows no
edge, a ticket's order, size and exits, a past day's board marked in-sample, the refusals."""

from __future__ import annotations

import math
from datetime import date
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.recommendations import no_edge_of
from app.api.strategies import Evidence, SavedModel, WalkOf
from app.assistant.claude import ClaudeGuardError, guard
from app.backtest.account import AgainstHolding, Role
from app.storage.documents import SCHEMA_VERSION, DocumentStore
from tests.api.test_leaderboard import URL as BOARDS
from tests.api.test_leaderboard import finish, long_term, synthetic
from tests.unit.test_account import _account  # pyright: ignore[reportPrivateUsage]

URL = "/api/recommendations"
#: Long on every bar: each symbol is held, so the board orders them by the forecast alone.
ALWAYS: dict[str, Any] = {
    "kind": "rules",
    "profile": "position",
    "long": {"entry": [[{"left": {"price": "close"}, "op": "gt", "right": {"value": 0}}]]},
}
#: A buy limit half the close away, renewed at every close: an order made at the last one.
LIMIT: dict[str, Any] = ALWAYS | {
    "entry": {"kind": "limit", "offset": {"kind": "percent", "value": 50}, "time_in_force": "gtc"},
    "exits": {"stop": {"kind": "atr", "value": 2}, "target": {"kind": "atr", "value": 4}},
}
COST = 0.0005  # the default commission, a fraction


def _model(client: TestClient, name: str, strategy: dict[str, Any], symbols: list[str]) -> None:
    """A saved model as the leaderboard saves one (without its evidence), its data to 1985."""
    store = cast(DocumentStore, cast(FastAPI, client.app).state.strategies)
    store.put(
        name,
        0,
        {
            "schema_version": SCHEMA_VERSION,
            "strategy": strategy,
            "model": {"data_until": "1985-01-01", "symbols": symbols},
        },
    )


def _board(client: TestClient, profile: str = "position", **params: Any) -> Any:
    r = client.get(f"{URL}/{profile}", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def _drawn(client: TestClient, name: str, mean_pct: float, seed: int) -> str:
    """A symbol of daily returns of that yearly mean, a volatility of 5 % a year (K2)."""
    definition = {
        "kind": "parametric",
        "name": name,
        "full_name": name,
        "seed": seed,
        "first_date": "1980-01-01",
        "bars": 2500,
        "currency": "USD",
        "mean_pct": mean_pct,
        "vol_pct": 5,
        "exact": True,
    }
    symbol = f"SYN:{name.upper()}"
    answer = client.put(f"/api/synthetic/{symbol}", json={"revision": 0, "definition": definition})
    assert answer.status_code == 200, answer.text
    return symbol


def test_a_planted_edge_ranks_first(client: TestClient) -> None:
    # A drift of 100 % a year beside three walks of the same volatility: the forecast sees it
    # (about 1.2 % over the 5 days, the walks' within 0.3 % of nothing, on every seed tried).
    up = _drawn(client, "up", 100, 1)
    walks = [_drawn(client, f"walk{k}", 0, k) for k in (2, 3, 4)]
    _model(client, "Position — v1", ALWAYS, [*walks, up])
    board = _board(client)
    assert (board["model"], board["edge"], board["models"]) == (
        "Position — v1",
        True,
        [{"name": "Position — v1", "edge": True, "side": "long"}],  # ALWAYS: long only
    )
    tickets = board["tickets"]
    assert tickets[0]["symbol"] == up
    assert sorted(t["symbol"] for t in tickets) == sorted([up, *walks])
    assert (board["more"], board["quiet"], board["skipped"]) == (0, 0, {})
    for t in tickets:
        assert (t["action"], t["side"], t["order"], t["size"]) == ("hold", 1, None, None)
        assert t["held"]["side"] == "long"
        assert t["in_sample"] is False  # the bars run to 1989, the model's data to 1985
        f = t["forecast"]
        assert f["horizon"] == 5  # the Position profile's
        # A held position's value: its side times the expected return, less its exit's cost.
        assert t["expected_value"] == f["expected"] + 100 * math.log(1 - COST)
    values = [t["expected_value"] for t in tickets]
    assert values == sorted(values, reverse=True)
    assert tickets[0]["forecast"]["expected"] > 0
    assert tickets[0]["regime"] in ("trend", "random", "reversion")
    assert 0 <= tickets[0]["volatility_percentile"] <= 100
    # The capital over the four (AG4): a fifth each, or 10 % / (5 sigma) each, through the
    # Position profile's limits.
    equal, parity = board["portfolios"]
    assert (equal["weighting"], parity["weighting"]) == ("equal", "risk_parity")
    assert equal["limits"]["max_symbol_pct"] == 25
    assert [a["symbol"] for a in equal["allocations"]] == [t["symbol"] for t in tickets]
    for a in equal["allocations"]:
        assert (a["asked_pct"], a["amount"]) == (pytest.approx(20), pytest.approx(20_000))
        assert (a["units"], a["cut"]) == (None, [])  # held: no entry to size
    assert equal["cash"] == pytest.approx(20_000)
    # A volatility of 5 % a year asks about 40 % each: each trimmed to the symbol's 25 %.
    for a in parity["allocations"]:
        assert a["asked_pct"] > 25
        assert (a["amount"], a["cut"]) == (pytest.approx(25_000), ["max_symbol"])
    assert parity["cash"] == pytest.approx(0, abs=1e-6)


def test_a_ticket_is_the_order_the_last_close_made_with_its_size_and_exits(
    client: TestClient,
) -> None:
    up = synthetic(client, "up", "uptrend", 1)
    _model(client, "Position — v1", LIMIT, [up])
    board = _board(client, capital=50_000)
    (t,) = board["tickets"]
    close = t["close"]
    assert (t["action"], t["side"]) == ("buy", 1)
    order = t["order"]
    assert (order["kind"], order["time_in_force"], order["waiting"]) == ("limit", "gtc", False)
    assert order["placed"] == t["time"]
    assert order["price"] == t["reference"]
    assert math.isclose(order["price"], close * 0.5, rel_tol=1e-12)  # 50 % below the close
    size = t["size"]
    # A fifth of the capital, in fractions of a unit (a synthetic symbol), at the limit.
    assert size["capital"] == 10_000
    assert size["units"] * order["price"] == size["value"]
    assert math.isclose(size["value"], 10_000, rel_tol=1e-12)
    exits = t["exits"]
    stop, target = exits["stop"], exits["target"]
    assert stop < order["price"] < target
    assert math.isclose(target - order["price"], 2 * (order["price"] - stop), rel_tol=1e-9)
    assert math.isclose(size["risk"], size["units"] * (order["price"] - stop), rel_tol=1e-9)
    assert t["held"] is None
    (allocation,) = board["portfolios"][0]["allocations"]  # a fifth: the ticket's own size
    assert allocation["units"] == pytest.approx(size["units"], rel=1e-12)
    # An entry pays its fill and its exit's.
    assert t["expected_value"] == t["forecast"]["expected"] + 200 * math.log(1 - COST)


def test_a_past_days_board_reads_only_the_bars_closed_then(client: TestClient) -> None:
    up = synthetic(client, "up", "uptrend", 1)
    _model(client, "Position — v1", ALWAYS, [up])
    now, then = _board(client), _board(client, as_of="1984-06-29")
    (t,) = then["tickets"]
    assert t["time"] == "1984-06-29"  # a Friday: its own bar
    assert t["in_sample"] is True  # within the model's data
    assert t["held"]["entry_time"] == now["tickets"][0]["held"]["entry_time"]
    assert t["close"] != now["tickets"][0]["close"]
    # The filter's line is the board of now's: its refit learnt from trades closed after then.
    assert (t["filter"], now["tickets"][0]["filter"]["status"]) == (None, "computing")


def test_a_model_that_does_not_beat_buy_and_hold_shows_no_edge(client: TestClient) -> None:
    walks = [synthetic(client, f"walk{k}", "random_walk", k, bars=10_000) for k in (1, 2, 3)]
    assert client.post(f"{BOARDS}/long_term/run", json=long_term(walks)).status_code == 200
    top = finish(client, "long_term")["run"]["rows"][0]
    saved = client.post(
        f"{BOARDS}/long_term/save", json={"family": top["family"], "side": top["side"]}
    )
    name = saved.json()["name"]
    assert name.endswith(" (does not beat buy-and-hold)")
    board = _board(client, "long_term")
    assert (board["model"], board["edge"], board["tickets"]) == (name, False, [])
    assert board["models"] == [{"name": name, "edge": False, "side": top["side"]}]
    evidence = board["evidence"]
    assert evidence["beat"] * 2 <= evidence["scored"]
    assert [s["symbol"] for s in evidence["symbols"]] == walks
    # Where it fails is what named it (AG13): at least one period, by the account it was judged on.
    no_edge = board["no_edge"]
    assert no_edge["fails_out_of_sample"] or no_edge["fails_holdout"]
    assert no_edge["risk_fall_pct"] is None
    for fails, account in (("out_of_sample", "account"), ("holdout", "holdout_account")):
        mine, held = (evidence[account][k]["cagr"] for k in ("strategy", "buy_and_hold"))
        assert no_edge[f"fails_{fails}"] == (mine <= held)


GOOD, BAD = _account((0.12, 0.9, -0.2), HELD := (0.10, 0.6, -0.5)), _account((0.1, 0.6, -0.5), HELD)


def _evidence(role: Role | None, **fields: Any) -> SavedModel:
    """A saved model of ``role``, its run's fall 50 %; 3 of 4 symbols beat it in both periods."""
    counts = {"beat": 3, "scored": 4, "holdout_beat": 3, "holdout_symbols": 4}
    shared: dict[str, Any] = {
        "family": "f",
        "side": "long",
        "median_dsr": None,
        "trades": 9,
        "symbols": [],
    }
    return SavedModel(
        data_until=date(2020, 1, 1),
        evidence=Evidence.model_validate(shared | counts | {"role": role} | fields),
        walk=WalkOf(family="f", symbols=[], config={"risk_fall_pct": 50}, holdout=0),
    )


@pytest.mark.parametrize("role", ["beat", "risk"])
def test_why_a_model_has_no_edge_is_the_period_its_account_fails(role: Role) -> None:
    fall = 50 if role == "risk" else None

    def fails(oos: AgainstHolding | None, held: AgainstHolding | None) -> tuple[bool, bool]:
        got = no_edge_of(_evidence(role, account=oos, holdout_account=held))
        assert got is not None
        assert got.risk_fall_pct == fall
        return got.fails_out_of_sample, got.fails_holdout

    assert [fails(a, b) for a in (GOOD, BAD) for b in (GOOD, BAD)] == [
        (False, False), (False, True), (True, False), (True, True),
    ]  # fmt: skip
    assert fails(BAD, None) == (True, False)  # no account, nothing to judge: no period named
    got = no_edge_of(_evidence(role, account=GOOD, holdout_account=BAD))
    assert got is not None
    with pytest.raises(ClaudeGuardError):  # a holdout's result: never in a call to Claude
        guard(got.model_dump_json(), [], holdout=True)


def test_why_a_model_of_before_roles_has_no_edge_is_half_its_symbols() -> None:
    def fails(**counts: int) -> tuple[bool, bool]:
        got = no_edge_of(_evidence(None, account=BAD, holdout_account=BAD, **counts))
        assert got is not None
        return got.fails_out_of_sample, got.fails_holdout

    assert (fails(), fails(beat=2), fails(holdout_beat=2)) == (
        (False, False),
        (True, False),  # exactly half is not more than half
        (False, True),
    )
    assert no_edge_of(SavedModel(data_until=date(2020, 1, 1))) is None  # saved before AG1b


def test_a_profile_without_a_model_and_an_unknown_model(client: TestClient) -> None:
    board = _board(client, "swing")
    assert (board["model"], board["models"], board["tickets"], board["interval"]) == (
        None,
        [],
        [],
        "1h",
    )
    r = client.get(f"{URL}/swing", params={"model": "Position — v1"})
    assert (r.status_code, r.json()["code"]) == (404, "strategy_not_found")
    assert client.get(f"{URL}/swing", params={"capital": 0}).status_code == 422


def test_the_filter_of_a_model_it_cannot_walk_says_why_and_so_do_its_tickets(
    client: TestClient,
) -> None:
    up = _drawn(client, "up", 100, 1)
    _model(client, "Position — v1", ALWAYS, [up])
    # The board does not start the filter: its card does (AG6).
    (ticket,) = _board(client)["tickets"]
    assert ticket["filter"] == {
        "status": "computing",
        "note": None,
        "take": None,
        "p": None,
        "model": None,
        "epv": None,
    }
    note = "Position — v1 was saved before AG1b: save it again from the leaderboard"
    shown = client.get(f"{URL}/position/filter").json()
    assert shown == {"status": "failed", "filter": None, "note": note}
    (ticket,) = _board(client)["tickets"]
    assert (ticket["filter"]["status"], ticket["filter"]["note"]) == ("failed", note)
    assert client.get(f"{URL}/swing/filter").json()["note"] == "The profile has no saved model"
    r = client.get(f"{URL}/swing/filter", params={"model": "Position — v1"})
    assert (r.status_code, r.json()["code"]) == (404, "strategy_not_found")


def test_a_close_and_a_market_entry_on_two_days_in_turn(client: TestClient) -> None:
    # Held one bar, then closed (the time stop); flat, then long again: one order a close (early
    # in the month: later its trade cap of 10 refuses the entries, and the order is a buy).
    up = synthetic(client, "up", "uptrend", 1)
    _model(client, "Position — v1", ALWAYS | {"exits": {"time_stop_bars": 1}}, [up])
    days = [_board(client, as_of=day)["tickets"][0] for day in ("1984-06-26", "1984-06-27")]
    by_action = {t["action"]: t for t in days}
    assert set(by_action) == {"close", "buy"}
    close, buy = by_action["close"], by_action["buy"]
    assert (close["side"], close["reason"], close["exits"], close["size"]) == (
        0,
        "time",
        None,
        None,
    )
    assert close["held"] is not None
    assert close["order"]["kind"] == "market"
    assert close["expected_value"] == 100 * math.log(1 - COST)  # flat: its fill's cost only
    assert (buy["order"]["kind"], buy["order"]["time_in_force"], buy["held"]) == (
        "market",
        None,
        None,
    )
    assert buy["reference"] == buy["close"]  # a market order: sized at the last close
    assert math.isclose(buy["size"]["value"], 20_000, rel_tol=1e-12)


def test_a_models_name_saved_over_with_other_rules_is_no_model(client: TestClient) -> None:
    # The user saved their own rules under the newest model's name: its data is gone, so the
    # board reads the model before it (and asked for by name, it is not found).
    up = synthetic(client, "up", "uptrend", 1)
    _model(client, "Position — v1", ALWAYS, [up])
    store = cast(DocumentStore, cast(FastAPI, client.app).state.strategies)
    store.put("Position — v2", 0, {"schema_version": SCHEMA_VERSION, "strategy": ALWAYS})
    board = _board(client)
    assert (board["model"], [m["name"] for m in board["models"]]) == (
        "Position — v1",
        ["Position — v1"],
    )
    r = client.get(f"{URL}/position", params={"model": "Position — v2"})
    assert (r.status_code, r.json()["code"]) == (404, "strategy_not_found")
