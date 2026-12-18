r"""A variant of a paper agent that the chat proposes, against the agent (XY11, ADR 0185).

**The gate.** An agent's only walk-forward and holdout returns are its saved models' records
(AG5, ``app.agent.record``): each model's family walked forward to its holdout, then the model on
the holdout, as daily returns; the account's record is their weighted mean each day
(``evaluate.combined_days`` with ``evaluate.model_weights``, the band's); fixed weights as
:math:`\sum_i w_i r_i / 100` each day (what they leave is cash at 0). A variant changes the
models and the weights only (the user's answer 1): the limits, the capital and the profile move
no return of a record, so they are never proposed. No record, no card.

**The comparison.** The two records on the days both have, cut at the latest of every model's
holdout (on both sides): a day before it is out of sample for every model (its walk-forward or
its holdout), a day from it is in the holdout of every model. Each part's total return
:math:`\prod (1 + r_d) - 1`, its annual Sharpe (``evaluate.sharpe_out``: from 60 returns) and its
deepest drawdown :math:`\min_t E_t / \max(1, E_0, \dots, E_t) - 1` on :math:`E_t = \prod_{d \le
t} (1 + r_d)`. The two equity curves, thinned to at most :data:`POINTS` for the card.

**Counting.** Each variant the user applies is a trial of the agent it changes
(``trials.record`` under ``agents.VARIANTS``, its annual Sharpe on all the days): the card shows
the Deflated Sharpe of the variant's returns with :math:`N` the variants so far, this one
included (B4's ``deflated_sharpe``, the trials' variance per session).
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Callable, Mapping
from datetime import date

import numpy as np
from pydantic import BaseModel, Field

from app.agent.definition import AgentDefinition
from app.agent.evaluate import MIN_RETURNS, combined_days, model_weights, sharpe_out
from app.agent.record import RecordState
from app.backtest import evaluation as stats
from app.backtest.portfolio import drawdown
from app.backtest.rolling import SESSIONS
from app.models.bars import FloatArray

#: The most points of each curve a card keeps (it is stored with the conversation).
POINTS = 300
EPOCH = date(1970, 1, 1).toordinal()


class NotReadyError(ValueError):
    """A model's record is not computed yet (or failed): no card."""


class Part(BaseModel):
    days: int
    total_return: float | None = Field(description="A fraction (0.12 is 12 %)")
    sharpe: float | None = Field(description="Annual; null under 60 returns")
    max_drawdown: float | None = Field(description="A fraction, 0 or below")


class Side(BaseModel):
    out_of_sample: Part
    holdout: Part


class Compared(BaseModel):
    current: Side
    proposed: Side
    holdout_from: date = Field(description="The first day in every model's holdout")
    days: list[int] = Field(description="The curves' days (days since 1970-01-01), thinned")
    current_curve: list[float] = Field(description="The current's equity from 1")
    proposed_curve: list[float] = Field(description="The variant's equity from 1")
    exact: bool = Field(description="Every record walked as its leaderboard run was")
    sharpe: float = Field(description="The variant's annual Sharpe on all the days (its trial)")
    variants: int = Field(description="N: the variants of this agent so far, this one included")
    dsr: float | None = Field(description="The variant's Deflated Sharpe among them")


def _part(r: FloatArray) -> Part:
    if len(r) == 0:
        return Part(days=0, total_return=None, sharpe=None, max_drawdown=None)
    equity = np.cumprod(1 + r)
    return Part(
        days=len(r),
        total_return=float(equity[-1] - 1),
        sharpe=sharpe_out(r).annual,
        max_drawdown=float(drawdown(equity, 1.0).min()),
    )


def _states(
    definition: AgentDefinition, records: Callable[[str], RecordState]
) -> list[tuple[RecordState, float]]:
    states: list[tuple[RecordState, float]] = []
    for name, w in model_weights(definition).items():
        state = records(name)
        if state.status != "ready" or state.record is None:
            why = state.note if state.status == "failed" else "ask again in a few minutes"
            raise NotReadyError(f"Computing the record of {name}: {why}")
        states.append((state, w))
    return states


def _combined(
    definition: AgentDefinition, states: list[tuple[RecordState, float]]
) -> tuple[list[int], FloatArray]:
    r"""The record at the account's weights: fixed weights as :math:`\sum_i w_i r_i / 100` over the
    models with a return that day (the rest is cash at 0, which a weighted mean would hide), the
    others as the band's weighted mean."""
    if definition.weighting != "fixed":
        return combined_days(states)
    by_day: dict[int, float] = {}
    for state, w in states:
        assert state.record is not None  # noqa: S101 - ready (_states)
        for d, r in zip(state.record.days, state.record.returns, strict=True):
            by_day[d] = by_day.get(d, 0.0) + w * r / 100
    days = sorted(by_day)
    return days, np.asarray([by_day[d] for d in days], dtype=np.float64)


def compare(
    current: AgentDefinition,
    proposed: AgentDefinition,
    records: Callable[[str], RecordState],
    variants: Mapping[str, float],
    key: str,
) -> Compared:
    """The two records side by side, and the variant (``key``) among the agent's ``variants``
    (module docstring); ``NotReadyError`` without a record."""
    now, new = _states(current, records), _states(proposed, records)
    cut = max(s.record.holdout_from for s, _ in now + new if s.record is not None)
    cut_day = cut.toordinal() - EPOCH
    a_days, a = _combined(current, now)
    b_days, b = _combined(proposed, new)
    common = sorted(set(a_days) & set(b_days))
    if not common:
        raise NotReadyError("The two records share no day")
    at = {d: i for i, d in enumerate(a_days)}
    bt = {d: i for i, d in enumerate(b_days)}
    ra = a[[at[d] for d in common]]
    rb = b[[bt[d] for d in common]]
    held = np.asarray(common) >= cut_day
    pick = np.unique(np.linspace(0, len(common) - 1, min(POINTS, len(common))).astype(int))
    exact = all(s.record is not None and s.record.exact for s, _ in now + new)
    full = sharpe_out(rb).annual
    sharpe = 0.0 if full is None else full
    tried = {**variants, key: sharpe}
    dsr = None
    if len(rb) >= MIN_RETURNS:
        variance = statistics.pvariance(tried.values()) if len(tried) > 1 else 0.0
        value = stats.deflated_sharpe(stats.moments(rb), len(tried), variance / SESSIONS)
        dsr = value if math.isfinite(value) else None
    return Compared(
        current=Side(out_of_sample=_part(ra[~held]), holdout=_part(ra[held])),
        proposed=Side(out_of_sample=_part(rb[~held]), holdout=_part(rb[held])),
        holdout_from=cut,
        days=[common[i] for i in pick],
        current_curve=np.cumprod(1 + ra)[pick].tolist(),
        proposed_curve=np.cumprod(1 + rb)[pick].tolist(),
        exact=exact,
        sharpe=sharpe,
        variants=len(tried),
        dsr=dsr,
    )
