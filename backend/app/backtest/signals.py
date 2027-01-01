r"""Entry and exit signals of a strategy, per bar of the decision interval, causal.

**Context intervals.** An indicator on a longer interval (the weekly SMA of a daily strategy) is
computed on that interval's bars and reaches decision bar :math:`t` only once its bar has closed:

* daily, weekly or monthly context: context bar :math:`j` is used from the first decision bar of a
  **later** period, :math:`\text{key}(j) < \text{key}(t)`, where the key is the day, the ISO week or
  the month of a bar's (session) date. The value of a week therefore arrives on the next week's
  first bar, never on the week's own last bar (which bar closes a week is only known once the next
  one exists: a holiday Friday moves it);
* intraday context (1h for 5m decisions): context bar :math:`j` is used once it has ended,
  :math:`s_j + L_c \le s_t + L_d` (bar starts :math:`s`, lengths :math:`L`).

Each decision bar takes the last such context bar, so its value depends only on bars that closed
no later than bar :math:`t` (no lookahead), and adding later bars never changes it.

**Signals.** ``rules`` strategies: see ``app.backtest.strategy``. A ``conflict`` is a bar where
both entries fire. Both are kept here: the engine (B1) settles a conflict by the side whose
*closed* trades so far earned the higher net annualised return, and takes neither side while it
cannot tell (the user, 2026-11-28).
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from app.analysis.conditions import BoolArray, Condition, Operand, evaluate, operand_series
from app.data.resample import period_keys
from app.indicators.catalog import get_spec
from app.indicators.expr import computed
from app.indicators.registry import IndicatorSpec, Params, bind_symbol, load_peers, resolve_params
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval
from app.models.symbols import SymbolInfo

from .strategy import RulesStrategy, StrategyIndicator

#: The bars of a context interval (the whole history the decision bars need, or more).
ContextBars = Callable[[Interval], BarFrame]
#: Another symbol's bars on an interval, for an indicator that reads them (QB1, ADR 0142).
PeerBars = Callable[[str, Interval], BarFrame]
Outputs = dict[str, FloatArray]


@dataclass(frozen=True, slots=True, eq=False)
class Signals:
    long_entry: BoolArray
    long_exit: BoolArray
    short_entry: BoolArray
    short_exit: BoolArray
    # The base of each side's entry order at each bar (AG1a, ``EntryOrder.long_at``); None: the
    # close.
    long_at: FloatArray | None = field(default=None, kw_only=True)
    short_at: FloatArray | None = field(default=None, kw_only=True)

    @property
    def conflict(self) -> BoolArray:
        return self.long_entry & self.short_entry

    def between(self, start: int, end: int) -> Signals:
        """The signals of bars ``start`` to ``end`` (each uses the bars up to its own only)."""
        return Signals(
            *(getattr(self, name)[start:end] for name in SIGNAL_NAMES),
            long_at=None if self.long_at is None else self.long_at[start:end],
            short_at=None if self.short_at is None else self.short_at[start:end],
        )

    def head(self, n: int) -> Signals:
        """The signals of the first ``n`` bars."""
        return self.between(0, n)


SIGNAL_NAMES = ("long_entry", "long_exit", "short_entry", "short_exit")


def bar_days(frame: BarFrame, interval: Interval) -> IntArray:
    """Day number of each bar's date (its session's for intraday bars)."""
    if interval.is_intraday and frame.session is not None:
        return frame.session
    return frame.time // SECONDS_PER_DAY


def session_opening(session: IntArray | None, i: int) -> int:
    """Bar ``i``, or the next session's first bar when ``i`` is inside a session (``len``: none),
    so a window or the holdout never starts mid-session, whatever the session's hours (V1a-7)."""
    if session is None or not 0 < i < len(session) or session[i] != session[i - 1]:
        return i
    later = np.flatnonzero(session[i:] != session[i])
    return i + int(later[0]) if len(later) else len(session)


def _period(days: IntArray, interval: Interval) -> IntArray:
    if interval is Interval.D1:
        return days
    return period_keys(days * SECONDS_PER_DAY, interval)


def align_context(
    decision: BarFrame, decision_interval: Interval, context: BarFrame, context_interval: Interval
) -> IntArray:
    """For each decision bar, the index of the last context bar closed by then (-1: none)."""
    if context_interval.is_intraday:
        ends = context.time + context_interval.seconds
        now = decision.time + decision_interval.seconds
        return np.searchsorted(ends, now, side="right").astype(np.int64) - 1
    ctx = _period(context.time // SECONDS_PER_DAY, context_interval)
    now = _period(bar_days(decision, decision_interval), context_interval)
    return np.searchsorted(ctx, now, side="left").astype(np.int64) - 1


def take_aligned(values: FloatArray, index: IntArray) -> FloatArray:
    """``values[index]``, NaN where ``index`` is -1."""
    if len(values) == 0:
        return np.full(len(index), np.nan)
    out = values[np.maximum(index, 0)]
    return np.where(index >= 0, out, np.nan)


class IndicatorSource:
    """Indicator outputs on the decision bars, computing context intervals on their own bars."""

    def __init__(
        self,
        frame: BarFrame,
        interval: Interval,
        context: ContextBars,
        allowed: Sequence[Interval],
        info: SymbolInfo | None = None,
        peers: PeerBars | None = None,
    ) -> None:
        self.frame = frame
        self.interval = interval
        self.info = info  # what an indicator takes from the symbol (the calendar's exchange)
        self._context = context
        # Other symbols' bars (the s-score's market and sector ETF); None: none (NaN values).
        self._peers = peers
        self._peer_bars: dict[tuple[str, Interval], BarFrame] = {}
        #: An indicator here read other symbols' bars (whether or not they were given).
        self.read_peers = False
        #: The indicators read here, those inside an expression too (shared by prefixes): what an
        #: account's run was computed with (ADR 0332).
        self.used: set[str] = set()
        self._allowed = tuple(allowed)
        # Context bars and their outputs do not depend on the decision bars: shared by prefixes.
        self._bars: dict[Interval, BarFrame] = {}
        self._outputs: dict[tuple[Interval, str, str], Outputs] = {}
        # Outputs on the decision bars too: a research's variations (C2) mostly reuse them.
        self._decision: dict[tuple[str, str], Outputs] = {}

    def prefix(self, n: int) -> IndicatorSource:
        """The same source on the first ``n`` decision bars (sharing the context caches)."""
        out = copy.copy(self)  # shallow: the context caches are shared
        out.frame = self.frame.take(slice(0, n))
        out._decision = {}  # other bars
        return out

    def __call__(
        self, indicator_id: str, interval: Interval | None, params: Mapping[str, object]
    ) -> Outputs:
        spec = get_spec(indicator_id)
        params = bind_symbol(spec, resolve_params(spec, params), self.info)
        self.used.update((indicator_id, *computed(indicator_id, params)))
        key = (indicator_id, repr(sorted(params.items())))
        if interval is None or interval is self.interval:
            if key not in self._decision:
                peers = self._peer_frames(spec, params, self.interval)
                self._decision[key] = spec.run(
                    self.frame, params, peers=peers, interval=self.interval
                )
            # Copies: a Python strategy may write into what it is given.
            return {name: v.copy() for name, v in self._decision[key].items()}
        if interval not in self._allowed:
            allowed = ", ".join(self._allowed) or "none"
            raise ValueError(f"{interval} is not a context interval here (allowed: {allowed})")
        if interval not in self._bars:
            self._bars[interval] = self._context(interval)
        bars = self._bars[interval]
        if (interval, *key) not in self._outputs:
            peers = self._peer_frames(spec, params, interval)
            self._outputs[(interval, *key)] = spec.run(bars, params, peers=peers, interval=interval)
        index = align_context(self.frame, self.interval, bars, interval)
        return {name: take_aligned(v, index) for name, v in self._outputs[(interval, *key)].items()}

    def _peer_frames(
        self, spec: IndicatorSpec, params: Params, interval: Interval
    ) -> dict[str, BarFrame] | None:
        peers = self._peers
        if not spec.peers(params):
            return None
        self.read_peers = True
        if peers is None:
            return None

        def load(symbol: str) -> BarFrame:
            if (symbol, interval) not in self._peer_bars:
                self._peer_bars[(symbol, interval)] = peers(symbol, interval)
            return self._peer_bars[(symbol, interval)]

        return load_peers(spec, params, load)


def any_group(
    groups: Sequence[Sequence[Condition]], frame: BarFrame, outputs: Sequence[Outputs]
) -> BoolArray:
    """OR over groups of the AND of each group's conditions (all false without groups)."""
    out = np.zeros(len(frame), dtype=np.bool_)
    for group in groups:
        out |= evaluate(group, frame, outputs)
    return out


def rule_outputs(indicators: Sequence[StrategyIndicator], source: IndicatorSource) -> list[Outputs]:
    return [source(ind.id, ind.interval, ind.params) for ind in indicators]


def rule_signals(strategy: RulesStrategy, source: IndicatorSource) -> Signals:
    """The four signals of a rules strategy on ``source.frame``."""
    frame = source.frame
    outputs = rule_outputs(strategy.indicators, source)
    gate = (
        any_group(strategy.filters, frame, outputs)
        if strategy.filters
        else np.ones(len(frame), dtype=np.bool_)
    )

    def base(at: Operand | None) -> FloatArray | None:
        return None if at is None else operand_series(at, frame, outputs)

    return Signals(
        long_entry=any_group(strategy.long.entry, frame, outputs) & gate,
        long_exit=any_group(strategy.long.exit, frame, outputs),
        short_entry=any_group(strategy.short.entry, frame, outputs) & gate,
        short_exit=any_group(strategy.short.exit, frame, outputs),
        long_at=base(strategy.entry.long_at),
        short_at=base(strategy.entry.short_at),
    )
