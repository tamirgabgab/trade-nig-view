"""The strategy families of the final models (B7, ADR 0050): built-in rules that a profile's
leaderboard walks forward on its symbols, each with the one or two numbers it tunes.

Each family is written once with both sides, the short mirroring the long; ``variant`` drops the
short side for the long-only run and the long side for the short-only one (AG2). Position families
size by a 15% volatility target with a 3 ATR stop (the plan: trends with volatility sizing);
Long-term families hold all the equity and leave by their rules only. A breakout reads the channel
of the bars before (``ago: 1``): the Donchian window includes the bar itself.

**Order types** (AG1a, ADR 0088): beside the families above, whose entries are market orders at
the next open, each profile has two that place a priced order. A pullback or a reversion with a
**limit** under the signal bar's close: the distance is an axis whose 0 is the market order, so
each window chooses the order type with its distance, and every choice is a trial. A breakout by
a **stop** at the channel itself: while the close is on a side of the channel's middle (of VWAP,
for the opening range), a stop rests at that side's edge for the next bar; the other side's
signal does not close a position (``on_opposite`` off), the exit channel does.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.indicators.residual_mr import ENTRY, EXIT

from .profiles import ProfileId
from .research import with_number
from .strategy import EntryOrder, RulesStrategy, SideRules

Side = Literal["long", "both", "short"]
SIDES: tuple[Side, ...] = ("long", "both", "short")
SIDE_LABELS: dict[Side, str] = {
    "long": "long only",
    "both": "long and short",
    "short": "short only",
}
#: The side each variant drops.
SIDE_DROPS: dict[Side, str] = {"long": "short", "short": "long"}


@dataclass(frozen=True, slots=True)
class Axis:
    what: str
    path: tuple[str | int, ...]
    values: tuple[float, ...]
    integer: bool = True
    mirror: tuple[str | int, ...] | None = None  # the other side's number, set to minus this one

    def moves(self, drops: str | None) -> bool:
        """Whether the axis moves a number of a side kept (``drops``: the side dropped)."""
        return self.path[0] != drops or (self.mirror is not None and self.mirror[0] != drops)


@dataclass(frozen=True, slots=True)
class Family:
    id: str
    profile: ProfileId
    name: str
    strategy: RulesStrategy
    axes: tuple[Axis, ...]

    def at(self, side: Side, values: Sequence[float]) -> RulesStrategy:
        """The strategy of ``side`` with the axes' numbers set to ``values`` (a limit's distance
        of 0: a market order at the next open)."""
        s = variant(self.strategy, side)
        drops = SIDE_DROPS.get(side)
        for a, v in zip(self.axes, values, strict=True):
            if a.path == _LIMIT and v == 0:
                s = s.model_copy(update={"entry": EntryOrder()})
                continue
            if a.path[0] != drops:  # a number of the dropped side moves nothing
                s = with_number(s, a.path, v, a.integer)
            if a.mirror is not None and a.mirror[0] != drops:  # the short mirrors the long
                s = with_number(s, a.mirror, -v, a.integer)
        assert isinstance(s, RulesStrategy)  # noqa: S101 - with_number keeps the kind
        return s

    def points(self, side: Side) -> Iterator[tuple[list[float], RulesStrategy]]:
        """Every point of the grid (the first axis outer) as the strategy of ``side``; an axis of
        the side it drops stays at its first number (a forecast's thresholds, short only)."""
        drops = SIDE_DROPS.get(side)
        grid = (a.values if a.moves(drops) else a.values[:1] for a in self.axes)
        for values in itertools.product(*grid):
            yield list(values), self.at(side, values)


def variant(strategy: RulesStrategy, side: Side) -> RulesStrategy:
    """``strategy`` long only (its short side dropped), short only (its long side dropped), or as
    it is."""
    drops = SIDE_DROPS.get(side)
    return strategy if drops is None else strategy.model_copy(update={drops: SideRules()})


def side_of(strategy: RulesStrategy) -> Side:
    """The sides a strategy enters on (none at all: long only, as it trades nothing)."""
    long, short = bool(strategy.long.entry), bool(strategy.short.entry)
    return "both" if long and short else "short" if short else "long"


def _ind(i: int, output: str, ago: int = 0) -> dict[str, Any]:
    return {"indicator": i, "output": output, "ago": ago}


def _c(left: dict[str, Any], op: str, right: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"left": left, "op": op, "right": right}]


def _length(i: int) -> tuple[str | int, ...]:
    return ("indicators", i, "params", "length")


def _steps(first: int, last: int, step: int) -> tuple[float, ...]:
    return tuple(float(v) for v in range(first, last + 1, step))


_CLOSE = {"price": "close"}
_LIMIT: tuple[str | int, ...] = ("entry", "offset", "value")
#: The order axis: a market order, or a limit this many ATRs under the close (over, for a short).
_LIMIT_AXIS = Axis("Limit under the close, ATR (0: market)", _LIMIT, (0.0, 0.25, 0.5, 1.0), False)


def _limit(bars: int) -> dict[str, Any]:
    """A limit half an ATR from the close, good for ``bars`` bars."""
    return {
        "kind": "limit",
        "offset": {"kind": "atr", "value": 0.5},
        "time_in_force": "bars",
        "bars": bars,
    }


def _stop_at(i: int, upper: str, lower: str) -> dict[str, Any]:
    """A stop at indicator ``i``'s edge of each side, for the next bar."""
    return {
        "kind": "stop",
        "long_at": _ind(i, upper),
        "short_at": _ind(i, lower),
        "time_in_force": "bars",
        "bars": 1,
    }


def _channel_stop(entry: int, leave: int) -> dict[str, Any]:
    """A stop at the ``entry`` channel's edge while the close is on that side of its middle; out
    on a close beyond the ``leave`` channel of the bars before."""
    middle = _ind(entry, "basis")
    return {
        "entry": _stop_at(entry, "upper", "lower"),
        "long": {
            "entry": [_c(_CLOSE, "gt", middle)],
            "exit": [_c(_CLOSE, "crosses_below", _ind(leave, "lower", 1))],
        },
        "short": {
            "entry": [_c(_CLOSE, "lt", middle)],
            "exit": [_c(_CLOSE, "crosses_above", _ind(leave, "upper", 1))],
        },
    }


def _no_opposite(profile: dict[str, Any]) -> dict[str, Any]:
    return {**profile, "exits": {**profile.get("exits", {}), "on_opposite": False}}


_POSITION: dict[str, Any] = {
    "profile": "position",
    "exits": {"stop": {"kind": "atr", "value": 3}},
    "sizing": {"kind": "volatility", "value": 15},
}
_LONG_TERM: dict[str, Any] = {"profile": "long_term"}
_SWING: dict[str, Any] = {"profile": "swing", "exits": {"stop": {"kind": "atr", "value": 3}}}
_DAY: dict[str, Any] = {"profile": "day"}


#: The forecast of each profile's horizon: what its Forecast family trades and its board of
#: recommendations shows (AG1b).
FORECAST: dict[str, dict[str, int | str]] = {
    "position": {"horizon": 5, "refit": "month", "window": 500},
    "long_term": {"horizon": 4, "refit": "month", "window": 250},
    "swing": {"horizon": 7, "refit": "week", "window": 500},
    "day": {"horizon": 12, "refit": "day", "window": 500},
}


def _forecast(profile: dict[str, Any], what: str) -> Family:
    """Long when the forecast's P(up) and expected return pass the axes' thresholds (the long
    side's; the short side's are fixed: P(up) under 40% and below -0.1%), out when P(up)
    crosses 50% or after the horizon."""
    params = FORECAST[profile["profile"]]
    p_up, expected = _ind(0, "p_up"), _ind(0, "expected")
    return _family(
        f"forecast_{profile['profile']}",
        "Forecast",
        (
            Axis("P(up) above, %", ("long", "entry", 0, 0, "right", "value"), _steps(52, 64, 3)),
            Axis(
                "Expected return above, %",
                ("long", "entry", 0, 1, "right", "value"),
                (0.0, 0.05, 0.1, 0.2),
                integer=False,
            ),
        ),
        {**profile, "exits": {**profile.get("exits", {}), "time_stop_bars": params["horizon"]}},
        description=f"Long when the forecast {what} gives a P(up) and an expected return above "
        "the thresholds; short when P(up) is under 40% and the expected return below -0.1%; "
        "out when P(up) crosses 50% or after the horizon.",
        indicators=[{"id": "forecast", "params": dict(params)}],
        long={
            "entry": [_c(p_up, "gt", {"value": 55}) + _c(expected, "gt", {"value": 0.05})],
            "exit": [_c(p_up, "lt", {"value": 50})],
        },
        short={
            "entry": [_c(p_up, "lt", {"value": 40}) + _c(expected, "lt", {"value": -0.1})],
            "exit": [_c(p_up, "gt", {"value": 50})],
        },
    )


def _family(
    fid: str, name: str, axes: tuple[Axis, ...], common: dict[str, Any], **rules: object
) -> Family:
    strategy = RulesStrategy.model_validate({**common, **rules})
    return Family(fid, strategy.profile, name, strategy, axes)


def _trend(fast: dict[str, Any], slow: dict[str, Any]) -> dict[str, Any]:
    """Long while (or when) ``fast`` is above ``slow``, short below: both sides' rules."""
    return {
        "long": {"entry": [_c(fast, "gt", slow)], "exit": [_c(fast, "lt", slow)]},
        "short": {"entry": [_c(fast, "lt", slow)], "exit": [_c(fast, "gt", slow)]},
    }


def _breakout(entry: int, leave: int) -> dict[str, Any]:
    """A close beyond the ``entry`` channel of the bars before; out beyond the ``leave`` one."""
    return {
        "long": {
            "entry": [_c(_CLOSE, "crosses_above", _ind(entry, "upper", 1))],
            "exit": [_c(_CLOSE, "crosses_below", _ind(leave, "lower", 1))],
        },
        "short": {
            "entry": [_c(_CLOSE, "crosses_below", _ind(entry, "lower", 1))],
            "exit": [_c(_CLOSE, "crosses_above", _ind(leave, "upper", 1))],
        },
    }


_FAST, _SLOW, _WEEKLY = _ind(0, "ma"), _ind(1, "ma"), _ind(2, "ma")
_S_SCORE = _ind(0, "s")
_RSI, _RSI_TREND = _ind(0, "rsi"), _ind(1, "ma")
#: The RSI under 30 with the trend (the close beyond a slower average), out over 70; mirrored.
_RSI_PULLBACK: dict[str, Any] = {
    "long": {
        "entry": [_c(_RSI, "lt", {"value": 30}) + _c(_CLOSE, "gt", _RSI_TREND)],
        "exit": [_c(_RSI, "gt", {"value": 70})],
    },
    "short": {
        "entry": [_c(_RSI, "gt", {"value": 70}) + _c(_CLOSE, "lt", _RSI_TREND)],
        "exit": [_c(_RSI, "lt", {"value": 30})],
    },
}
#: The RSI (indicator 1) under 25 below VWAP (indicator 0), out on a close across it; mirrored.
_VWAP_REVERSION: dict[str, Any] = {
    "long": {
        "entry": [_c(_ind(1, "rsi"), "lt", {"value": 25}) + _c(_CLOSE, "lt", _ind(0, "vwap"))],
        "exit": [_c(_CLOSE, "crosses_above", _ind(0, "vwap"))],
    },
    "short": {
        "entry": [_c(_ind(1, "rsi"), "gt", {"value": 75}) + _c(_CLOSE, "gt", _ind(0, "vwap"))],
        "exit": [_c(_CLOSE, "crosses_below", _ind(0, "vwap"))],
    },
}

FAMILIES: tuple[Family, ...] = (
    # --- Position: daily decisions, the weekly trend as context -------------------------------
    _family(
        "ma_trend",
        "Moving-average trend",
        (
            Axis("Fast SMA", _length(0), _steps(10, 50, 10)),
            Axis("Slow SMA", _length(1), _steps(60, 240, 20)),
        ),
        _POSITION,
        description="Long when the fast SMA crosses above the slow one while the close is above "
        "the weekly SMA 30; short in the mirror case. 15% volatility target, 3 ATR stop.",
        indicators=[
            {"id": "sma", "params": {"length": 20}},
            {"id": "sma", "params": {"length": 100}},
            {"id": "sma", "params": {"length": 30}, "interval": "1W"},
        ],
        long={
            "entry": [_c(_FAST, "crosses_above", _SLOW) + _c(_CLOSE, "gt", _WEEKLY)],
            "exit": [_c(_FAST, "crosses_below", _SLOW)],
        },
        short={
            "entry": [_c(_FAST, "crosses_below", _SLOW) + _c(_CLOSE, "lt", _WEEKLY)],
            "exit": [_c(_FAST, "crosses_above", _SLOW)],
        },
    ),
    _family(
        "channel_breakout",
        "Channel breakout",
        (
            Axis("Entry channel", _length(0), _steps(20, 120, 10)),
            Axis("Exit channel", _length(1), _steps(10, 60, 10)),
        ),
        _POSITION,
        description="Long on a close above the highest high of the last N days, out on a close "
        "below the lowest low of the last M; short in the mirror case. 15% volatility target, "
        "3 ATR stop.",
        indicators=[
            {"id": "donchian", "params": {"length": 55}},
            {"id": "donchian", "params": {"length": 20}},
        ],
        **_breakout(0, 1),
    ),
    _family(
        "rsi_pullback",
        "Pullback in a trend",
        (
            Axis("RSI length", _length(0), (2.0, 3.0, 4.0, 5.0, 7.0, 10.0, 14.0)),
            Axis("Time stop, days", ("exits", "time_stop_bars"), _steps(5, 30, 5)),
        ),
        {**_POSITION, "exits": {**_POSITION["exits"], "time_stop_bars": 10}},
        description="Long when the RSI falls under 30 while the close is above the weekly SMA 30, "
        "out over 70 or after the time stop; short in the mirror case. 15% volatility target, "
        "3 ATR stop.",
        indicators=[
            {"id": "rsi", "params": {"length": 4}},
            {"id": "sma", "params": {"length": 30}, "interval": "1W"},
        ],
        **_RSI_PULLBACK,
    ),
    _family(
        "rsi_pullback_limit",
        "Pullback in a trend, by a limit",
        (Axis("RSI length", _length(0), (2.0, 3.0, 4.0, 5.0, 7.0, 10.0, 14.0)), _LIMIT_AXIS),
        {**_POSITION, "exits": {**_POSITION["exits"], "time_stop_bars": 10}},
        description="Pullback in a trend (the RSI under 30 above the weekly SMA 30, out over 70 "
        "or after 10 days), entered by a limit order under the signal day's close, good for 3 "
        "days: the leaderboard chooses its distance, or a market order. 15% volatility target, "
        "3 ATR stop.",
        entry=_limit(3),
        indicators=[
            {"id": "rsi", "params": {"length": 4}},
            {"id": "sma", "params": {"length": 30}, "interval": "1W"},
        ],
        **_RSI_PULLBACK,
    ),
    _family(
        "residual_reversion",
        "Residual mean reversion",
        (
            Axis(
                "Entry: s-score under (short: over minus it)",
                ("long", "entry", 0, 0, "right", "value"),
                (-1.0, -1.25, -1.5, -2.0),
                integer=False,
                mirror=("short", "entry", 0, 0, "right", "value"),
            ),
            Axis(
                "Exit: s-score over (short: under minus it)",
                ("long", "exit", 0, 0, "right", "value"),
                (-0.75, -0.5, -0.25, 0.0),
                integer=False,
                mirror=("short", "exit", 0, 0, "right", "value"),
            ),
        ),
        {**_POSITION, "exits": {**_POSITION["exits"], "time_stop_bars": 30}},
        description="Long when a stock's s-score against SPY and its sector ETF falls under "
        "-1.25 (it fell more than they explain, and its residual mean-reverts), out over -0.5 or "
        "after 30 days; short over 1.25, out under 0.5 (QB1, Avellaneda and Lee). US stocks "
        "only. 15% volatility target, 3 ATR stop.",
        indicators=[{"id": "residual_mr"}],
        long={
            "entry": [_c(_S_SCORE, "lt", {"value": -ENTRY})],
            "exit": [_c(_S_SCORE, "gt", {"value": -EXIT})],
        },
        short={
            "entry": [_c(_S_SCORE, "gt", {"value": ENTRY})],
            "exit": [_c(_S_SCORE, "lt", {"value": EXIT})],
        },
    ),
    _family(
        "channel_breakout_stop",
        "Channel breakout, by a stop",
        (
            Axis("Entry channel", _length(0), _steps(20, 120, 10)),
            Axis("Exit channel", _length(1), _steps(10, 60, 10)),
        ),
        _no_opposite(_POSITION),
        description="A buy stop at the highest high of the last N days while the close is in "
        "the channel's upper half (filled the moment the price breaks out, not at the next "
        "open), out on a close below the lowest low of the last M; short in the mirror case. "
        "15% volatility target, 3 ATR stop.",
        indicators=[
            {"id": "donchian", "params": {"length": 55}},
            {"id": "donchian", "params": {"length": 20}},
        ],
        **_channel_stop(0, 1),
    ),
    # --- Long-term: weekly decisions, the monthly trend as context -----------------------------
    _family(
        "weekly_trend",
        "Weekly trend",
        (Axis("SMA, weeks", _length(0), _steps(10, 60, 5)),),
        _LONG_TERM,
        description="Long while the close is above the weekly SMA, short while it is below.",
        indicators=[{"id": "sma", "params": {"length": 40}}],
        **_trend(_CLOSE, _ind(0, "ma")),
    ),
    _family(
        "weekly_cross",
        "Weekly moving-average cross",
        (
            Axis("Fast SMA, weeks", _length(0), (4.0, 8.0, 13.0, 20.0, 26.0)),
            Axis("Slow SMA, weeks", _length(1), (30.0, 40.0, 52.0, 65.0, 80.0, 104.0)),
        ),
        _LONG_TERM,
        description="Long while the fast weekly SMA is above the slow one, short while below.",
        indicators=[
            {"id": "sma", "params": {"length": 13}},
            {"id": "sma", "params": {"length": 52}},
        ],
        **_trend(_ind(0, "ma"), _ind(1, "ma")),
    ),
    _family(
        "weekly_breakout",
        "Weekly channel breakout",
        (
            Axis("Entry channel, weeks", _length(0), (13.0, 26.0, 39.0, 52.0)),
            Axis("Exit channel, weeks", _length(1), (4.0, 8.0, 13.0, 26.0)),
        ),
        _LONG_TERM,
        description="Long on a close above the highest high of the last N weeks, out on a close "
        "below the lowest low of the last M; short in the mirror case.",
        indicators=[
            {"id": "donchian", "params": {"length": 52}},
            {"id": "donchian", "params": {"length": 13}},
        ],
        **_breakout(0, 1),
    ),
    _family(
        "monthly_trend",
        "Hold above the monthly average",
        (Axis("SMA, months", _length(0), _steps(6, 14, 1)),),
        _LONG_TERM,
        description="Long while the close is above the SMA of the last closed months (the "
        "10-month rule), short while it is below.",
        indicators=[{"id": "sma", "params": {"length": 10}, "interval": "1M"}],
        **_trend(_CLOSE, _ind(0, "ma")),
    ),
    _family(
        "weekly_trend_limit",
        "Weekly trend, by a limit",
        (Axis("SMA, weeks", _length(0), _steps(10, 60, 5)), _LIMIT_AXIS),
        _LONG_TERM,
        description="Long while the close is above the weekly SMA, short while it is below, "
        "entered by a limit order under the signal week's close, good for 2 weeks: the "
        "leaderboard chooses its distance, or a market order.",
        entry=_limit(2),
        indicators=[{"id": "sma", "params": {"length": 40}}],
        **_trend(_CLOSE, _ind(0, "ma")),
    ),
    _family(
        "weekly_breakout_stop",
        "Weekly channel breakout, by a stop",
        (
            Axis("Entry channel, weeks", _length(0), (13.0, 26.0, 39.0, 52.0)),
            Axis("Exit channel, weeks", _length(1), (4.0, 8.0, 13.0, 26.0)),
        ),
        _no_opposite(_LONG_TERM),
        description="A buy stop at the highest high of the last N weeks while the close is in "
        "the channel's upper half, out on a close below the lowest low of the last M; short in "
        "the mirror case.",
        indicators=[
            {"id": "donchian", "params": {"length": 52}},
            {"id": "donchian", "params": {"length": 13}},
        ],
        **_channel_stop(0, 1),
    ),
    _forecast(_POSITION, "5 days ahead (refitted monthly)"),
    _forecast(_LONG_TERM, "4 weeks ahead (refitted monthly)"),
    # --- Swing: hourly decisions, the daily trend as context ------------------------------------
    _family(
        "hourly_pullback",
        "Pullback in a daily trend",
        (
            Axis("RSI length, hours", _length(0), (2.0, 3.0, 5.0, 7.0, 14.0)),
            Axis("Time stop, hours", ("exits", "time_stop_bars"), (7.0, 14.0, 21.0, 35.0, 70.0)),
        ),
        {**_SWING, "exits": {**_SWING["exits"], "time_stop_bars": 21}},
        description="Long when the hourly RSI falls under 30 while the close is above the daily "
        "SMA 20, out over 70 or after the time stop; short in the mirror case. 3 ATR stop.",
        indicators=[
            {"id": "rsi", "params": {"length": 3}},
            {"id": "sma", "params": {"length": 20}, "interval": "1D"},
        ],
        **_RSI_PULLBACK,
    ),
    _family(
        "band_reversion",
        "Band reversion outside trends",
        (
            Axis("Bands length, hours", _length(0), (10.0, 20.0, 35.0, 70.0)),
            Axis(
                "Bands width, sigma",
                ("indicators", 0, "params", "mult"),
                (1.5, 2.0, 2.5, 3.0),
                integer=False,
            ),
        ),
        _SWING,
        description="Long when the close crosses under the lower Bollinger band, short over the "
        "upper one, while the daily regime is not trending; out at the basis. 3 ATR stop.",
        indicators=[
            {"id": "bb", "params": {"length": 20, "mult": 2.0}},
            {"id": "regime", "interval": "1D"},
        ],
        long={
            "entry": [
                _c(_CLOSE, "crosses_below", _ind(0, "lower"))
                + _c(_ind(1, "regime"), "lt", {"value": 0.5})
            ],
            "exit": [_c(_CLOSE, "crosses_above", _ind(0, "basis"))],
        },
        short={
            "entry": [
                _c(_CLOSE, "crosses_above", _ind(0, "upper"))
                + _c(_ind(1, "regime"), "lt", {"value": 0.5})
            ],
            "exit": [_c(_CLOSE, "crosses_below", _ind(0, "basis"))],
        },
    ),
    _family(
        "hourly_breakout",
        "Hourly channel breakout",
        (
            Axis("Entry channel, hours", _length(0), (14.0, 21.0, 35.0, 70.0, 140.0)),
            Axis("Exit channel, hours", _length(1), (7.0, 14.0, 21.0, 35.0)),
        ),
        _SWING,
        description="Long on a close above the highest high of the last N hours, out on a close "
        "below the lowest low of the last M; short in the mirror case. 3 ATR stop.",
        indicators=[
            {"id": "donchian", "params": {"length": 35}},
            {"id": "donchian", "params": {"length": 14}},
        ],
        **_breakout(0, 1),
    ),
    _family(
        "hourly_pullback_limit",
        "Pullback in a daily trend, by a limit",
        (Axis("RSI length, hours", _length(0), (2.0, 3.0, 5.0, 7.0, 14.0)), _LIMIT_AXIS),
        {**_SWING, "exits": {**_SWING["exits"], "time_stop_bars": 21}},
        description="Pullback in a daily trend (the hourly RSI under 30 above the daily SMA 20, "
        "out over 70 or after 21 hours), entered by a limit order under the signal hour's close, "
        "good for 7 hours: the leaderboard chooses its distance, or a market order. 3 ATR stop.",
        entry=_limit(7),
        indicators=[
            {"id": "rsi", "params": {"length": 3}},
            {"id": "sma", "params": {"length": 20}, "interval": "1D"},
        ],
        **_RSI_PULLBACK,
    ),
    _family(
        "hourly_breakout_stop",
        "Hourly channel breakout, by a stop",
        (
            Axis("Entry channel, hours", _length(0), (14.0, 21.0, 35.0, 70.0, 140.0)),
            Axis("Exit channel, hours", _length(1), (7.0, 14.0, 21.0, 35.0)),
        ),
        _no_opposite(_SWING),
        description="A buy stop at the highest high of the last N hours while the close is in "
        "the channel's upper half, out on a close below the lowest low of the last M; short in "
        "the mirror case. 3 ATR stop.",
        indicators=[
            {"id": "donchian", "params": {"length": 35}},
            {"id": "donchian", "params": {"length": 14}},
        ],
        **_channel_stop(0, 1),
    ),
    _forecast(_SWING, "a session ahead (7 hours, refitted weekly)"),
    # --- Day: 5-minute decisions, flat at the close ----------------------------------------------
    _family(
        "opening_range_breakout",
        "Opening-range breakout",
        (
            Axis(
                "Opening range, minutes",
                ("indicators", 0, "params", "minutes"),
                (5.0, 15.0, 30.0, 45.0, 60.0),
            ),
            Axis("Stop, ATR", ("exits", "stop", "value"), (1.0, 1.5, 2.0, 3.0), integer=False),
        ),
        {**_DAY, "exits": {"stop": {"kind": "atr", "value": 2}}},
        description="Long on a close above the session's opening range, short below it; out on "
        "a close back through the other side, the stop, or the session's close.",
        indicators=[{"id": "opening_range", "params": {"minutes": 30}}],
        long={
            "entry": [_c(_CLOSE, "crosses_above", _ind(0, "high"))],
            "exit": [_c(_CLOSE, "crosses_below", _ind(0, "low"))],
        },
        short={
            "entry": [_c(_CLOSE, "crosses_below", _ind(0, "low"))],
            "exit": [_c(_CLOSE, "crosses_above", _ind(0, "high"))],
        },
    ),
    _family(
        "vwap_reversion",
        "Reversion to VWAP",
        (
            Axis("RSI length, bars", _length(1), (3.0, 5.0, 7.0, 14.0)),
            Axis("Time stop, bars", ("exits", "time_stop_bars"), (6.0, 12.0, 24.0, 48.0)),
        ),
        {**_DAY, "exits": {"time_stop_bars": 12}},
        description="Long when the RSI falls under 25 below VWAP, short over 75 above it; out when "
        "the close crosses VWAP, after the time stop, or at the session's close.",
        indicators=[{"id": "vwap"}, {"id": "rsi", "params": {"length": 5}}],
        **_VWAP_REVERSION,
    ),
    _family(
        "momentum_burst",
        "Momentum burst with the daily trend",
        (
            Axis("Breakout bars", _length(0), (6.0, 12.0, 24.0, 48.0)),
            Axis("Time stop, bars", ("exits", "time_stop_bars"), (6.0, 12.0, 24.0)),
        ),
        {**_DAY, "exits": {"time_stop_bars": 12, "stop": {"kind": "atr", "value": 2}}},
        description="Long on a close above the highest high of the last N bars while the close is "
        "above the daily SMA 20; short in the mirror case; out after the time stop, the 2 ATR "
        "stop or at the session's close.",
        indicators=[
            {"id": "donchian", "params": {"length": 12}},
            {"id": "sma", "params": {"length": 20}, "interval": "1D"},
        ],
        long={
            "entry": [
                _c(_CLOSE, "crosses_above", _ind(0, "upper", 1)) + _c(_CLOSE, "gt", _ind(1, "ma"))
            ],
        },
        short={
            "entry": [
                _c(_CLOSE, "crosses_below", _ind(0, "lower", 1)) + _c(_CLOSE, "lt", _ind(1, "ma"))
            ],
        },
    ),
    _family(
        "vwap_reversion_limit",
        "Reversion to VWAP, by a limit",
        (Axis("RSI length, bars", _length(1), (3.0, 5.0, 7.0, 14.0)), _LIMIT_AXIS),
        {**_DAY, "exits": {"time_stop_bars": 12}},
        description="Reversion to VWAP (the RSI under 25 below it, over 75 above it; out when "
        "the close crosses VWAP, after an hour or at the session's close), entered by a limit "
        "order under the signal bar's close, good for 6 bars: the leaderboard chooses its "
        "distance, or a market order.",
        entry=_limit(6),
        indicators=[{"id": "vwap"}, {"id": "rsi", "params": {"length": 5}}],
        **_VWAP_REVERSION,
    ),
    _family(
        "opening_range_stop",
        "Opening-range breakout, by a stop",
        (
            Axis(
                "Opening range, minutes",
                ("indicators", 0, "params", "minutes"),
                (5.0, 15.0, 30.0, 45.0, 60.0),
            ),
            Axis("Stop, ATR", ("exits", "stop", "value"), (1.0, 1.5, 2.0, 3.0), integer=False),
        ),
        {**_DAY, "exits": {"stop": {"kind": "atr", "value": 2}, "on_opposite": False}},
        description="A buy stop at the opening range's high while the close is above VWAP, a "
        "sell stop at its low while below; out on a close back through the other side, the "
        "stop, or the session's close.",
        entry=_stop_at(0, "high", "low"),
        indicators=[{"id": "opening_range", "params": {"minutes": 30}}, {"id": "vwap"}],
        long={
            "entry": [_c(_CLOSE, "gt", _ind(1, "vwap")) + _c(_CLOSE, "lt", _ind(0, "high"))],
            "exit": [_c(_CLOSE, "crosses_below", _ind(0, "low"))],
        },
        short={
            "entry": [_c(_CLOSE, "lt", _ind(1, "vwap")) + _c(_CLOSE, "gt", _ind(0, "low"))],
            "exit": [_c(_CLOSE, "crosses_above", _ind(0, "high"))],
        },
    ),
    _forecast(_DAY, "an hour ahead (12 bars, refitted each session)"),
)


def families_of(profile: ProfileId) -> list[Family]:
    return [f for f in FAMILIES if f.profile == profile]
