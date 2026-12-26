"""Recorded snapshots (``tests/**/fixtures/*_before.json``) and the float rule (AB2, ADR 0174).

A float the code computes goes through the platform's libm (``exp``, ``log``, ``pow``), whose last
bit differs between Linux, where the snapshots were recorded, and Windows (LP7's lesson). So a
snapshot with computed floats is compared through ``near`` (``rtol = atol = 1e-12``); a stored
document (typed values, settings, specs) and bars read from fixtures stay exact.
``tests/unit/test_snapshot_rule.py`` holds the documents compared exactly.
"""

from __future__ import annotations

from typing import Any

import pytest

from app.api.watchlists import TEL_AVIV_FUNDS
from app.config import Settings
from app.data.universe import Universe

RTOL = ATOL = 1e-12


def near(expected: Any) -> Any:
    """``expected`` with every float compared to ``RTOL`` and ``ATOL``."""
    if isinstance(expected, float):
        return pytest.approx(expected, rel=RTOL, abs=ATOL)
    if isinstance(expected, dict):
        return {k: near(v) for k, v in expected.items()}  # pyright: ignore[reportUnknownVariableType]
    if isinstance(expected, list):
        return [near(v) for v in expected]  # pyright: ignore[reportUnknownVariableType]
    return expected


#: XY5's and XY6's indicators (ADR 0177) and what they added to a listing and to a computed
#: response; an earlier round's snapshot reads the registry without them.
XY5_IDS = frozenset({"ichimoku", "psar", "aroon", "cci", "mfi", "willr", "roc"})
XY5_OUTPUT_KEYS = ("readable",)
XY5_RESPONSE_KEYS = ("offsets", "note", "benchmark_note")
#: LK1's money flow indicators; an earlier round's snapshot reads the registry without them.
LK1_IDS = frozenset({"accdist", "cmf", "chaikin_osc", "efi", "klinger"})
#: LK2's squeeze and trend-quality indicators, filtered the same way.
LK2_IDS = frozenset({"squeeze", "chop", "vortex", "efficiency_ratio"})
#: LK3's classic momentum indicators, filtered the same way.
LK3_IDS = frozenset({"stoch_rsi", "trix", "kst", "coppock", "cmo", "ultimate", "chandelier"})
#: LK4's rolling statistics, filtered the same way.
LK4_IDS = frozenset({"skew", "kurtosis", "autocorr", "vol_of_vol", "rolling_sharpe", "drawdown"})
#: LK5's rotation, filtered the same way.
LK5_IDS = frozenset({"rotation"})


#: AB4's Tel Aviv funds (ADR 0178) and BT1's four ETFs (ADR 0259): the benchmark param offers every
#: universe symbol, so they joined its options after the earlier rounds' snapshots.
LATER_FUNDS = frozenset(
    info.symbol
    for info in Universe.load(Settings.model_fields["universe_file"].default).symbols
    if info.group == TEL_AVIV_FUNDS
) | {"EFA", "EEM", "DBC", "VNQ"}


def _without_funds(param: dict[str, Any]) -> dict[str, Any]:
    options = param.get("options")
    if not options or not LATER_FUNDS & set(options):
        return param
    keep = [i for i, o in enumerate(options) if o not in LATER_FUNDS]
    labels = param.get("option_labels")
    return {
        **param,
        "options": [options[i] for i in keep],
        **({"option_labels": [labels[i] for i in keep]} if labels else {}),
    }


def without_xy5(listing: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """``GET /api/indicators`` without XY5's and LK1's indicators and XY5's outputs' added key, and
    without the funds that joined a param's options later."""
    return [
        {
            **spec,
            "params": [_without_funds(p) for p in spec["params"]],
            "outputs": [
                {k: v for k, v in o.items() if k not in XY5_OUTPUT_KEYS} for o in spec["outputs"]
            ],
        }
        for spec in listing
        if spec["id"] not in XY5_IDS | LK1_IDS | LK2_IDS | LK3_IDS | LK4_IDS | LK5_IDS
    ]


def rows_before_lk8(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Board rows with what LK8 (ADR 0219) added or measures anew left out, so the others compare
    as recorded: each form's row's values, verdict, % and ATR. A row's distance is the deciding
    condition's now, in sigma, and an expression's parts are listed under it."""
    out: list[dict[str, Any]] = []
    for r in rows:
        kept = {k: v for k, v in r.items()
                if k not in ("groups", "needed", "deciding", "pct", "atr")}  # fmt: skip
        kept["conditions"] = [
            {k: v for k, v in c.items() if k not in ("depth", "gap", "sigma")}
            for c in r["conditions"]
            if c.get("depth", 0) == 0
        ]
        out.append(kept)
    return out
