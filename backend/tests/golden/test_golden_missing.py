"""LK8's needed conditions (``app.analysis.missing``) against a brute-force golden model: every way
of turning a rule's leaves, tried one by one on random trees of gates, sharing no code with it."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from itertools import product

import numpy as np
import pytest

from app.analysis.missing import (
    MOVE_BARS,
    UNKNOWN,
    UNREAD,
    Branch,
    Join,
    need,
    typical_move,
)
from app.analysis.screen import gated
from app.models.screens import Gate

Truth = bool | None


@dataclass
class Tree:
    """A gate (``op``, its number, its weights) of others, or the leaf number ``leaf``."""

    leaf: int = -1
    op: str = ""
    k: float = 0
    weights: tuple[float, ...] = ()
    parts: tuple[Tree, ...] = ()


def holds(tree: Tree, truths: list[bool]) -> bool:
    if tree.leaf >= 0:
        return truths[tree.leaf]
    total = 0.0
    for part, w in zip(tree.parts, tree.weights, strict=True):
        if holds(part, truths):
            total += w
    total = round(total, 9)
    return {
        "<": total < tree.k, "<=": total <= tree.k, ">": total > tree.k, ">=": total >= tree.k,
    }[tree.op]  # fmt: skip


def verdict(tree: Tree, leaves: list[Truth]) -> Truth:
    """What the rule is whatever its undecided leaves turn out to be (None: it depends)."""
    seen = {
        holds(tree, list(full))
        for full in product(*[(True, False) if v is None else (v,) for v in leaves])
    }
    return seen.pop() if len(seen) == 1 else None


def golden(tree: Tree, leaves: list[Truth], far: list[float]) -> tuple[float, int, float]:
    """(the fewest leaves to turn, the fewest undecided ones among those choices, the least
    farthest distance of the decided ones among these)."""
    best = (math.inf, 0, UNKNOWN)
    for after in product(*[(None, True, False) if v is None else (v, not v) for v in leaves]):
        turned = [i for i, v in enumerate(after) if v is not leaves[i]]
        if verdict(tree, list(after)) is True:
            decided = [far[i] for i in turned if leaves[i] is not None]
            best = min(
                best, (len(turned), len(turned) - len(decided), max(decided, default=UNREAD))
            )
    return best


def grow(rng: random.Random, room: int, start: int, depth: int) -> tuple[Tree, int]:
    """A random tree over the leaves from ``start``, at most ``room`` of them."""
    if (room == 1 and rng.random() < 0.8) or depth == 0:
        return Tree(leaf=start), start + 1
    parts: list[Tree] = []
    at, left = start, room
    for _ in range(rng.randint(1, min(4, room))):
        part, after = grow(rng, rng.randint(1, max(1, left - 1)), at, depth - 1)
        parts.append(part)
        left -= after - at
        at = after
        if left <= 0:
            break
    n = len(parts)
    ones = (1.0,) * n
    kind = rng.choice(["and", "or", "not", "at_least", "score", "score"])
    if kind == "and":
        return Tree(op=">=", k=n, weights=ones, parts=tuple(parts)), at
    if kind == "or":
        return Tree(op=">=", k=1, weights=ones, parts=tuple(parts)), at
    if kind == "at_least":
        return Tree(op=">=", k=rng.randint(1, n), weights=ones, parts=tuple(parts)), at
    if kind == "not":
        inner = Tree(op=">=", k=n, weights=ones, parts=tuple(parts))
        return Tree(op="<", k=1, weights=(1.0,), parts=(inner,)), at
    weights = tuple(rng.choice([-2.0, -1.0, 0.0, 0.1, 0.2, 0.5, 1.0, 2.0]) for _ in parts)
    op, k = rng.choice(["<", "<=", ">", ">="]), rng.choice([-1.0, 0.3, 0.5, 1.0, 1.5, 2.0])
    return Tree(op=op, k=k, weights=weights, parts=tuple(parts)), at


def branch(tree: Tree, leaves: list[Truth], far: list[float]) -> Branch:
    if tree.leaf >= 0:
        return Branch(leaves[tree.leaf], tree.leaf, far[tree.leaf])
    parts = tuple(branch(p, leaves, far) for p in tree.parts)
    gate = Gate(tree.k, tree.weights)
    return Branch(gated(gate, [p.met for p in parts], tree.op), None, join=Join(tree.op, gate),
                  parts=parts)  # fmt: skip


@pytest.mark.parametrize("seed", range(12))
def test_the_fewest_and_nearest_against_every_choice(seed: int) -> None:
    rng = random.Random(seed)
    missed = undecided = never = 0
    for _ in range(120):
        tree, n = grow(rng, rng.randint(1, 6), 0, 3)
        leaves: list[Truth] = [rng.choice([True, False, False, None][: 4 - rng.randint(0, 1)])
                               for _ in range(n)]  # fmt: skip
        far = [rng.choice([UNKNOWN, *(round(rng.uniform(0, 5), 2) for _ in range(6))])
               for _ in range(n)]  # fmt: skip
        root = branch(tree, leaves, far)
        assert root.met is verdict(tree, leaves)
        got = need(root)
        if root.met is True:
            assert got is None
            continue
        assert got is not None
        assert (got.turns, got.unread, got.far) == golden(tree, leaves, far)
        if math.isinf(got.turns):
            never += 1
            assert got.at is None
            continue
        assert got.at is not None
        if got.far == UNREAD:  # every leaf it needs is undecided
            assert leaves[got.at] is None
        else:
            assert leaves[got.at] is not None
            assert far[got.at] == got.far
        undecided += got.unread > 0
        missed += got.unread == 0
    assert min(missed, undecided, never) > 0, "every kind was tried"


def test_a_typical_move_against_a_loop() -> None:
    rng = np.random.default_rng(3)
    gap = np.cumsum(rng.standard_normal(200)) * 7
    total = 0.0
    for i in range(MOVE_BARS):
        change = float(gap[len(gap) - 1 - i]) - float(gap[len(gap) - 2 - i])
        total += change * change
    got = typical_move(gap, 100.0)
    assert got is not None
    assert got == pytest.approx(math.sqrt(total / MOVE_BARS), rel=1e-12)
    # 60 changes need 61 bars, all of them there; a gap that stands still has no move
    assert typical_move(gap[-61:], 100.0) == got
    assert typical_move(gap[-60:], 100.0) is None
    holed = gap.copy()
    holed[-30] = np.nan
    assert typical_move(holed, 100.0) is None
    assert typical_move(np.full(200, 5.0), 100.0) is None
    assert typical_move(1e-14 * gap, 100.0) is None  # rounding, not a move


def test_an_undecided_leaf_deep_in_a_gate_still_comes_last() -> None:
    """``(a and b) or (c and d)``: ``a`` is undecided, so ``c`` and ``d`` are what is needed."""
    far = [0.0, 0.1, 5.0, 6.0]
    pair = Join(">=", Gate(2, (1.0, 1.0)))
    leaves = [Branch(None if i == 0 else False, i, d) for i, d in enumerate(far)]
    both = [Branch(False, None, join=pair, parts=tuple(leaves[i : i + 2])) for i in (0, 2)]
    root = Branch(False, None, join=Join(">=", Gate(1, (1.0, 1.0))), parts=tuple(both))
    assert need(root) == (2, 0, 6.0, 3)


@pytest.mark.parametrize("seed", range(4))
def test_an_odd_number_of_against_every_choice(seed: int) -> None:
    rng = random.Random(seed)
    for _ in range(60):
        trees: list[Tree] = []
        n = 0
        for _ in range(rng.randint(1, 3)):
            tree, n = grow(rng, rng.randint(1, 3), n, 2)
            trees.append(tree)
        leaves: list[Truth] = [rng.choice([True, False, False, None]) for _ in range(n)]
        parts = tuple(branch(t, leaves, [1.0] * n) for t in trees)
        met = [p.met for p in parts]
        root = Branch(None if None in met else met.count(True) % 2 == 1, None,
                      join=Join("xor", Gate(1, (1.0,) * len(parts))), parts=parts)  # fmt: skip
        got = need(root)
        if root.met is True:
            assert got is None
            continue
        best = (math.inf, 0)
        for after in product(*[(None, True, False) if v is None else (v, not v) for v in leaves]):
            seen = [verdict(t, list(after)) for t in trees]
            if None not in seen and seen.count(True) % 2 == 1:
                turned = [i for i, v in enumerate(after) if v is not leaves[i]]
                best = min(best, (len(turned), sum(leaves[i] is None for i in turned)))
        assert got == (*best, UNKNOWN, None)
