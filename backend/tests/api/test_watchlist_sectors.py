"""``/api/watchlist/run`` split by sector (E4, ADR 0069): the split adds up to the whole run, a
sector's own portfolio is the watchlist run of its stocks, and a symbol's result does not change
with the sector it is grouped in."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api import watchlist_runs
from app.api.sectors import NO_SECTOR
from tests.api.conftest import E2E_DATA
from tests.api.test_sectors import app_with
from tests.api.test_strategies import SMA_CROSS

ALL = ["AAPL", "NVDA", "MSFT", "XLK", "JPM", "XLF", "SPY", "TEVA.TA", "TA35.TA"]
CAPITAL = 100_000  # the default


def _run(api: TestClient, symbols: list[str], **body: Any) -> Any:
    r = api.post("/api/watchlist/run", json={"strategy": SMA_CROSS, "symbols": symbols} | body)
    assert r.status_code == 200, r.text
    return r.json()


def _sector(body: Any, name: str) -> Any:
    return next(s for s in body["sectors"] if s["sector"] == name)


def test_the_split_adds_up_to_the_whole_run(api: TestClient) -> None:
    body = _run(api, ALL)
    assert [s["sector"] for s in body["sectors"]] == [
        "Information Technology",
        "Financials",
        "Tel Aviv 35",
        NO_SECTOR,
    ]
    # Every symbol that ran is in one sector, once; one run a symbol (its trial counted once).
    assert sorted(x for s in body["sectors"] for x in s["symbols"]) == sorted(ALL)
    assert {r["trials"] for r in body["symbols"]} == {1}
    for k, whole in enumerate(body["portfolios"]):
        parts = [s["attribution"][k] for s in body["sectors"]]
        assert sum(p["share"] for p in parts) * CAPITAL == pytest.approx(
            whole["equity"][-1] - CAPITAL, rel=1e-9, abs=1e-6
        )
        assert sum(p["share"] for p in parts) == pytest.approx(
            whole["strategy"]["total_return"], rel=1e-9, abs=1e-12
        )
        assert sum(p["allocations"] for p in parts) == whole["strategy"]["trades"]
        assert sum(p["skipped"] for p in parts) == whole["skipped"]
        assert any(p["share"] != 0 for p in parts)


def test_a_sector_s_own_portfolio_is_the_run_of_its_stocks_against_its_etf(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(watchlist_runs, "MAX_POINTS", 10**9)  # whole curves, to compare them
    body = _run(api, ALL)
    tech = _sector(body, "Information Technology")
    assert (tech["symbols"], tech["benchmark"]) == (["AAPL", "NVDA", "MSFT", "XLK"], "XLK")
    alone = _run(api, ["AAPL", "NVDA", "MSFT"])
    etf = api.post("/api/backtest", json={"symbol": "XLK", "strategy": SMA_CROSS}).json()
    for own, same in zip(tech["portfolios"], alone["portfolios"], strict=True):
        assert own["strategy"] == same["strategy"]  # the ETF is not in it
        assert (own["time"], own["equity"]) == (same["time"], same["equity"])
        assert own["skipped"] == same["skipped"]
        # Against buy-and-hold of the ETF, not of the three stocks; XLK's bars start years after
        # the stocks': cash until then.
        first = own["time"].index(etf["time"][0])
        assert first > 0
        assert own["time"][first:] == etf["time"]
        assert set(own["buy_and_hold_equity"][:first]) == {CAPITAL}
        np.testing.assert_allclose(
            own["buy_and_hold_equity"][first:], etf["buy_and_hold_equity"], rtol=1e-12
        )
        assert own["buy_and_hold"]["total_return"] == pytest.approx(
            etf["buy_and_hold"]["total_return"]
        )
        assert own["buy_and_hold"] != same["buy_and_hold"]
    # A Tel Aviv share belongs to Tel Aviv (against its index), not to its GICS sector.
    tel_aviv = _sector(body, "Tel Aviv 35")
    assert (tel_aviv["symbols"], tel_aviv["benchmark"]) == (["TEVA.TA", "TA35.TA"], "TA35.TA")
    # A benchmark whose bars start with the portfolio's: its own buy-and-hold, cash before.
    banks = _sector(body, "Financials")
    xlf = api.post("/api/backtest", json={"symbol": "XLF", "strategy": SMA_CROSS}).json()
    assert banks["portfolios"][0]["time"] == xlf["time"]
    np.testing.assert_allclose(
        banks["portfolios"][0]["buy_and_hold_equity"], xlf["buy_and_hold_equity"], rtol=1e-12
    )
    # No sector: its symbols against themselves held in equal weight, as the whole run is.
    rest = _sector(body, NO_SECTOR)
    spy = _run(api, ["SPY"])
    assert (rest["symbols"], rest["benchmark"]) == (["SPY"], None)
    assert [p["buy_and_hold"] for p in rest["portfolios"]] == [
        p["buy_and_hold"] for p in spy["portfolios"]
    ]


def test_a_sector_without_its_etf_or_with_nothing_else(api: TestClient) -> None:
    body = _run(api, ["JPM", "XLK"])
    banks, tech = _sector(body, "Financials"), _sector(body, "Information Technology")
    # The ETF did not run: against the sector's stocks held in equal weight.
    alone = _run(api, ["JPM"])
    assert banks["benchmark"] is None
    assert [p["buy_and_hold"] for p in banks["portfolios"]] == [
        p["buy_and_hold"] for p in alone["portfolios"]
    ]
    # Only the ETF ran: its part of the one portfolio, and no portfolio of its own.
    assert (tech["symbols"], tech["benchmark"], tech["portfolios"]) == (["XLK"], "XLK", [])
    assert tech["attribution"][0]["allocations"] > 0
    # A watchlist all in one sector: its portfolio is the watchlist's (not combined again).
    assert _sector(alone, "Financials")["portfolios"] == alone["portfolios"]


def test_a_symbol_s_result_does_not_change_with_its_sector(api: TestClient, tmp_path: Path) -> None:
    """NVDA moved to Financials and MSFT to no sector: every symbol's row and the watchlist's
    portfolios are the same to the last digit; only the split differs."""
    text = (E2E_DATA / "universe.toml").read_text(encoding="utf-8")
    head, nvda, rest = text.partition('symbol = "NVDA"')
    nvda_block, msft, tail = rest.partition('symbol = "MSFT"')
    moved = (
        head
        + nvda
        + nvda_block.replace('sector = "Information Technology"', 'sector = "Financials"', 1)
        + msft
        + tail.replace('sector = "Information Technology"\n', "", 1)
    )
    assert moved != text
    before = _run(api, ALL)
    with app_with(tmp_path / "moved", "", rate=False, base=moved) as other:
        after = _run(other, ALL)
    assert after["symbols"] == before["symbols"]
    assert after["portfolios"] == before["portfolios"]
    assert _sector(after, "Financials")["symbols"] == ["NVDA", "JPM", "XLF"]
    assert _sector(after, NO_SECTOR)["symbols"] == ["MSFT", "SPY"]
    assert _sector(after, "Information Technology")["symbols"] == ["AAPL", "XLK"]
    assert after["sectors"] != before["sectors"]


def test_a_benchmark_older_than_its_stocks_starts_with_the_portfolio(
    api: TestClient, tmp_path: Path
) -> None:
    """NVDA (3,000 bars) as the ETF of Financials over JPM and XLF (1,500): it is bought on the
    portfolio's first bar at the run's costs, not on its own first bar years before."""
    text = (E2E_DATA / "universe.toml").read_text(encoding="utf-8")
    head, nvda, rest = text.partition('symbol = "NVDA"')
    block, msft, tail = rest.partition('symbol = "MSFT"')
    block = block.replace('sector = "Information Technology"', 'sector = "Financials"', 1)
    block = block.replace('type = "stock"', 'type = "etf"', 1)
    with app_with(tmp_path / "older", "", rate=False, base=head + nvda + block + msft + tail) as a:
        body = _run(a, ["JPM", "XLF", "NVDA"])
        banks = _sector(body, "Financials")
        own = banks["portfolios"][0]
        whole = a.post("/api/backtest", json={"symbol": "NVDA", "strategy": SMA_CROSS}).json()
        etf = a.post(
            "/api/backtest",
            json={"symbol": "NVDA", "strategy": SMA_CROSS, "start": own["time"][0]},
        ).json()
    assert (banks["symbols"], banks["benchmark"]) == (["JPM", "XLF", "NVDA"], "NVDA")
    assert whole["time"].index(own["time"][0]) > 1000
    assert etf["time"] == own["time"]
    assert own["buy_and_hold_equity"] == etf["buy_and_hold_equity"]
    assert own["buy_and_hold"]["total_return"] == pytest.approx(etf["buy_and_hold"]["total_return"])
    assert own["buy_and_hold_equity"][0] < CAPITAL * 1.2  # not years of gains already


def test_long_curves_are_thinned_and_keep_their_peaks_and_troughs(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def deepest(curve: list[float]) -> float:
        values = np.array(curve)
        return float((values / np.maximum.accumulate(values) - 1).min())

    full = _sector(_run(api, ALL), "Financials")["portfolios"][0]
    monkeypatch.setattr(watchlist_runs, "MAX_POINTS", 100)
    thin = _sector(_run(api, ALL), "Financials")["portfolios"][0]
    assert len(thin["time"]) <= 102 < len(full["time"])
    assert len(thin["equity"]) == len(thin["buy_and_hold_equity"]) == len(thin["time"])
    assert (thin["time"][0], thin["time"][-1]) == (full["time"][0], full["time"][-1])
    assert thin["strategy"] == full["strategy"]  # the numbers read every bar
    for curve in ("equity", "buy_and_hold_equity"):  # and the chart draws the same extremes
        assert (thin[curve][-1], max(thin[curve]), min(thin[curve])) == (
            full[curve][-1],
            max(full[curve]),
            min(full[curve]),
        )
        assert deepest(thin[curve]) == deepest(full[curve])
    # The watchlist's own portfolios are never thinned.
    assert len(_run(api, ["JPM"])["portfolios"][0]["time"]) == len(full["time"])
