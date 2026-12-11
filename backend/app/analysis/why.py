r"""The "why" card and what would change the decision (DT12, ADR 0132). Pure: it reads DT11's
fitted model and map, DT4's size and DT5's verdict, and moves none of their numbers.

**The terms** (idea e). DT11's stacked model at the origin's raw inputs :math:`r` is

.. math:: L = \beta_0 + \sum_k \Big(\sum_c \beta_{kc}\, x_{kc} + \gamma_k u_k\Big), \qquad
   x_{kc} = \frac{r_{kc} - \mu_{kc}}{s_{kc}}

(:math:`x = 0` and :math:`u_k = 1` when source :math:`k` is unknown; :math:`\gamma_k` only when
its training rows had an unknown value). Each term is exact and they add up to the log-odds;
:math:`\hat p = \sigma(L)` before the calibration, :math:`p = g(\hat p)` after it. A calibration
map does not split into terms, so the card shows it as its own step.

**The threshold.** The decision is :math:`p \ge \theta` with :math:`\theta = 1/(1+R)`, the
break-even hit rate before costs: at or above it the probability *reaches* break-even.

**Inverting the map.** Platt, :math:`g(s) = \sigma(a\,\operatorname{logit} s + b)` with
:math:`s` clipped to :math:`[\epsilon, 1-\epsilon]`: for :math:`a > 0` and :math:`\theta` inside
:math:`g`'s image, exactly :math:`L^* = (\operatorname{logit}\theta - b)/a`. Isotonic, linear
between its knots :math:`(s_j, g_j)` and flat beyond them: the first :math:`s` where
:math:`g(s) \ge \theta` (between the knots :math:`j-1, j` with :math:`g_{j-1} < \theta \le g_j`)
is :math:`s_j^- + (\theta - g_{j-1})(s_j - s_{j-1})/(g_j - g_{j-1})`; when :math:`\theta` is the
level of a flat step, every :math:`s` on it gives :math:`p = \theta`, and the crossing is that
range. :math:`\theta \le g` everywhere: always reaches; above :math:`g` everywhere: never.

**One input** (idea f). With the others fixed, :math:`L` is linear in a column's raw value
(:math:`r^* = \mu + s (L^* - L_{\text{rest}})/\beta`), or quadratic in the session's share gone
(its two columns, :math:`f` and :math:`(f - \tfrac12)^2`, move together): solved exactly, then
kept to the input's own range. A weight 0 never moves it; a flag is toggled.

**The close and the range.** :math:`p` as a function of the last bar's close (or of its wicks'
multiple :math:`k`) is neither monotone nor continuous (F1's P(up) is a share of residuals, the
volatility rank and a setup's flag are steps), so a bisection between the two ends could miss a
flip. ``scan`` walks a grid out from the actual value on each side and bisects the first bracket
whose decision differs, to the stated tolerance; with none in the range it says so.

**The stop where the binding limit changes.** Every risk row of DT4 allows :math:`m_i/\rho` units
and every other row :math:`m_j/P`, so the smallest risk row binds while
:math:`\min_i m_i/\rho \le \min_j m_j/P`, and the binding row changes exactly at
:math:`\rho^* = \min_i m_i \,/\, \min_j (m_j/P)` (before whole units).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.analysis import calibration as cb
from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.models.bars import FloatArray
from app.models.settings import CheckSettings, SizingSettings

#: A probability's logit lies in [LOGIT_LO, LOGIT_HI] (DT11's clip).
LOGIT_LO = math.log(cb.EPS / (1 - cb.EPS))
LOGIT_HI = -LOGIT_LO


def reaches(p: float, threshold: float) -> bool:
    """The decision: ``p`` at or above the threshold."""
    return p >= threshold


# --- the terms ----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Term:
    source: int
    column: int  # the column's place inside its source
    raw: float  # NaN: unknown
    x: float  # standardised (0 when unknown)
    beta: float
    mean: float  # the training rows' mean and deviation of the raw column
    scale: float

    @property
    def value(self) -> float:
        return self.beta * self.x


@dataclass(frozen=True, slots=True)
class Flag:
    source: int
    gamma: float
    unknown: bool

    @property
    def value(self) -> float:
        return self.gamma if self.unknown else 0.0


@dataclass(frozen=True, slots=True)
class Terms:
    intercept: float
    terms: tuple[Term, ...]
    flags: tuple[Flag, ...]

    @property
    def log_odds(self) -> float:
        return math.fsum(
            [self.intercept, *(t.value for t in self.terms), *(f.value for f in self.flags)]
        )


def terms(stack: cb.Stack, raw: FloatArray) -> Terms:
    """The model's terms at one row of raw columns (module docstring)."""
    out: list[Term] = []
    flags: list[Flag] = []
    at = 1
    for k, cols, flagged, mu, sd in zip(
        stack.sources, stack.columns, stack.flagged, stack.mean, stack.scale, strict=True
    ):
        r = raw[cols]
        unknown = not bool(np.isfinite(r).all())
        x = np.zeros(len(cols)) if unknown else (r - mu) / sd
        out.extend(
            Term(
                k,
                c,
                float(r[c]),
                float(x[c]),
                float(stack.beta[at + c]),
                float(mu[c]),
                float(sd[c]),
            )
            for c in range(len(cols))
        )
        at += len(cols)
        if flagged:
            flags.append(Flag(k, float(stack.beta[at]), unknown))
            at += 1
    return Terms(float(stack.beta[0]), tuple(out), tuple(flags))


# --- inverting the calibration ------------------------------------------------------------------

CrossingKind = Literal["point", "range", "always", "never"]


@dataclass(frozen=True, slots=True)
class Crossing:
    """Where the stacked log-odds meets the threshold: ``lo`` to ``hi`` (equal for a point); at
    and above ``lo`` the decision reaches it. ``always``/``never``: no log-odds changes it."""

    kind: CrossingKind
    lo: float = math.nan
    hi: float = math.nan
    rising: bool = True  # Platt with a < 0: the decision reaches at and below ``lo``


def _logit(s: float) -> float:
    return math.inf if s >= 1 else -math.inf if s <= 0 else math.log(s / (1 - s))


def crossing(cal: cb.Calibrator, threshold: float) -> Crossing:  # noqa: PLR0911 - each case
    """The log-odds at which the calibrated probability meets ``threshold`` (module docstring)."""
    if isinstance(cal.model, cb.Platt):
        m = cal.model
        ends = cb.platt_predict(m, np.array([cb.EPS, 1 - cb.EPS]))
        if threshold <= float(ends.min()):
            return Crossing("always")
        if threshold > float(ends.max()):
            return Crossing("never")
        star = (_logit(threshold) - m.b) / m.a  # a != 0 here: a flat map has one level
        return Crossing("point", star, star, rising=m.a > 0)
    knots, levels = cal.model.x, cal.model.y
    if threshold <= levels[0]:
        return Crossing("always")
    if threshold > levels[-1]:
        return Crossing("never")
    j = int(np.argmax(levels >= threshold))  # g[j-1] < threshold <= g[j]
    s0, s1, g0, g1 = knots[j - 1], knots[j], levels[j - 1], levels[j]
    lo = _logit(float(s0 + (threshold - g0) * (s1 - s0) / (g1 - g0)))
    if g1 != threshold:
        return Crossing("point", lo, lo)
    k = j  # a flat step at the threshold: every score on it gives p == threshold
    while k + 1 < len(levels) and levels[k + 1] == threshold:
        k += 1
    hi = math.inf if k == len(levels) - 1 else _logit(float(knots[k]))
    return Crossing("range" if hi > lo else "point", lo, hi)


# --- one input ----------------------------------------------------------------------------------


def quadratic_roots(a: float, b: float, c: float) -> list[float]:
    """The real roots of a u² + b u + c (ascending); a linear one when a is 0."""
    if a == 0:
        return [] if b == 0 else [-c / b]
    disc = b * b - 4 * a * c
    if disc < 0:
        return []
    q = -0.5 * (b + math.copysign(math.sqrt(disc), b))  # the stable form
    roots = [q / a] if q == 0 else [q / a, c / q]
    return sorted(set(roots))


def in_range(xs: Sequence[float], lo: float, hi: float) -> list[float]:
    return [x for x in xs if lo <= x <= hi]


# --- the scan -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Flip:
    """The decision flips between ``before`` (the actual one) and ``at`` (the other)."""

    before: float
    at: float


def _bisect(decide: Callable[[float], bool], a: float, b: float, side: bool, tol: float) -> Flip:
    """``decide(a) == side`` and ``decide(b) != side``: halve until ``|b - a| <= tol``."""
    while abs(b - a) > tol:
        mid = 0.5 * (a + b)
        if mid in (a, b):  # no float between them
            break
        if decide(mid) == side:
            a = mid
        else:
            b = mid
    return Flip(a, b)


def scan(
    decide: Callable[[float], bool],
    x0: float,
    end: float,
    now: bool,
    steps: int,
    tol: float,
) -> Flip | None:
    """The nearest flip from ``x0`` towards ``end`` (module docstring): a grid of ``steps``
    points, then a bisection of the first bracket; None with no flip on the grid."""
    prev = x0
    for i in range(1, steps + 1):
        x = end if i == steps else x0 + (end - x0) * i / steps  # the end exactly, not an ulp past
        if decide(x) != now:
            return _bisect(decide, prev, x, now, tol)
        prev = x
    return None


# --- the size -----------------------------------------------------------------------------------

#: DT4's rows sized by the risk a unit (the rest by the price).
RISK_ROWS: frozenset[ps.LimitId] = frozenset({"max_loss", "kelly", "ladder", "correlated"})


@dataclass(frozen=True, slots=True)
class StopFlip:
    """The stop where the binding row changes (before whole units), from ``now`` to ``to``."""

    stop: float | None
    risk: float | None
    now: Literal["risk", "price"] | None  # which kind of row binds at the drawing's stop
    risk_row: ps.LimitId | None  # the smallest risk row
    price_row: ps.LimitId | None  # the smallest value row
    why: str | None  # no flip: why


def stop_flip(sized: ps.Size, stop: float, side: int, refuse_at: float | None = None) -> StopFlip:
    """The crossover of the risk rows and the value rows (module docstring); none past
    ``refuse_at``, the stop where reward:risk refuses (the size is 0 there; DT16, DT-D5)."""
    risk_rows = [r for r in sized.rows if r.id in RISK_ROWS and r.money is not None]
    value_rows = [r for r in sized.rows if r.id not in RISK_ROWS and r.money is not None]
    if (sized.price - stop) * side <= 0:
        return StopFlip(None, None, None, None, None, "the stop is on the wrong side of the entry")
    if not risk_rows or not value_rows:
        return StopFlip(None, None, None, None, None, "no limit of the other kind is on")
    r = min(risk_rows, key=lambda x: x.money or 0.0)
    v = min(value_rows, key=lambda x: x.money or 0.0)
    m_risk, units_value = r.money or 0.0, (v.money or 0.0) / sized.price
    units_risk = m_risk / ((sized.price - stop) * side)
    order = [row.id for row in sized.rows]  # a tie binds the earlier row, as the size does
    first = order.index(r.id) < order.index(v.id)
    now: Literal["risk", "price"] = (
        "risk" if units_risk < units_value or (units_risk == units_value and first) else "price"
    )
    if units_value <= 0 or m_risk <= 0:
        return StopFlip(None, None, now, r.id, v.id, "a limit allows nothing: no stop changes it")
    star = m_risk / units_value
    stop = sized.price - side * star
    if stop <= 0:
        return StopFlip(None, star, now, r.id, v.id, "only a stop at or below zero would")
    if refuse_at is not None and star > (sized.price - refuse_at) * side:
        why = "reward:risk refuses first: at that stop the size is 0"
        return StopFlip(None, star, now, r.id, v.id, why)
    return StopFlip(stop, star, now, r.id, v.id, None)


def stop_for_reward_risk(price: float, target: float, side: int, minimum: float) -> float | None:
    """The stop at which reward:risk equals ``minimum``: farther from the entry it blocks."""
    reward = (target - price) * side
    if reward <= 0 or minimum <= 0:
        return None
    return price - side * reward / minimum


# --- the check ----------------------------------------------------------------------------------

RuleState = Literal["pass", "block", "warn", "off", "unchecked"]
Op = Literal["<=", ">=", ">", "=="]


@dataclass(frozen=True, slots=True)
class Rule:
    code: pt.Code
    state: RuleState
    value: float | None
    threshold: float | None
    op: Op
    kind: Literal["money", "ratio", "count", "number", "fraction", "price", "none"]
    note: str | None = None

    @property
    def margin(self) -> float | None:
        """Room left to the threshold (negative: past it)."""
        if self.value is None or self.threshold is None:
            return None
        return self.threshold - self.value if self.op == "<=" else self.value - self.threshold


def rules(
    ticket: pt.Ticket,
    entries: Sequence[pt.Entry],
    info_window: tuple[float, float] | str,
    account: float,
    sizing: SizingSettings,
    s: CheckSettings,
    verdict: pt.Verdict,
) -> list[Rule]:
    """Every rule of DT5's check with its value and threshold; the state is the verdict's own
    (a reason that blocks or warns), so the card never disagrees with the check."""
    found = {r.code: r for r in verdict.reasons}

    def state(codes: Sequence[pt.Code], on: bool) -> RuleState:
        for c in codes:
            if c in found:
                return "block" if found[c].block else "warn"
        return "pass" if on else "off"

    risk = (ticket.entry - ticket.stop) * ticket.side
    max_loss = ps.stricter(sizing.max_loss_pct, sizing.max_loss_usd, account)
    bet = [e for e in entries if not e.closed]  # a trade closed today is not in it (DT-D2)
    day_limit = ps.stricter(s.day_loss_pct, s.day_loss_usd, account)
    today = [e for e in entries if e.today]
    same = [e for e in bet if e.today and e.symbol == ticket.symbol and e.side == ticket.side]
    rr = (ticket.target - ticket.entry) * ticket.side / risk if risk > 0 else None
    age = None if ticket.price_age is None else ticket.price_age / 60
    out = [
        Rule("stop_side", state(["stop_side"], True), risk, 0.0, ">", "price"),
        Rule(
            "max_loss",
            state(["max_loss"], max_loss is not None),
            verdict.loss,
            max_loss,
            "<=",
            "money",
        ),
        Rule(
            "reward_risk", state(["reward_risk"], True), rr, sizing.min_reward_risk, ">=", "ratio"
        ),
        Rule(
            "day_risk",
            state(["day_risk"], day_limit is not None),
            verdict.day_risk,
            day_limit,
            "<=",
            "money",
        ),
        Rule(
            "trades",
            state(["trades"], s.trades_a_day is not None),
            len(today) + 1,
            s.trades_a_day,
            "<=",
            "count",
        ),
    ]
    if isinstance(info_window, tuple):
        out.append(Rule("window", state(["window", "closed"], True), None, None, "==", "none"))
    elif info_window == "unchecked":
        out.append(Rule("window", "unchecked", None, None, "==", "none"))
    elif info_window == "closed":
        out.append(Rule("window", state(["closed"], True), None, None, "==", "none"))
    else:
        out.append(Rule("window", "pass", None, None, "==", "none", "a coin trades all day"))
    out += [
        Rule("duplicate", state(["duplicate"], True), len(same), 0, "<=", "count"),
        Rule(
            "price_age",
            state(["price_age", "no_price"], True),
            age,
            sizing.quote_max_age_min,
            "<=",
            "number",
        ),
        Rule(
            "kelly", state(["kelly"], ticket.kelly is not None), ticket.kelly, 0.0, ">", "fraction"
        ),
        Rule(
            "ladder",
            state(["ladder"], max_loss is not None and ticket.cap < 1),
            verdict.loss,
            None if max_loss is None else ticket.cap * max_loss,
            "<=",
            "money",
        ),
        Rule(
            "correlated",
            state(["correlated"], max_loss is not None and bool(bet)),
            verdict.correlated,
            max_loss,
            "<=",
            "money",
            None
            if verdict.correlated > verdict.loss or not bet
            else "no correlated entry adds to its loss (the max loss rule covers it)",
        ),
        Rule(
            "size",
            ("warn" if verdict.exit else "block")  # an exit only warns, as the check does
            if ticket.units <= 0 and "size" not in found
            else state(["size"], True),
            ticket.units,
            0.0,
            ">",
            "number",
            "the size is 0: the check names the rule that blocks"
            if ticket.units <= 0 and "size" not in found
            else None,
        ),
    ]
    if verdict.exit:
        out.insert(0, Rule("exit", "warn", None, None, "==", "none"))
    return out
