r"""A strategy: rules (or a Python file) that say when to enter and leave, long and short.

Two kinds share one document (stored in ``DocumentStore("strategies")``):

* ``rules``: indicators plus condition groups. A side's entry fires at bar :math:`t` when **any**
  of its groups holds, and a group holds when **all** of its conditions hold
  (``app.analysis.conditions``):

  .. math:: \text{entry}_t = \bigvee_g \bigwedge_{c \in g} c_t

  Filters (the same shape) gate the entries of both sides; exits are not filtered.
* ``python``: a file in ``strategies/`` (``app.backtest.python_loader``) with its parameters.

Both sides always exist (the user, 2026-11-28); either may be left without entries.

**Fills** (C0, ADR 0038): a side's entries and its exits fill at the next open (``next_open``, the
default) or, for rules on the calendar only, at the ``open`` or the ``close`` of the bar the rule
holds on: the calendar is known before the bar starts, a price or any other indicator only at its
close. For entries, the filters must be on the calendar too. The exits
(stop, target, trailing stop, time stop, the opposite signal) and the trade cap are stored and
validated here and executed by the engine (B1).

**The entry order** (AG1a, ADR 0088; ``entry``): what an entry signal places. ``market`` (the
default) fills at the next open. The others are priced at the signal bar's close :math:`t` and
wait from bar :math:`t + 1`; with :math:`b` the side's base (``long_at`` / ``short_at``, an
indicator's output or a price field; null: the close), :math:`d` the ``offset`` (a percent of
:math:`b`, or ATRs) and :math:`s = \pm 1` the side:

.. math:: \text{limit} = b - s\,d,\qquad \text{stop} = b + s\,d,\qquad
    \text{stop-limit's limit} = \text{stop} + s\,d_\ell

(a limit on the better side of its base, a stop on the worse one; :math:`d_\ell` the ``limit``
offset of a stop-limit, from its stop). ``limit_on_open`` and ``limit_on_close`` are limits for
the next bar's opening or closing auction only (daily and weekly decisions). The order lives for
its ``time_in_force``: the session (``day``; one bar on daily and longer bars), ``bars`` bars, or
until cancelled (``gtc``). The engine's module docstring has the fill rules.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.analysis.conditions import Condition, Operand
from app.errors import ChartLabError
from app.indicators.catalog import get_spec
from app.indicators.registry import ParamValue, resolve_params
from app.models.bars import Interval

from .profiles import PROFILES, ProfileId

ConditionGroup = Annotated[list[Condition], Field(min_length=1, max_length=8)]
Fill = Literal["next_open", "open", "close"]
#: The only indicator a same-bar fill may read: known before the bar starts.
CALENDAR = "calendar"
Groups = Annotated[list[ConditionGroup], Field(max_length=8)]


class StrategyIndicator(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1, max_length=40, description="Indicator id")]
    params: dict[str, ParamValue] = Field(
        default_factory=dict[str, ParamValue], description="Missing parameters use defaults"
    )
    interval: Interval | None = Field(
        default=None,
        description="Null: the decision interval; else one of the profile's context intervals, "
        "every interval of 1h, 4h, 1D, 1W and 1M longer than its decision intervals (its value "
        "reaches a decision bar once that context bar has closed)",
    )


class SideRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entry: Groups = Field(default_factory=list[list[Condition]], description="OR of AND-groups")
    exit: Groups = Field(default_factory=list[list[Condition]], description="OR of AND-groups")
    entry_fill: Fill = Field(
        default="next_open", description="open or close of the bar: calendar rules only"
    )
    exit_fill: Fill = Field(
        default="next_open", description="open or close of the bar: calendar rules only"
    )


class Level(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["percent", "atr"]
    value: float = Field(gt=0, le=1000, description="Percent of the entry price, or ATR multiples")


class Exits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    on_opposite: bool = Field(default=True, description="Leave when the other side's entry fires")
    stop: Level | None = None
    target: Level | None = None
    trailing: Level | None = None
    time_stop_bars: int | None = Field(default=None, ge=1, le=10_000)
    atr_length: int = Field(default=14, ge=1, le=500, description="ATR of the ATR levels")
    break_even: Level | None = Field(
        default=None, description="The gain that moves the stop to the entry price (AG1a)"
    )
    second_target: Level | None = Field(
        default=None, description="Scale out: the rest of the position leaves here (AG1a)"
    )
    first_share: float | None = Field(
        default=None, gt=0, lt=100, description="Scale out: % of the position closed at `target`"
    )

    @model_validator(mode="after")
    def _scale_out(self) -> Self:
        if (self.second_target is None) != (self.first_share is None):
            raise ValueError("exits: a scale out needs both second_target and first_share")
        if self.second_target is not None:
            if self.target is None:
                raise ValueError("exits.second_target: a scale out needs a first target")
            same = self.second_target.kind == self.target.kind
            if same and self.second_target.value <= self.target.value:
                raise ValueError("exits.second_target: must lie beyond the first target")
        return self


OrderKind = Literal["market", "limit", "stop", "stop_limit", "limit_on_open", "limit_on_close"]
TimeInForce = Literal["day", "bars", "gtc"]
#: The orders of one auction: they live for it alone.
AUCTION_ORDERS = ("limit_on_open", "limit_on_close")


class EntryOrder(BaseModel):
    """The order an entry signal places (the module docstring)."""

    model_config = ConfigDict(extra="forbid")

    kind: OrderKind = "market"
    long_at: Operand | None = Field(
        default=None, description="The base of a long's order; null: the signal bar's close"
    )
    short_at: Operand | None = Field(default=None, description="The same for a short's order")
    offset: Level | None = Field(
        default=None,
        description="How far from its base: a limit on the better side, a stop on the worse; "
        "null: at the base",
    )
    limit: Level | None = Field(
        default=None, description="A stop-limit's limit: this far beyond its stop"
    )
    time_in_force: TimeInForce = "day"
    bars: int | None = Field(default=None, ge=1, le=10_000, description="With `bars`: how many")

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.kind == "market" and self != EntryOrder.model_construct():
            raise ValueError("entry: a market order has no price and no time in force")
        if (self.kind == "stop_limit") != (self.limit is not None):
            raise ValueError("entry.limit: a stop-limit's own (and it needs one)")
        if (self.time_in_force == "bars") != (self.bars is not None):
            raise ValueError("entry.bars: the number of bars of the time in force `bars`")
        if self.kind in AUCTION_ORDERS and self.time_in_force != "day":
            raise ValueError(f"entry: a {self.kind} order lives for its one auction (day)")
        for name, at in (("long_at", self.long_at), ("short_at", self.short_at)):
            if at is not None and at.price is None and at.indicator is None:
                raise ValueError(f"entry.{name}: an indicator's output or a price field")
        return self


SizingKind = Literal["equity", "units", "money", "risk", "volatility"]
VolatilityForecast = Literal["har", "har_rv"]


class Sizing(BaseModel):
    """How much an entry buys or sells (B3, ADR 0046); never more than the equity (no leverage).

    * ``equity``: ``value`` % of the equity (100: all of it, as in B1);
    * ``units``: ``value`` units; ``money``: ``value`` in the symbol's currency;
    * ``risk``: the units that lose ``value`` % of the equity at the stop (``exits.stop``);
    * ``volatility``: ``value`` % a year of target volatility over the forecast's: the HAR
      forecast from the OHLC bars (``forecast`` ``har``, the default), or the HAR-RV forecast
      from the realized variance of the 5m bars (``har_rv``, E6: daily bars of a symbol that has
      them; elsewhere it has no value and the entries are unsized).

    ``var_cap``: at most this % of the equity as the position's one-bar 99% VaR (historical,
    the 250 bars before); null: no cap.
    """

    model_config = ConfigDict(extra="forbid")

    kind: SizingKind = "equity"
    value: float = Field(default=100, gt=0, le=1e12)
    var_cap: float | None = Field(default=None, gt=0, le=100)
    forecast: VolatilityForecast = "har"

    @model_validator(mode="after")
    def _percent(self) -> Self:
        if self.kind in ("equity", "risk") and self.value > 100:  # noqa: PLR2004 - a percent
            raise ValueError(f"sizing.value: {self.kind} is a percent of the equity (at most 100)")
        if self.forecast != "har" and self.kind != "volatility":
            raise ValueError("sizing.forecast: only a volatility sizing reads a forecast")
        return self


class StrategyBase(BaseModel):
    """The fields both kinds share (and the rules as Claude writes them, `app.assistant`)."""

    model_config = ConfigDict(extra="forbid")

    description: str = Field(default="", max_length=500)
    profile: ProfileId
    entry: EntryOrder = Field(default_factory=EntryOrder)
    exits: Exits = Field(default_factory=Exits)
    sizing: Sizing = Field(default_factory=Sizing)
    max_trades: int | None = Field(
        default=None,
        ge=1,
        le=10_000,
        description="Trade cap per the profile's period; null = the profile's default",
    )

    @model_validator(mode="after")
    def _risk_needs_a_stop(self) -> Self:
        if self.sizing.kind == "risk" and self.exits.stop is None:
            raise ValueError("sizing: fixed-risk sizing needs a stop (exits.stop) to size by")
        intraday = PROFILES[self.profile].decision_intervals[0].is_intraday
        if self.entry.kind in AUCTION_ORDERS and intraday:
            raise ValueError(
                f"entry: a {self.entry.kind} order needs daily or weekly decisions (an intraday "
                "bar seldom opens or closes a session)"
            )
        return self

    def reads_atr(self) -> bool:
        """Whether an exit's or its entry order's distance is a multiple of the ATR."""
        e = self.exits
        levels = (e.stop, e.target, e.trailing, e.break_even, e.second_target,
                  self.entry.offset, self.entry.limit)  # fmt: skip
        return any(level is not None and level.kind == "atr" for level in levels)


class RulesStrategy(StrategyBase):
    kind: Literal["rules"] = "rules"
    indicators: list[StrategyIndicator] = Field(
        default_factory=list[StrategyIndicator], max_length=12
    )
    long: SideRules = Field(default_factory=SideRules)
    short: SideRules = Field(default_factory=SideRules)
    filters: Groups = Field(
        default_factory=list[list[Condition]], description="Gate both sides' entries"
    )

    def _entry_order(self, outputs: list[list[str]]) -> None:
        """A priced entry order is made at the close, from outputs the strategy has."""
        for name, at in (("long_at", self.entry.long_at), ("short_at", self.entry.short_at)):
            if at is not None:
                check_operand(at, outputs, f"entry.{name}")
        for name, side in (("long", self.long), ("short", self.short)):
            if self.entry.kind != "market" and side.entry_fill != "next_open":
                raise ValueError(
                    f"{name}.entry_fill: a {self.entry.kind} entry order is made at the close "
                    "(next_open)"
                )

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if not self.long.entry and not self.short.entry:
            raise ValueError("give at least one entry group (long or short)")
        context = PROFILES[self.profile].context_intervals
        outputs: list[list[str]] = []
        for i, ind in enumerate(self.indicators):
            if ind.interval is not None and ind.interval not in context:
                allowed = ", ".join(context) or "none"
                raise ValueError(
                    f"indicators[{i}]: {ind.interval} is not a context interval of the "
                    f"{self.profile} profile ({allowed})"
                )
            try:
                spec = get_spec(ind.id)
                resolve_params(spec, ind.params)
            except ChartLabError as e:
                raise ValueError(f"indicators[{i}]: {e.detail}") from None
            outputs.append(spec.rule_outputs())
        ids = [ind.id for ind in self.indicators]
        self._entry_order(outputs)
        for name, side in (("long", self.long), ("short", self.short)):
            if side.entry_fill != "next_open":
                _calendar_only(side.entry, ids, f"{name}.entry", side.entry_fill)
                _calendar_only(self.filters, ids, "filters", side.entry_fill)
            if side.exit_fill != "next_open":
                _calendar_only(side.exit, ids, f"{name}.exit", side.exit_fill)
        for where, groups in (
            ("long.entry", self.long.entry),
            ("long.exit", self.long.exit),
            ("short.entry", self.short.entry),
            ("short.exit", self.short.exit),
            ("filters", self.filters),
        ):
            for g, group in enumerate(groups):
                for c, cond in enumerate(group):
                    for side, op in (("left", cond.left), ("right", cond.right)):
                        check_operand(op, outputs, f"{where}[{g}][{c}].{side}")
        return self


def _calendar_only(groups: Groups, ids: list[str], where: str, fill: str) -> None:
    """A fill at the bar's open or close needs rules known before the bar: calendar or numbers."""
    for g, group in enumerate(groups):
        for c, cond in enumerate(group):
            for side, op in (("left", cond.left), ("right", cond.right)):
                if op.price is not None or (
                    op.indicator is not None
                    and op.indicator < len(ids)
                    and ids[op.indicator] != CALENDAR
                ):
                    raise ValueError(
                        f"{where}[{g}][{c}].{side}: a fill at the bar's {fill} needs rules on the "
                        "calendar only (a price or another indicator is known at the close: use "
                        "next_open)"
                    )


def check_operand(op: Operand, outputs: list[list[str]], where: str) -> None:
    if op.indicator is None:
        return
    if op.indicator >= len(outputs):
        raise ValueError(f"{where}: indicator {op.indicator} is out of range")
    if op.output not in outputs[op.indicator]:
        names = ", ".join(outputs[op.indicator])
        raise ValueError(f"{where}: no output '{op.output}' (outputs: {names})")


class PythonStrategy(StrategyBase):
    kind: Literal["python"] = "python"
    module: str = Field(
        pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,63}$", description="File stem in strategies/"
    )
    params: dict[str, ParamValue] = Field(
        default_factory=dict[str, ParamValue], description="Missing parameters use defaults"
    )

    @model_validator(mode="after")
    def _no_indicator_base(self) -> Self:
        for name, at in (("long_at", self.entry.long_at), ("short_at", self.entry.short_at)):
            if at is not None and at.indicator is not None:
                raise ValueError(f"entry.{name}: a Python strategy's order is based on a price")
        return self


Strategy = Annotated[RulesStrategy | PythonStrategy, Field(discriminator="kind")]


def stable_json(strategy: RulesStrategy | PythonStrategy) -> dict[str, Any]:
    """``strategy`` as JSON without AG1a's fields where they are at their defaults: the hashes
    and the trial keys made of a strategy before them do not move."""
    out: dict[str, Any] = strategy.model_dump(mode="json")
    if strategy.entry.kind == "market":
        del out["entry"]
    for name in ("break_even", "second_target", "first_share"):
        if out["exits"][name] is None:
            del out["exits"][name]
    return out
