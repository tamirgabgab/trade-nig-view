"""Scalar-loop golden models of DT12 (``app.analysis.why``, ADR 0132): the log-odds terms, Platt's
exact inverse, each sizing limit's arithmetic and the stop where the binding limit changes. Plain
Python loops and ``math`` only, written from the formulas, not from the code under test."""

from __future__ import annotations

import math


def golden_terms(
    beta: list[float],
    columns: list[list[int]],
    flagged: list[bool],
    mean: list[list[float]],
    scale: list[list[float]],
    raw: list[float],
) -> tuple[float, list[float], list[float]]:
    """The intercept, each column's beta * x and each flag's gamma * unknown, in the model's order.
    x = (raw - mean) / scale, 0 when any of the source's raw values is unknown (NaN)."""
    at = 1
    terms: list[float] = []
    flags: list[float] = []
    for k, cols in enumerate(columns):
        unknown = any(math.isnan(raw[c]) for c in cols)
        for j, c in enumerate(cols):
            x = 0.0 if unknown else (raw[c] - mean[k][j]) / scale[k][j]
            terms.append(beta[at] * x)
            at += 1
        if flagged[k]:
            flags.append(beta[at] if unknown else 0.0)
            at += 1
    return beta[0], terms, flags


def golden_log_odds(intercept: float, terms: list[float], flags: list[float]) -> float:
    total = intercept
    for v in terms:
        total += v
    for v in flags:
        total += v
    return total


def golden_platt_star(a: float, b: float, threshold: float) -> float:
    """The stacked log-odds L* where sigmoid(a * L* + b) equals the threshold."""
    return (math.log(threshold / (1 - threshold)) - b) / a


def golden_limits(
    *,
    price: float,
    stop: float,
    account: float,
    cash: float,
    max_loss_pct: float | None,
    max_loss_usd: float | None,
    cap_pct: float | None,
    cap_usd: float | None,
    largest: float | None,
    buffer_pct: float,
    kelly: float | None,
    mean_loss: float | None,
    ladder_cap: float,
    correlated: float | None,
) -> dict[str, tuple[float | None, float | None]]:
    """Each limit's (money, units before whole units) as DT4 states them."""

    def stricter(pct: float | None, usd: float | None) -> float | None:
        best = None
        for v in (None if pct is None else pct / 100 * account, usd):
            if v is not None and (best is None or v < best):
                best = v
        return best

    risk = abs(price - stop)
    max_loss = stricter(max_loss_pct, max_loss_usd)
    money: dict[str, tuple[float | None, bool]] = {
        "max_loss": (max_loss, True),
        "position_cap": (stricter(cap_pct, cap_usd), False),
        "largest_order": (largest, False),
        "cash": (max(0.0, cash - buffer_pct / 100 * account), False),
        "kelly": (None if kelly is None or not mean_loss else kelly * account / mean_loss, True),
        "ladder": (None if max_loss is None else ladder_cap * max_loss, True),
    }
    if correlated is not None and max_loss is not None:
        money["correlated"] = (max(0.0, max_loss - correlated), True)
    out: dict[str, tuple[float | None, float | None]] = {}
    for key, (m, per_risk) in money.items():
        out[key] = (m, None if m is None else m / (risk if per_risk else price))
    return out


def golden_stop_flip(
    rows: list[tuple[str, float | None]], risk_rows: set[str], price: float, side: int
) -> float | None:
    """The stop where the smallest risk row's units equal the smallest value row's."""
    m_risk = None
    u_value = None
    for key, m in rows:
        if m is None:
            continue
        if key in risk_rows:
            m_risk = m if m_risk is None else min(m_risk, m)
        else:
            u = m / price
            u_value = u if u_value is None else min(u_value, u)
    if m_risk is None or u_value is None or m_risk <= 0 or u_value <= 0:
        return None
    return price - side * m_risk / u_value
