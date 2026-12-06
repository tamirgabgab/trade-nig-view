"""Writes ``dt2_snapshot.json``: the Trade plan's and the setup history's numbers as they were
before DT2/DT3, for the regression test (``test_dt2_regression.py``). Run once, by hand."""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any, cast

import numpy as np

from app.analysis import setup_history as sh
from app.analysis import trade_plan as tp
from app.analysis.volatility import unit_volatility
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame
from tests.golden.realized_models import daily_from, five_minute_bars

CAL = nyse_hours()
FIRST = int(np.searchsorted(CAL[0], 18_995))
OUT = Path(__file__).with_name("dt2_snapshot.json")


def frames() -> dict[str, BarFrame]:
    five = five_minute_bars(CAL, FIRST, 30, 41)
    return {"5m": five, "1d": daily_from(five_minute_bars(CAL, FIRST, 300, 42))}


def clean(x: Any) -> Any:
    if isinstance(x, float):
        return None if not math.isfinite(x) else x
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in cast("list[Any]", x)]
    if isinstance(x, dict):
        return {k: clean(v) for k, v in cast("dict[str, Any]", x).items()}
    return x


def plan_numbers(frame: BarFrame, origin: int, side: str) -> dict[str, Any]:
    c = float(frame.close[origin])
    entry, target, stop = (c, c * 1.01, c * 0.995) if side == "long" else (c, c * 0.99, c * 1.005)
    p = tp.plan(frame, origin, entry, target, stop, 12)
    assert p is not None
    return {
        "summary": asdict(p.summary) if p.summary else None,
        "heat": p.heat,
        "reference": p.reference,
        "calibration": asdict(p.calibration) if p.calibration else None,
        "actual": p.actual,
        "actual_r": p.actual_r,
    }


def history_numbers(frame: BarFrame, side: sh.Side) -> dict[str, Any]:
    sigma = unit_volatility(frame)
    closes = sh.session_closes(frame, CAL[1], CAL[2])
    fired = sh.level_firings(frame, float(np.median(frame.close)), side)
    h = sh.history(
        frame,
        sigma,
        fired,
        1.0,
        1.0,
        12,
        side,
        sh.Costs(0.0005, 0.0002),
        1.96,
        int(frame.time[-1]) - 10 * 86_400,
        np.zeros(len(frame)),
        np.full(len(frame), 60.0),
        5,
        closes,
    )
    return {
        "all": asdict(h.all),
        "recent": asdict(h.recent),
        "baseline": asdict(h.baseline),
        "excursions": h.excursions,
        "r_net": h.firings.r_net.tolist(),
        "skipped": h.skipped,
        "open": h.open,
    }


def snapshot() -> Any:
    out: dict[str, Any] = {}
    sides: tuple[sh.Side, ...] = ("long", "short")
    for name, frame in frames().items():
        origin = len(frame) - 40
        for side in sides:
            out[f"plan {name} {side}"] = plan_numbers(frame, origin, side)
            out[f"history {name} {side}"] = history_numbers(frame, side)
    return clean(out)


if __name__ == "__main__":
    OUT.write_text(json.dumps(snapshot(), indent=1, sort_keys=True))
