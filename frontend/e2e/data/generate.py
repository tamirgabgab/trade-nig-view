"""Generate the deterministic market data the Playwright tests run on (OFFLINE=1).

Synthetic random walks, not real prices: the tests check that the UI shows exactly what the API
serves, so the numbers only need to be stable and realistic in shape. AAPL has more than 5,000
daily bars, so the first page (5,000) leaves older history for the lazy-loading test.

Run from ``backend/`` (re-run only when the data layout changes, then commit the CSVs)::

    uv run python ../frontend/e2e/data/generate.py
"""

from __future__ import annotations

import csv
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).parent
LAST_DAY = date(2026, 11, 20)  # a Friday
NEW_YORK = ZoneInfo("America/New_York")

# symbol, file stem, daily bars, start price, yearly drift, yearly volatility, dividend date
SPECS = [
    ("AAPL", "AAPL", 6_500, 1.2, 0.20, 0.32, date(2026, 8, 11)),
    ("NVDA", "NVDA", 3_000, 4.0, 0.45, 0.50, date(2026, 9, 3)),
    ("MSFT", "MSFT", 2_000, 60.0, 0.15, 0.25, date(2026, 8, 20)),
    ("^GSPC", "_GSPC", 3_000, 1_400.0, 0.08, 0.17, None),
    ("SPY", "SPY", 1_500, 200.0, 0.08, 0.17, date(2026, 9, 19)),
]
# Phase E (sector research): a second technology symbol's ETF, a second sector with one member,
# and a Tel Aviv index and share (on Tel Aviv's days: Sunday to Thursday until 2026-01-04). Their
# own generator, after everything else: the files above stay as they are.
SECTOR_SPECS = [
    ("XLK", "XLK", 1_500, 60.0, 0.14, 0.22, date(2026, 9, 21), "nyse"),
    ("XLF", "XLF", 1_500, 25.0, 0.09, 0.20, date(2026, 9, 21), "nyse"),
    ("JPM", "JPM", 1_500, 90.0, 0.12, 0.26, date(2026, 10, 5), "nyse"),
    ("TA35.TA", "TA35.TA", 1_200, 1_500.0, 0.07, 0.16, None, "tase"),
    ("TEVA.TA", "TEVA.TA", 1_200, 30.0, 0.10, 0.34, date(2026, 6, 2), "tase"),
]
# AB4: a Tel Aviv bond fund near 4 shekels, on Tel Aviv's days with one in five left unpriced (no
# bar: a fund with no trade that day). Its own generator, after the coin: the files above stay.
FUND, FUND_DAYS = "HRL-F4.TA", 900
# XY11b: a Tel Aviv share outside the universe (in no universe file), for the e2e of adding it from
# Yahoo's recorded search (e2e/data/tase): whole agorot. Its own generator, after the fund.
ADDED, ADDED_DAYS = "ESLT.TA", 600
# E5: a coin, every UTC day (weekends too): daily bars in dollars of volume, and 1h bars around the
# clock of its last days (as Alpaca serves them; Yahoo's are never used). Its own generator, last.
CRYPTO_DAYS, CRYPTO_HOUR_DAYS = 800, 10
TASE_MONDAY_TO_FRIDAY = date(2026, 1, 5)
HOURLY_SESSIONS = 40
HOURLY_STARTS = [time(9, 30), *(time(h, 30) for h in range(10, 16))]  # 7 bars a session
# AAPL's minute bases (2m and 10m ... 90m are resampled from them): sessions and bar minutes.
MINUTE_BASES = [("5m", 20, 5), ("1m", 5, 1)]


def business_days(count: int) -> list[date]:
    days: list[date] = []
    day = LAST_DAY
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day -= timedelta(days=1)
    return days[::-1]


def tase_days(count: int) -> list[date]:
    """Tel Aviv's sessions: Sunday to Thursday, Monday to Friday from 2026-01-05."""
    days: list[date] = []
    day = LAST_DAY
    while len(days) < count:
        open_days = (0, 1, 2, 3, 4) if day >= TASE_MONDAY_TO_FRIDAY else (6, 0, 1, 2, 3)
        if day.weekday() in open_days:
            days.append(day)
        day -= timedelta(days=1)
    return days[::-1]


def write_coin() -> None:
    rng = np.random.default_rng(20261202)
    days = [LAST_DAY - timedelta(days=k) for k in range(CRYPTO_DAYS)][::-1]
    close = walk(rng, CRYPTO_DAYS, 30_000.0, 0.40, 0.60)
    volume = rng.uniform(2e10, 6e10, CRYPTO_DAYS).round()
    write_daily("BTC-USD", days, ohlc(rng, close, 0.60), volume, None)
    path = ROOT / "1h" / "BTC-USD.csv"
    hours = 24 * CRYPTO_HOUR_DAYS
    first = datetime.combine(days[-CRYPTO_HOUR_DAYS], time(0, 0), UTC)
    rows = ohlc(rng, walk(rng, hours, float(close[-1]), 0.0, 0.60 / np.sqrt(24)), 0.1)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["time", "open", "high", "low", "close", "volume"])
        for k, (o, h, lo, c) in enumerate(rows):
            stamp = first + timedelta(hours=k)
            out.writerow([stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), o, h, lo, c,
                          round(float(rng.uniform(20, 400)), 4)])  # fmt: skip


def write_fund() -> None:
    rng = np.random.default_rng(20261217)
    days = [d for k, d in enumerate(tase_days(FUND_DAYS)) if k % 5 != 2]
    close = walk(rng, len(days), 4.0, 0.03, 0.04)
    volume = rng.integers(5_000, 900_000, len(days)).astype(float)
    write_daily(FUND, days, ohlc(rng, close, 0.04, digits=4), volume, None)  # 0.01 agora


def write_added() -> None:
    rng = np.random.default_rng(20261218)
    days = tase_days(ADDED_DAYS)
    close = walk(rng, len(days), 1_300.0, 0.12, 0.30)
    volume = rng.integers(20_000, 400_000, len(days)).astype(float)
    write_daily(ADDED, days, ohlc(rng, close, 0.30), volume, None)


def walk(rng: np.random.Generator, n: int, start: float, drift: float, vol: float) -> np.ndarray:
    steps = rng.normal(drift / 252, vol / np.sqrt(252), n)
    return start * np.exp(np.cumsum(steps))


def ohlc(
    rng: np.random.Generator, close: np.ndarray, vol: float, digits: int = 2
) -> list[tuple[float, ...]]:
    rows: list[tuple[float, ...]] = []
    previous = close[0]
    for c in close:
        o = previous * float(np.exp(rng.normal(0, vol / 40)))
        spread = abs(rng.normal(0, vol / 25)) * max(o, c)
        h = max(o, c) + spread * float(rng.uniform(0.1, 1))
        lo = max(min(o, c) - spread * float(rng.uniform(0.1, 1)), 0.01)
        rows.append(tuple(round(float(x), digits) for x in (o, h, lo, c)))
        previous = c
    return rows


def write_daily(stem: str, days: list[date], rows: list[tuple[float, ...]], volume: np.ndarray,
                dividend: date | None) -> None:  # fmt: skip
    path = ROOT / "daily" / f"{stem}.csv"
    path.parent.mkdir(exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["date", "open", "high", "low", "close", "adj_close", "volume"])
        for day, (o, h, lo, c), v in zip(days, rows, volume, strict=True):
            factor = 0.99 if dividend is not None and day < dividend else 1.0
            out.writerow([day.isoformat(), o, h, lo, c, round(c * factor, 4), float(v)])


def write_hourly(stem: str, days: list[date], rng: np.random.Generator, last_close: float) -> None:
    path = ROOT / "1h" / f"{stem}.csv"
    path.parent.mkdir(exist_ok=True)
    sessions = days[-HOURLY_SESSIONS:]
    close = walk(rng, len(sessions) * len(HOURLY_STARTS), last_close, 0.0, 0.25 / np.sqrt(7))
    rows = ohlc(rng, close, 0.1)
    with path.open("w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["time", "open", "high", "low", "close", "volume"])
        i = 0
        for day in sessions:
            for start in HOURLY_STARTS:
                stamp = datetime.combine(day, start, NEW_YORK).astimezone(UTC)
                o, h, lo, c = rows[i]
                out.writerow([stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), o, h, lo, c,
                              float(rng.integers(50_000, 500_000))])  # fmt: skip
                i += 1


def write_minutes(stem: str, days: list[date], last_close: float) -> None:
    """Regular-hours 1m and 5m bars of the last sessions (their own generator: the daily and 1h
    files stay as they are)."""
    rng = np.random.default_rng(20261126)
    for folder, count, minutes in MINUTE_BASES:
        path = ROOT / folder / f"{stem}.csv"
        path.parent.mkdir(exist_ok=True)
        per_session = 390 // minutes
        sessions = days[-count:]
        bars = len(sessions) * per_session
        close = walk(rng, bars, last_close, 0.0, 0.25 / np.sqrt(per_session))
        rows = ohlc(rng, close, 0.05)
        with path.open("w", newline="", encoding="utf-8") as handle:
            out = csv.writer(handle, lineterminator="\n")
            out.writerow(["time", "open", "high", "low", "close", "volume"])
            for i, (o, h, lo, c) in enumerate(rows):
                day, k = sessions[i // per_session], i % per_session
                start = datetime.combine(day, time(9, 30), NEW_YORK) + timedelta(
                    minutes=minutes * k
                )
                out.writerow([start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), o, h, lo, c,
                              float(rng.integers(5_000, 50_000))])  # fmt: skip


def write_macro() -> None:
    """The macro series of the planner's comparison (``macro/``; ``usd_ils_boi.csv`` and the two
    ``mortgage_*.csv`` there are copies of the backend's recorded snapshots): a dwelling price
    index and a CPI that grow by a constant monthly rate from 1994-01 to 2026-08, and a Bank of
    Israel rate that moves in three steps."""
    months = [date(1994 + k // 12, k % 12 + 1, 1) for k in range(392)]
    rates = {"1994-01-27": 10.0, "2005-01-01": 4.0, "2015-01-01": 0.25, "2026-11-20": 0.25}
    series = {
        "dwelling": [(d.isoformat(), 100.0 * 1.004**k) for k, d in enumerate(months)],
        "cpi": [(d.isoformat(), 50.0 * 1.002**k) for k, d in enumerate(months)],
        "boi_rate": list(rates.items()),
    }
    for name, rows in series.items():
        with (ROOT / "macro" / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
            out = csv.writer(handle, lineterminator="\n")
            out.writerow(["date", "value"])
            out.writerows(rows)


def main() -> None:
    write_macro()
    rng = np.random.default_rng(20261122)
    for symbol, stem, count, start, drift, vol, dividend in SPECS:
        days = business_days(count)
        close = walk(rng, count, start, drift, vol)
        volume = (
            np.zeros(count)
            if symbol.startswith("^")
            else rng.integers(1_000_000, 90_000_000, count).astype(float)
        )
        write_daily(stem, days, ohlc(rng, close, vol), volume, dividend)
        if symbol == "AAPL":
            write_hourly(stem, days, rng, float(close[-1]))
            write_minutes(stem, days, float(close[-1]))
    rng = np.random.default_rng(20261201)
    for symbol, stem, count, start, drift, vol, dividend, calendar in SECTOR_SPECS:
        days = tase_days(count) if calendar == "tase" else business_days(count)
        close = walk(rng, count, start, drift, vol)
        traded = symbol != "TA35.TA"  # an index has no volume
        volume = rng.integers(1_000_000, 90_000_000, count).astype(float) * traded
        write_daily(stem, days, ohlc(rng, close, vol), volume, dividend)
    write_coin()
    write_fund()
    write_added()


if __name__ == "__main__":
    main()
