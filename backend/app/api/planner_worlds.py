"""TY6's ways to draw a Planner simulation's worlds (ADR 0203): the request fields Compare,
Withdraw and the retirement share, the ``WorldSpec`` they make, and the crises a plan can play.

The methods: history's months in fixed blocks (``bootstrap``, as before), in blocks of a random
length (``stationary``) or one by one (``iid``), each optionally moved to a typed yearly mean and
volatility (``rescale_*``); a lognormal market (``monte_carlo``, as before); K2's family on each
asset at its own mean and volatility from history, jointly (``families``), or as one market at a
typed mean and volatility; one market in two regimes (``regimes``). Any of them except the
retirement's can play a historical crisis first (``stress``).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import replace
from typing import Literal

from pydantic import BaseModel, Field

from app.display import fmt
from app.models.bars import IntArray
from app.models.synthetic import FamilyShape
from app.planner import crises
from app.planner.data import Macro
from app.planner.deposits import EPOCH
from app.planner.market import AssetData, PlanError
from app.planner.notes import Assumption
from app.planner.paths import (
    Regime,
    Sampling,
    WorldSpec,
    asset_model,
    one_market,
    rescaled,
    stress_refusal,
)
from app.planner.scenario_data import asset_growth, asset_key, asset_series, mix_growth, panel_of

WorldMethod = Literal["bootstrap", "stationary", "iid", "monte_carlo", "families", "regimes"]
#: The methods that resample history's months, and how each draws them.
HISTORY: dict[str, Sampling] = {"bootstrap": "blocks", "stationary": "stationary", "iid": "iid"}

_FAMILIES = {
    "normal": "normal",
    "student_t": "Student-t",
    "uniform": "uniform",
    "laplace": "Laplace",
    "skew_normal": "skew-normal",
}


class RegimeIn(BaseModel):
    mean_pct: float = Field(ge=-90, le=200, description="Yearly mean growth")
    sd_pct: float = Field(ge=0, le=200, description="Yearly volatility")
    stay_pct: float = Field(ge=0, le=99.9, description="The chance of staying another month")


class RegimesIn(BaseModel):
    bull: RegimeIn = RegimeIn(mean_pct=14, sd_pct=14, stay_pct=98)
    bear: RegimeIn = RegimeIn(mean_pct=-20, sd_pct=25, stay_pct=92)


class StressIn(BaseModel):
    """A historical crisis played first: its first month (any day of it) and its length."""

    start: dt.date
    months: int = Field(ge=1, le=240)


class MethodsIn(BaseModel):
    """How a simulation draws its worlds (TY6)."""

    method: WorldMethod = Field(
        default="bootstrap",
        description="History's months in blocks, stationary blocks or one by one; a lognormal "
        "market; K2's family on each asset; two regimes",
    )
    market_mean_pct: float | None = Field(
        default=None, ge=-50, le=100, description="A modelled market; null: estimated from the mix"
    )
    market_sd_pct: float | None = Field(default=None, ge=0, le=200)
    family: FamilyShape = Field(default_factory=FamilyShape, description="K2's family (families)")
    regimes: RegimesIn = Field(default_factory=RegimesIn)
    rescale_mean_pct: float | None = Field(
        default=None, ge=-50, le=100, description="History's months moved to this yearly mean"
    )
    rescale_vol_pct: float | None = Field(default=None, gt=0, le=200)
    stress: StressIn | None = Field(default=None, description="A historical crisis played first")

    def one_market(self, *, assumed: bool = False) -> bool:
        """Whether one modelled market stands for every mix: a lognormal, two regimes, or K2's
        family at a typed mean and volatility (always on an assumed return)."""
        typed = self.market_mean_pct is not None or self.market_sd_pct is not None
        return self.method in ("monte_carlo", "regimes") or (
            self.method == "families" and (typed or assumed)
        )


class CrisisOut(BaseModel):
    id: str
    name: str
    region: Literal["US", "Israel"]
    start: dt.date
    months: int
    reason: str | None = Field(description="Why this plan cannot play it (null: it can)")


def _span(months: IntArray) -> str:
    since, until = (EPOCH + dt.timedelta(days=int(d)) for d in (months[0], months[-1]))
    return f"{since:%m/%Y}–{until:%m/%Y}"  # noqa: RUF001 - the dash of a range


def _family(shape: FamilyShape) -> str:
    layers = [
        name
        for name, on in (
            ("memory", shape.memory != 0),
            ("jumps", shape.jumps_per_year > 0),
            ("volatility clustering", shape.garch_alpha + shape.garch_beta > 0),
        )
        if on
    ]
    named = f"K2's {_FAMILIES[shape.distribution]} family"
    return f"{named} with {' and '.join(layers)}" if layers else named


def _one(spec: WorldSpec) -> bool:
    """Whether ``spec``'s worlds hold one modelled market (a crisis plays the first mix for it)."""
    return (
        spec.market is not None
        or spec.regimes is not None
        or (spec.model is not None and "MARKET" in spec.model.shapes)
    )


def _refusal(spec: WorldSpec, first: Sequence[AssetData]) -> str | None:
    """Why no crisis can be played in ``spec``'s worlds (None: each can, if its series reach)."""
    if _one(spec) and not first:
        return "A crisis plays the mix's history: an assumed return has none"
    return stress_refusal(spec)


def _rescale(
    spec: WorldSpec, body: MethodsIn, mixes: Sequence[Sequence[AssetData]]
) -> tuple[WorldSpec, list[str]]:
    mean, vol = body.rescale_mean_pct, body.rescale_vol_pct
    if mean is None and vol is None:
        return spec, []
    if mean is None or vol is None:
        raise PlanError("Give both the rescale's yearly mean and its volatility, or neither")
    if body.method not in HISTORY:
        raise PlanError("The rescale moves history's months: not with a modelled market")
    if not mixes or spec.panel is None:
        raise PlanError("The rescale moves the mix's months: a plan without assets has none")
    panel = spec.panel
    keys = {asset_key(a) for mix in mixes for a in mix}
    growth = mix_growth(mixes[0], dict(panel.ratios))
    spec = replace(spec, panel=rescaled(panel, growth, sorted(keys), mean / 100, vol / 100))
    whose = "the first option's mix" if len(mixes) > 1 else "the mix"
    return spec, [
        Assumption(
            f"History's months ({_span(panel.months)}) are moved by one map, fitted so "
            f"{whose} has a yearly mean of {fmt(mean, 'percent')} and a volatility of "
            f"{fmt(vol, 'percent')}: every asset moves by the same factor a month, and a "
            "world's own mean and volatility differ"
        )
    ]


def methods_spec(
    worlds: WorldSpec,
    body: MethodsIn,
    mixes: Sequence[Sequence[AssetData]],
    macro: Macro,
    typed: tuple[float, float] | None = None,
    *,
    assumed_home: bool = False,
) -> tuple[WorldSpec, list[str]]:
    """``worlds`` with the request's TY6 choices, and what they assume. ``mixes``: each option's
    (the first's is the one a single market or the rescale stands for); ``typed``: K2's family
    as one market at this yearly mean and volatility (%); ``assumed_home``: an apartment's value
    grows as assumed, not by an index a crisis plays. Today's methods change nothing and say
    nothing."""
    notes: list[str] = []
    assets = list({asset_key(a): a for mix in mixes for a in mix}.values())
    first = list(mixes[0]) if mixes else []
    spec = worlds
    if body.method in HISTORY:
        spec = replace(spec, sampling=HISTORY[body.method])
        if body.method == "stationary":
            notes.append(
                Assumption(
                    "History's months are drawn in blocks of a random length, "
                    f"{spec.block} months on average, wrapping around its end"
                )
            )
        elif body.method == "iid":
            notes.append(
                Assumption(
                    "History's months are drawn one by one: a month does not follow the one "
                    "before it, so no slump or boom lasts longer than chance makes it"
                )
            )
    spec, found = _rescale(spec, body, mixes)
    notes.extend(found)
    if body.method == "families":
        family = _family(body.family)
        if typed is not None:
            mean, vol = typed
            spec = replace(spec, model=one_market(body.family, mean, vol))
            notes.append(
                Assumption(
                    f"The market follows {family} at the typed yearly mean of "
                    f"{fmt(mean, 'percent')} and volatility of {fmt(vol, 'percent')}"
                )
            )
        else:
            if not assets:
                raise PlanError(
                    "K2's family on each asset needs an asset mix: type the market's mean and "
                    "volatility"
                )
            series: crises.Series = {}
            for asset in assets:
                series.update(asset_series(asset))
            months, ratios = panel_of(series)
            growths = {asset_key(a): asset_growth(a, ratios) for a in assets}
            total = sum(a.weight for a in first)
            weights = dict.fromkeys(growths, 0.0) | {asset_key(a): a.weight / total for a in first}
            model = asset_model(body.family, growths, weights)
            spec = replace(spec, model=model)
            measured = ", ".join(
                f"{key.removesuffix(':fx')} {fmt(shape.mean_pct, 'percent')} and "
                f"{fmt(shape.vol_pct, 'percent')}"
                for key, shape in model.shapes.items()
            )
            notes.append(
                Assumption(
                    f"Each asset follows {family} at its own yearly mean and volatility in "
                    f"shekels, measured on {_span(months)} ({measured}), and they move together "
                    "by the correlation of their monthly returns then"
                )
            )
    if body.method == "regimes":
        bull, bear = body.regimes.bull, body.regimes.bear
        bull_state, bear_state = (
            Regime(r.mean_pct / 100, r.sd_pct / 100, r.stay_pct / 100) for r in (bull, bear)
        )
        spec = replace(spec, regimes=(bull_state, bear_state))
        notes.append(
            Assumption(
                "The market is in a bull state (a yearly mean of "
                f"{fmt(bull.mean_pct, 'percent')}, a volatility of {fmt(bull.sd_pct, 'percent')}, "
                f"staying another month at {fmt(bull.stay_pct, 'percent')}) or a bear one "
                f"({fmt(bear.mean_pct, 'percent')}, {fmt(bear.sd_pct, 'percent')}, "
                f"{fmt(bear.stay_pct, 'percent')}): typed values, not measured"
            )
        )
    if body.stress is not None:
        reason = _refusal(spec, first)
        if reason is not None:
            raise PlanError(reason)
        s = body.stress
        series = crises.series_of(assets, macro, spec.dwellings, rate=spec.rate_now is not None)
        spec = replace(spec, stress=crises.stress(s.start, s.months, series, assets, first))
        notes.append(
            Assumption(
                f"Every world starts with history's {_span(crises.window(s.start, s.months))}: "
                "every series the plan uses plays what it did then, and the world follows from "
                "its own first month, cut to the plan's length. After it, the CPI and the shekel "
                "are drawn as the plan sets them"
                + (
                    ". The apartment's value is assumed: it grows at its median through the crisis"
                    if assumed_home
                    else ""
                )
            )
        )
    return spec, notes


def crisis_options(
    worlds: WorldSpec, mixes: Sequence[Sequence[AssetData]], macro: Macro
) -> list[CrisisOut]:
    """Each crisis of the list, with why this plan's worlds cannot play it."""
    assets = list({asset_key(a): a for mix in mixes for a in mix}.values())
    refusal = _refusal(worlds, mixes[0] if mixes else [])
    series = crises.series_of(assets, macro, worlds.dwellings, rate=worlds.rate_now is not None)
    spans = {name: (int(days[0]), int(days[-1])) for name, (days, _) in series.items()}
    return [
        CrisisOut(
            id=c.id,
            name=c.name,
            region=c.region,
            start=c.start,
            months=c.months,
            reason=refusal or crises.missing(c.start, c.months, spans),
        )
        for c in crises.CRISES
    ]
