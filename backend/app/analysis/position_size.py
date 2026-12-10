r"""Sizing a trade (DT4, ADR 0126): the smallest of the limits, Kelly from the lower bound of the
edge, and the evidence ladder. Pure; every number comes from its inputs.

**The limits.** With :math:`A` the account, :math:`P` the price sized at, :math:`\rho = |P - S|`
the risk a unit (the stop :math:`S`) and a limit given in % and in $ taken as the stricter
(:math:`\min(pA, D)`, either off), the units each limit allows are

* max loss :math:`M`: :math:`M / \rho`;
* the position cap :math:`V`: :math:`V / P`;
* the largest order :math:`O`: :math:`O / P`;
* the cash after the buffer :math:`b`: :math:`\max(0, \text{cash} - bA) / P`;
* Kelly :math:`K` (below): :math:`K A / \rho`;
* the ladder's cap :math:`c_\ell`: :math:`c_\ell M / \rho`;
* the correlated bet: :math:`\max(0, M - \sum_j \rho^+_j L_j) / \rho` (below).

The size is the smallest (whole units, a coin's in fractions), and the row that gave it is the
binding one. A row with no value (off, not computed) does not bind.

**Kelly from the lower bound** (idea h). On the firings that hit a side, with :math:`\bar W` the
mean net R of the target exits, :math:`\bar L < 0` of the stop exits, :math:`b = \bar W / |\bar L|`
and :math:`\underline p` the lower end of the hit rate's Wilson interval (DT1's, widened by Šidák):

.. math::
    f = \phi \cdot \max\!\left(0,\ \underline p - \frac{1 - \underline p}{b}\right)

the share of the account a loss may take, with :math:`\phi` the user's fraction (½). A loss costs
:math:`|\bar L|` R on average, so the money at risk to the stop is :math:`K A` with
:math:`K = f / |\bar L|`. Exits hitting neither side are not in the edge; their share is shown.

**The evidence ladder** (idea i). Strong when :math:`n \ge n_s`, the interval's width
:math:`\le w_s`, the recent window agrees and PBO :math:`\le \pi_s`; moderate likewise with
:math:`n_m, w_m, \pi_m`; thin otherwise. :math:`n` counts the firings that hit a side (the
interval's own sample). The recent window agrees when it has at least :math:`r` such firings and
its hit rate lies inside the all-history interval. A criterion with no value (PBO not measured)
is skipped; no history at all is thin.

**The correlated bet** (idea j). The new ticket's own loss :math:`L` plus each open position's
loss at its stop :math:`L_j \ge 0` times :math:`\rho^+_j = \max(0, s\, s_j\, \rho_j)`, with
:math:`\rho_j` the correlation of the two symbols' daily returns and :math:`s` the sides: a
position on the same bet adds its loss, a hedge adds nothing; a correlation not measured counts
:math:`\rho^+_j = 1`, the cautious side (``pre_trade.open_bet``). Since :math:`\rho^+ \ge 0`
this can only shrink a size, never grow it.

**The fresh price.** An immediate entry is sized at the worse of the plan's price and a fresh one
for its side (long: the higher; short: the lower); a resting order at its own price. Sized there,
a reward:risk :math:`|T - P| / \rho` under the minimum is refused: the move already happened.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray
from app.models.settings import SizingSettings

LimitId = Literal[
    "max_loss", "position_cap", "largest_order", "cash", "kelly", "ladder", "correlated"
]
Level = Literal["thin", "moderate", "strong"]
#: Floats within this relative distance of a whole number are that number (3p / p).
WHOLE = 1e-12


def stricter(pct: float | None, usd: float | None, account: float) -> float | None:
    """The stricter of a % of ``account`` and a $ amount; None when both are off."""
    values = [v for v in (None if pct is None else pct / 100 * account, usd) if v is not None]
    return min(values) if values else None


def stricter_floor(pct: float | None, usd: float | None, base: float) -> float | None:
    """The stricter of two minimums, a % of ``base`` and a $ amount: the larger; None when both
    are off."""
    values = [v for v in (None if pct is None else pct / 100 * base, usd) if v is not None]
    return max(values) if values else None


def whole(units: float, fractional: bool) -> float:
    """Whole units (a ratio within 1e-12 of a whole number is that number), or as they are."""
    if fractional or not math.isfinite(units):
        return max(units, 0.0)
    return float(max(math.floor(units * (1 + WHOLE)), 0))


def kelly_lower(p_low: float, b: float, fraction: float) -> float:
    r"""The share of the account a loss may take: :math:`\phi\max(0, \underline p - (1-\underline
    p)/b)`; 0 when ``b`` is not positive."""
    if not (b > 0 and math.isfinite(b) and math.isfinite(p_low)):
        return 0.0
    return fraction * max(0.0, p_low - (1 - p_low) / b)


@dataclass(frozen=True, slots=True)
class Edge:
    """DT1's numbers of the drawing's last History Run (all history and the recent window)."""

    target: int  # target exits
    stop: int  # stop exits (both-level bars included)
    neither: int
    low: float | None  # the hit rate's interval, widened
    high: float | None
    win: float | None  # mean net R of the target exits
    loss: float | None  # mean net R of the stop exits (negative)
    recent_target: int
    recent_stop: int
    pbo: float | None = None

    @property
    def sides(self) -> int:
        return self.target + self.stop

    @property
    def recent_hit(self) -> float | None:
        n = self.recent_target + self.recent_stop
        return self.recent_target / n if n else None


@dataclass(frozen=True, slots=True)
class Criterion:
    name: Literal["firings", "width", "agreement", "pbo"]
    value: float | None  # None: not measured (skipped)
    moderate: bool | None  # met for moderate (None: skipped)
    strong: bool | None


@dataclass(frozen=True, slots=True)
class Ladder:
    level: Level
    cap: float  # the share of the max loss allowed
    criteria: tuple[Criterion, ...]  # empty: no history run


def ladder(edge: Edge | None, s: SizingSettings) -> Ladder:
    """The evidence level of ``edge`` (module docstring) and its cap."""
    caps = {"thin": s.cap_thin, "moderate": s.cap_moderate, "strong": s.cap_strong}
    if edge is None:
        return Ladder("thin", caps["thin"], ())
    n = edge.sides
    width = None if edge.low is None or edge.high is None else edge.high - edge.low
    hit = edge.recent_hit
    recent_n = edge.recent_target + edge.recent_stop
    agrees = (
        hit is not None
        and recent_n >= s.recent_min
        and edge.low is not None
        and edge.high is not None
        and edge.low <= hit <= edge.high
    )
    criteria = (
        Criterion("firings", n, n >= s.moderate_n, n >= s.strong_n),
        Criterion(
            "width",
            width,
            width is not None and width <= s.moderate_width,
            width is not None and width <= s.strong_width,
        ),
        Criterion("agreement", hit, agrees, agrees),
        Criterion(
            "pbo",
            edge.pbo,
            None if edge.pbo is None else edge.pbo <= s.moderate_pbo,
            None if edge.pbo is None else edge.pbo <= s.strong_pbo,
        ),
    )
    level: Level = "thin"
    if all(c.moderate is not False for c in criteria):
        level = "moderate"
        if all(c.strong is not False for c in criteria):
            level = "strong"
    return Ladder(level, caps[level], criteria)


@dataclass(frozen=True, slots=True)
class OpenRisk:
    """An open position or today's entry: its side and its loss at the stop (money, at least 0)."""

    symbol: str
    side: int  # 1 long, -1 short
    loss: float


def correlated_loss(side: int, open_: Sequence[OpenRisk], rho: Sequence[float]) -> float:
    r""":math:`\sum_j \max(0, s\,s_j\,\rho_j)\,L_j`: what the open positions add to the new bet."""
    return float(sum(max(0.0, side * o.side * r) * o.loss for o, r in zip(open_, rho, strict=True)))


def correlation(a: FloatArray, b: FloatArray) -> float:
    """Pearson's correlation of two aligned return series (NaN with under 2 pairs or no spread)."""
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 2:  # noqa: PLR2004 - a correlation needs two points
        return math.nan
    x, y = a[ok] - a[ok].mean(), b[ok] - b[ok].mean()
    den = math.sqrt(float(x @ x) * float(y @ y))
    return float(x @ y) / den if den > 0 else math.nan


@dataclass(frozen=True, slots=True)
class Row:
    id: LimitId
    money: float | None  # the limit's money: a loss for the risk rows, a value for the others
    units: float | None  # None: off or not computed


@dataclass(frozen=True, slots=True)
class Size:
    price: float  # what it is sized at
    rr: float  # reward:risk there
    units: float
    binding: LimitId | None  # None: refused, or no limit is on
    rows: tuple[Row, ...]
    kelly: float | None  # f, the share of the account a loss may take (None: no history)
    ladder: Ladder
    refused: Literal["stop_side", "reward_risk"] | None
    resized: bool  # the fresh price moved the price sized at


def reward_risk_ok(rr: float, minimum: float) -> bool:
    """Whether a reward to risk reaches the minimum; a ratio of prices on a tick that equals it
    (1.71 / 1.14 = 1.5) may land a float's width under it, so it is compared at a relative 1e-9."""
    return rr >= minimum * (1 - 1e-9)


def sized_price(entry: float, side: int, fresh: float | None, immediate: bool) -> float:
    """An immediate entry: the worse of the plan's price and ``fresh`` for the side; else as is."""
    if not immediate or fresh is None:
        return entry
    return max(entry, fresh) if side == 1 else min(entry, fresh)


def size(
    *,
    side: int,
    entry: float,
    stop: float,
    target: float,
    fresh: float | None,
    immediate: bool,
    account: float,
    cash: float,
    s: SizingSettings,
    edge: Edge | None,
    open_: Sequence[OpenRisk] = (),
    rho: Sequence[float] = (),
    fractional: bool = False,
    kelly_rows: bool = True,
) -> Size:
    """The size of one entry (module docstring). ``kelly_rows`` False: a model's ticket, which
    has no setup history (no Kelly or ladder row)."""
    price = sized_price(entry, side, fresh, immediate)
    risk = (price - stop) * side
    rr = (target - price) * side / risk if risk > 0 else math.nan
    lad = ladder(edge, s)
    kelly = None
    if edge is not None and edge.low is not None and edge.win is not None and edge.loss:
        f = kelly_lower(edge.low, edge.win / abs(edge.loss), s.kelly_fraction)
        kelly = f if s.kelly_fraction > 0 else None
    max_loss = stricter(s.max_loss_pct, s.max_loss_usd, account)
    money: list[tuple[LimitId, float | None, bool]] = [  # (id, money, per risk)
        ("max_loss", max_loss, True),
        ("position_cap", stricter(s.position_cap_pct, s.position_cap_usd, account), False),
        ("largest_order", s.largest_order_usd, False),
        ("cash", max(0.0, cash - s.cash_buffer_pct / 100 * account), False),
    ]
    if kelly_rows:
        k_money = None
        if kelly is not None and edge is not None and edge.loss:
            k_money = kelly * account / abs(edge.loss)
        money.append(("kelly", k_money, True))
        money.append(("ladder", None if max_loss is None else lad.cap * max_loss, True))
    if open_ and max_loss is not None:
        money.append(("correlated", max(0.0, max_loss - correlated_loss(side, open_, rho)), True))
    rows = tuple(
        Row(
            i,
            m,
            None
            if m is None or (per_risk and not risk > 0)
            else whole(m / (risk if per_risk else price), fractional),
        )
        for i, m, per_risk in money
    )
    if not risk > 0:
        return Size(price, rr, 0.0, None, rows, kelly, lad, "stop_side", price != entry)
    on = [r for r in rows if r.units is not None]
    best = min(on, key=lambda r: r.units or 0.0) if on else None
    if not reward_risk_ok(rr, s.min_reward_risk):
        return Size(price, rr, 0.0, None, rows, kelly, lad, "reward_risk", price != entry)
    units = 0.0 if best is None else best.units or 0.0
    binding = None if best is None else best.id
    return Size(price, rr, units, binding, rows, kelly, lad, None, price != entry)


#: Common daily returns a correlation needs; under it it is not measured (DT16, DT-D6).
MIN_RHO_RETURNS = 20


def daily_rho(a: BarFrame, b: BarFrame, days: int, upto: int) -> float:
    r"""The correlation of two symbols' daily close-to-close returns over the last ``days`` days
    both traded, from the bars that opened by ``upto`` (UTC s): no later bar is read. NaN (not
    measured) under ``MIN_RHO_RETURNS`` common returns: 2 returns always give +-1."""

    def closes(f: BarFrame) -> dict[int, float]:
        n = int(np.searchsorted(f.time, upto, side="right"))
        return dict(
            zip((f.time[:n] // SECONDS_PER_DAY).tolist(), f.close[:n].tolist(), strict=True)
        )

    ca, cb = closes(a), closes(b)
    common = sorted(set(ca) & set(cb))[-(days + 1) :]
    if len(common) < MIN_RHO_RETURNS + 1:
        return math.nan
    x = np.array([ca[d] for d in common])
    y = np.array([cb[d] for d in common])
    return correlation(np.diff(np.log(x)), np.diff(np.log(y)))
