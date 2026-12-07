"""The Size & check tab's "why" card (DT12, ADR 0132; ``app.analysis.why``): each limit's
arithmetic with the drawing's numbers, the binding one, the stop where another limit would bind,
and every rule of the check with its value against its threshold. Read only: DT4's size and DT5's
verdict are computed as before, and this card is built from them.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field

from app.analysis import position_size as ps
from app.analysis import pre_trade as pt
from app.analysis import why as wy
from app.models.settings import CheckSettings, SizingSettings

Kind = Literal["money", "percent", "fraction", "ratio", "price", "count", "number", "none"]


class Input(BaseModel):
    name: str
    value: float | None = Field(description="Null: off")
    kind: Kind


class LimitMath(BaseModel):
    id: ps.LimitId
    inputs: list[Input] = Field(description="What its money is made of")
    money: float | None = Field(description="Its money (null: off or not computed)")
    per: Literal["risk", "price"] = Field(description="Divided by the risk a unit, or the price")
    units_raw: float | None = Field(description="money / per, before whole units")
    units: float | None


class StopFlipOut(BaseModel):
    stop: float | None = Field(description="Where the binding kind of limit changes")
    risk: float | None
    now: Literal["risk", "price"] | None
    risk_row: ps.LimitId | None
    price_row: ps.LimitId | None
    why: str | None


class RuleOut(BaseModel):
    code: pt.Code
    state: wy.RuleState
    value: float | None
    threshold: float | None
    op: wy.Op
    kind: Kind
    margin: float | None = Field(description="Room left to the threshold (negative: past it)")
    note: str | None


class SizeExplain(BaseModel):
    price: float = Field(description="What it is sized at")
    risk: float = Field(description="The risk a unit, |price - stop|")
    limits: list[LimitMath]
    binding: ps.LimitId | None
    stop_flip: StopFlipOut = Field(
        description="Sized as the screen would after the stop moves: no History Run (no Kelly, "
        "the ladder thin)"
    )
    stop_reward_risk: float | None = Field(
        description="The stop at which reward:risk falls to the minimum: farther, the check blocks"
    )
    rules: list[RuleOut]


def _inputs(  # noqa: PLR0911 - one case a limit
    row: ps.Row,
    s: SizingSettings,
    account: float,
    cash: float,
    sized: ps.Size,
    edge: ps.Edge | None,
    max_loss: float | None,
    correlated: float,
) -> list[Input]:
    """The parts of a row's money (``position_size``'s module docstring)."""
    match row.id:
        case "max_loss":
            return [
                Input(name="% of the account", value=s.max_loss_pct, kind="percent"),
                Input(name="account", value=account, kind="money"),
                Input(name="$", value=s.max_loss_usd, kind="money"),
            ]
        case "position_cap":
            return [
                Input(name="% of the account", value=s.position_cap_pct, kind="percent"),
                Input(name="account", value=account, kind="money"),
                Input(name="$", value=s.position_cap_usd, kind="money"),
            ]
        case "largest_order":
            return [Input(name="$", value=s.largest_order_usd, kind="money")]
        case "cash":
            return [
                Input(name="cash", value=cash, kind="money"),
                Input(name="buffer % of the account", value=s.cash_buffer_pct, kind="percent"),
                Input(name="account", value=account, kind="money"),
            ]
        case "kelly":
            loss = None if edge is None or not edge.loss else abs(edge.loss)
            return [
                Input(name="f at the lower bound", value=sized.kelly, kind="fraction"),
                Input(name="account", value=account, kind="money"),
                Input(name="mean loss at the stop, R", value=loss, kind="ratio"),
            ]
        case "ladder":
            return [
                Input(name=f"cap, {sized.ladder.level}", value=sized.ladder.cap, kind="fraction"),
                Input(name="max loss", value=max_loss, kind="money"),
            ]
        case "correlated":
            return [
                Input(name="max loss", value=max_loss, kind="money"),
                Input(name="correlated entries at their stops", value=correlated, kind="money"),
            ]


def explain(
    *,
    sized: ps.Size,
    screen: ps.Size,
    stop: float,
    target: float,
    side: int,
    s: SizingSettings,
    check: CheckSettings,
    account: float,
    cash: float,
    edge: ps.Edge | None,
    open_: Sequence[ps.OpenRisk],
    rho: Sequence[float],
    ticket: pt.Ticket,
    entries: Sequence[pt.Entry],
    window: tuple[float, float] | str,
    verdict: pt.Verdict,
) -> SizeExplain:
    """The card (module docstring); ``screen`` is the size after the stop moves (no edge)."""
    risk = abs(sized.price - stop)
    max_loss = ps.stricter(s.max_loss_pct, s.max_loss_usd, account)
    correlated = ps.correlated_loss(side, open_, rho)
    limits = [
        LimitMath(
            id=r.id,
            inputs=_inputs(r, s, account, cash, sized, edge, max_loss, correlated),
            money=r.money,
            per="risk" if r.id in wy.RISK_ROWS else "price",
            units_raw=None
            if r.money is None or (r.id in wy.RISK_ROWS and not risk > 0)
            else r.money / (risk if r.id in wy.RISK_ROWS else sized.price),
            units=r.units,
        )
        for r in sized.rows
    ]
    f = wy.stop_flip(screen, stop, side)
    return SizeExplain(
        price=sized.price,
        risk=risk,
        limits=limits,
        binding=sized.binding,
        stop_flip=StopFlipOut(
            stop=f.stop,
            risk=f.risk,
            now=f.now,
            risk_row=f.risk_row,
            price_row=f.price_row,
            why=f.why,
        ),
        stop_reward_risk=wy.stop_for_reward_risk(sized.price, target, side, s.min_reward_risk),
        rules=[
            RuleOut(
                code=r.code,
                state=r.state,
                value=r.value,
                threshold=r.threshold,
                op=r.op,
                kind=r.kind,
                margin=r.margin,
                note=r.note,
            )
            for r in wy.rules(ticket, entries, window, account, s, check, verdict)
        ],
    )
