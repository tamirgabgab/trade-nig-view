"""QB1 (ADR 0142) through the API on the e2e universe (XLK over AAPL, NVDA and MSFT; XLF over
JPM; SPY the market; TEVA.TA in Tel Aviv): ``/sectors/residuals``, the ``residual_mr``
indicator on the chart, DT11's sixth source, and a paper account refusing the short side."""

from __future__ import annotations

import csv
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.analysis import beta
from app.api.agents import _shorts_on_residual  # pyright: ignore[reportPrivateUsage]
from app.api.odds import closed_days
from app.api.sectors import TAIL, cumulative_residual
from app.backtest.families import FAMILIES, Side, variant
from app.backtest.strategy import RulesStrategy
from app.indicators.registry import bar_keys
from app.models.bars import Interval
from tests.api.conftest import E2E_DATA
from tests.api.test_odds import run as odds


def series(stem: str) -> tuple[np.ndarray, np.ndarray]:
    """(day numbers, adjusted closes) of an e2e CSV."""
    with (E2E_DATA / "daily" / f"{stem}.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    days = np.array([np.datetime64(r["date"], "D").astype(np.int64) for r in rows])
    return days, np.array([float(r["adj_close"]) for r in rows])


def fit_of(
    stem: str,
    etf: str,
    window: int = 60,
    tail: int | None = None,
    band: tuple[float, float] = beta.HALF_LIFE,
) -> beta.Fit:
    cut = slice(-tail if tail else None, None)  # each one's own last ``tail`` days, as read
    (days, close), (md, mc), (sd, sc) = (
        (d[cut], c[cut]) for d, c in (series(stem), series("SPY"), series(etf))
    )
    return beta.fit_closes(close, beta.align(days, md, mc), beta.align(days, sd, sc), window, band)


def _num(x: float) -> float | None:
    return None if np.isnan(x) else float(x)


def test_every_us_stock_against_spy_and_its_sector_etf(e2e_client: TestClient) -> None:
    body = e2e_client.get("/api/sectors/residuals").json()
    assert (body["market"], body["window"]) == ("SPY", 60)
    assert (body["min_half_life"], body["max_half_life"]) == (2.0, 30.0)
    assert [(r["symbol"], r["benchmark"]) for r in body["rows"]] == [
        ("AAPL", "XLK"),
        ("NVDA", "XLK"),
        ("MSFT", "XLK"),
        ("JPM", "XLF"),
    ]  # not TEVA.TA: in shekels, against an index
    assert body["survivorship"] is True
    assert body["series"] is None
    for row in body["rows"]:
        fit = fit_of(row["symbol"], row["benchmark"])
        assert row["beta_market"] == pytest.approx(fit.beta_m[-1], rel=1e-9)
        assert row["beta_sector"] == pytest.approx(fit.beta_s[-1], rel=1e-9)
        assert row["r2"] == pytest.approx(fit.r2[-1], rel=1e-9)
        assert row["resid_vol"] == pytest.approx(fit.resid_vol[-1] * np.sqrt(252), rel=1e-9)
        assert row["s"] == pytest.approx(_num(fit.s[-1]), rel=1e-9)
        assert row["half_life"] == pytest.approx(_num(fit.half_life[-1]), rel=1e-9)
        assert row["last"] == "2026-11-20"


def test_one_stocks_s_score_and_cumulative_residual(e2e_client: TestClient) -> None:
    body = e2e_client.get(
        "/api/sectors/residuals",
        params={"symbol": "NVDA", "window": 40, "min_half_life": 1, "max_half_life": 60},
    ).json()
    fit = fit_of("NVDA", "XLK", 40, TAIL, (1, 60))  # the view reads the last 1,200 days
    first = int(np.flatnonzero(np.isfinite(fit.resid))[0])
    s = fit.s[first:]
    got = body["series"]
    assert (got["symbol"], got["benchmark"]) == ("NVDA", "XLK")
    assert len(got["time"]) == len(got["s"]) == len(got["cumulative"]) == len(s)
    np.testing.assert_allclose(
        np.array(got["s"], dtype=float), s, rtol=1e-9, atol=1e-12, equal_nan=True
    )
    want = np.expm1(np.cumsum(np.nan_to_num(fit.resid[first:])))
    np.testing.assert_allclose(np.array(got["cumulative"], dtype=float), want, rtol=1e-9)
    assert np.isfinite(np.array(got["s"], dtype=float)).any()


@pytest.mark.parametrize(
    ("params", "code"),
    [
        ({"symbol": "SPY"}, "invalid_pair"),  # the market, not a stock of a sector
        ({"symbol": "TEVA.TA"}, "invalid_pair"),
        ({"min_half_life": 40, "max_half_life": 10}, "invalid_params"),
    ],
)
def test_what_has_no_residual_is_refused(
    e2e_client: TestClient, params: dict[str, Any], code: str
) -> None:
    response = e2e_client.get("/api/sectors/residuals", params=params)
    assert response.status_code == 422
    assert response.json()["code"] == code


def test_the_chart_indicator_reads_spy_and_the_sector_etf(e2e_client: TestClient) -> None:
    body = e2e_client.post(
        "/api/indicators/compute", json={"symbol": "NVDA", "id": "residual_mr"}
    ).json()
    assert body["params"]["benchmark"] == "auto"  # as asked; computed against XLK
    values = np.array([np.nan if v is None else v for v in body["outputs"]["s"]])
    assert np.isfinite(values).sum() > 100
    start = int(np.datetime64(body["time"][-300], "s").astype(np.int64))
    window = e2e_client.post(
        "/api/indicators/compute", json={"symbol": "NVDA", "id": "residual_mr", "start": start}
    ).json()
    tail = np.array([np.nan if v is None else v for v in window["outputs"]["s"]])
    np.testing.assert_allclose(tail, values[-300:], rtol=1e-9, equal_nan=True)


@pytest.mark.parametrize("symbol", ["SPY", "TEVA.TA"])
def test_on_anything_but_a_us_stock_the_line_is_empty(e2e_client: TestClient, symbol: str) -> None:
    body = e2e_client.post(
        "/api/indicators/compute", json={"symbol": symbol, "id": "residual_mr"}
    ).json()
    assert all(v is None for v in body["outputs"]["s"])


def jpm(client: TestClient, **body: Any) -> Any:
    """DT11 on JPM, whose history is as long as SPY's and XLF's (the s-score is known on most
    of its bars; AAPL's starts in 2001, the ETFs' in 2021)."""
    days, close = series("JPM")
    time = int(days[-1]) * 86_400
    plan = {"time": time, "entry": close[-1], "target": close[-1] * 1.05}
    return odds(client, symbol="JPM", adjusted=True, stop=close[-1] * 0.975, **plan, **body)


def test_the_s_score_is_dt11s_sixth_source(e2e_client: TestClient) -> None:
    by_id = {s["id"]: s for s in jpm(e2e_client, setup=None)["sources"]}
    assert list(by_id)[-1] == "residual"
    assert by_id["residual"]["name"] == "Residual s-score (QB1)"
    assert by_id["residual"]["status"] in ("kept", "zero")  # a random walk: no help expected
    assert by_id["residual"]["n"] > 500  # scored alone out of sample
    # AAPL's s-score starts in 2021 (its ETFs' first bars): known on under 30% of its rows.
    aapl = {s["id"]: s for s in odds(e2e_client)["sources"]}["residual"]
    assert aapl["status"] == "left_out"
    assert aapl["why"].startswith("known on under 30%")
    spy = {s["id"]: s for s in odds(e2e_client, symbol="SPY", setup=None)["sources"]}
    assert spy["residual"]["status"] == "left_out"
    assert spy["residual"]["why"] == "a US stock with a sector ETF only"


def test_the_quant_settings_reach_the_source(e2e_client: TestClient) -> None:
    narrow = jpm(e2e_client, setup=None, quant={"min_half_life": 20, "max_half_life": 30})
    wide = jpm(e2e_client, setup=None, quant={"min_half_life": 1, "max_half_life": 200})
    n = [{s["id"]: s for s in b["sources"]}["residual"]["n"] for b in (narrow, wide)]
    assert n[0] < n[1]
    bad = e2e_client.post("/api/odds", json={"quant": {"min_half_life": 30, "max_half_life": 2}})
    assert bad.status_code == 422


def _save(client: TestClient, name: str, side: Side) -> None:
    family = next(f for f in FAMILIES if f.id == "residual_reversion")
    strategy = variant(family.strategy, side).model_dump(mode="json")
    r = client.put(f"/api/strategies/{name}", json={"revision": 0, "strategy": strategy})
    assert r.status_code == 200, r.text


def test_a_paper_account_takes_the_long_side_only(e2e_client: TestClient) -> None:
    """The user's decision (QB1): the s-score's short side is for backtests only."""
    _save(e2e_client, "resid-both", "both")
    _save(e2e_client, "resid-long", "long")
    definition = {
        "profile": "position",
        "strategies": [{"strategy": "resid-both", "symbols": ["AAPL"]}],
        "start": "2026-10-01",
        "mode": "replay",
        "end": "2026-11-20",
    }
    refused = e2e_client.post("/api/agents", json={"name": "a", "definition": definition})
    assert refused.status_code == 422
    assert "for backtests only" in refused.json()["detail"]
    definition["strategies"] = [{"strategy": "resid-long", "symbols": ["AAPL"]}]
    ok = e2e_client.post("/api/agents", json={"name": "a", "definition": definition})
    assert ok.status_code == 200, ok.text


def test_a_reversed_half_life_band_is_refused_not_blank(e2e_client: TestClient) -> None:
    params = {"min_half_life": 40, "max_half_life": 10}
    r = e2e_client.post(
        "/api/indicators/compute", json={"symbol": "NVDA", "id": "residual_mr", "params": params}
    )
    assert r.status_code == 422
    assert "must not be above" in r.json()["detail"]


def test_the_learn_lab_reads_the_market_and_the_etf(e2e_client: TestClient) -> None:
    body = e2e_client.post(
        "/api/learn/lab",
        json={"source": {"kind": "symbol", "symbol": "JPM", "bars": 600},
              "indicators": [{"id": "residual_mr"}]},
    ).json()  # fmt: skip
    s = body["indicators"][0]["outputs"]["s"]
    assert any(v is not None for v in s)


def test_the_luck_check_says_why_it_cannot_shuffle_the_s_score(e2e_client: TestClient) -> None:
    family = next(f for f in FAMILIES if f.id == "residual_reversion")
    strategy = variant(family.strategy, "long").model_dump(mode="json")
    r = e2e_client.post("/api/research/run", json={"symbol": "JPM", "strategy": strategy})
    assert r.status_code == 200, r.text
    assert r.json()["luck"] is None
    assert r.json()["luck_note"] == (
        "No luck check for the s-score: the copies shuffle one symbol's days."
    )


def test_only_a_short_entry_on_the_s_score_is_refused() -> None:
    family = next(f for f in FAMILIES if f.id == "residual_reversion")
    long, both = (variant(family.strategy, side) for side in ("long", "both"))
    assert isinstance(long, RulesStrategy)
    assert isinstance(both, RulesStrategy)
    assert not _shorts_on_residual(long)
    assert _shorts_on_residual(both)
    # A short on another rule, the s-score a long filter only: allowed.
    other = both.model_copy(
        update={
            "short": both.short.model_copy(
                update={"entry": [[c.model_copy(update={"left": c.right}) for c in g]
                                  for g in both.short.entry]}
            )
        }
    )  # fmt: skip
    assert not _shorts_on_residual(other)


def test_a_short_gated_by_the_s_score_in_a_filter_is_refused() -> None:
    """QB9's review: filters gate both sides, so an s-score filter behind a trivial short entry
    still shorts on the s-score; so does a short's order based on it."""
    family = next(f for f in FAMILIES if f.id == "residual_reversion")
    both = variant(family.strategy, "both")
    assert isinstance(both, RulesStrategy)
    doc = both.model_dump(mode="json")
    doc["filters"] = [[doc["short"]["entry"][0][0]]]
    doc["short"]["entry"] = [[{"left": {"price": "close"}, "op": "gt", "right": {"value": 0}}]]
    doc["long"] = {"entry": [], "exit": []}
    gated = RulesStrategy.model_validate(doc)
    assert _shorts_on_residual(gated)
    # The same filter with no short side at all: a long-only strategy, allowed.
    doc["short"] = {"entry": [], "exit": []}
    doc["long"] = both.model_dump(mode="json")["long"]
    assert not _shorts_on_residual(RulesStrategy.model_validate(doc))


def test_a_day_without_a_residual_is_a_gap_the_sum_carries_on_after() -> None:
    """QB-D12: no flat line at the gap; the next day starts from the last value."""
    got = cumulative_residual(np.array([0.01, np.nan, np.nan, 0.02]))
    assert np.isnan(got[1:3]).all()
    np.testing.assert_allclose(got[[0, 3]], np.expm1([0.01, 0.03]), rtol=1e-12)


def test_a_crypto_reads_spy_on_its_trading_days_from_any_start(e2e_client: TestClient) -> None:
    """QB-D11: BTC-USD's beta against SPY on the days both have (it had none on its own days,
    each window holding a weekend), the same from a later start as on the whole history."""
    ask = {"symbol": "BTC-USD", "id": "beta_vs", "params": {"benchmark": "SPY"}}
    body = e2e_client.post("/api/indicators/compute", json=ask).json()
    values = np.array([np.nan if v is None else v for v in body["outputs"]["beta"]])
    weekend = np.array([np.datetime64(t).astype(object).weekday() >= 5 for t in body["time"]])
    assert np.isfinite(values).sum() > 400
    assert np.isnan(values[weekend]).all()
    start = int(np.datetime64(body["time"][-100], "s").astype(np.int64))
    window = e2e_client.post("/api/indicators/compute", json={**ask, "start": start}).json()
    tail = np.array([np.nan if v is None else v for v in window["outputs"]["beta"]])
    np.testing.assert_allclose(tail, values[-100:], rtol=1e-9, equal_nan=True)


def test_an_intraday_plan_reads_the_s_score_of_the_last_closed_day(e2e_client: TestClient) -> None:
    """QB-D13: on 1h bars the source is the daily s-score (SPY and XLK have no 1h bars here),
    each hour reading the day closed before its session's."""
    time = int(np.datetime64("2026-11-20T20:30:00", "s").astype(np.int64))
    body = odds(e2e_client, interval="1h", time=time, entry=23.88, target=25.0, stop=23.3, h=7)
    residual = {s["id"]: s for s in body["sources"]}["residual"]
    assert residual["why"] == "Not enough yet (0 of 50 events)"  # computed: two months of hours


def test_closed_days_read_the_day_up_to_or_before_each_row() -> None:
    days, s = np.array([10, 11, 13]), np.array([1.0, 2.0, 3.0])
    rows = np.array([9, 10, 11, 12, 13, 14])
    same = closed_days(days, s, rows, before=False)
    np.testing.assert_array_equal(same, [np.nan, 1, 2, 2, 3, 3])
    np.testing.assert_array_equal(
        closed_days(days, s, rows, before=True), [np.nan, np.nan, 1, 2, 2, 3]
    )


def test_a_weekly_row_reads_its_weeks_last_closed_day() -> None:
    """QB10's review: a weekly bar (timed at its first day) reads Friday's s-score, not Monday's."""
    monday = 19_730  # 2024-01-08
    day = np.arange(monday, monday + 12)  # two weeks of days (weekends in: the keys are weeks)
    s = np.arange(12, dtype=np.float64)
    week = np.array([monday, monday + 7]) * 86_400
    keys = bar_keys(day * 86_400, Interval.W1)
    got = closed_days(keys, s, bar_keys(week, Interval.W1), before=False)
    np.testing.assert_array_equal(got, [6, 11])
