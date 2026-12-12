r"""Which stocks move together (QB5, ADR 0149): a denoised correlation matrix, its clusters and
its minimum spanning tree.

Pure functions of arrays: nothing here reads the cache or knows a symbol.

**The panel.** :math:`T` days by :math:`N` stocks of daily returns :math:`r_{ti}` (log returns,
or QB1's residuals), NaN on a day a stock has no bar. Each column is standardised over its own
days, :math:`z_{ti} = (r_{ti} - \bar r_i) / s_i` (:math:`s_i` the population deviation), and a
missing day's :math:`z` is 0 (``standardise``). Then

.. math:: E = \tfrac1T Z^\top Z, \qquad C_{ij} = \frac{E_{ij}}{\sqrt{E_{ii} E_{jj}}}

(``correlation``): with no day missing :math:`C` is Pearson's matrix; with some missing it is
still positive semi-definite (a congruence of the Gram matrix :math:`Z^\top Z`), which a matrix
of pairs, each on its own days, need not be. A column with no spread (:math:`s_i = 0`) is
dropped by the caller.

**Marchenko-Pastur denoising** (Laloux, Cizeau, Bouchaud and Potters, 1999; López de Prado,
2020). The eigenvalues of the correlation matrix of :math:`N` independent series over :math:`T`
days fall below

.. math:: \lambda_+ = \sigma^2 \left(1 + \sqrt{N/T}\right)^2, \qquad
   \sigma^2 = 1 - \lambda_1 / N

(:math:`\sigma^2` the share of the variance outside the largest eigenvalue :math:`\lambda_1`, the
market's mode, as Laloux et al.). Eigenvalues :math:`\lambda_k \le \lambda_+` are noise: each is
replaced by their mean, which keeps the trace (``denoise``),

.. math:: \tilde C = V \operatorname{diag}(\tilde\lambda) V^\top, \qquad
   \tilde\lambda_k = \begin{cases} \lambda_k & \lambda_k > \lambda_+ \\
   \frac{1}{|\mathcal N|} \sum_{j \in \mathcal N} \lambda_j & k \in \mathcal N \end{cases}

and the result is rescaled to a unit diagonal, :math:`C'_{ij} = \tilde C_{ij} /
\sqrt{\tilde C_{ii} \tilde C_{jj}}` (so :math:`d_{ii} = 0` below and the trace is still
:math:`N`). :math:`C'` is symmetric and positive semi-definite. The eigenvalues above
:math:`\lambda_+` are the **signals**; their count sets the number of clusters.

**The distance** (Mantegna, 1999): :math:`d_{ij} = \sqrt{2 (1 - \rho_{ij})}`, from 0 (moving as
one) to 2 (opposite); a metric on any positive semi-definite :math:`\rho` with a unit diagonal
(the Euclidean distance between the standardised series).

**The minimum spanning tree** (Mantegna, 1999; ``tree``): the :math:`N - 1` edges joining every
stock at the least total distance, by Prim's algorithm from the first stock (ties to the lowest
index). Each stock hangs on the one it moves most like.

**Clusters** (``clusters``): average linkage (UPGMA) on :math:`d`, merging the two nearest
clusters until :math:`k` remain, the distance of a merged cluster by Lance and Williams,

.. math:: d(a \cup b, c) = \frac{n_a\, d(a, c) + n_b\, d(b, c)}{n_a + n_b}

(the mean distance between their members; ties to the lowest pair of indices). Average linkage,
not single: single linkage is the tree itself and chains a sector into one long cluster.
:math:`k` is the signals' count (at least 2, at most :math:`N`). Clusters are numbered by size,
the largest first (ties by their first stock).

**A group's tree** (``group_tree``): a watchlist, a sector, a cluster or the trading universe's
stocks, at most ``nodes`` of them (50 by default): a larger group keeps the stocks with the most
edges in the group's own tree (ties to the smaller total distance to the group, then the index),
and its tree is built again on those.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray, IntArray

#: A column whose deviation is under this share of its mean absolute value is no spread.
NO_SPREAD = 1e-12


@dataclass(frozen=True, slots=True)
class Denoised:
    matrix: FloatArray  # C', unit diagonal
    eigenvalues: FloatArray  # of C, descending
    edge: float  # lambda_+
    sigma2: float
    signals: int  # eigenvalues above lambda_+


def standardise(panel: FloatArray) -> FloatArray:
    """Each column less its mean over its own days, over its population deviation; 0 where NaN
    (module docstring). A column with no spread is all 0."""
    have = np.isfinite(panel)
    n = have.sum(axis=0)
    x = np.where(have, panel, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = x.sum(axis=0) / n
        centred = np.where(have, panel - mean, 0.0)
        sd = np.sqrt((centred**2).sum(axis=0) / n)
        scale = np.abs(np.where(have, panel, 0.0)).sum(axis=0) / n
        flat = ~(sd > NO_SPREAD * np.maximum(scale, 1e-300)) | (n == 0)
        z = centred / np.where(flat, 1.0, sd)
    z[:, flat] = 0.0
    return z


def correlation(z: FloatArray) -> FloatArray:
    """:math:`C` of the standardised panel (module docstring)."""
    e = z.T @ z / len(z)
    d = np.sqrt(np.diag(e))
    with np.errstate(invalid="ignore", divide="ignore"):
        c = e / np.outer(d, d)
    c = (c + c.T) / 2
    np.fill_diagonal(c, 1.0)
    return c


def edge(n: int, t: int, sigma2: float) -> float:
    """:math:`\\lambda_+ = \\sigma^2 (1 + \\sqrt{N/T})^2`."""
    return sigma2 * (1 + math.sqrt(n / t)) ** 2


def denoise(c: FloatArray, t: int) -> Denoised:
    """Marchenko-Pastur denoising of a correlation matrix over ``t`` days (module docstring)."""
    n = len(c)
    values, vectors = np.linalg.eigh(c)  # ascending
    values = np.clip(values, 0.0, None)
    sigma2 = max(1 - float(values[-1]) / n, 0.0) if n > 1 else 0.0
    lam = edge(n, t, sigma2)
    noise = values <= lam
    kept = values.copy()
    if noise.any():
        kept[noise] = values[noise].mean()
    m = (vectors * kept) @ vectors.T
    d = np.sqrt(np.clip(np.diag(m), 1e-300, None))
    out = m / np.outer(d, d)
    out = (out + out.T) / 2
    np.fill_diagonal(out, 1.0)
    return Denoised(out, values[::-1].copy(), lam, sigma2, int((~noise).sum()))


def distance(rho: FloatArray) -> FloatArray:
    """:math:`d = \\sqrt{2 (1 - \\rho)}`, 0 on the diagonal."""
    d = np.sqrt(np.clip(2 * (1 - rho), 0.0, None))
    np.fill_diagonal(d, 0.0)
    return d


def tree(dist: FloatArray) -> IntArray:
    """The minimum spanning tree's edges (``n - 1`` rows of ``[parent, child]``) by Prim's
    algorithm from node 0, each new node the nearest outside the tree (ties: the lowest index)."""
    n = len(dist)
    edges = np.zeros((max(n - 1, 0), 2), dtype=np.int64)
    if n < 2:  # noqa: PLR2004 - a tree needs two nodes
        return edges
    inside = np.zeros(n, dtype=bool)
    inside[0] = True
    best = dist[0].astype(np.float64, copy=True)
    parent = np.zeros(n, dtype=np.int64)
    for k in range(n - 1):
        key = np.where(inside, np.inf, best)
        j = int(np.argmin(key))
        edges[k] = (parent[j], j)
        inside[j] = True
        closer = ~inside & (dist[j] < best)
        best[closer] = dist[j][closer]
        parent[closer] = j
    return edges


def clusters(dist: FloatArray, k: int) -> IntArray:
    """Each stock's cluster (0 the largest) by average linkage down to ``k`` clusters (module
    docstring)."""
    n = len(dist)
    k = min(max(k, 1), n)
    d = dist.astype(np.float64, copy=True)
    np.fill_diagonal(d, np.inf)
    size = np.ones(n)
    label = np.arange(n)
    alive = np.ones(n, dtype=bool)
    for _ in range(n - k):
        flat = int(np.argmin(d))
        a, b = divmod(flat, n)
        a, b = min(a, b), max(a, b)
        merged = (size[a] * d[a] + size[b] * d[b]) / (size[a] + size[b])
        d[a], d[:, a] = merged, merged
        d[a, a] = np.inf
        d[b], d[:, b] = np.inf, np.inf
        size[a] += size[b]
        alive[b] = False
        label[label == b] = a
    roots = np.flatnonzero(alive)
    first = {int(r): int(np.argmax(label == r)) for r in roots}
    order = sorted(roots.tolist(), key=lambda r: (-size[r], first[r]))
    rank = {r: i for i, r in enumerate(order)}
    return np.array([rank[int(x)] for x in label], dtype=np.int64)


def group_tree(dist: FloatArray, members: IntArray, nodes: int) -> tuple[IntArray, IntArray]:
    """The group's kept stocks (indices into ``dist``) and their tree's edges as indices into
    them (module docstring)."""
    sub = dist[np.ix_(members, members)]
    if len(members) <= nodes:
        return members, tree(sub)
    degree = np.bincount(tree(sub).ravel(), minlength=len(members))
    total = sub.sum(axis=1)
    order = np.lexsort((np.arange(len(members)), total, -degree))[:nodes]
    kept = members[np.sort(order)]
    return kept, tree(dist[np.ix_(kept, kept)])
