r"""What a rule still needs to hold (LK8, ADR 0218): which of its conditions have to turn, how far
the farthest of them is, and which one that is.

**A rule is a tree.** Its leaves are conditions; every branch joins its parts :math:`p_i` as a
weighted sum against a number,

.. math:: \sum_i w_i\, p_i \;\mathrm{op}\; k, \qquad p_i \in \{0, 1\}

* ``and`` of n: the sum of weights of 1 is at least :math:`n`; ``or``: at least 1;
* ``at_least(k, ...)``: at least :math:`k`; ``score(...) op k``: its own weights and comparison;
* ``not x``: :math:`p < 1`.

A form's groups are branches (joined by one ``and``), and so are an expression's own ``and``,
``or``, ``not``, ``at_least`` and ``score`` (:func:`split`): a gate means the same in both.
A branch's verdict is ``app.analysis.screen.gated``'s, the one the check itself uses.

**What is needed** (:func:`need`): the smallest number of conditions that have to turn for the
rule to hold, and among those choices the one whose farthest condition is nearest:

.. math:: \min_S \Big( |S|,\; \max_{i \in S} d_i \Big)

with :math:`d_i` the leaf's distance in its own typical moves (below). A part whose weight pushes
the wrong way (a ``not``, a negative weight) has to *stop* holding: its distance is its margin.
Each condition is taken as moving alone; a condition written twice counts twice.

* A leaf that has to turn and has no distance (a sector, a sequence, a crossing already past) is
  farther than any number: when it is needed the distance is unknown, never a guess, and it is
  the one named.
* An undecided leaf (a warm-up) counts among those needed, is chosen last, and is not measured:
  the distance is of the decided ones beside it, if any.
* ``xor`` has no direction: one condition has to turn, any of them, and no distance.
* A score that no choice can reach needs infinitely many.

**A typical move** (:func:`typical_move`) of a condition ``a op b`` is the root mean square of the
one-bar changes of its gap :math:`g_t = a_t - b_t` over the last :math:`n = 60` bars (a standard
deviation around zero, so a steady drift counts; both sides' moves are in it),

.. math:: \sigma_t = \sqrt{\tfrac1n \sum_{i=0}^{n-1} (g_{t-i} - g_{t-i-1})^2}

and the distance is :math:`d = |g_t| / \sigma_t`. None when one of the changes is missing, or when
the gap does not move (:math:`\sigma \le 10^{-12} \max(|a_t|, |b_t|)`). It says how far, not how
likely: conditions move together, and a move of :math:`1\sigma` is an ordinary bar's.

A clock or a counter (``hour``, ``days_to``, ``count``, ``bars_since``, ``score``;
:func:`stepped`) has its gap in its own units and no :math:`\sigma`: its steps are not a spread.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from app.analysis.expr import Binary, Call, Logic, Name, Node, Num, Unary
from app.analysis.expr_eval import MIRROR, TIMES, compare
from app.models.bars import FloatArray
from app.models.screens import Gate

#: The one-bar changes a typical move is read from.
MOVE_BARS = 60
#: A distance that is not known, and an undecided condition's: after every number, in this order.
UNKNOWN = sys.float_info.max
UNDECIDED = math.inf

OPPOSITE = {"<": ">=", ">=": "<", ">": "<=", "<=": ">"}
#: The functions whose value is a counter.
STEPPED = frozenset({"count", "bars_since", "score", "days_to"})


@dataclass(frozen=True, slots=True)
class Join:
    """How a branch joins its parts: the weights' sum ``op`` the threshold (``xor``: an odd
    number of them)."""

    op: str
    gate: Gate


@dataclass(frozen=True, slots=True)
class Branch:
    """A condition of a rule at the last bar, or the join of some."""

    met: bool | None
    at: int | None  # its place in the caller's list
    far: float = UNKNOWN  # a leaf's distance until it turns
    join: Join | None = None
    parts: tuple[Branch, ...] = ()


class Need(NamedTuple):
    turns: float  # the conditions that have to turn (infinite: it can never hold)
    far: float  # the farthest one's distance (UNKNOWN or UNDECIDED: none)
    at: int | None  # that one


def every(n: int) -> Join:
    return Join(">=", Gate(n, (1.0,) * n))


def split(node: Node) -> tuple[Join, tuple[Node, ...]] | None:
    """The parts of a true/false expression that is a gate of others, and how they join."""
    match node:
        case Unary(op="not", x=x):
            return Join("<", Gate(1, (1.0,))), (x,)
        case Logic(op=op, args=args):
            return Join(">=", Gate(1 if op == "or" else len(args), (1.0,) * len(args))), args
        case Call(name="at_least", args=(Num(value=k), *parts)):
            return Join(">=", Gate(k, (1.0,) * len(parts))), tuple(parts)
        case Binary(op=op, a=a, b=b) if op in OPPOSITE:
            if isinstance(a, Num):
                a, b, op = b, a, MIRROR[op]
            if isinstance(a, Call) and a.name == "score" and isinstance(b, Num):
                weights = tuple(w.value for w in a.args[1::2] if isinstance(w, Num))
                return Join(op, Gate(b.value, weights)), a.args[::2]
        case _:
            pass
    return None


def need(b: Branch, want: bool = True) -> Need | None:
    """What has to turn for ``b`` to be ``want`` (module docstring); None: it is."""
    join = b.join
    if b.met is want:
        return None
    if join is None:
        return Need(1, UNDECIDED if b.met is None else b.far, b.at)
    if join.op == "xor":
        return Need(1, UNDECIDED if b.met is None else UNKNOWN, None)
    op = join.op if want else OPPOSITE[join.op]
    up = op in (">", ">=")
    standing = 0.0  # the sum with every part that can still help standing the other way
    turns: list[tuple[Need, float]] = []
    for part, w in zip(b.parts, join.gate.weights, strict=True):
        toward = (w > 0) == up
        found = need(part, toward)
        standing += w * (toward == (found is None))
        if found is not None:
            turns.append((found, w if toward else -w))

    def reached(gain: float) -> bool:
        total = np.array([round(standing + gain, 9)])  # rounded as the check's own sum
        return compare(op, total, np.array([join.gate.threshold]))[0] == 1

    # Nearest first: for each count, the largest gain so far. The first choice to reach the
    # threshold at a count is that count's nearest one, so it stays.
    best: dict[float, tuple[float, tuple[Need, ...]]] = {0: (0.0, ())}
    for found, gain in sorted(turns, key=lambda t: t[0].far):
        for count, (sofar, chosen) in list(best.items()):
            total, at = sofar + gain, count + found.turns
            held = best.get(at)
            if held is None or (abs(total) > abs(held[0]) and not reached(held[0])):
                best[at] = (total, (*chosen, found))
    count = min((count for count, (gain, _) in best.items() if reached(gain)), default=math.inf)
    if count == math.inf:
        return Need(count, UNKNOWN, None)
    chosen = best[count][1]
    known = [c for c in chosen if c.far != UNDECIDED] or chosen
    far = max(known, key=lambda c: c.far)
    return Need(count, far.far, far.at)


def typical_move(gap: FloatArray, scale: float) -> float | None:
    """The gap's typical one-bar move (module docstring); ``scale``: its sides' size."""
    changes = np.diff(gap[-MOVE_BARS - 1 :])
    if len(changes) < MOVE_BARS:
        return None
    move = float(np.sqrt(np.mean(changes * changes)))
    return move if np.isfinite(move) and move > 1e-12 * scale else None


def stepped(node: Node) -> bool:
    """Whether a number is a clock or a counter (module docstring)."""
    match node:
        case Name(name=name):
            return name in TIMES
        case Unary(x=x):
            return stepped(x)
        case Binary(a=a, b=b):
            return stepped(a) or stepped(b)
        case Call(name="if", args=args):
            return any(stepped(a) for a in args[1:])
        case Call(name=name, args=args):
            return name in STEPPED or any(stepped(a) for a in args)
        case _:
            return False
