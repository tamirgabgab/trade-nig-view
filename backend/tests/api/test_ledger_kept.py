"""DH2 (ADR 0292): every screen of the portfolio says after a change what it would say had nothing
been kept, whatever changed; and asked again with nothing changed it computes nothing."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any, cast

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import ledger_performance
from app.data.cache.bar_cache import BarCache
from app.ledger import performance as perf
from app.ledger import tail
from tests.api import rich_ledger
from tests.api.rich_ledger import add, ok, put, rich_client, tax_settings, write_ledger

__all__ = ["rich_client"]

SCREENS: tuple[tuple[str, dict[str, Any]], ...] = (
    ("overview", {}),
    ("performance", {}),
    ("performance", {"currency": "USD"}),
    ("risk", {}),
    ("allocation", {}),
    ("income", {}),
    ("decisions", {"index": "SPY"}),
    ("costs", {}),
    ("rules", {}),
    ("day", {"day": "2026-11-20"}),
    ("stress", {}),
    ("var", {"past": "recent"}),
)


def screens(client: TestClient) -> list[Any]:
    return [ok(client, path, **params) for path, params in SCREENS]


def forget() -> None:
    perf._KEPT.clear()  # pyright: ignore[reportPrivateUsage]
    tail._KEPT.clear()  # pyright: ignore[reportPrivateUsage]


Change = Callable[[TestClient, dict[str, int], pytest.MonkeyPatch], None]


def _bars(client: TestClient, ids: dict[str, int], patch: pytest.MonkeyPatch) -> None:
    """The last close of a holding's bars as another refresh left it, at the same moment."""
    app = cast("FastAPI", client.app)
    cache = cast("BarCache", app.state.bar_service._cache)
    frame, c = cache.read("AAPL", "1D"), cache.coverage("AAPL", "1D")
    assert c is not None
    close = frame.close.copy()
    close[-1] *= 1.05
    cache.store(
        "AAPL",
        "1D",
        replace(frame, close=close, adj_close=close),
        covered_start_ts=c.start_ts,
        covered_end_ts=c.end_ts,
        fetched_at=c.fetched_at,
        source=c.source,
    )


def _rate(client: TestClient, ids: dict[str, int], patch: pytest.MonkeyPatch) -> None:
    real = ledger_performance.official_usd_ils

    def moved(macro: Any) -> Any:
        fx = real(macro)
        values = np.asarray(fx.values).copy()
        values[-400:] *= 1.02  # the series goes on after the day the test stands on
        return replace(fx, values=values)

    patch.setattr(ledger_performance, "official_usd_ils", moved)


def _delete(client: TestClient, ids: dict[str, int], patch: pytest.MonkeyPatch) -> None:
    rows = client.get("/api/ledger/transactions").json()
    fee = next(t["id"] for t in rows if t["kind"] == "fee")
    assert client.delete(f"/api/ledger/transactions/{fee}").status_code == 204


BASKET = {"members": [{"symbol": "SPY", "weight": 100}]}
USD: dict[str, Any] = {"currency": "USD"}
CHANGES: dict[str, Change] = {
    "a buy": lambda c, ids, _: add(
        c, ids["Bank"], "2026-11-20", "buy", symbol="AAPL", units=9, price=27, **USD
    ),
    "a deleted fee": _delete,
    "a split": lambda c, ids, _: add(
        c, ids["Bank"], "2026-11-20", "split", symbol="AAPL", ratio=2, **USD
    ),
    "a typed price": lambda c, _ids, _: put(c, "prices/PRIV", {"day": "2026-11-20", "price": 170}),
    "a balance": lambda c, ids, _: add(c, ids["Pension"], "2026-11-20", "balance", amount=300_000),
    "a basket": lambda c, ids, _: put(c, f"baskets/{ids['Pension']}", BASKET),
    "new bars": _bars,
    "a new rate": _rate,
    "a new day": lambda _c, _ids, patch: patch.setattr(rich_ledger, "DAY", date(2026, 11, 25)),
    "a setting": lambda c, _ids, _: tax_settings(c, var_level_pct=90),
}


def test_after_each_change_every_screen_says_what_a_fresh_one_would(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = write_ledger(rich_client)
    before = screens(rich_client)
    for name, change in CHANGES.items():
        change(rich_client, ids, monkeypatch)
        after = screens(rich_client)
        assert after != before, f"{name} reached no screen"
        forget()
        assert screens(rich_client) == after, name
        before = after


def test_nothing_is_computed_again_when_nothing_changed(
    rich_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_ledger(rich_client)
    screens(rich_client)
    first = screens(rich_client)

    def again(*_: object, **__: object) -> None:
        raise AssertionError("computed again")

    monkeypatch.setattr(tail, "_walk", again)
    monkeypatch.setattr(perf, "_frozen", again)  # a holding, on a day it changed
    monkeypatch.setattr(perf, "_basket_return", again)  # a fund, on every day
    assert screens(rich_client) == first
