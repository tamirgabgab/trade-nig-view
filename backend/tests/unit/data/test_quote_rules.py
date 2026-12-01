"""The quotes report on synthetic recordings of the recorder's shape (A2b, stage 1)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.data.quote_rules import Quotes, as_is, main, measure, order_flow, rebuilt, windows
from app.data.seconds import NS

NAME = "AAPL_2026-11-24_mid"
T0 = int(np.datetime64("2026-11-24T15:00:00", "ns").astype(np.int64))  # 10:00 New York
BOUNDS = "2026-11-24T15:00:00Z 2026-11-24T15:00:59.999Z"


def _iso(ns: int) -> str:
    return f"{np.datetime64(ns, 'ns')}Z"


def _quote(ns: int, bx: str, bp: float, ax: str, ap: float, codes: str = "R") -> dict[str, Any]:
    return {"t": _iso(ns), "bx": bx, "bp": bp, "bs": 1, "ax": ax, "ap": ap, "as": 2,
            "c": [codes], "z": "C"}  # fmt: skip


def _trade(ns: int, price: float, codes: str = "@") -> dict[str, Any]:
    return {"t": _iso(ns), "p": price, "s": 100, "x": "Q", "c": [codes], "i": 1, "z": "C"}


def _record(
    folder: Path,
    quotes: list[dict[str, Any]],
    trades: list[dict[str, Any]],
    prev: list[dict[str, Any]] | None = None,
    bounds: str = BOUNDS,
) -> None:
    half = len(quotes) // 2  # two pages: the report joins them
    for n, page in enumerate((quotes[:half], quotes[half:]), start=1):
        body = {"quotes": page, "symbol": "AAPL", "next_page_token": None}
        (folder / f"quotes_{NAME}_p{n}.json").write_text(json.dumps(body), "utf-8")
    (folder / f"quotes_{NAME}.done").write_text(bounds, "utf-8")
    if prev:  # newest first, as the recorder asks them (sort=desc)
        body = {"quotes": prev[::-1]}
        (folder / f"quotes_{NAME}_prev.json").write_text(json.dumps(body), "utf-8")
    (folder / f"trades_{NAME}_p1.json").write_text(json.dumps({"trades": trades}), "utf-8")
    (folder / f"trades_{NAME}.done").write_text("", "utf-8")


def _trades() -> list[dict[str, Any]]:
    # At the bid and the ask; the odd lots far off never set the price, so they are not checked.
    return [_trade(T0 + k * NS // 4, 99.99 if k % 2 else 100.01) for k in range(240)] + [
        _trade(T0 + k * NS + 7, 97.0, "I") for k in range(10)
    ]


def _verdict(out: str) -> str:
    return out.rstrip().splitlines()[-1]


def test_the_spread_is_weighted_by_the_time_each_quote_holds(tmp_path: Path) -> None:
    # 2 cents from before the window for 1 s, then 4 cents for the 2 s left: (2 + 8) / 3.
    _record(
        tmp_path,
        [_quote(T0 + NS, "Q", 99.98, "Q", 100.02)],
        [],
        prev=[_quote(T0 - 5 * NS, "Q", 99.99, "Q", 100.01)],
        bounds="2026-11-24T15:00:00Z 2026-11-24T15:00:02.999Z",
    )
    [w] = windows(tmp_path)
    m = measure(w, *as_is(w.quotes))
    assert m.seconds == pytest.approx(3.0)
    assert m.spread == pytest.approx(10 / 3, rel=1e-9)
    assert m.bps == pytest.approx(1e4 * (0.02 / 100 * 1 + 0.04 / 100 * 2) / 3, rel=1e-9)


def test_the_part_after_the_close_is_left_out(tmp_path: Path) -> None:
    after = int(np.datetime64("2026-11-24T21:00:10", "ns").astype(np.int64))
    _record(
        tmp_path,
        [_quote(after, "Q", 99.50, "Q", 100.50)],
        [],
        prev=[_quote(after - 60 * NS, "Q", 99.99, "Q", 100.01)],
        bounds="2026-11-24T20:59:30Z 2026-11-24T21:00:29.999Z",
    )
    [w] = windows(tmp_path)
    m = measure(w, *as_is(w.quotes))
    assert m.seconds == pytest.approx(30.0)
    assert m.spread == pytest.approx(2.0)


def test_a_rebuilt_nbbo_is_the_best_of_the_latest_quote_of_each_exchange() -> None:
    rows = [
        _quote(T0, "P", 10.00, "P", 10.04),
        _quote(T0 + 1, "Q", 10.01, "Q", 10.03),
        _quote(T0 + 2, "P", 9.99, "P", 10.02),  # P's bid falls: Q's stays the best
        _quote(T0 + 3, "Q", 0.0, "Q", 10.05),  # Q withdraws its bid
    ]
    bid, ask = rebuilt(Quotes.from_rows(rows))
    np.testing.assert_allclose(bid, [10.00, 10.01, 10.01, 9.99])
    np.testing.assert_allclose(ask, [10.04, 10.03, 10.02, 10.02])


def test_the_rebuilt_book_starts_from_the_quotes_before_the_window(tmp_path: Path) -> None:
    # P and Q quoted before the window, Z inside it: the best bid is P's, the best ask Q's.
    prev = [_quote(T0 - 2 * NS, "P", 99.99, "P", 100.03), _quote(T0 - NS, "Q", 99.97, "Q", 100.01)]
    _record(tmp_path, [_quote(T0 + NS, "Z", 99.98, "Z", 100.02)] * 2, [], prev=prev)
    [w] = windows(tmp_path)
    assert w.before == 2
    bid, ask = rebuilt(w.quotes)
    np.testing.assert_allclose(bid, [99.99, 99.99, 99.99, 99.99])
    np.testing.assert_allclose(ask, [100.03, 100.01, 100.01, 100.01])
    assert measure(w, bid, ask).spread == pytest.approx(2.0)  # from the window's start


def test_rows_naming_two_exchanges_are_read_as_the_nbbo_itself(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pairs = [("P", "Q"), ("Q", "Z"), ("Z", "P")]
    quotes = [
        _quote(T0 + k * NS // 10, pairs[k % 3][0], 99.99, pairs[k % 3][1], 100.01)
        for k in range(600)
    ]
    _record(tmp_path, quotes, _trades())
    assert main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "rows naming two exchanges: 100.0%" in out
    assert "as is    spread 2.00 c (2.00 bps)" in out
    assert "trades within a cent: 240 of 240" in out
    assert (
        "spread by time of day, read as is (New York, cents):\n  AAPL_2026-11-24_mid: 10:00 2.00"
        in out
    )
    assert "-> read as is;" in _verdict(out)
    assert _verdict(out).endswith("PASS")


def test_each_exchange_s_own_quote_is_rebuilt_into_the_nbbo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sides = {"P": (99.99, 100.03), "Q": (99.97, 100.01), "Z": (99.98, 100.02)}
    quotes = [
        _quote(T0 + k * NS // 10, x, sides[x][0], x, sides[x][1]) for k, x in enumerate("PQZ" * 200)
    ]
    (tmp_path / "meta_conditions_quote_C.json").write_text(json.dumps({"R": "Regular"}), "utf-8")
    _record(tmp_path, quotes, _trades())
    main([str(tmp_path)])
    out = capsys.readouterr().out
    assert "as is    spread 4.00 c" in out  # one exchange's quote at a time
    assert "rebuilt  spread 2.00 c" in out  # the best of the three
    assert "C 'R' Regular: 600 rows" in out
    assert "-> read rebuilt;" in _verdict(out)
    assert _verdict(out).endswith("PASS")


def test_the_spread_s_spread_names_the_rows_behind_the_mean(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 2 c every 0.1 s, but $1.00 wide for the 0.1 s from 0.5 s: the mean is (59.9 * 2 + 0.1 * 100)
    # / 60 = 2.16 c, the median still 2 c; the trade at 0.5 s (100.01) is inside that quote.
    quotes = [_quote(T0 + k * NS // 10, "P", 99.99, "Q", 100.01) for k in range(600)]
    quotes[5] = _quote(T0 + 5 * NS // 10, "P", 99.50, "Q", 100.50)
    quotes[7] = {**quotes[7], "bs": 0}
    _record(tmp_path, quotes, _trades())
    main([str(tmp_path)])
    out = capsys.readouterr().out
    assert "as is    spread 2.16 c" in out
    assert (
        "as is, by time: median 2.00 c, p90 2.00, p99 2.00, max 100.00; a cent or less 0.00% of"
        " the time; rows with a zero size: 1; rows out of time order: 0" in out
    )
    assert (
        "(New York; bid, ask: exchange price x size):\n"
        "    10:00:00.500 P 99.5 x 1, Q 100.5 x 2 (C R): 100.00 c for 0.100 s, 7.7% of the mean\n"
        "    10:00:59.900 P 99.99 x 1, Q 100.01 x 2 (C R): 2.00 c for 0.100 s, 0.2% of the mean"
        in out
    )
    assert (
        "against the quote in force (240): at the bid or the ask 99.58%, between 0.42%, outside"
        " 0.00%; 2|p - mid| / spread: median 1.00 (0 the mid, 1 the bid or the ask);"
        " 2|p - mid|: median 2.00 c" in out
    )


def test_a_crossed_nbbo_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    quotes = [
        _quote(T0 + k * NS // 10, "P", 100.02 if k % 3 == 0 else 99.99, "Q", 100.01)
        for k in range(600)
    ]
    _record(tmp_path, quotes, _trades())
    main([str(tmp_path)])
    verdict = _verdict(capsys.readouterr().out)
    assert "crossed 33.33% of the regular time" in verdict
    assert verdict.endswith("FAIL")


def test_a_window_not_saved_whole_is_left_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _record(tmp_path, [_quote(T0, "P", 99.99, "Q", 100.01)], [])
    (tmp_path / f"quotes_{NAME}.done").unlink()
    assert main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert f"quotes_{NAME}: not saved whole (no .done with its bounds), left out" in out
    assert "record-alpaca.ps1" in out


def test_the_sample_and_the_official_open_print_are_shown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The open of 2026-11-24 (14:30 UTC): 10 c for 5 s, then 2 c; the official open print at 5 s.
    t0 = int(np.datetime64("2026-11-24T14:30:00", "ns").astype(np.int64))
    quotes = [_quote(t0, "P", 99.95, "Q", 100.05), _quote(t0 + 5 * NS, "P", 99.99, "Q", 100.01)]
    _record(
        tmp_path,
        quotes,
        [_trade(t0 + 5 * NS, 100.0, "Q")],
        bounds=f"{_iso(t0)} {_iso(t0 + 60 * NS - 1)}",
    )
    main([str(tmp_path)])
    out = capsys.readouterr().out
    assert f"  {NAME}: 10 s 6.00 c, a minute 2.67 c" in out
    assert (
        f"  {NAME}: the official open print at 09:30:05.000; spread before it 10.00 c, the 10 s"
        " after it 2.00 c" in out
    )


def test_the_order_flow_of_a_recorded_window_adds_up(tmp_path: Path) -> None:
    """E10 on the recorder's files: every trade of the window against its quotes."""
    # 99.99 / 100.01 the whole minute: 120 trades at the ask, 120 at the bid, 10 odd lots.
    book = [_quote(T0, "Q", 99.99, "Q", 100.01), _quote(T0 + NS, "Q", 99.99, "Q", 100.01)]
    _record(tmp_path, book, _trades())
    [w] = windows(tmp_path)
    buy, sell, other, volume = order_flow(w, tmp_path)
    assert (buy, sell, other) == (12_000, 12_000, 1_000)
    assert buy + sell + other == volume
