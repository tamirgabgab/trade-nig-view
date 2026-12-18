# Relationships: clusters, the tree and correlation breaks

The Sectors view's **Relations** tab looks at the whole research universe at once: which stocks move together, how
they group, and which stock has stopped moving with its sector. It reads one stored run, made after each close (or
when you press **Recompute**). Everything here is a description of the past to study on paper, not investment advice:
a break is a candidate to look at, not a trade.

## What it answers

*"Which stocks are really one bet? Do the clusters follow the sectors? And has any stock I watch stopped moving with
its sector lately, by more than its own history would explain?"*

## Formula

### The matrix

Over the matrix window ($T$ days, 504 by default) each stock's daily log returns (or its residuals against its sector
ETF, QB1) are standardised over its own days, a missing day counting 0, and the matrix is rescaled to a unit diagonal:

$$
z_{ti} = \frac{r_{ti} - \bar r_i}{s_i}, \qquad E = \tfrac1T Z^\top Z, \qquad C_{ij} = \frac{E_{ij}}{\sqrt{E_{ii}E_{jj}}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_{ti}$ | stock $i$'s daily log return (or QB1 residual) on day $t$ | about −0.1 to 0.1 |
| $\bar r_i$, $s_i$ | its mean and population deviation over its own days | a day |
| $z_{ti}$ | the standardised return; 0 on a day with no bar | about −4 to 4 |
| $T$ | days in the matrix window | 504 |
| $Z$ | the $T \times N$ panel of $z_{ti}$ | |
| $E$, $C$ | the Gram matrix over $T$, and the correlation matrix | $C_{ij}$ in −1 to 1 |

With no day missing $C$ is Pearson's matrix. With some missing it stays positive semi-definite, which a matrix of
pairs, each on its own days, need not be.

### Marchenko-Pastur denoising

The eigenvalues of the correlation matrix of $N$ independent series over $T$ days fall between two edges (Marchenko
and Pastur 1967). Laloux et al. (1999) take the variance outside the market's mode as $\sigma^2$:

$$
\lambda_\pm = \sigma^2\left(1 \pm \sqrt{N/T}\right)^2,\qquad \sigma^2 = 1 - \lambda_1/N
$$

Every eigenvalue at or below $\lambda_+$ is replaced by their mean (so the trace stays $N$), the matrix is rebuilt
from the eigenvectors and rescaled to a unit diagonal:

$$
\tilde C = V \operatorname{diag}(\tilde\lambda) V^\top, \qquad \tilde\lambda_k = \begin{cases} \lambda_k & \lambda_k > \lambda_+ \\ \text{mean of the } \lambda_j \le \lambda_+ & \lambda_k \le \lambda_+ \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $N$ | stocks in the matrix | about 500 on the research universe |
| $\lambda_1$ | the largest eigenvalue: the market's mode | well above 1 |
| $\sigma^2$ | the share of the variance outside $\lambda_1$ | 0 to 1 |
| $\lambda_+$, $\lambda_-$ | the noise band's upper and lower edge | $\lambda_+$ about 3.4 at $N/T = 1$, $\sigma^2 = 0.85$ |
| $V$ | the eigenvectors of $C$ | |
| $\tilde\lambda_k$ | the eigenvalues kept (signals) or replaced (noise) | |
| $\tilde C$ | the rebuilt matrix, before the unit-diagonal rescale | |

The count of eigenvalues above $\lambda_+$, the **signals**, sets the number of clusters (at least 2).

### Distance, the tree and the clusters

$$
d_{ij} = \sqrt{2(1-\rho_{ij})}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\rho_{ij}$ | the denoised correlation of stocks $i$ and $j$ | −1 to 1 |
| $d_{ij}$ | Mantegna's distance: 0 moving as one, 2 opposite | 0 to 2 |

$d$ is a metric: the Euclidean distance between the standardised series (Mantegna 1999). The **minimum spanning
tree** (Prim's algorithm) joins every stock by the $N-1$ edges of least total distance; each stock hangs on the one it
moves most like. A group's map is the tree of its own stocks, at most Settings › Quant's **Map nodes** (50), keeping
the most connected.

**Clusters** are average linkage (UPGMA) on $d$, merging the two nearest clusters until the signals' count remain:

$$
d(a \cup b, c) = \frac{n_a\, d(a,c) + n_b\, d(b,c)}{n_a + n_b}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a$, $b$, $c$ | clusters; $a \cup b$ the merged one | |
| $n_a$, $n_b$ | the stocks in $a$ and in $b$ | 1 to $N$ |
| $d(a,c)$ | the mean distance between the members of $a$ and of $c$ | 0 to 2 |

Average linkage, not single: single linkage is the tree itself and chains a sector into one long cluster. Cluster 1
is the largest.

### Correlation break

A stock's rolling correlation with its sector ETF over the break window ($w$ = 63 days) is taken on Fisher's scale,
where its sampling spread hardly depends on its level. Its range is one-sided split-conformal (only a fall is a
break): from the finite $z_i$ of the last range-history days that end at least $w$ days before $t$ (so they share no
day with $z_t$), $n$ of them,

$$
z_t = \operatorname{artanh}\rho_t, \qquad L_t = z_{(n+1-k)},\quad k = \lceil (n+1)\,c\rceil,\qquad p_t = \frac{1 + \#\{z_i \le z_t\}}{n+1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\rho_t$ | the stock's correlation with its ETF over the last $w$ days | −1 to 1 |
| $z_t$ | the same on Fisher's scale | about −1 to 2 |
| $z_i$ | the stock's own past values, the calibration rows | |
| $n$ | calibration rows; under 126: no range | 126 to 756 |
| $z_{(j)}$ | the $j$-th smallest calibration value | |
| $c$ | the range's coverage | 0.95 |
| $L_t$ | the range's lower bound | |
| $p_t$ | the conformal p-value | $1/(n+1)$ to 1 |

A stock **below its range** has $z_t < L_t$; it is a **break** when its q-value (Benjamini-Hochberg over every stock
scanned, Settings › Quant's FDR) is at most $q$. If the rows were exchangeable, $P(z_t < L_t) \le 1 - c$; overlapping
windows are not, which is why the tab also shows the coverage measured over the last year.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Matrix of | Returns | Settings › Quant › Relationships |
| Matrix window | 504 days | Settings › Quant › Relationships |
| Map nodes | 50 | Settings › Quant › Relationships |
| Break window | 63 days | Settings › Quant › Relationships |
| Range coverage | 0.95 | Settings › Quant › Relationships |
| Range history | 756 days | Settings › Quant › Relationships |
| False discovery rate q, FDR method | 0.10, Benjamini-Hochberg | Settings › Quant › Family of strategies |
| Least calibration rows for a range | 126 | Settings › Quant › Relationships (DEF13) |
| Coverage measured over | the last 252 days | `app.analysis.breaks.MEASURED` |
| A stock's days needed in the window | 95% of the trading days with a bar | `app.api.relations_run.MIN_COVERED` |
| The residuals' regression window | 60 days | Settings › Quant › Residual s-score (as the Residuals tab) |

The run starts by itself after a session closes (once 95% of the stocks have the new bar) or when Settings › Quant
changes, checked every 15 minutes.

## Worked example

**Denoising.** Three stocks with eigenvalues 2, 0.6 and 0.4 over $T = 12$ days: $\sigma^2 = 1 - 2/3 = 1/3$ and
$\lambda_+ = \tfrac13(1+\sqrt{1/4})^2 = \tfrac13 \cdot 2.25 = 0.75$. Only 2 is a signal; 0.6 and 0.4 become 0.5 each
(the trace stays 3). If the top eigenvector is the equal-weighted $(1,1,1)/\sqrt3$, the rebuilt matrix is
$0.5I + 0.5\,\mathbf 1\mathbf 1^\top$: 1 on the diagonal and 0.5 off it.

**Distance.** $\rho = 0.5$ gives $d = \sqrt{2 \cdot 0.5} = 1$; $\rho = 1$ gives 0; $\rho = -1$ gives 2.

**A break.** A stock's correlation with its ETF is $\rho_t = 0.3$, so $z_t = \operatorname{artanh} 0.3 = 0.31$. It
has $n = 200$ calibration rows and $c = 0.95$: $k = \lceil 201 \cdot 0.95 \rceil = \lceil 190.95 \rceil = 191$, so
$L_t = z_{(10)}$, the 10th smallest. Say that is 0.42 (a correlation of 0.4): $0.31 < 0.42$, the stock is below its
range. None of its 200 rows is at or below 0.31, so $p_t = 1/201 = 0.005$. On a watchlist of 10 stocks where the
other nine p-values are large, its BH q-value is $10 \times 0.005 = 0.05 \le 0.10$: a **break**. In a scan of 500
stocks it is $500 \times 0.005 = 2.49$, capped at 1: below its range, not a break.

## How to read it

- **The run** card: **Stocks** (and how many members of the S&P 500 on the last day), **Matrix** (the series, the
  window and how many eigenvalues are above $\lambda_+$), **Breaks**, **Coverage** and, when some were dropped,
  **Left out** with the reason.
- **The map:** stocks of one colour (one sector) on one branch move together; a stock far out on another sector's
  branch moves with them more than with its own.
- **Clusters:** each with its stocks, mean ρ and sectors; a cluster that spans sectors is one bet across them.
- **Coverage:** the share of the last year's days inside their own range; near the coverage aimed at means the
  ranges are honest. Well under it means the past has stopped describing the present.
- **Correlation breaks**, the **State** column: **Break** (below its range and past BH over the scan), **Below its
  range** (below it, but BH does not pass it), **Inside**, **No range yet** (fewer than 126 calibration rows).
  **Range from** is $L_t$ turned back into a correlation.
- A break says a stock has moved apart from its sector, not which way it goes next. Candidates to study, not trades.

## Evidence

This is a statistics method: the evidence is about estimating correlations, not about profit.

- Laloux, Cizeau, Bouchaud and Potters (1999) found that most eigenvalues of the S&P 500's correlation matrix fall
  inside the band random matrices predict: most of the matrix's structure is noise.
- Plerou et al. (1999) found the same on the 1,000 largest US stocks over 1994-1995: the bulk follows the statistics
  of random matrices (GOE), and only a few of the largest eigenvalues deviate; the largest is the market's mode.
- Mantegna (1999) built the minimum spanning tree of correlation distances for the Dow Jones and S&P 500 stocks and
  found it groups them into an economic taxonomy.
- The conformal range has a guarantee only in theory: at most $1 - c$ of new values fall below it when the rows are
  exchangeable (Vovk, Gammerman and Shafer 2005). Benjamini-Hochberg controls the false discovery rate under
  independence or positive dependence (Benjamini and Hochberg 1995).
- There is no published evidence cited here that trading correlation breaks pays.

## Decay

There is no alpha to decay here. The question is whether the estimate stays valid out of sample.

- Correlations change with the regime, and a matrix over 504 days mixes calm and stressed days. No study cited here
  measures how fast a denoised matrix goes stale.
- The noise band depends on $N/T$: with about 500 stocks over 504 days, $N/T$ is near 1 and the raw matrix is mostly
  noise, which is why the denoising matters most on the research universe.
- The break's range is checked out of sample in the app itself: the **Coverage** line counts the last year's days
  inside their own range. If it falls well under 0.95, the stocks' past correlations no longer describe them.

## Limits

- **Survivorship:** the matrix holds the members of the S&P 500 on its last day; past members are not in it.
- **Few stocks:** $\sigma^2 = 1 - \lambda_1/N$ assumes a market mode. On a handful of unrelated stocks it is too small,
  and every eigenvalue counts as a signal.
- **BH over 500 stocks:** with 756 calibration days the smallest p-value is $1/757 = 0.0013$, so one stock's break
  rarely passes BH over the whole scan ($500 \times 0.0013 = 0.66$). The watchlist alert runs BH over the
  watchlist's own stocks, a smaller family ($10 \times 0.0013 = 0.013$ for 10 stocks).
- **Overlapping windows:** neighbouring 63-day correlations share most of their days, so the calibration rows are not
  independent and the stated coverage is not guaranteed.
- A correlation is no cause, and a past range is no promise.

## Where it comes from

- Marchenko, V. A. and Pastur, L. A. (1967), *Distribution of eigenvalues for some sets of random matrices*,
  Mathematics of the USSR-Sbornik 1(4).
- Laloux, L., Cizeau, P., Bouchaud, J.-P. and Potters, M. (1999), *Noise dressing of financial correlation matrices*,
  Physical Review Letters 83.
- Plerou, V., Gopikrishnan, P., Rosenow, B., Amaral, L. A. N. and Stanley, H. E. (1999), *Universal and nonuniversal
  properties of cross correlations in financial time series*, Physical Review Letters 83.
- Mantegna, R. N. (1999), *Hierarchical structure in financial markets*, European Physical Journal B 11.
- López de Prado, M. (2020), *Machine Learning for Asset Managers*, Cambridge University Press, for denoising by the
  noise eigenvalues' mean.
- Vovk, V., Gammerman, A. and Shafer, G. (2005), *Algorithmic Learning in a Random World*, Springer, for conformal
  prediction.
- Benjamini, Y. and Hochberg, Y. (1995), *Controlling the false discovery rate*, Journal of the Royal Statistical
  Society B 57(1).
- ChartLab: `app/analysis/relations.py`, `app/analysis/breaks.py`, `app/api/relations_run.py`, ADR 0149. Factor
  exposure, on the same tab: [Factor exposure](learn:factor-exposure).
