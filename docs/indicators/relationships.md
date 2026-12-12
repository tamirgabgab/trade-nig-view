# Relationships: clusters, the tree and correlation breaks

The Sectors view's **Relations** tab looks at the whole research universe at once: which stocks move together, how
they group, and which stock has stopped moving with its sector. It reads one stored run, made after each close (or
when you press **Recompute**).

## What it answers

*"Which stocks are really one bet? Do the clusters follow the sectors? And has any stock I watch stopped moving with
its sector lately, by more than its own history would explain?"*

## Formula

**The matrix.** Over the matrix window ($T$ days, 504 by default) each stock's daily log returns (or its residuals
against its sector ETF, QB1) are standardised over its own days, $z_{ti} = (r_{ti} - \bar r_i)/\sigma_i$, a missing day
counting 0, and $C = \tfrac1T Z^\top Z$ rescaled to a unit diagonal.

**Marchenko-Pastur denoising** (Laloux et al. 1999). The eigenvalues of a pure-noise correlation matrix of $N$ stocks
over $T$ days fall below
$$\lambda_+ = \sigma^2\left(1 + \sqrt{N/T}\right)^2,\qquad \sigma^2 = 1 - \lambda_1/N,$$
where $\lambda_1$, the largest, is the market's mode. Every eigenvalue at or below $\lambda_+$ is replaced by their
mean (so the trace stays $N$), the matrix is rebuilt from the eigenvectors and rescaled to a unit diagonal. The count
of eigenvalues above $\lambda_+$, the **signals**, sets the number of clusters (at least 2).

**Distance and the tree.** $d_{ij} = \sqrt{2(1-\rho_{ij})}$ is a metric (Mantegna 1999). The **minimum spanning tree**
(Prim's) joins every stock by the $N-1$ shortest distances; a group's map is the tree of its own stocks, at most
Settings › Quant's **Map nodes** (50), keeping the most connected.

**Clusters.** Average linkage (UPGMA) on $d$, cut into the signals' count; cluster 1 is the largest.

**Correlation break.** A stock's rolling correlation with its sector ETF over the break window ($w$ = 63 days) is
taken on Fisher's scale, $z_t = \operatorname{artanh}\rho_t$. Its range is one-sided split-conformal: from the finite
$z_i$ of the last range-history days that end at least $w$ days before $t$ (so they share no day with $z_t$),
$n$ of them,
$$L_t = z_{(n+1-k)},\quad k = \lceil (n+1)\,c\rceil,\qquad p_t = \frac{1 + \#\{z_i \le z_t\}}{n+1},$$
with $c$ the coverage (95%). A stock **below its range** has $z_t < L_t$; it is a **break** when its q-value
(Benjamini-Hochberg over every stock scanned, Settings › Quant's FDR) is at most $q$. Fewer than 126 calibration days:
no range.

## Defaults

| Setting (Settings › Quant › Relationships) | Default |
|---|---|
| Matrix of | Returns |
| Matrix window | 504 days |
| Map nodes | 50 |
| Break window | 63 days |
| Range coverage | 0.95 |
| Range history | 756 days |

## Worked example

Three stocks with eigenvalues 2, 0.6 and 0.4 over $T = 12$ days: $\sigma^2 = 1 - 2/3 = 1/3$ and
$\lambda_+ = \tfrac13(1+\sqrt{1/4})^2 = 0.75$. Only 2 is a signal; 0.6 and 0.4 become 0.5 each (the trace stays 3),
and the rebuilt matrix has 0.5 off its diagonal. A distance of $\rho = 0.5$ is $\sqrt{2 \cdot 0.5} = 1$.

## How to read it

- **The map:** stocks of one colour (one sector) on one branch move together; a stock far out on another sector's
  branch moves with them more than with its own.
- **The clusters:** each with its sectors; a cluster that spans sectors is one bet across them.
- **Coverage:** the share of the last year's days inside their own range; near the coverage aimed at means the
  ranges are honest.
- **A break** says a stock has moved apart from its sector, not which way it goes next. Candidates to study, not
  trades.

## Where it comes from

Laloux, Cizeau, Bouchaud and Potters (1999), *Noise dressing of financial correlation matrices*; Mantegna (1999),
*Hierarchical structure in financial markets*; Vovk, Gammerman and Shafer (2005) for conformal prediction; Benjamini
and Hochberg (1995).

## Limits

- **Survivorship:** the matrix holds the members of the S&P 500 on its last day; past members are not in it.
- **Few stocks:** $\sigma^2 = 1 - \lambda_1/N$ assumes a market mode. On a handful of unrelated stocks it is too small,
  and every eigenvalue counts as a signal.
- **BH over 500 stocks:** with 756 calibration days the smallest p-value is about 0.0013, so one stock's break rarely
  passes BH over the whole scan. The watchlist alert runs BH over the watchlist's own stocks, a smaller family.
- A correlation is no cause, and a past range is no promise.
