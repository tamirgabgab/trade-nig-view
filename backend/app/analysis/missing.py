r"""What a rule still needs to hold (LK8, ADR 0219): which of its conditions have to turn, how far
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
rule to hold; among those choices, the fewest undecided ones, and then the one whose farthest
condition is nearest:

.. math:: \min_S \Big( |S|,\; |S \cap U|,\; \max_{i \in S \setminus U} d_i \Big)

with :math:`U` the undecided leaves and :math:`d_i` a leaf's distance in its own typical moves
(below). A part whose weight pushes
the wrong way (a ``not``, a negative weight) has to *stop* holding: its distance is its margin.
Each condition is taken as moving alone; a condition written twice counts twice.

* A leaf that has to turn and has no distance (a sector, a sequence, a crossing already past) is
  farther than any number: when it is needed the distance is unknown, never a guess, and it is
  the one named.
* An undecided leaf (a warm-up) is not measured: the distance is of the decided ones beside it,
  if any.
* ``xor`` has no direction: any one part will do, the one with the fewest conditions to turn,
  and no distance.
* A score that no choice can reach needs infinitely many.

**A typical move** (:func:`typical_move`) of a condition ``a op b`` is the root mean square of the
one-bar changes of its gap :math:`g_t = a_t - b_t` over the last :math:`n = 60` bars (a standard
deviation around zero, so a steady drift counts; both sides' moves are in it),

.. math:: \sigma_t = \sqrt{\tfrac1n \sum_{i=0}^{n-1} (g_{t-i} - g_{t-i-1})^2}

and the distance is :math:`d = |g_t| / \sigma_t`. None when one of the changes is missing, or when
the gap does not move (:math:`\sigma \le 10^{-12} \max(|a_t|, |b_t|)`). It says how far, not how
likely: conditions move together, and a move of :math:`1\sigma` is an ordinary bar's.

A clock, a counter or a flag (``hour``, ``days_to``, ``count``, ``bars_since``, ``score``, the
Calendar indicator, a regime, a squeeze's state, ``sign``, an ``if`` between two numbers;
:func:`stepped`) has its gap in its own units and no :math:`\sigma`: its steps are not a spread. Nor
has an indicator on a longer interval than the rule's against a number or another such one: they
move once in many bars.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from app.analysis.expr import Binary, Call, Logic, Name, Node, Num, Output, Unary
from app.analysis.expr_eval import FLAGS, MIRROR, TIMES, compare
from app.models.bars import FloatArray
from app.models.screens import Gate

#: The one-bar changes a typical move is read from.
MOVE_BARS = 60
#: A distance that is not known: after every number.
UNKNOWN = sys.float_info.max
#: An undecided condition's: before every number, so it is never the farthest beside a decided one.
UNREAD = -1.0

OPPOSITE = {"<": ">=", ">=": "<", ">": "<=", "<=": ">"}
#: The functions and indicators whose value is a counter, a clock or a label.
STEPPED = frozenset({
    "count", "count_since", "bars_since", "score", "days_to", "calendar", "sign",
})  # fmt: skip
#: The functions whose first value is a condition: it is not what their value is made of.
CHOOSERS = frozenset({"if", "value_when", "highest_since", "lowest_since"})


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
    unread: int  # the undecided ones among them
    far: float  # the farthest decided one's distance (UNKNOWN, or UNREAD: none is decided)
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
        return Need(1, 1, UNREAD, b.at) if b.met is None else Need(1, 0, b.far, b.at)
    if join.op == "xor":
        # The least to leave an even and an odd number of parts true.
        even, odd = (0.0, 0), (math.inf, 0)
        for part in b.parts:
            on, off = _cost(need(part)), _cost(need(part, False))
            even, odd = min(_add(even, off), _add(odd, on)), min(_add(odd, off), _add(even, on))
        return Need(*(odd if want else even), UNKNOWN, None)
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

    # Nearest first: for each cost, the largest gain so far. The first choice to reach the
    # threshold at a cost is that cost's nearest one, so it stays.
    best: dict[tuple[float, int], tuple[float, tuple[Need, ...]]] = {(0, 0): (0.0, ())}
    for found, gain in sorted(turns, key=lambda t: t[0].far):
        for cost, (sofar, chosen) in list(best.items()):
            total, at = sofar + gain, _add(cost, _cost(found))
            held = best.get(at)
            if held is None or (abs(total) > abs(held[0]) and not reached(held[0])):
                best[at] = (total, (*chosen, found))
    cost = min((c for c, (gain, _) in best.items() if reached(gain)), default=(math.inf, 0))
    if cost[0] == math.inf:
        return Need(math.inf, 0, UNKNOWN, None)
    far = max(best[cost][1], key=lambda n: n.far)
    return Need(*cost, far.far, far.at)


def _cost(n: Need | None) -> tuple[float, int]:
    """What is compared first: (the conditions to turn, the undecided ones among them)."""
    return (0, 0) if n is None else (n.turns, n.unread)


def _add(a: tuple[float, int], b: tuple[float, int]) -> tuple[float, int]:
    return a[0] + b[0], a[1] + b[1]


def typical_move(gap: FloatArray, scale: float) -> float | None:
    """The gap's typical one-bar move (module docstring); ``scale``: its sides' size."""
    changes = np.diff(gap[-MOVE_BARS - 1 :])
    if len(changes) < MOVE_BARS:
        return None
    move = float(np.sqrt(np.mean(changes * changes)))
    return move if np.isfinite(move) and move > 1e-12 * scale else None


def stepped(node: Node) -> bool:
    """Whether a number is a clock, a counter or a flag (module docstring)."""
    match node:
        case Name(name=name):
            return name in TIMES
        case Output(base=Call(name=name), name=output):
            return stepped_output(name, output)
        case Unary(x=x):
            return stepped(x)
        case Binary(a=a, b=b):
            return stepped(a) or stepped(b)
        case Call(name=name, args=args):
            read = args[1:] if name in CHOOSERS else args
            fixed = name == "if" and all(isinstance(a, Num) for a in read)
            return fixed or stepped_output(name, name) or any(stepped(a) for a in read)
        case _:
            return False


def stepped_output(indicator: str, output: str) -> bool:
    return indicator in STEPPED or f"{indicator}.{output}" in FLAGS
