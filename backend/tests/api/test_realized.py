"""The realized volatility through the API (E6): the Volatility tab's cone, VaR and ES, the trade
plan and a backtest's volatility sizing, on a universe of this file's own (synthetic 5m bars on
the NYSE calendar); and what each answers when the estimator cannot be computed."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.analysis import realized
from app.api.realized import RealizedSizing, realized_variance, unit_volatility
from app.data.bar_service import BarService
from app.data.providers.fixtures import write_fixture, write_intraday_fixture
from app.data.trading_calendar import nyse_hours
from app.main import create_app
from app.models.bars import BarFrame, Interval, ts_to_iso_dates
from tests.api.test_strategies import SMA_CROSS
from tests.conftest import IsolatedSettings
from tests.golden.realized_models import daily_from, five_minute_bars

CALENDAR = nyse_hours()
FIRST = int(np.searchsorted(CALENDAR[0], 18_995))  # 2022-01-03
SESSIONS = 700

#: symbol -> (exchange, sessions of 5m bars, 5m bars cut from the end)
#: LIVE's last session is still trading; NEW was listed two months ago; HOLE lacks the 5m bars
#: of one session, four sessions before its last.
SYMBOLS: dict[str, tuple[str, int, int]] = {
    "AAPL": ("NASDAQ", SESSIONS, 0),
    "LIVE": ("NYSE", 320, 40),
    "NEW": ("NYSE", 40, 0),
    "HOLE": ("NYSE", 320, 0),
    "COLD": ("NYSE", 60, 0),
    "MSFT": ("NASDAQ", 0, 0),
    "TEVA.TA": ("TASE", SESSIONS, 0),
}


def _entry(symbol: str, exchange: str) -> str:
    tase = 'currency = "ILS"\ntimezone = "Asia/Jerusalem"\n' if exchange == "TASE" else ""
    return (
        f'[[symbols]]\nsymbol = "{symbol}"\ndisplay = "{symbol}"\nname = "{symbol}"\n'
        f'type = "stock"\ngroup = "Stocks"\nexchange = "{exchange}"\n{tase}\n'
    )


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    root: Path = tmp_path_factory.mktemp("realized")
    whole = five_minute_bars(CALENDAR, FIRST, SESSIONS, 11)
    for seed, (symbol, (_, count, cut)) in enumerate(SYMBOLS.items()):
        five = five_minute_bars(CALENDAR, FIRST, count or SESSIONS, 11 + seed)
        write_fixture(root / "daily" / f"{symbol}.csv", daily_from(five))
        if count:
            kept = five.take(slice(0, len(five) - cut))
            if symbol == "HOLE":
                assert kept.session is not None
                kept = kept.take(kept.session != np.unique(kept.session)[-4])
            write_intraday_fixture(root / "5m" / f"{symbol}.csv", kept)
    assert len(whole) > 50_000
    universe = root / "universe.toml"
    universe.write_text("".join(_entry(s, e) for s, (e, _, _) in SYMBOLS.items()), encoding="utf-8")
    settings = IsolatedSettings(
        offline=True,
        chartlab_data_dir=root / "data",
        universe_file=universe,
        fixtures_dir=root,
    )
    with TestClient(create_app(settings)) as c:
        yield c


def _service(client: TestClient) -> BarService:
    return client.app.state.bar_service  # type: ignore[attr-defined, no-any-return]


def _daily(client: TestClient, symbol: str) -> tuple[BarFrame, np.ndarray]:
    """The daily bars the API reads and their realized variance, by the functions themselves."""
    service = _service(client)
    result = service.get_bars(symbol, Interval.D1, limit=1_000_000_000)
    rv = realized_variance(service, result.symbol, result.frame, Interval.D1, True)
    return result.frame, rv


def get(client: TestClient, path: str, status: int = 200, **params: Any) -> Any:
    response = client.get(f"/api/{path}", params=params)
    assert response.status_code == status, response.text
    return response.json()


# --- the Volatility tab -------------------------------------------------------------------------


def test_the_cone_of_the_realized_variance(client: TestClient) -> None:
    body = get(client, "volatility", symbol="AAPL", estimator="realized_5m")
    frame, rv = _daily(client, "AAPL")
    assert body["estimator"] == "realized_5m"
    assert body["last_time"] == ts_to_iso_dates(frame.time[-1:])[0]
    cone = realized.cone(frame, rv)
    assert cone is not None
    assert [h["label"] for h in body["horizons"]] == [h.label for h in cone.horizons]
    for got, want in zip(body["horizons"], cone.horizons, strict=True):
        assert got["current"] == want.current
        assert (got["forecast"] is None) == (want.forecast is None)
    week = body["horizons"][0]
    assert week["forecast"]["low"] < week["forecast"]["median"] < week["forecast"]["high"]
    assert week["forecast"]["qlike"] < week["forecast"]["qlike_naive"]
    # 700 sessions: a month ahead has too few walk-forward forecasts to be scored (a fit needs
    # 30 months of outcomes), a week ahead has them.
    assert "har_rv" not in {s["estimator"] for s in body["scores"]}
    week_scores = get(client, "volatility", symbol="AAPL", estimator="realized_5m", horizon="week")
    scores = {s["estimator"]: s for s in week_scores["scores"]}
    assert {"realized_5m", "har_rv", "yang_zhang", "close"} <= set(scores)
    assert scores["har_rv"]["qlike"] < scores["realized_5m"]["qlike"]
    assert scores["har_rv"]["label"] == "HAR-RV forecast"
    assert scores["realized_5m"]["label"] == "Realised (5m)"
    assert body["realized"] is False  # the flag of the 1h row, which this table does not have


def test_the_default_estimator_does_not_read_the_5m_bars(client: TestClient) -> None:
    body = get(client, "volatility", symbol="AAPL")
    assert body["estimator"] == "yang_zhang"
    assert not {"realized_5m", "har_rv"} & {s["estimator"] for s in body["scores"]}


def test_a_session_still_trading_gives_the_cone_of_the_session_before(client: TestClient) -> None:
    body = get(client, "volatility", symbol="LIVE", estimator="realized_5m")
    frame, rv = _daily(client, "LIVE")
    assert np.isnan(rv[-1])
    assert np.isfinite(rv[-2])
    assert body["last_time"] == ts_to_iso_dates(frame.time[-2:-1])[0]
    cone = realized.cone(frame.take(slice(0, -1)), rv[:-1])
    assert cone is not None
    assert body["horizons"][0]["current"] == cone.horizons[0].current


def test_the_replay_cursor_cuts_the_5m_bars_too(client: TestClient) -> None:
    frame, rv = _daily(client, "AAPL")
    k = 400
    origin = int(frame.time[k])
    body = get(client, "volatility", symbol="AAPL", estimator="realized_5m", origin=origin)
    cone = realized.cone(frame.take(slice(0, k + 1)), rv[: k + 1])
    assert cone is not None
    assert body["last_time"] == ts_to_iso_dates(frame.time[k : k + 1])[0]
    assert [h["current"] for h in body["horizons"]] == [h.current for h in cone.horizons]
    for got, want in zip(body["horizons"], cone.horizons, strict=True):
        median = None if got["forecast"] is None else got["forecast"]["median"]
        assert median == (want.forecast.median if want.forecast else None)


@pytest.mark.parametrize(
    ("params", "says"),
    [
        ({"symbol": "AAPL", "interval": "5m"}, "per daily bar"),
        ({"symbol": "AAPL", "interval": "1W"}, "per daily bar"),
        ({"symbol": "TEVA.TA"}, "US stock or ETF"),
        ({"symbol": "MSFT"}, "no 5m bars"),
    ],
)
@pytest.mark.parametrize("path", ["volatility", "risk"])
def test_no_number_when_the_estimator_cannot_be_computed(
    client: TestClient, path: str, params: dict[str, str], says: str
) -> None:
    choice = {"estimator": "realized_5m"} if path == "volatility" else {"volatility": "har_rv"}
    body = get(client, path, 422, **params, **choice)
    assert body["code"] == "realized_unavailable"
    assert says in body["detail"]
    # The default estimator still answers for the same symbol, where it can.
    if "interval" not in params:
        assert client.get(f"/api/{path}", params=params).status_code == 200


def test_a_short_history_gives_what_it_can_and_says_what_it_cannot(client: TestClient) -> None:
    # 40 sessions (39 with a night before them): a cone of weeks without a forecast; no month.
    body = get(client, "volatility", symbol="NEW", estimator="realized_5m")
    assert [(h["label"], h["forecast"]) for h in body["horizons"]] == [("week", None)]
    assert "har_rv" not in {s["estimator"] for s in body["scores"]}
    frame, _ = _daily(client, "NEW")
    few = int(frame.time[10])
    short = get(client, "volatility", 422, symbol="NEW", estimator="realized_5m", origin=few)
    assert short["code"] == "not_enough_history"
    assert "10 complete sessions of 5m bars are too few" in short["detail"]
    for source in ("realized_5m", "har_rv"):
        risk = get(client, "risk", 422, symbol="NEW", volatility=source)
        assert risk["code"] == "not_enough_history"
        assert "39 complete sessions of 5m bars are too few" in risk["detail"]
    assert "40 bars are too few" in get(client, "risk", 422, symbol="NEW")["detail"]


def test_a_missing_day_is_named_not_called_a_short_history(client: TestClient) -> None:
    """A session without its bars four days ago (and the day after it without a night): the
    monthly mean has no value for 22 sessions, and the message names the day, not "too few"."""
    frame, rv = _daily(client, "HOLE")
    np.testing.assert_array_equal(np.isnan(rv[-5:]), [False, True, True, False, False])
    day = ts_to_iso_dates(frame.time[-4:-3])[0]
    says = f"the 5m bars of {day} are missing or incomplete"
    risk = get(client, "risk", 422, symbol="HOLE", volatility="realized_5m")
    assert risk["code"] == "not_enough_history"
    assert says in risk["detail"]
    assert "too few" not in risk["detail"]
    # A week after the hole there is no week either: the cone has no row at all.
    cone = get(client, "volatility", 422, symbol="HOLE", estimator="realized_5m")
    assert says in cone["detail"]
    # Before the hole the same symbol answers.
    before = int(frame.time[-5])
    assert get(client, "risk", symbol="HOLE", volatility="realized_5m", origin=before)["sigma"] > 0
    body = _run(client, "HOLE", HAR_RV)
    assert body["volatility_note"] is None  # the run has forecasts on its earlier bars
    assert body["strategy"]["trades"] > 0


def test_the_learn_lab_knows_only_the_ohlc_estimators(client: TestClient) -> None:
    body = {"source": {"kind": "symbol", "symbol": "AAPL", "bars": 600}}
    r = client.post("/api/learn/volatility", json=body | {"estimator": "realized_5m"})
    assert r.status_code == 422


# --- VaR, ES and the trade plan -----------------------------------------------------------------


@pytest.mark.parametrize("source", ["realized_5m", "har_rv"])
def test_var_and_es_by_the_realized_volatility(client: TestClient, source: str) -> None:
    frame, rv = _daily(client, "AAPL")
    sigma = unit_volatility(rv, frame, source)  # type: ignore[arg-type]
    body = get(client, "risk", symbol="AAPL", volatility=source)
    assert body["sigma"] == sigma[-1]
    default = get(client, "risk", symbol="AAPL")
    assert default["sigma"] != body["sigma"]
    assert get(client, "risk", symbol="AAPL", volatility="yang_zhang") == default
    assert {e["horizon"] for e in body["estimates"]} == {"bar", "week", "month"}
    one = next(e for e in body["estimates"] if e["method"] == "fhs" and e["level"] == 0.99)
    assert 0 < one["var"] <= one["es"]


def test_the_realized_month_is_the_root_of_the_mean_of_the_last_month(client: TestClient) -> None:
    _frame, rv = _daily(client, "AAPL")
    body = get(client, "risk", symbol="AAPL", volatility="realized_5m")
    assert body["sigma"] == pytest.approx(float(np.sqrt(rv[-21:].mean())), rel=1e-12)
    # While the last session trades, the value known is the session before's.
    live, live_rv = _daily(client, "LIVE")
    body = get(client, "risk", symbol="LIVE", volatility="realized_5m")
    assert body["sigma"] == pytest.approx(float(np.sqrt(live_rv[-22:-1].mean())), rel=1e-12)
    assert body["last_close"] == live.close[-1]


def test_the_realized_month_reads_no_later_bar(client: TestClient) -> None:
    """Combined review of DT16 and DT17 (as DT-D13 for Yang-Zhang): the month is counted at each
    bar from the bar rate up to it, so a later bar moves no earlier sigma."""
    frame, rv = _daily(client, "AAPL")
    whole = unit_volatility(rv, frame, "realized_5m")
    for k in (22, 27, 32, 60, 300):  # a month of 22 bars at 22, 27 and 32, of 21 at the end
        cut = unit_volatility(rv[: k + 1], frame.take(slice(0, k + 1)), "realized_5m")
        np.testing.assert_array_equal(cut, whole[: k + 1])


def test_var_in_replay_reads_no_later_5m_bar(client: TestClient) -> None:
    frame, rv = _daily(client, "AAPL")
    k = 500
    body = get(client, "risk", symbol="AAPL", volatility="har_rv", origin=int(frame.time[k]))
    past = frame.take(slice(0, k + 1))
    assert body["sigma"] == unit_volatility(rv[: k + 1], past, "har_rv")[-1]


@pytest.mark.parametrize("source", ["realized_5m", "har_rv"])
def test_the_trade_plan_by_the_realized_volatility(client: TestClient, source: str) -> None:
    frame, rv = _daily(client, "AAPL")
    k = 600
    close = float(frame.close[k])
    plan: dict[str, Any] = {"symbol": "AAPL", "time": int(frame.time[k]), "entry": close,
                            "target": close * 1.04, "stop": close * 0.98, "h": 10}  # fmt: skip
    body = get(client, "trade-plan", **plan, volatility=source)
    past = frame.take(slice(0, k + 1))
    # Made at bar k from what was known then: the 5m bars after it are not read.
    assert body["sigma"] == unit_volatility(rv[: k + 1], past, source)[-1]  # type: ignore[arg-type]
    default = get(client, "trade-plan", **plan)
    assert default["sigma"] != body["sigma"]
    assert get(client, "trade-plan", **plan, volatility="yang_zhang") == default
    s = body["summary"]
    assert abs(s["p_target"] + s["p_stop"] + s["p_neither"] - 1) < 1e-9
    assert body["actual"] in {"target", "stop", "neither", "both"}


def test_a_trade_plan_without_the_estimator_has_no_number(client: TestClient) -> None:
    frame, _ = _daily(client, "AAPL")
    close = float(frame.close[-1])
    plan: dict[str, Any] = {"time": int(frame.time[-1]), "entry": close, "target": close * 1.04,
                            "stop": close * 0.98, "h": 10, "volatility": "realized_5m"}  # fmt: skip
    assert (
        get(client, "trade-plan", 422, symbol="TEVA.TA", **plan)["code"] == "realized_unavailable"
    )
    short = get(client, "trade-plan", 422, symbol="NEW", **plan)
    assert short["code"] == "not_enough_history"
    assert "39 complete sessions of 5m bars are too few" in short["detail"]


# --- a backtest's volatility sizing -------------------------------------------------------------


def _run(client: TestClient, symbol: str, sizing: dict[str, Any], **strategy: Any) -> Any:
    body = {"symbol": symbol, "strategy": SMA_CROSS | {"sizing": sizing} | strategy}
    response = client.post("/api/backtest", json=body)
    assert response.status_code == 200, response.text
    return response.json()


HAR_RV = {"kind": "volatility", "value": 15, "forecast": "har_rv"}


def test_a_sizing_by_the_har_rv_forecast(client: TestClient) -> None:
    body = _run(client, "AAPL", HAR_RV)
    assert body["volatility_note"] is None
    assert body["strategy"]["trades"] > 5
    # Before the first fit (150 pairs for a week ahead) there is no forecast: nothing opens.
    assert body["decisions"]["unsized"] > 0
    first = body["trades"][0]["entry_time"]
    frame, _ = _daily(client, "AAPL")
    assert first > ts_to_iso_dates(frame.time[150:151])[0]
    ohlc = _run(client, "AAPL", {"kind": "volatility", "value": 15})
    assert ohlc["volatility_note"] is None
    assert ohlc["equity"] != body["equity"]
    assert _run(client, "AAPL", {"kind": "volatility", "value": 15, "forecast": "har"}) == ohlc


@pytest.mark.parametrize(
    ("symbol", "says"),
    [
        ("TEVA.TA", "US stock or ETF"),
        ("MSFT", "no 5m bars"),
        ("NEW", "no HAR-RV forecast: 39 complete sessions of 5m bars are too few"),
    ],
)
def test_without_the_forecast_nothing_opens_and_the_run_says_why(
    client: TestClient, symbol: str, says: str
) -> None:
    body = _run(client, symbol, HAR_RV)
    assert body["strategy"]["trades"] == 0
    assert body["decisions"]["unsized"] > 0
    assert says in body["volatility_note"]
    assert body["equity"][-1] == 100_000  # nothing fell back to another forecast


def test_a_day_strategy_has_no_realized_forecast(client: TestClient) -> None:
    day = {"profile": "day", "indicators": [{"id": "sma", "params": {"length": 6}}]}
    body = _run(client, "AAPL", HAR_RV, **day)
    assert body["interval"] == "5m"
    assert body["strategy"]["trades"] == 0
    assert "per daily bar" in body["volatility_note"]


def test_a_watchlist_run_says_which_symbols_have_no_forecast(client: TestClient) -> None:
    strategy = SMA_CROSS | {"sizing": HAR_RV}
    r = client.post(
        "/api/watchlist/run", json={"strategy": strategy, "symbols": ["AAPL", "TEVA.TA"]}
    )
    assert r.status_code == 200, r.text
    rows = {row["symbol"]: row for row in r.json()["symbols"]}
    assert rows["AAPL"]["volatility_note"] is None
    assert rows["AAPL"]["strategy"]["trades"] > 0
    assert "US stock or ETF" in rows["TEVA.TA"]["volatility_note"]
    assert rows["TEVA.TA"]["strategy"]["trades"] == 0


def test_only_a_volatility_sizing_names_a_forecast(client: TestClient) -> None:
    strategy = SMA_CROSS | {"sizing": {"kind": "equity", "value": 50, "forecast": "har_rv"}}
    r = client.post("/api/backtest", json={"symbol": "AAPL", "strategy": strategy})
    assert r.status_code == 422
    assert "only a volatility sizing reads a forecast" in r.text


# --- the studies around a run -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "extra"),
    [
        ("evaluate/sweep", {"axes": [{"path": ["indicators", 0, "params", "length"],
                                      "min": 10, "max": 20, "step": 10}]}),
        ("evaluate/walk-forward", {}),
        ("evaluate/luck", {}),
        ("research/run", {}),
    ],
)  # fmt: skip
def test_a_study_of_a_symbol_without_the_forecast_is_refused_with_the_reason(
    client: TestClient, path: str, extra: dict[str, Any]
) -> None:
    strategy = SMA_CROSS | {"sizing": HAR_RV}
    r = client.post(f"/api/{path}", json={"symbol": "TEVA.TA", "strategy": strategy} | extra)
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "realized_unavailable"
    assert "US stock or ETF" in r.json()["detail"]
    # The same study with the default forecast runs.
    ohlc = SMA_CROSS | {"sizing": {"kind": "volatility", "value": 15}}
    ok = client.post(f"/api/{path}", json={"symbol": "TEVA.TA", "strategy": ohlc} | extra)
    # (700 days are too few for a walk-forward's windows: it gets as far as saying so.)
    assert ok.status_code == 200 or ok.json()["code"] == "too_few_bars", ok.text


def test_practice_by_a_size_without_the_forecast_is_refused(client: TestClient) -> None:
    frame = _service(client).get_bars("TEVA.TA", Interval.D1, limit=1_000_000_000).frame
    times = ts_to_iso_dates(frame.time)
    body = {"symbol": "TEVA.TA", "strategy": SMA_CROSS | {"sizing": HAR_RV}, "start": times[300],
            "cursor": times[400], "orders": [{"time": times[310], "action": "buy"}]}  # fmt: skip
    r = client.post("/api/practice/run", json=body)
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "realized_unavailable"


def test_a_research_reads_the_other_symbols_5m_bars_from_the_cache_only(
    client: TestClient,
) -> None:
    """The research's own symbol may download; its watchlist never does (the user, 2026-11-28):
    a symbol whose 5m bars are not in the cache has no forecast, although a provider has them."""
    for symbol in ("LIVE", "COLD", "TEVA.TA"):  # their daily bars are cached; LIVE's 5m too
        get(client, "bars", symbol=symbol, interval="1D")
    get(client, "bars", symbol="LIVE", interval="5m")
    cold = _service(client).resolve("COLD")  # no other test reads its 5m bars
    assert _service(client).coverage(cold, Interval.MIN5) is None
    body = {"symbol": "AAPL", "strategy": SMA_CROSS | {"sizing": HAR_RV},
            "symbols": ["LIVE", "COLD", "TEVA.TA"]}  # fmt: skip
    r = client.post("/api/research/run", json=body)
    assert r.status_code == 200, r.text
    rows = {row["symbol"]: row for row in r.json()["watchlist"]}
    assert rows["LIVE"]["note"] is None
    assert rows["LIVE"]["trades"] > 0
    assert "no 5m bars" in rows["COLD"]["note"]
    assert rows["COLD"]["trades"] is None  # nothing opened: no scores
    assert "US stock or ETF" in rows["TEVA.TA"]["note"]
    assert _service(client).coverage(cold, Interval.MIN5) is None  # and nothing was downloaded
    # A shuffled copy keeps the dates and not the days' 5m bars: no luck check by this size.
    assert r.json()["luck"] is None
    assert "HAR-RV forecast" in r.json()["luck_note"]


def test_the_note_is_of_the_last_frame_asked_for(client: TestClient) -> None:
    service = _service(client)
    info = service.resolve("AAPL")
    frame = service.get_bars("AAPL", Interval.D1, limit=1_000_000_000).frame
    source = RealizedSizing(service)
    early = frame.take(slice(0, 100))  # 100 days: no fit a week ahead yet
    assert np.isnan(source.variance(info, early, Interval.D1)).all()
    assert "99 complete sessions of 5m bars are too few" in (source.note(info) or "")
    whole = source.variance(info, frame, Interval.D1)
    assert np.isfinite(whole[-1])
    assert source.note(info) is None
    assert source.variance(info, frame, Interval.D1) is whole  # computed once for a frame
