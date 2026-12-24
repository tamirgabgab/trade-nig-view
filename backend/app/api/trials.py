"""The trials of each set of rules on each symbol (B4, ADR 0047).

Every configuration that a backtest, a research's variation, an idea, a sweep or a walk-forward
runs is kept with its annual Sharpe, across sessions (``DocumentStore("trials")``), under the
rules without their numbers (``research.structure_key``) and the symbol: the Deflated Sharpe always
knows how many were tried and how far their Sharpes spread. A configuration counts once on each
interval (a walk-forward's once in each window).
"""

from __future__ import annotations

import hashlib
import math
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

from app.backtest.evaluation import deflated_sharpe, moments
from app.backtest.metrics import Metrics, excess_returns
from app.backtest.python_loader import PythonStrategies
from app.backtest.research import structure_key
from app.backtest.strategy import PythonStrategy, Strategy
from app.errors import RevisionConflictError
from app.indicators.registry import ParamSpec
from app.models.bars import FloatArray
from app.storage.documents import SCHEMA_VERSION, DocumentStore


@dataclass(frozen=True, slots=True)
class Trials:
    count: int
    variance: float  # of the trials' annual Sharpes


def record(
    store: DocumentStore, structure: str, symbol: str, sharpes: Mapping[str, float]
) -> Trials:
    """Add ``sharpes`` (configuration: annual Sharpe) to the trials of ``structure`` on
    ``symbol``; all the trials so far."""
    name = _name(structure, symbol)
    while True:  # another request saved meanwhile (it got through): read again
        found = store.get(name)
        revision, document = (0, {}) if found is None else found[:2]
        trials = {**cast("dict[str, Any]", document.get("trials") or {}), **sharpes}
        try:
            store.put(name, revision, {"schema_version": SCHEMA_VERSION, "trials": trials})
            break
        except RevisionConflictError:
            continue
    return _trials(trials)


def _name(structure: str, symbol: str) -> str:
    return hashlib.sha1(f"{structure}|{symbol}".encode()).hexdigest()  # noqa: S324 - a key


def _trials(trials: Mapping[str, object]) -> Trials:
    values = [float(cast("float", v)) for v in trials.values()]
    return Trials(len(values), statistics.pvariance(values) if len(values) > 1 else 0.0)


def values(store: DocumentStore, structure: str, symbol: str) -> dict[str, float]:
    """The trials of ``structure`` on ``symbol`` so far: configuration, annual Sharpe."""
    found = store.get(_name(structure, symbol))
    trials = cast("dict[str, Any]", (found or (0, {}))[1].get("trials") or {})
    return {k: float(v) for k, v in trials.items()}


def counted(store: DocumentStore, structure: str, symbol: str) -> Trials:
    """The trials of ``structure`` on ``symbol`` so far (none: 0)."""
    found = store.get(_name(structure, symbol))
    return _trials(cast("dict[str, Any]", (found or (0, {}))[1].get("trials") or {}))


def params_of(strategy: Strategy, files: PythonStrategies) -> tuple[ParamSpec, ...]:
    """A Python file's parameters (a rules strategy has none)."""
    return files.load(strategy.module).params if isinstance(strategy, PythonStrategy) else ()


def config(
    strategy: Strategy, interval: str, python_params: Sequence[ParamSpec] = ()
) -> tuple[str, str]:
    """(structure, configuration on ``interval``) of a strategy."""
    structure, full = structure_key(strategy, python_params)
    return structure, f"{full}:{interval}"


def record_run(
    store: DocumentStore,
    strategy: Strategy,
    symbol: str,
    interval: str,
    metrics: Metrics,
    python_params: Sequence[ParamSpec] = (),
) -> Trials:
    """One run among the trials of its rules on ``symbol`` (no Sharpe: 0)."""
    structure, key = config(strategy, interval, python_params)
    return record(store, structure, symbol, {key: metrics.sharpe or 0.0})


def deflated(
    equity: FloatArray,
    capital: float,
    trials: Trials,
    bars_per_year: float,
    idle: FloatArray | None = None,
) -> float | None:
    """The Deflated Sharpe of a run's equity among ``trials`` (None: not defined); ``idle``: the
    growth of its idle cash, which its returns are read above (BT1)."""
    if not bars_per_year > 0:
        return None
    m = moments(excess_returns(equity, capital, idle))
    value = deflated_sharpe(m, trials.count, trials.variance / bars_per_year)
    return value if math.isfinite(value) else None
