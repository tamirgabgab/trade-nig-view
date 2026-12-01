"""AlpacaProvider against real responses, where they exist (ADR 0040, 0042).

``scripts/record-alpaca.ps1`` saves them to ``data/alpaca-recordings/`` on the user's machine only
(the repository is public; Alpaca's data comes from the exchanges). Elsewhere these tests skip.
Each checks a fact the provider relies on, on the real tape:

* a regular session has 390 one-minute bars, the half day of 2026-11-27 has 210;
* a 5-minute bar is the aggregate of its five 1-minute bars (prices exactly; volume within 0.5 %,
  in case a late report lands in one and not the other);
* ``1Hour`` bars start on the clock hour, so ``1h`` is built from ``30Min`` (7 bars a day, the
  hour's volume the sum of its halves);
* ``adjustment=split`` divides NVDA's prices by 10 before 2024-06-10 (to the cent: Alpaca rounds
  the adjusted price) and multiplies the volume by exactly 10;
* two pages of 400 bars are the first 800 bars of the whole day;
* the 403 inside the 15 minutes is told apart from a rejected key;
* the corporate actions (``scripts/record-corporate-actions.ps1``): a dividend is divided by the
  later splits, a merger the symbol made is not its action, BRK.B has none since 2016;
* the stream (``scripts/alpaca_stream_probe.py``): the rules decide every condition IEX sent, a
  trade is placed by its own time, the saved auth frame holds no key, and the multi-symbol
  snapshot gives a latest trade the same code reads.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import httpx2
import numpy as np
import pytest

from app.config import REPO_ROOT
from app.data.corporate_actions import alpaca_events
from app.data.providers.alpaca import (
    AlpacaProvider,
    error_text,
    frame_from_bars,
    hours_from_halves,
    regular_hours,
)
from app.data.providers.alpaca_stream import price_trade, price_trades
from app.data.quote_rules import as_is, measure, order_flow, windows
from app.data.quotes import Quotes, spread_sums
from app.data.resample import aggregate
from app.data.seconds import RULES
from app.models.bars import BarFrame, date_to_ts

RECORDINGS = REPO_ROOT / "data" / "alpaca-recordings"
pytestmark = pytest.mark.skipif(
    not RECORDINGS.is_dir(), reason="no local Alpaca recordings (scripts/record-alpaca.ps1)"
)
NEVER = float("inf")  # no 15-minute cut: the recorded days are long over


def load(name: str) -> Any:
    path: Path = RECORDINGS / name
    if not path.is_file():
        pytest.skip(f"{name} was not recorded")
    return json.loads(path.read_text(encoding="utf-8"))


def raw(name: str) -> BarFrame:
    return frame_from_bars(load(name)["bars"] or [])


def regular(name: str, step: int) -> tuple[BarFrame, np.ndarray[Any, np.dtype[np.int64]]]:
    return regular_hours(raw(name), step, NEVER)


@pytest.mark.parametrize(
    ("name", "bars", "first", "last"),
    [
        ("bars_AAPL_1Min_2026-11-24.json", 390, "2026-11-24T14:30", "2026-11-24T20:59"),
        ("bars_SPY_1Min_2026-11-24.json", 390, "2026-11-24T14:30", "2026-11-24T20:59"),
        ("bars_AAPL_1Min_2026-11-27_half_day.json", 210, "2026-11-27T14:30", "2026-11-27T17:59"),
    ],
)
def test_a_session_keeps_its_regular_minutes(name: str, bars: int, first: str, last: str) -> None:
    frame, _ = regular(name, 60)
    assert len(raw(name)) > bars  # the response carried extended hours too
    assert len(frame) == bars
    assert str(np.datetime64(int(frame.time[0]), "s"))[:16] == first
    assert str(np.datetime64(int(frame.time[-1]), "s"))[:16] == last


def test_five_minute_bars_aggregate_their_minutes() -> None:
    minutes, _ = regular("bars_AAPL_1Min_2026-11-24.json", 60)
    fives, _ = regular("bars_AAPL_5Min_2026-11-24.json", 300)
    assert len(fives) == 78
    mine = aggregate(minutes, minutes.time // 300)
    np.testing.assert_array_equal(mine.time, fives.time)
    for column in ("open", "high", "low", "close"):
        np.testing.assert_allclose(getattr(mine, column), getattr(fives, column), rtol=1e-12)
    np.testing.assert_allclose(mine.volume, fives.volume, rtol=5e-3)


def test_hourly_bars_come_from_halves_because_1hour_starts_on_the_clock() -> None:
    clock_hours, _ = regular("bars_AAPL_1Hour_2026-11-24.json", 3600)
    assert all(t % 3600 == 0 for t in clock_hours.time)  # 14:00, 15:00, ...: 09:30 is not one
    halves, opens = regular("bars_AAPL_30Min_2026-11-24.json", 1800)
    assert len(halves) == 13
    hours = hours_from_halves(halves, opens, NEVER)
    assert len(hours) == 7
    assert hours.time[0] == date_to_ts(date(2026, 11, 24)) + 14 * 3600 + 1800
    np.testing.assert_allclose(hours.volume.sum(), halves.volume.sum(), rtol=1e-12)


def test_split_adjustment_divides_prices_and_multiplies_volume() -> None:
    split, _ = regular("bars_NVDA_30Min_2024-06-06_11_split.json", 1800)
    raw_, _ = regular("bars_NVDA_30Min_2024-06-06_11_raw.json", 1800)
    np.testing.assert_array_equal(split.time, raw_.time)
    before = split.time < date_to_ts(date(2024, 6, 10))
    assert before.any()
    assert (~before).any()
    np.testing.assert_allclose(split.close[before], raw_.close[before] / 10, atol=0.006)
    np.testing.assert_allclose(split.volume[before], raw_.volume[before] * 10, rtol=1e-12)
    np.testing.assert_allclose(split.close[~before], raw_.close[~before], rtol=1e-12)


def test_two_pages_are_the_start_of_the_whole_day() -> None:
    page1, page2 = (
        load("bars_AAPL_1Min_2026-11-24_page1.json"),
        load("bars_AAPL_1Min_2026-11-24_page2.json"),
    )
    assert page1["next_page_token"]
    paged = frame_from_bars(page1["bars"] + page2["bars"])
    whole = raw("bars_AAPL_1Min_2026-11-24.json")
    np.testing.assert_array_equal(paged.time, whole.time[: len(paged)])
    np.testing.assert_array_equal(paged.close, whole.close[: len(paged)])


def test_the_15_minute_refusal_is_not_a_bad_key() -> None:
    body = json.dumps(load("error_sip_recent.json"))
    text = error_text(httpx2.Response(403, text=body))
    assert "15 minutes" in text
    assert "rejected the keys" not in text


def test_the_spread_module_matches_the_first_stage_on_the_recorded_quotes() -> None:
    """``app.data.quotes`` (the pane's and the table's code) against ``quote_rules.measure`` (A2b's
    first stage, written apart): the time-weighted spread of every recorded window, as is."""
    recorded = windows(RECORDINGS)
    if not recorded:
        pytest.skip("no quotes recorded")
    for w in recorded:
        m = measure(w, *as_is(w.quotes))
        sums = spread_sums(Quotes(w.quotes.time_ns, w.quotes.bid, w.quotes.ask), w.lo_ns, w.hi_ns)
        held = float(sums.held.sum())
        assert held == pytest.approx(m.seconds - m.crossed - m.one_sided, rel=1e-9), w.name
        assert 100 * float(sums.quoted.sum()) / held == pytest.approx(m.spread, rel=1e-9), w.name
        assert 1e4 * float(sums.rel.sum()) / held == pytest.approx(m.bps, rel=1e-9), w.name


def test_the_order_flow_of_every_recorded_window_adds_up_and_most_of_it_is_classified() -> None:
    """E10 on the real tape: buy + sell + unclassified is the volume of the trades that count,
    both sides trade, and the share left unclassified (odd lots, auction prints, late reports,
    trades the tick test could not place) is printed: it could not be measured in the cloud."""
    recorded = windows(RECORDINGS)
    if not recorded:
        pytest.skip("no quotes recorded")
    for w in recorded:
        buy, sell, other, volume = order_flow(w, RECORDINGS)
        if volume == 0:
            continue
        assert buy + sell + other == pytest.approx(volume, rel=1e-12), w.name
        assert buy > 0, w.name
        assert sell > 0, w.name
        share = other / volume
        print(f"{w.name}: buy {buy:,.0f} sell {sell:,.0f} unclassified {100 * share:.1f}%")
        assert share < 0.9, w.name  # a window that is nearly all unclassified is a broken rule


def stream(name: str) -> list[dict[str, Any]]:
    """The lines of a recorded connection (``{"at", "sent" | "received" | "note"}``)."""
    path = RECORDINGS / name
    if not path.is_file():
        pytest.skip(f"{name} was not recorded (scripts/alpaca_stream_probe.py)")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_the_recorded_iex_stream_reads_as_the_live_feed_expects() -> None:
    lines = stream("stream-iex.jsonl")
    auth = [x["sent"] for x in lines if x.get("sent", {}).get("action") == "auth"]
    assert auth == [{"action": "auth", "key": "<key>", "secret": "<secret>"}]  # never the keys
    frames = [(x["at"], x["received"]) for x in lines if "received" in x]
    trades = [(at, m) for at, frame in frames for m in frame if m.get("T") == "t"]
    if not trades:
        pytest.skip("recorded while the market was closed")
    # Every condition IEX sent is one A2a's rules decide (an unseen one would be kept out of the
    # price without anybody having looked at it).
    sent = {(str(m["z"]), str(c)) for _, m in trades for c in m["c"]}
    assert sent <= RULES.keys(), sorted(sent - RULES.keys())
    ticks = [t for _, frame in frames for t in price_trades(frame)]
    assert 0 < len(ticks) <= len(trades)
    # A trade carries its own time: within a minute of when it arrived, whatever this clock says.
    arrived = {(str(m["S"]), float(m["p"])): at for at, m in trades}
    assert all(abs(arrived[t.symbol, t.price] - t.time) < 60 for t in ticks)


def test_the_recorded_snapshot_gives_each_symbols_latest_trade() -> None:
    body = load("snapshots-iex.json")
    client = httpx2.Client(
        base_url="https://data.alpaca.markets",
        transport=httpx2.MockTransport(lambda _request: httpx2.Response(200, json=body)),
    )
    rows = AlpacaProvider("key-id", "secret", client=client).latest_trades(["AAPL", "SPY"])
    assert rows
    assert all({"t", "p"} <= row.keys() for row in rows.values())
    read = [price_trade(symbol, row) for symbol, row in rows.items()]
    assert any(t is not None and t.price > 0 for t in read)


def test_the_recorded_corporate_actions_read_as_the_check_expects() -> None:
    """``scripts/record-corporate-actions.ps1``: AAPL, NVDA, SPY and BRK.B since 2016."""
    actions = load("corporate_actions_since_2016.json")["corporate_actions"]
    events = {s: alpaca_events(actions, s) for s in ("AAPL", "NVDA", "SPY", "BRK.B", "MLNX")}
    splits = {
        s: [(e.ex_date, e.value) for e in ev if e.kind == "split"] for s, (ev, _) in events.items()
    }
    assert splits["AAPL"] == [(date(2020, 8, 31), 4.0)]
    assert sorted(splits["NVDA"]) == [(date(2021, 7, 20), 4.0), (date(2024, 6, 10), 10.0)]
    dividends = {
        s: {e.ex_date: e.value for e in ev if e.kind == "dividend"} for s, (ev, _) in events.items()
    }
    assert dividends["AAPL"][date(2016, 2, 4)] == pytest.approx(0.13)  # 0.52 before the 4:1 split
    assert min(len(dividends[s]) for s in ("AAPL", "NVDA", "SPY")) >= 40  # quarterly since 2016
    assert events["BRK.B"] == ([], [])  # no dividend, no split since 2016
    assert events["NVDA"][1] == []  # NVDA bought Mellanox: not NVDA's action
    assert [o.type for o in events["MLNX"][1]] == ["cash_mergers"]
