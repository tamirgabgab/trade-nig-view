r"""Exit rules for the Trade plan drawing (DT3, ADR 0124): a stop from a rule, a target as a
multiple of R, both on the symbol's tick, and the checks that refuse a plan with the reason and the
fix. A plan, not a guarantee: a gap fills past a stop.

With :math:`s = +1` long and :math:`-1` short, the entry :math:`E` and the plan's bar (the entry
anchor) :math:`t_0`:

* **Opening range, mid or edge** (intraday only): the ``opening_range`` indicator's high
  :math:`H` and low :math:`L` at :math:`t_0` (NaN until the range's last bar has closed), the stop
  at :math:`(H + L) / 2`, or at :math:`L` long and :math:`H` short.
* **Percent**: :math:`E (1 - s\,p/100)`.
* **K x ATR**: :math:`E - s\,K\,\text{ATR}_{14}(t_0)`, the ``atr`` indicator (Wilder) on the bars
  up to :math:`t_0`.
* **Price**: the price given (also the MAE/MFE rule's, read from the History tab).

The stop is rounded **away** from the entry to the tick :math:`\delta = 10^{-d}` (``decimals``):
:math:`\lfloor S/\delta \rfloor \delta` long, :math:`\lceil S/\delta \rceil \delta` short; the
target :math:`E + s\,R\,|E - S|` (or a price) to the **nearest** tick.

**Refusals**, each with its fix: the stop or the target on the wrong side of the entry; the target
already passed by the close at :math:`t_0`; the stop inside the spread, :math:`|E - S| / E <
m \cdot \text{spread}(t_0)` (the spread measured at that time of day, A2b; "not checked" without a
table or on daily bars); the entry's bar ending after its session's flat-by; an opening range still
forming, or asked on daily bars; no ATR yet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from app.analysis import session_clock as sc
from app.display import fmt
from app.indicators.catalog import CATALOG
from app.models.bars import BarFrame

StopRule = Literal["manual", "range_mid", "range_edge", "percent", "atr", "price"]
Side = Literal["long", "short"]
#: Floating error allowed when a price sits on the tick already.
EPS = 1e-9


@dataclass(frozen=True, slots=True)
class Refusal:
    code: Literal[
        "wrong_side_stop",
        "wrong_side_target",
        "target_passed",
        "inside_spread",
        "after_flat",
        "intraday_only",
        "range_forming",
        "no_atr",
        "not_a_price",
    ]
    reason: str
    fix: str


@dataclass(frozen=True, slots=True)
class Rule:
    stop: StopRule
    minutes: int = 15  # the opening range's length
    percent: float = 1.0
    k: float = 2.0  # x ATR(14)
    price: float | None = None  # the stop's price (rule "price")
    target_r: float | None = None  # the target as R (None: target_price, or the drawing's)
    target_price: float | None = None


@dataclass(frozen=True, slots=True)
class Spread:
    """The spread floor's check: ``checked`` with the spread (a fraction of the price) and the
    nearest stop that passes, or why not."""

    status: Literal["checked", "not_checked"]
    spread: float | None = None
    floor_stop: float | None = None
    note: str | None = None


@dataclass(frozen=True, slots=True)
class Exits:
    stop: float
    target: float
    refusals: tuple[Refusal, ...]
    spread: Spread
    range_high: float | None = None
    range_low: float | None = None
    atr: float | None = None


def tick_round(price: float, decimals: int, mode: Literal["down", "up", "nearest"]) -> float:
    """``price`` on the tick :math:`10^{-d}`: down, up or to the nearest."""
    scale = 10.0**decimals
    x = price * scale
    if mode == "nearest":
        return round(x) / scale
    return (math.floor(x + EPS) if mode == "down" else math.ceil(x - EPS)) / scale


@dataclass(frozen=True, slots=True)
class Context:
    """What the rules read at the plan's bar: the bars up to it, the symbol's decimals, the full
    spread at its time (a fraction; None: not measured) and why not, the floor's multiple of it,
    and its session's close and flat-by (UTC s; None on daily bars)."""

    past: BarFrame
    decimals: int
    spread: float | None
    spread_note: str | None
    multiple: float
    close: int | None
    flat: int | None


def _stop(  # noqa: PLR0911 - one return a rule
    rule: Rule, ctx: Context, entry: float, stop: float, sign: int
) -> tuple[float | None, Refusal | None, tuple[float | None, float | None, float | None]]:
    """The rule's raw stop, or a refusal; and the range's high and low and the ATR it read."""
    past = ctx.past
    if rule.stop in ("range_mid", "range_edge"):
        if past.session is None:
            return (
                None,
                Refusal(
                    "intraday_only",
                    "An opening range needs intraday bars.",
                    "Use %, K × ATR or a price on daily bars.",  # noqa: RUF001 - the UI's sign
                ),
                (None, None, None),
            )
        out = CATALOG["opening_range"].run(past, {"minutes": rule.minutes})
        hi, lo = float(out["high"][-1]), float(out["low"][-1])
        if not (math.isfinite(hi) and math.isfinite(lo)):
            return (
                None,
                Refusal(
                    "range_forming",
                    f"The {fmt(rule.minutes, 'count')}-minute opening range is still forming "
                    "at the entry.",
                    "Draw the entry after the range's last bar, or shorten the range.",
                ),
                (None, None, None),
            )
        mid = (hi + lo) / 2
        edge = lo if sign > 0 else hi
        return (mid if rule.stop == "range_mid" else edge), None, (hi, lo, None)
    if rule.stop == "percent":
        return entry * (1 - sign * rule.percent / 100), None, (None, None, None)
    if rule.stop == "atr":
        atr = float(CATALOG["atr"].run(past)["atr"][-1])
        if not math.isfinite(atr) or atr <= 0:
            return (
                None,
                Refusal(
                    "no_atr",
                    "ATR(14) has too few bars before the entry.",
                    "Move the entry later or use another rule.",
                ),
                (None, None, None),
            )
        return entry - sign * rule.k * atr, None, (None, None, atr)
    if rule.stop == "price" and rule.price is not None:
        return rule.price, None, (None, None, None)
    return stop, None, (None, None, None)


def exits(rule: Rule, ctx: Context, entry: float, target: float, stop: float, side: Side) -> Exits:
    """The stop and target of ``rule`` for a ``side`` plan at ``entry`` (the drawing's ``target``
    and ``stop`` stand for "keep"), rounded to the tick, with every refusal that applies."""
    sign = 1 if side == "long" else -1
    raw, refused, (hi, lo, atr) = _stop(rule, ctx, entry, stop, sign)
    refusals: list[Refusal] = [] if refused is None else [refused]
    manual = rule.stop == "manual"
    new_stop = (
        stop
        if raw is None or manual
        else tick_round(raw, ctx.decimals, "down" if sign > 0 else "up")
    )
    if rule.target_r is not None:
        new_target = tick_round(
            entry + sign * rule.target_r * abs(entry - new_stop), ctx.decimals, "nearest"
        )
    elif rule.target_price is not None:
        new_target = tick_round(rule.target_price, ctx.decimals, "nearest")
    else:
        new_target = target
    if sign * (entry - new_stop) <= 0:
        refusals.append(
            Refusal(
                "wrong_side_stop",
                f"The stop is {'above' if sign > 0 else 'below'} the entry of a {side} plan.",
                f"Put the stop {'below' if sign > 0 else 'above'} the entry.",
            )
        )
    if sign * (new_target - entry) <= 0:
        refusals.append(
            Refusal(
                "wrong_side_target",
                f"The target is {'below' if sign > 0 else 'above'} the entry of a {side} plan.",
                f"Put the target {'above' if sign > 0 else 'below'} the entry.",
            )
        )
    if min(new_stop, new_target) <= 0:
        refusals.append(
            Refusal(
                "not_a_price",
                "The rule puts the stop or the target at or below zero: not a price.",
                "Use a smaller R multiple, or a nearer stop.",
            )
        )
    last = float(ctx.past.close[-1])
    if sign * (last - new_target) >= 0 and sign * (new_target - entry) > 0:
        refusals.append(
            Refusal(
                "target_passed",
                "The last close is already beyond the target.",
                "Move the target past the last close, or the entry to before the move.",
            )
        )
    if ctx.flat is not None and ctx.close is not None:
        t0 = int(ctx.past.time[-1])
        # The entry's bar ending at flat-by leaves no bar to hold: refused, as the Plan tab's clock.
        if t0 >= ctx.close or min(t0 + sc.step_of(ctx.past.time), ctx.close) >= ctx.flat:
            refusals.append(
                Refusal(
                    "after_flat",
                    "The entry is at or after flat-by: the plan would be flat before it starts.",
                    "Draw the entry earlier, or set flat-by in Settings › Day trading.",  # noqa: RUF001
                )
            )
    spread = _spread(ctx, entry, sign)
    if (
        spread.status == "checked"
        and spread.floor_stop is not None
        and sign * (new_stop - spread.floor_stop) > 0
        and sign * (entry - new_stop) > 0
    ):
        refusals.append(
            Refusal(
                "inside_spread",
                "The stop is too close to the entry for the spread at that time of day.",
                "Move the stop to the floor or beyond it.",
            )
        )
    return Exits(new_stop, new_target, tuple(refusals), spread, hi, lo, atr)


def _spread(ctx: Context, entry: float, sign: int) -> Spread:
    """The floor: the nearest stop at least ``multiple x spread`` from the entry, on the tick away
    from it."""
    if ctx.spread is None:
        return Spread("not_checked", note=ctx.spread_note)
    gap = ctx.multiple * ctx.spread
    floor = tick_round(entry * (1 - sign * gap), ctx.decimals, "down" if sign > 0 else "up")
    return Spread("checked", spread=ctx.spread, floor_stop=floor)
