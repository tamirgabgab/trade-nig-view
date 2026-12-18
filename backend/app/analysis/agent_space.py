r"""The research agent's search space (NT7, ADR 0170): a closed, countable set of conditions.

**Atoms.** Each atom is one true/false expression of NT3's language (``app.analysis.expr``) over
the registry's indicators on daily bars, from one of six **templates**:

* ``level``: an output against a fixed level (``rsi(14) < 30``);
* ``versus``: an output against another output (``close > sma(200)``);
* ``cross``: one output crossing another or a level (``cross_above(close, sma(50))``);
* ``zscore``: the z-score of an expression past a level (``zscore(close, 20) < -2``);
* ``trend``: ``rising`` / ``falling`` (``rising(sma(50), 5)``);
* ``time``: a weekday or a month (``weekday == 1``).

and, when asked, QB8's ranking features as conditions (``qb8``: 12-1 momentum and the 52-week
high's nearness; its s-score and beta read other symbols, which an expression cannot). The
parameters sit on a coarse grid of round values, so the family stays small and every number is a
convention, not a fit. Each atom has a **group** (its indicator family): a candidate takes at
most one atom of a group (two RSI levels would contradict or repeat each other).

**Candidates.** One to :data:`MAX_ATOMS` atoms (Settings > Quant's, 1 to 4, DEF13) joined by AND
(an LP9 group, one row each: the watcher's own rule, so Approve watches the bars that were
tested). :func:`candidates` lists every single atom first, then pairs (:data:`PAIR_SHARE` of the
budget left), triples and fours drawn without repetition by a seeded generator until the budget is
spent: the same space, budget and seed give the same list, so a rerun tries the same candidates
and the trial registry counts each once.
"""

from __future__ import annotations

import itertools
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Literal

from app.models.screens import FilterGroup, FilterRow, ScreenFilters, ScreenOperand

Template = Literal["level", "versus", "cross", "zscore", "trend", "time", "qb8"]
TEMPLATES: tuple[Template, ...] = ("level", "versus", "cross", "zscore", "trend", "time")
MAX_ATOMS = 3
#: The share of the budget past the single atoms given to pairs (the rest to triples).
PAIR_SHARE = 0.6
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip


@dataclass(frozen=True, slots=True)
class Atom:
    template: Template
    group: str
    expr: str
    words: str


def _atoms() -> list[Atom]:
    out: list[Atom] = []

    def add(template: Template, group: str, expr: str, words: str) -> None:
        out.append(Atom(template, group, expr, words))

    for n in (7, 14):
        for lvl in (20, 30):
            add("level", f"rsi{n}", f"rsi({n}) < {lvl}", f"RSI {n} below {lvl}")
        for lvl in (70, 80):
            add("level", f"rsi{n}", f"rsi({n}) > {lvl}", f"RSI {n} above {lvl}")
    add("level", "stoch", "stoch(14).k < 20", "Stochastic %K 14 below 20")
    add("level", "stoch", "stoch(14).k > 80", "Stochastic %K 14 above 80")
    add("level", "adx", "adx(14).adx > 25", "ADX 14 above 25 (a trend)")
    add("level", "adx", "adx(14).adx < 20", "ADX 14 below 20 (no trend)")
    add("level", "rvol", "rvol(20) > 1.5", "Relative volume 20 above 1.5")
    add("level", "rvol", "rvol(20) > 2", "Relative volume 20 above 2")
    add("level", "hvp", "hv_percentile().rank < 20", "Volatility in its lowest fifth of a year")
    add("level", "hvp", "hv_percentile().rank > 80", "Volatility in its highest fifth of a year")
    for n in (20, 50, 200):
        add("versus", f"close-sma{n}", f"close > sma({n})", f"Close above SMA {n}")
        add("versus", f"close-sma{n}", f"close < sma({n})", f"Close below SMA {n}")
    for a, b in ((20, 50), (50, 200)):
        add("versus", f"sma{a}-sma{b}", f"sma({a}) > sma({b})", f"SMA {a} above SMA {b}")
        add("versus", f"sma{a}-sma{b}", f"sma({a}) < sma({b})", f"SMA {a} below SMA {b}")
    add("versus", "bb", "close > bb(20, 2).upper", "Close above the upper Bollinger band")
    add("versus", "bb", "close < bb(20, 2).lower", "Close below the lower Bollinger band")
    add("versus", "macd", "macd().macd > macd().signal", "MACD above its signal")
    add("versus", "macd", "macd().macd < macd().signal", "MACD below its signal")
    for n in (20, 55):
        up, low = f"lag(donchian({n}).upper, 1)", f"lag(donchian({n}).lower, 1)"
        add("versus", f"donchian{n}", f"close > {up}", f"Close above the prior {n}-day high")
        add("versus", f"donchian{n}", f"close < {low}", f"Close below the prior {n}-day low")
    for n in (20, 50, 200):
        g = f"x-close-sma{n}"
        add("cross", g, f"cross_above(close, sma({n}))", f"Close crosses above SMA {n}")
        add("cross", g, f"cross_below(close, sma({n}))", f"Close crosses below SMA {n}")
    for a, b in ((20, 50), (50, 200)):
        g = f"x-sma{a}-sma{b}"
        add("cross", g, f"cross_above(sma({a}), sma({b}))", f"SMA {a} crosses above SMA {b}")
        add("cross", g, f"cross_below(sma({a}), sma({b}))", f"SMA {a} crosses below SMA {b}")
    add("cross", "x-rsi", "cross_above(rsi(14), 30)", "RSI 14 crosses back above 30")
    add("cross", "x-rsi", "cross_below(rsi(14), 70)", "RSI 14 crosses back below 70")
    add("cross", "x-macd", "cross_above(macd().macd, macd().signal)", "MACD crosses above signal")
    add("cross", "x-macd", "cross_below(macd().macd, macd().signal)", "MACD crosses below signal")
    for n in (20, 50):
        add(
            "zscore",
            f"z-close{n}",
            f"zscore(close, {n}) < -2",
            f"Close 2 sd below its {n}-day mean",
        )
        add(
            "zscore", f"z-close{n}", f"zscore(close, {n}) > 2", f"Close 2 sd above its {n}-day mean"
        )
    add("zscore", "z-volume", "zscore(volume, 20) > 2", "Volume 2 sd above its 20-day mean")
    add("zscore", "z-ret", "zscore(pct(close, 1), 20) < -2", "A day's return 2 sd below normal")
    add("zscore", "z-ret", "zscore(pct(close, 1), 20) > 2", "A day's return 2 sd above normal")
    for n in (20, 50, 200):
        g = f"t-sma{n}"
        add("trend", g, f"rising(sma({n}), 5)", f"SMA {n} rising over 5 days")
        add("trend", g, f"falling(sma({n}), 5)", f"SMA {n} falling over 5 days")
    add("trend", "t-close", "rising(close, 20)", "Close above its value 20 days ago")
    add("trend", "t-close", "falling(close, 20)", "Close below its value 20 days ago")
    for d, name in enumerate(WEEKDAYS, start=1):
        add("time", "weekday", f"weekday == {d}", f"On a {name}")
    for m, name in enumerate(MONTHS, start=1):
        add("time", "month", f"month == {m}", f"In {name}")
    add("qb8", "momentum", "momentum_12_1() > 0", "12-1 momentum positive (QB8)")
    add("qb8", "momentum", "momentum_12_1() < 0", "12-1 momentum negative (QB8)")
    add("qb8", "high52", "high_52w() > 0.95", "Within 5% of the 52-week high (QB8)")
    add("qb8", "high52", "high_52w() < 0.8", "More than 20% under the 52-week high (QB8)")
    return out


#: Every atom of the space, in a fixed order.
ATOMS: tuple[Atom, ...] = tuple(_atoms())
#: The groups (indicator families) Claude may narrow the space to, with an example each.
GROUPS: dict[str, str] = {a.group: a.words for a in reversed(ATOMS)}


def atoms(
    templates: Iterable[Template] = TEMPLATES, groups: Iterable[str] | None = None
) -> list[Atom]:
    """The atoms of ``templates`` (and of ``groups`` only, when given), in the fixed order."""
    keep_t = set(templates)
    keep_g = None if groups is None else set(groups)
    return [a for a in ATOMS if a.template in keep_t and (keep_g is None or a.group in keep_g)]


@dataclass(frozen=True, slots=True)
class Candidate:
    atoms: tuple[int, ...]  # indices into the run's atom list, ascending

    def key(self, space: Sequence[Atom]) -> str:
        """The rule as one NT3 expression: its trial and holdout key."""
        return " and ".join(space[i].expr for i in self.atoms)

    def words(self, space: Sequence[Atom]) -> str:
        return " and ".join(space[i].words for i in self.atoms)

    def filters(self, space: Sequence[Atom]) -> ScreenFilters:
        """The rule as a watcher's: one AND group, one expression row an atom."""
        rows = [FilterRow(left=ScreenOperand(expr=space[i].expr)) for i in self.atoms]
        return ScreenFilters(groups=[FilterGroup(rows=rows)])


def _draw(space: Sequence[Atom], size: int, want: int, rng: random.Random) -> list[tuple[int, ...]]:
    """``want`` combinations of ``size`` atoms of distinct groups, drawn by ``rng``, sorted."""
    if size <= 3:  # noqa: PLR2004 - every combination listed, then a sample without repeats
        pool = [
            c
            for c in itertools.combinations(range(len(space)), size)
            if len({space[i].group for i in c}) == size
        ]
        return sorted(rng.sample(pool, min(want, len(pool))))
    # shortcut: fours are too many to list (1.6M of 80 atoms), so they are drawn one at a time
    # with up to 50 tries each; a space with fewer distinct fours may end a little short.
    seen: set[tuple[int, ...]] = set()
    if len({a.group for a in space}) < size:  # no four of distinct groups at all
        return []
    for _ in range(50 * want):
        if len(seen) >= want:
            break
        c = tuple(sorted(rng.sample(range(len(space)), size)))
        if len({space[i].group for i in c}) == size:
            seen.add(c)
    return sorted(seen)


def candidates(
    space: Sequence[Atom],
    budget: int,
    seed: int,
    max_atoms: int = MAX_ATOMS,
    pair_share: float = PAIR_SHARE,
) -> list[Candidate]:
    """At most ``budget`` candidates over ``space`` (module docstring): the singles, then pairs
    and triples of distinct groups drawn by ``seed``. A budget under the space draws its singles
    from every template in turn (each template's own order shuffled by ``seed``)."""
    rng = random.Random(seed)  # noqa: S311 - a reproducible draw, not a secret
    if budget < len(space):
        by: dict[str, list[int]] = {}
        for i, a in enumerate(space):
            by.setdefault(a.template, []).append(i)
        for ids in by.values():
            rng.shuffle(ids)
        turns = itertools.chain.from_iterable(itertools.zip_longest(*by.values()))
        picked = [i for i in turns if i is not None][:budget]
        return [Candidate((i,)) for i in sorted(picked)]
    singles = [Candidate((i,)) for i in range(len(space))]
    left = budget - len(singles)
    if left <= 0:
        return singles
    out = list(singles)
    for size in range(2, max_atoms + 1):
        # The largest size takes what is left; pairs their share; triples, under fours, half.
        rest = budget - len(out)
        want = (
            rest
            if size == max_atoms
            else round(left * pair_share)
            if size == 2  # noqa: PLR2004
            else round(rest / (max_atoms - size + 1))
        )
        out += [Candidate(c) for c in _draw(space, size, want, rng)]
    return out
