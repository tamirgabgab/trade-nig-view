"""Phase XY on real data (XY17): the tools, the seven indicators, a saved run and your ledger.

Run on the user's machine while ChartLab runs (the desktop shortcut or ``scripts/dev``), from
``backend/``::

    uv run python ../scripts/xy_real_run.py [SYMBOL]

Through the app's own API at ``http://127.0.0.1:8000/api`` only (no other host), it prints:

- **the tools:** every tool of the catalogue (XY7) called as the chat and the MCP server call it,
  with the time it took and the size of its answer, or its error; the real portfolio's tools too
  when Settings > Keys & privacy lets Claude read it (XY16);
- **the seven indicators** (XY5, XY6) on SYMBOL's daily bars (SPY by default), as
  ``POST /indicators/compute`` gives them, against TA-Lib on the same bars (Ichimoku against its
  formula): the bars compared and the largest difference; Parabolic SAR's share of bars that agree
  (TA-Lib clamps before its flip test, Pine and ChartLab after: ADR 0177);
- **a saved backtest run** (XY2): the newest one reopened, its metrics read again;
- **your ledger** (XY12 to XY15): the value and returns, the allocation (its total against the
  value's last day), the VaR and the warnings, the tax by year.

Nothing is written in the app. The report is saved to ``data/xy-real-run.txt``, which is not in
git: it holds your portfolio's numbers.
"""

from __future__ import annotations

import math
import sys
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from app.tools import catalog
from app.tools.http import sender

OUT = Path(__file__).resolve().parents[1] / "data" / "xy-real-run.txt"
SEND = sender()
#: Parabolic SAR's least share of bars that agree with TA-Lib (``test_talib_xy5.py``'s).
SAR_AGREE = 0.85


def api(method: str, path: str, body: dict[str, Any] | None = None) -> Any:  # noqa: ANN401
    status, answer = SEND(method, path, body)
    if status >= 400:  # noqa: PLR2004 - HTTP's error range
        raise RuntimeError(f"{method} {path}: {status} {answer}")
    return answer


def examples(symbol: str) -> dict[str, dict[str, Any]]:
    """Arguments for each tool that takes some."""
    runs = api("GET", "/backtest/runs")
    run_id = runs[0]["id"] if runs else None
    out: dict[str, dict[str, Any]] = {
        "quotes": {"symbols": [symbol]},
        "bars": {"symbol": symbol, "interval": "1D", "limit": 50},
        "indicator": {"symbol": symbol, "id": "rsi", "limit": 50},
        "screen_fields": {"symbols": [symbol], "fields": ["change_pct"]},
        "calendar": {
            "start": date.today().isoformat(),
            "end": (date.today() + timedelta(days=90)).isoformat(),
        },
        "news": {"symbol": symbol},
        "learn_page": {"slug": "portfolio-returns"},
        "portfolio_plan": {"dimension": "holding"},
    }
    real = [h for h in api("GET", "/ledger/holdings")["holdings"] if not h["model"]]
    for held in real[:1]:
        first = {"account_id": held["account_id"], "symbol": held["symbol"]}
        out["portfolio_sale"] = {**first, "units": min(1, held["units"])}
    if run_id is not None:
        out["backtest_run"] = {"run_id": run_id}
    return out


def tools(lines: list[str], symbol: str) -> None:
    on = catalog.portfolio_on(SEND)
    listed = catalog.listed(on)
    lines.append(
        f"== The tools: {len(listed)} (the real portfolio's "
        + ("included: the switch is on)" if on else "left out: the switch is off)")
    )
    args = examples(symbol)
    for name in listed:
        needs = {"backtest_run": "no saved run", "portfolio_sale": "nothing held"}.get(name)
        if needs and name not in args:
            lines.append(f"  {name}: skipped ({needs})")
            continue
        began = time.monotonic()
        try:
            shaped = catalog.call(name, args.get(name), SEND)
            size = len(catalog.render(shaped))
            cut = shaped.get("cut")
            lines.append(
                f"  {name}: ok, {time.monotonic() - began:.1f} s, {size} characters"
                + (f", cut: {cut}" if cut else "")
            )
        except catalog.ToolError as error:
            # The plan needs saved targets: without them its refusal is the expected answer.
            skipped = name == "portfolio_plan" and "No targets" in str(error)
            lines.append(
                f"  {name}: " + ("skipped (no targets saved)" if skipped else f"ERROR {error}")
            )


def _computed(symbol: str, indicator: str, output: str, times: list[Any]) -> np.ndarray:
    """The app's values of ``output`` on the bars of ``times`` (its full history cut to them)."""
    got = api("POST", "/indicators/compute", {"symbol": symbol, "id": indicator})
    at = dict(zip(got["time"], got["outputs"][output], strict=True))
    return np.array([math.nan if at.get(t) is None else at[t] for t in times])


def _diff(ours: np.ndarray, theirs: np.ndarray) -> tuple[int, float]:
    both = ~np.isnan(ours) & ~np.isnan(theirs)
    return int(both.sum()), float(np.max(np.abs(ours[both] - theirs[both]), initial=0.0))


def indicators(lines: list[str], symbol: str) -> None:
    import talib  # noqa: PLC0415 - only this part needs it

    bars = api("GET", f"/bars?symbol={symbol}&interval=1D")["bars"]
    times = [b["time"] for b in bars]
    h, lo, c, v = (
        np.array([b[k] for b in bars], dtype=float) for k in ("high", "low", "close", "volume")
    )
    lines.append(f"== The seven indicators on {symbol} 1D: {len(bars)} bars, against TA-Lib")
    down, up = talib.AROON(h, lo, 14)
    checks = [
        ("roc", "roc", talib.ROC(c, 9)),
        ("willr", "percent_r", talib.WILLR(h, lo, c, 14)),
        ("cci", "cci", talib.CCI(h, lo, c, 20)),
        ("aroon", "up", up),
        ("aroon", "down", down),
    ]
    for indicator, output, theirs in checks:
        n, worst = _diff(_computed(symbol, indicator, output, times), theirs)
        lines.append(f"  {indicator}.{output}: {n} bars, largest difference {worst:.3g}")
    # Not compared (``test_talib_xy5.py``): a window holding a bar whose typical price moved by a
    # rounding error only (TA-Lib sees no change, ChartLab a rise of one ulp), and TA-Lib's 0 where
    # a window's money flow is under 1.
    mfi, theirs = _computed(symbol, "mfi", "mfi", times), talib.MFI(h, lo, c, v, 14)
    tp = (h + lo + c) / 3
    tiny = np.concatenate([[False], np.abs(np.diff(tp)) < 1e-9 * tp[1:]])
    touched = np.convolve(tiny, np.ones(15), mode="full")[: len(tiny)] > 0
    n, worst = _diff(mfi, np.where((theirs == 0) | touched, np.nan, theirs))
    lines.append(
        f"  mfi.mfi: {n} bars (not where a rounding-error move or TA-Lib's 0 is in the window), "
        f"largest difference {worst:.3g}"
    )
    sar = _computed(symbol, "psar", "sar", times)
    theirs = np.abs(talib.SAREXT(h, lo, 0.0, 0.0, 0.02, 0.02, 0.2, 0.02, 0.02, 0.2))
    have = ~np.isnan(sar)
    agree = float(np.isclose(sar[have], theirs[have], rtol=1e-9).mean()) if have.any() else 0.0
    lines.append(
        f"  psar.sar: {agree:.1%} of bars agree with TA-Lib "
        + ("(as expected)" if agree >= SAR_AGREE else "(BELOW the expected share)")
    )
    tenkan = _computed(symbol, "ichimoku", "tenkan", times)
    mid = np.array(
        [
            (h[max(0, i - 8) : i + 1].max() + lo[max(0, i - 8) : i + 1].min()) / 2
            for i in range(len(h))
        ]
    )
    mid[:8] = math.nan
    n, worst = _diff(tenkan, mid)
    lines.append(
        f"  ichimoku.tenkan: {n} bars against the 9-bar (high + low) / 2, "
        f"largest difference {worst:.3g}"
    )


def saved_run(lines: list[str]) -> None:
    runs = api("GET", "/backtest/runs")
    lines.append(f"== Saved backtest runs: {len(runs)}")
    if not runs:
        lines.append("  none saved: run a backtest first")
        return
    newest = runs[0]
    again = api("GET", f"/backtest/runs/{newest['id']}")
    keys = sorted(set(newest) & set(again))
    lines.append(f"  the newest ({newest['id']}) reopened; fields of the list in it: {len(keys)}")


def _pct(x: float | None) -> str:
    return "-" if x is None else f"{x:.2%}"


def ledger(lines: list[str]) -> None:
    accounts = api("GET", "/ledger/accounts")
    lines.append(f"== Your ledger: {len(accounts)} accounts")
    if not accounts:
        lines.append("  empty: add an account on the Portfolio page")
        return
    perf = api("GET", "/ledger/performance?currency=ILS&benchmark=%5ESP500TR")
    last = perf["value"][-1] if perf["value"] else 0.0
    lines.append(f"  value on {perf['days'][-1] if perf['days'] else '-'}: {last:,.2f} ILS")
    lines += [
        f"  {p['name']}: TWR {p['twr']:.2%}, MWR "
        + ("-" if p["mwr"] is None else f"{p['mwr']:.2%} a year")
        + f", profit {p['profit']:,.2f} (prices {p['prices']:,.2f}, dollar {p['dollar']:,.2f})"
        for p in perf["periods"]
    ]
    lines += [f"  warning: {w}" for w in perf["warnings"]]
    allocation = api("GET", "/ledger/allocation")
    gap = allocation["total"] - last
    lines.append(
        f"  allocation total {allocation['total']:,.2f} ILS, against the value: {gap:+,.2f}"
        + (" (OK)" if abs(gap) < max(1.0, 1e-6 * abs(last)) else " (MISMATCH)")
    )
    risk = api("GET", "/ledger/risk")
    lines.append(
        f"  VaR {risk['level']:.0%} a day: Normal {_pct(risk['var_normal'])}, historical "
        f"{_pct(risk['var_historical'])} on {risk['periods']} days; "
        f"left out: {len(risk['excluded'])}"
    )
    lines += [
        f"  warning {c['rule']}: {_pct(c['value'])} against {c['threshold']:.0%}"
        + (" FIRED" if c["fired"] else "")
        for c in risk["checks"]
    ]
    income = api("GET", "/ledger/income?fetch=false")  # read only: no download of the holdings
    lines += [
        f"  tax {y['year']}: net {y['net']:,.2f}, taxable {y['taxable']:,.2f}, tax {y['tax']:,.2f}"
        for y in income["years"]
    ]


def main() -> int:
    symbol = (sys.argv[1] if len(sys.argv) > 1 else "SPY").upper()
    lines: list[str] = []
    for part in (
        lambda: tools(lines, symbol),
        lambda: indicators(lines, symbol),
        lambda: saved_run(lines),
        lambda: ledger(lines),
    ):
        try:
            part()
        except (RuntimeError, catalog.ToolError, KeyError, ImportError, ValueError) as error:
            lines.append(f"  ERROR: {error}")
    text = "\n".join(lines) + "\n"
    print(text)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"Saved to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
