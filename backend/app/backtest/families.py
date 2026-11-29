"""The strategy families of the final models (B7, ADR 0050): built-in rules that a profile's
leaderboard walks forward on its symbols, each with the one or two numbers it tunes.

Each family is written once with both sides, the short mirroring the long; ``variant`` drops the
short side for the long-only run. Position families size by a 15 % volatility target with a
3 ATR stop (the plan: trends with volatility sizing); Long-term families hold all the equity and
leave by their rules only. A breakout reads the channel of the bars before (``ago: 1``): the
Donchian window includes the bar itself.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from .profiles import ProfileId
from .research import with_number
from .strategy import RulesStrategy, SideRules

Side = Literal["long", "both"]
SIDES: tuple[Side, ...] = ("long", "both")
SIDE_LABELS: dict[Side, str] = {"long": "long only", "both": "long and short"}


@dataclass(frozen=True, slots=True)
class Axis:
    what: str
    path: tuple[str | int, ...]
    values: tuple[float, ...]
    integer: bool = True


@dataclass(frozen=True, slots=True)
class Family:
    id: str
    profile: ProfileId
    name: str
    strategy: RulesStrategy
    axes: tuple[Axis, ...]

    def at(self, side: Side, values: Sequence[float]) -> RulesStrategy:
        """The strategy of ``side`` with the axes' numbers set to ``values``."""
        s = variant(self.strategy, side)
        for a, v in zip(self.axes, values, strict=True):
            s = with_number(s, a.path, v, a.integer)
        assert isinstance(s, RulesStrategy)  # noqa: S101 - with_number keeps the kind
        return s

    def points(self, side: Side) -> Iterator[tuple[list[float], RulesStrategy]]:
        """Every point of the grid (the first axis outer) as the strategy of ``side``."""
        for values in itertools.product(*(a.values for a in self.axes)):
            yield list(values), self.at(side, values)


def variant(strategy: RulesStrategy, side: Side) -> RulesStrategy:
    """``strategy`` long only (its short side dropped), or as it is."""
    return strategy if side == "both" else strategy.model_copy(update={"short": SideRules()})


def _ind(i: int, output: str, ago: int = 0) -> dict[str, Any]:
    return {"indicator": i, "output": output, "ago": ago}


def _c(left: dict[str, Any], op: str, right: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"left": left, "op": op, "right": right}]


def _length(i: int) -> tuple[str | int, ...]:
    return ("indicators", i, "params", "length")


def _steps(first: int, last: int, step: int) -> tuple[float, ...]:
    return tuple(float(v) for v in range(first, last + 1, step))


_CLOSE = {"price": "close"}
_POSITION: dict[str, Any] = {
    "profile": "position",
    "exits": {"stop": {"kind": "atr", "value": 3}},
    "sizing": {"kind": "volatility", "value": 15},
}
_LONG_TERM: dict[str, Any] = {"profile": "long_term"}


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
_RSI, _RSI_TREND = _ind(0, "rsi"), _ind(1, "ma")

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
        "the weekly SMA 30; short in the mirror case. 15 % volatility target, 3 ATR stop.",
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
        "below the lowest low of the last M; short in the mirror case. 15 % volatility target, "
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
        "out over 70 or after the time stop; short in the mirror case. 15 % volatility target, "
        "3 ATR stop.",
        indicators=[
            {"id": "rsi", "params": {"length": 4}},
            {"id": "sma", "params": {"length": 30}, "interval": "1W"},
        ],
        long={
            "entry": [_c(_RSI, "lt", {"value": 30}) + _c(_CLOSE, "gt", _RSI_TREND)],
            "exit": [_c(_RSI, "gt", {"value": 70})],
        },
        short={
            "entry": [_c(_RSI, "gt", {"value": 70}) + _c(_CLOSE, "lt", _RSI_TREND)],
            "exit": [_c(_RSI, "lt", {"value": 30})],
        },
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
)


def families_of(profile: ProfileId) -> list[Family]:
    return [f for f in FAMILIES if f.profile == profile]
