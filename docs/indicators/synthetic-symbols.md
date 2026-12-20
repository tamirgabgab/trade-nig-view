# Synthetic symbols: invented series, how they are built

A synthetic symbol (`SYN:` and a name) is a series ChartLab makes up from a definition, then serves like a market
symbol: on the chart, in Compare, in a watchlist, in the Planner's mix. It is marked **SYN** wherever it is listed and
**Synthetic** on the chart, so an invented series is never read as a market. This page is how each kind is built.

## What it answers

*"What does a pure random walk look like on a chart, next to a real stock? How did dwelling prices move against the
S&P 500, on the same axis? What does a stock of 7 % a year, 18 % volatility and fat tails look like, and does my rule
still work on it? Would my rule still have worked on the same days of the S&P 500 in another order?"*

Four kinds exist today:

- **A lab scenario**: one of the learn lab's eight scenarios (random walk, uptrend, range, reversal, shock,
  volatility regime, accumulation, regimes), from a seed, a first date, a first price and a length.
- **Dwelling prices**: the CBS dwelling price index (Israel from 1994, or a district from 2017-10) as the close,
  with a little noise around it.
- **Statistics (parametric)**: daily returns drawn from what you set: the expected yearly return, the yearly
  volatility, one of five families for the daily shock (normal, Student-t, uniform, Laplace, skew-normal), and three
  optional layers (memory, volatility clusters, jumps).
- **A resampled copy** of a market symbol: its real days in a frozen range, cut into blocks and put in another order
  (the total return and the set of days are the real ones; only the order changes), or drawn with replacement by
  day, week or month, optionally rescaled to a chosen mean and volatility.
- **Statistics fitted to a symbol** (a *twin*): the parametric kind's fields fitted to a market symbol's range.

All have 1h, 4h, daily, weekly and monthly bars, seven 1h bars a day from 09:30 to 16:00 New York; the first three
are Monday to Friday, a resampled copy has its source's trading days.

## Formula

### The day's close: a lab scenario

The daily close follows the scenario's own recursion in the learn lab, with the first price in place of 100:

$$
C_t = P_0\, e^{d_t}, \qquad O_t = C_{t-1}\, J_t\, e^{\eta_t \sigma_t / 4}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | the day, counted from the first one | 0 to 9,999 |
| $C_t$, $O_t$ | the day's close and open | price |
| $P_0$ | the first price you set ($C_{-1} = P_0$) | 100 by default |
| $d_t$ | the scenario's log path: the drift, volatility, mean reversion or regimes it is named for | log points |
| $\sigma_t$ | the scenario's daily volatility on day $t$ | 0.008 to 0.03 |
| $J_t$ | the shock scenario's jump (0.85 on its one day, 1 elsewhere) | 0.85 or 1 |
| $\eta_t$ | a standard normal draw of the day (the overnight gap) | about −3 to 3 |

### The day's close: dwelling prices

The index has a value $I_j$ on each month date $M_j$ (the first of the month). Its first value is put at the first
price, so every close is $P_0$ times the index over its first value. Between two **anchors** $A_j$ and $E_j$ the log
close runs from $a_j$ to $b_j$ in steps of weekdays (the bars' time), plus a noise $\beta$ that is zero on every
anchor. An anchor on a weekend lands on the next weekday, so every value of the index is a close:

$$
\ln C_d = a_j + \frac{k}{\tau_j}\,(b_j - a_j) + \beta_{j,k},
\qquad \lambda_j = \ln P_0 + \ln\frac{I_j}{I_0}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $d$, $k$ | a weekday with a bar, and the weekdays from $A_j$ to it | a date; 0 to $\tau_j - 1$ |
| $\tau_j$ | the weekdays from $A_j$ to $E_j$ | about 21 to 23 |
| $C_d$ | that day's close | ₪ |
| $I_j$, $M_j$ | the index's value for month $j$ and its date (the first of the month) | index points; a date |
| $I_0$ | the index's first value | index points |
| $\lambda_j$ | month $j$'s value as a log price | log ₪ |
| $A_j$, $E_j$ | the segment's start and end anchors | dates |
| $a_j$, $b_j$ | the log close at the two anchors | log ₪ |
| $\beta_{j,k}$ | the noise on the segment's $k$-th weekday (next section) | log points, about ±1 % |

**Interpolated** (the default): $A_j = M_j$, $E_j = M_{j+1}$, $a_j = \lambda_j$, $b_j = \lambda_{j+1}$. The close runs
geometrically from one month's value to the next, as the Planner reads the index between month dates (counted in
weekdays here, in days there). A day in January already uses February's value: the series **looks ahead**.

**Causal**: $A_j$ is the date month $j$'s value is assumed to be published, $L$ months after $M_j$, $E_j = A_{j+1}$,
and $a_j = b_j = \lambda_j$. Each value holds from its publication to the next one, and no bar falls on or after today.
No day uses a value published after it. Past the last value in the data, it holds until yesterday; a value that
arrives after its assumed publication then rewrites the bars from that publication (they held the previous one), so
set the lag at least as long as the real one.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $L$ | the assumed publication lag (the data carries no publication dates) | months, 0 to 12, 2 by default |

### The noise: a bridge back to the index

On the $k$-th weekday of a segment of $\tau_j$ weekdays, the noise is a Brownian bridge: a random walk of daily step
$\sigma$, with its own end pulled back to zero, so the close lands exactly on the index on every anchor.

$$
\beta_{j,k} = W_k - \frac{k}{\tau_j}\,W_{\tau_j}, \qquad W_k = \sigma \sum_{i=1}^{k} z_i,
\qquad \operatorname{Var}\,\beta_{j,k} = \sigma^2\,\frac{k\,(\tau_j - k)}{\tau_j}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $k$ | the weekday's place in its segment, from 0 (the anchor) | 0 to $\tau_j - 1$ |
| $\tau_j$ | the weekdays in the segment | about 21 to 23 |
| $\sigma$ | the noise: its daily standard deviation | 0 to 5 %, 0.2 % by default |
| $W_k$ | the walk after $k$ steps | log points |
| $z_i$ | standard normal draws, the segment's own (seeded by the seed and $j$) | about −3 to 3 |

Each segment draws its own numbers, so a month added to the data leaves every earlier bar as it was. With
$\sigma = 0$ the close is the plain interpolation (or the plain steps).

### The day's return: a parametric symbol

A parametric symbol draws each day's simple return $R_t$ from the statistics you set. With the layers off:

$$
C_t = C_{t-1}\,(1 + R_t), \qquad R_t = m + \sqrt{q}\, z_t, \qquad (1 + m)^N = 1 + \mu,
\qquad q = \frac{\sigma^2}{n}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_t$ | the day's close ($C_0 = P_0$, the first price) | price |
| $R_t$ | the day's simple return | about ±3 % |
| $\mu$ | the expected simple return of a year | −50 to 100 %, 7 % by default |
| $\sigma$ | the yearly volatility: the standard deviation of a year's summed daily returns | 1 to 100 %, 18 % by default |
| $N$ | the bars in an average year, 365.25 × 5/7 weekdays | 260.89 |
| $n$ | $N$ rounded: the days a year's sum adds up | 261 |
| $m$ | the daily mean that compounds to $\mu$ over $N$ bars | % a day |
| $q$ | the shock's daily variance | (% a day)² |
| $z_t$ | the day's shock, mean 0 and variance 1, from the family you pick | about −3 to 3 |

The shocks have mean 0 and the days are independent, so $E\big[\prod_t (1 + R_t)\big] = (1 + m)^N = 1 + \mu$ exactly
over a year: $\mu$ is the expected simple return of a year, an average over many paths (a typical path earns less,
by about $\sigma^2/2$ in log terms).

### The shocks: five families

Each family is drawn, then shifted and scaled to mean 0 and variance 1, so $\sigma$ alone sets the spread and the
family only the shape:

$$
z^{t} = t_\nu \sqrt{\frac{\nu - 2}{\nu}}, \qquad z^{U} \sim U(-\sqrt3, \sqrt3), \qquad
z^{L} \sim \operatorname{Laplace}\big(0, 1/\sqrt2\big), \qquad
z^{SN} = \frac{\delta\, \lvert u_0 \rvert + \sqrt{1 - \delta^2}\, u_1 - \delta\sqrt{2/\pi}}{\sqrt{1 - 2\delta^2/\pi}},
\quad \delta = \frac{\alpha}{\sqrt{1 + \alpha^2}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t_\nu$ | a Student-t draw with $\nu$ degrees of freedom (variance $\nu/(\nu-2)$ before scaling) | about −5 to 5 |
| $\nu$ | degrees of freedom: the lower, the fatter the tails; above 2 for a finite variance | 2 to 100, 5 by default |
| $U(a, b)$ | uniform between $a$ and $b$ | — |
| $\operatorname{Laplace}(0, s)$ | the double exponential of scale $s$ (variance $2s^2$) | — |
| $\alpha$ | the skew-normal's shape: negative, a long left tail | −20 to 20, −4 by default |
| $\delta$ | $\alpha / \sqrt{1 + \alpha^2}$ | −1 to 1 |
| $u_0$, $u_1$ | two standard normal draws | about −3 to 3 |

What each family gives the daily shock (with $b = \delta\sqrt{2/\pi}$):

| Family | Shape | Skewness | Excess kurtosis |
|---|---|---|---|
| Normal | the bell curve, thin tails | 0 | 0 |
| Student-t | more quiet days and more huge ones | 0; none for $\nu \le 3$ | $6/(\nu - 4)$; infinite for $\nu \le 4$ |
| Uniform | a flat band, nothing beyond it | 0 | −1.2 |
| Laplace | a sharp peak, exponential tails | 0 | 3 |
| Skew-normal | lopsided, at most about ±1 of skewness | $\frac{4 - \pi}{2}\, b^3 / (1 - b^2)^{3/2}$ | $2(\pi - 3)\, b^4 / (1 - b^2)^2$ |

### The layers: memory, volatility clusters, jumps

Three layers can sit on the shocks, each off by default:

$$
R_t = m + D_t + J_t, \qquad D_t = \varphi\, D_{t-1} + e_t, \qquad e_t = \sqrt{h_t}\, z_t, \qquad
h_{t+1} = q\,(1 - a - b) + a\, e_t^2 + b\, h_t
$$

$$
J_t = k_t\, \mu_J + \sqrt{k_t}\, \sigma_J\, y_t - \frac{\lambda}{N}\, \mu_J,
\qquad k_t \sim \operatorname{Poisson}(\lambda / N)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $D_t$ | the diffusion: the day's move without jumps ($D_0 = e_0 / \sqrt{1 - \varphi^2}$) | % a day |
| $\varphi$ | memory, AR(1): the share of yesterday's move carried into today | −0.9 to 0.9, 0 by default |
| $e_t$ | the day's innovation | % a day |
| $h_t$ | its variance, GARCH(1,1), from its long-run value ($h_0 = q$) | (% a day)² |
| $a$, $b$ | GARCH: how much a big day raises the next day's variance, and how long that lasts ($a + b < 1$) | 0 to 0.5; 0 to 0.99 |
| $J_t$ | the day's jumps, less their expected sum (compensated, so they do not move $\mu$) | % |
| $k_t$ | the jumps that day | 0, rarely 1 |
| $\lambda$ | jumps a year | 0 to 50, 0 by default |
| $\mu_J$, $\sigma_J$ | a jump's mean and standard deviation | −5 % and 5 % by default |
| $y_t$ | a standard normal draw for the jump's size | about −3 to 3 |

The layers keep $\mu$ and $\sigma$: the jumps take their share of a year's variance, the diffusion the rest, and
memory spreads the diffusion's share over the year's covariances:

$$
\sigma^2 = \lambda\,(\mu_J^2 + \sigma_J^2) + \gamma_0 K, \qquad K = n + 2C, \qquad
C = \sum_{k=1}^{n-1} (n - k)\, \varphi^k, \qquad q = \gamma_0\,(1 - \varphi^2), \qquad
(1 + m)^N = \frac{1 + \mu}{1 + \gamma_0 C / (1 + m_0)^2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\gamma_0$ | the diffusion's daily variance | (% a day)² |
| $K$ | a year's variance of the diffusion, in units of $\gamma_0$: $n$ without memory | about $n(1+\varphi)/(1-\varphi)$ |
| $C$ | the year's covariances between days, in units of $\gamma_0$ | 0 without memory |
| $m_0$ | the daily mean without memory, $(1 + m_0)^N = 1 + \mu$ | % a day |

Without memory the diffusion and the jumps are martingale differences, and $\mu$ holds exactly; with memory the
year's covariances enter the product of the days, and $m$ holds $\mu$ to second order. GARCH moves the variance from
day to day around $q$, not its average, so $\sigma$ holds with it too.

### Exact in this path, and the floor

By default $\mu$ and $\sigma$ are what the path is drawn from: one path lands near them, not on them. **Exact in this
path** shifts and scales the whole path so its own daily mean and standard deviation are the targets:

$$
R_t \leftarrow m + (R_t - \bar R)\,\frac{s}{\hat s}, \qquad
s^2 = \gamma_0 + \frac{\lambda}{N}\,(\mu_J^2 + \sigma_J^2), \qquad 1 + R_t \ge 0.01
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar R$, $\hat s$ | the path's own mean and standard deviation of its daily returns | % a day |
| $s$ | the targeted daily standard deviation | % a day |

The shape, the clusters and the jumps stay, scaled; the day's $\sqrt{h_t}$ and jump in the bars' wicks and open
(below) are scaled by the same $s / \hat s$. Since the whole path sets $\bar R$ and $\hat s$, a longer exact
path is not the shorter one extended (without Exact, it is). The last rule is the **floor**: a day falls 99 % at
most. With sane statistics it never binds; the dialog's preview counts the days it does.

### A shuffled copy: the same days in another order

A copy takes its source's dividend-adjusted daily bars in the range you set, $t = 0 \dots n-1$, and keeps every bar
after the first as its ratios to the previous close, so it can be moved without a jump at either side:

$$
o_t = \frac{O_t}{C_{t-1}}, \qquad h_t = \frac{H_t}{C_{t-1}}, \qquad \ell_t = \frac{L_t}{C_{t-1}}, \qquad
c_t = \frac{C_t}{C_{t-1}} \qquad (t \ge 1)
$$

Days $1 \dots n-1$ are cut in order into blocks of $B$ days (the last one may be shorter), and the blocks are put in
another order drawn from the seed: a permutation, drawn again if it leaves every block in place. With $\pi(t)$ the
source's day that lands on day $t$, the copy is rebuilt from the source's first bar on the source's dates:

$$
C'_t = C'_{t-1}\, c_{\pi(t)}, \quad O'_t = C'_{t-1}\, o_{\pi(t)}, \quad H'_t = C'_{t-1}\, h_{\pi(t)}, \quad
L'_t = C'_{t-1}\, \ell_{\pi(t)}, \quad V'_t = V_{\pi(t)}, \qquad C'_0 = C_0
$$

$$
C'_{n-1} = C_0 \prod_{t=1}^{n-1} c_{\pi(t)} = C_0 \prod_{t=1}^{n-1} c_t = C_{n-1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$, $n$ | the day in the range, and the days in it | 0 to $n-1$; 100 days at least |
| $O_t$, $H_t$, $L_t$, $C_t$, $V_t$ | the source's dividend-adjusted bar on day $t$, and its volume | price; shares |
| $o_t$, $h_t$, $\ell_t$, $c_t$ | the day's open, high, low and close over the previous close | about 0.9 to 1.1 |
| $B$ | the days in a block | 1 to 1,000, 21 by default (about a month) |
| $\pi(t)$ | the source's day on the copy's day $t$: whole blocks, each in its own order, the blocks permuted | a day number |
| $O'_t$, $H'_t$, $L'_t$, $C'_t$, $V'_t$ | the copy's bar on day $t$ | price; shares |

The product of the same ratios in any order is the same, so the copy ends on the source's last close: the same
total return, the same days, the same set of gaps, ranges and volumes. What changes is everything that depends on
the order: the drawdowns, the worst year, the streaks, and what a rule sees before each day. Inside a block the days
keep their order, so a block keeps its own trend and its volatility clusters; across a joint nothing carries over.

### Other draws: bootstraps by day, week or month (TY5)

The kind is now a **resampled copy**; the permutation above is its default method, and a copy saved before keeps its
bars exactly. The moves $1 \dots n-1$ are grouped into **units**, in order: one a day, or the moves of a calendar
week (Monday to Sunday) or month. A permutation by weeks or months moves blocks of $B$ units. The three
**bootstraps** draw units *with replacement* from the seed, $M$ units in the range:

- **One unit at a time** (iid): each unit drawn uniformly from all $M$; $B$ is not used.
- **Fixed blocks** (the circular block bootstrap): blocks of $B$ units, each from a uniform start $j$: units
  $j, j+1, \dots \pmod M$, so a block may wrap from the range's end to its start.
- **Stationary blocks** (Politis and Romano): a uniform start, then each next unit is the one after with
  probability $1 - 1/B$, or a new uniform start with $1/B$. The blocks' lengths are geometric with mean $B$, so no
  joint falls at a fixed place.

The drawn units are laid end to end and the last is cut where they reach $n-1$ moves, so the copy keeps the source's
dates and bar count (a week of four bars may land on five dates). The rebuild is the one above with $\pi(t)$ the
drawn moves. A bootstrap repeats some days and leaves others out, so its last close is no longer the source's.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $M$ | the units in the range | days, weeks or months; at least two blocks of $B$ for a block method |
| $B$ | the units in a block (their mean for stationary) | 21 days, 4 weeks or 3 months by default |

### The rescale: a chosen mean and volatility

Optionally the copy's returns are moved to a yearly mean $\mu$ and volatility $\sigma$. With $r_t = c_{\pi(t)} - 1$
the copy's daily returns, $\bar r$ and $\hat s$ their mean and population standard deviation, and $P$ the range's
bars a year ($n - 1$ over its years of 365.25 days: about 252 for a stock, 365 for a coin), every ratio $x$ of a bar
(open, high, low and close) becomes

$$
m = (1 + \mu)^{1/P} - 1, \qquad s = \frac{\sigma}{\sqrt P}, \qquad
x' = 1 + m + (x - 1 - \bar r)\,\frac{s}{\hat s}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mu$, $\sigma$ | the yearly mean and volatility asked | −50 % to 100 %; 1 % to 100 % |
| $P$ | the range's bars a year | about 252 for a stock |
| $m$, $s$ | the daily mean and standard deviation they give | about 0.03 %; about 1.1 % |
| $\bar r$, $\hat s$ | the copy's own daily mean and population standard deviation before the rescale | fractions |
| $x$, $x'$ | a bar's open, high, low or close over the previous close, before and after | about 0.9 to 1.1 |

One increasing map, so each bar keeps its open and close inside its range, and the copy's own daily mean and
standard deviation are $m$ and $s$ exactly: its compounded mean $(1 + m)^P - 1$ is $\mu$ and its daily σ × √P is
$\sigma$. The order and the shape (skewness, kurtosis, clusters) are the draw's. The floor of 99 % a day still holds
and the preview counts the days it caught.

### A synthetic twin: K2's parameters fitted to a range

**Fit to a symbol** fits a parametric symbol's parameters to a market symbol's adjusted daily returns $r_t$ in a
range, each by a stated method:

- **Memory** $\varphi$: least squares of a day's demeaned return on the day before's,
  $\hat\varphi = \sum x_t x_{t-1} / \sum x_{t-1}^2$ with $x_t = r_t - \bar r$.
- **GARCH** $(\alpha, \beta)$ on the innovations $e_t = x_t - \hat\varphi x_{t-1}$: Gaussian quasi maximum
  likelihood with the long-run variance targeted at the innovations' mean square, a grid refined five times
  (no optimiser library). It is kept only if it raises the log likelihood by 3 or more over no GARCH (with
  $\alpha \ge 0.005$); otherwise $\alpha = \beta = 0$ and the twin says so.
- **The family**: each family's shape by maximum likelihood on the standardised innovations $z_t = e_t / \sqrt{h_t}$
  (Student-t's $\nu$, the skew-normal's $\alpha$), and the lowest **AIC** $= 2k - 2 \ln L$ names it ($k$ its shape
  parameters). The uniform is out when a day lies beyond its range.
- **Volatility** by moments: $\sigma = \sqrt{\hat\gamma_0 K}$ with $\hat\gamma_0$ the returns' variance and $K$ the
  memory's year above, so K2's daily variance is $\hat\gamma_0$ again.
- **Mean**: the $\mu$ whose daily $m$ (with the memory's lift) is $\bar r$, solved by bisection.
- **Jumps** are not fitted and stay at 0: their likelihood on one range is unstable.

A parameter past K2's bounds is held at the bound and said. The table puts the range's statistics beside one twin
path as long as the range (seed 0, exact), in the same formulas: the mean and σ agree by construction; the skewness,
the kurtosis (the family's plus GARCH's clusters) and the lag-1 autocorrelation are that path's, so they carry one
path's sampling noise. A moment the family does not have (a t with $\nu \le 4$) shows as ∞ or none. A range whose
closes do not move is refused.

### A pair: two symbols as one (LP7)

A pair is not drawn from anything: it is two market symbols, $A$ and $B$, on the bars both have (a bar missing in one
is missing in the pair, never filled), with $f(x, y) = x / y$ (a ratio) or $f(x, y) = x - y$ (a spread):

$$O_t = f(O^A_t, O^B_t), \quad C_t = f(C^A_t, C^B_t), \quad H_t = \max(O_t, C_t), \quad L_t = \min(O_t, C_t)$$

The high and low span only the open and the close: the legs' highs need not come at the same moment, so their
ratio is no price the pair ever had. That is why a pair is drawn as a line.

When one leg is in shekels and the other in dollars, the shekel leg is first divided by $r_{d^-}$, the last
shekels-per-dollar rate published before the bar's day $d$ (the day's own rate is published in the afternoon, after
an intraday bar of the morning). Adjusted, each leg is adjusted first, then joined: a spread cannot be adjusted
afterwards, since $A' - B'$ is no multiple of $A - B$. A hedge ratio ($A - kB$ with $k$ fitted on the history) is not
offered: a $k$ fitted on all the bars knows the future.

### The hours and the bars

A day's seven 1h bars run from its open to its close along a second bridge scaled by the day's volatility, with
wicks drawn around each; the daily bar is their aggregate. For dwelling prices the open is the last close moved by a
small gap, $O_d = C_{d-1}\,e^{\eta_d \sigma / 4}$, and there is no volume.

$$
H = \max_h H_h, \qquad L = \min_h L_h, \qquad O = O_{h=1}, \qquad C = C_{h=7}
$$

For a parametric symbol the hours use the day's diffusion standard deviation $\sqrt{h_t}$, the day's jumps show as a
gap at the open, and the volume grows with the day's move:

$$
O_t = C_{t-1}\, e^{\eta_t \sqrt{h_t} / 4}\, \max\big(1 + k_t \mu_J + \sqrt{k_t}\, \sigma_J\, y_t,\ 0.05\big),
\qquad V_t = V_0\, e^{0.3\, \xi_t + 20\, \lvert \ln (C_t / C_{t-1}) \rvert}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V_t$, $V_0$ | the day's volume, and its base | shares |
| $\xi_t$ | a standard normal draw of the day (the volume's own noise) | about −3 to 3 |
| $h$ | the day's 1h bar, 1 (09:30) to 7 (15:30, half an hour) | 1 to 7 |
| $O_h$, $H_h$, $L_h$, $C_h$ | that bar's open, high, low and close | price |
| $O$, $H$, $L$, $C$ | the daily bar | price |

A shuffled copy's daily bar is the source's real one, moved; its seven hours are invented to land on it exactly: a
bridge from the open to the close kept inside the day's range, every wick inside it too, one hour touching the high
and one the low. They are stamped 09:30–16:00 New York on each of the source's dates, weekend ones included for a
source that trades on them.

## Worked example

The national index was 117.2 for January 1994 (dated 1994-01-01) and 119.6 for February (1994-02-01). With a first
price of 100 and no noise:

- **Interpolated**: 1994-01-01 was a Saturday, so January's value is the close of Monday 1994-01-03, 100.00. On
  Monday 1994-01-17, 10 of January's 21 weekdays in, $C = 100 \cdot (119.6 / 117.2)^{10/21} = 100.97$. On
  1994-02-01 the close is February's value exactly, $100 \cdot 119.6 / 117.2 = 102.05$.
- **Causal** with a lag of two months: January's value, 100.00, holds from 1994-03-01 to 1994-03-31; February's,
  102.05, from 1994-04-01.
- **The noise** at 0.2 % a day, in a month of $\tau = 22$ weekdays, is widest in the middle: at $k = 11$ its
  standard deviation is $0.2\,\% \cdot \sqrt{11 \cdot 11 / 22} \approx 0.47\,\%$, and it is 0 on the month dates.

A parametric symbol with the defaults, $\mu = 7\,\%$, $\sigma = 18\,\%$, normal, no layers:

- **The day**: $N = 260.89$ and $n = 261$, so $m = 1.07^{1/N} - 1 = 0.0259\,\%$ a day and
  $\sqrt{q} = 18\,\% / \sqrt{261} = 1.114\,\%$ a day. A day with $z = -2$ returns
  $0.0259\,\% - 2 \cdot 1.114\,\% = -2.20\,\%$: from 100 to 97.80.
- **Student-t** with $\nu = 5$: each draw is multiplied by $\sqrt{3/5} = 0.775$, so its variance is 1 again, and
  its excess kurtosis is $6 / (5 - 4) = 6$.
- **Memory** $\varphi = 0.3$: $K = 483.5$ instead of 261, so the daily standard deviation falls to
  $18\,\% / \sqrt{483.5} = 0.819\,\%$ (days that follow each other add up to more over a year) and $m$ to
  $0.0231\,\%$.
- **Jumps**, 4 a year of $N(-6\,\%, 4\,\%)$: they carry $4 \cdot (0.06^2 + 0.04^2) = 0.0208$ of
  $\sigma^2 = 0.0324$; the diffusion keeps 0.0116 ($10.8\,\%$ a year, $0.667\,\%$ a day), and every day adds back
  $4 / N \cdot 6\,\% = 0.092\,\%$.

A shuffled copy of five closes, 100, 120, 108, 86.4 and 108, in blocks of $B = 2$: block A is days 1 and 2
(×1.2, ×0.9), block B days 3 and 4 (×0.8, ×1.25). With two blocks the only order that moves one is B then A, so the
copy is 100, 80, 100, 120, 108:

- **The same total return**: +8 % in both, since $1.2 \cdot 0.9 \cdot 0.8 \cdot 1.25 = 1.08$ in any order.
- **Another path**: the source falls 28 % from its peak (120 to 86.4); the copy only 20 % (100 to 80). The source
  falls two days in a row, the copy never more than one.

The same copy **rescaled** to $\mu = 9\,\%$, $\sigma = 22\,\%$: its four days are consecutive, so
$P = 4 / (4 / 365.25) = 365.25$; $m = 1.09^{1/365.25} - 1 = 0.0236\,\%$ and $s = 22\,\% / \sqrt{365.25} = 1.151\,\%$.
Its returns $-20\,\%$, $+25\,\%$, $+20\,\%$, $-10\,\%$ have $\bar r = 3.75\,\%$ and $\hat s = 19.16\,\%$, so the
first day becomes $0.0236\,\% + (-20\,\% - 3.75\,\%) \cdot 1.151 / 19.16 = -1.40\,\%$, and the copy is 100, 98.60,
99.88, 100.88, 100.07.

The same five closes **resampled** (TY5): their four days are the units, $M = 4$.

- **One day at a time**, drawing days 1, 1, 4 and 3: ×1.2, ×1.2, ×1.25, ×0.8, so the copy is
  100, 120, 144, 180, 144. Day 1 comes twice and day 2 never, and the last close is 144, not 108. Stationary
  blocks with $B = 1$ start afresh every day, so they are this draw.
- **Fixed blocks** of $B = 2$ from days 4 and 3: days 4, 1, 3 and 4 (the first block wraps from the range's end to
  its start), so the copy is 100, 125, 150, 120, 150.
- **What is left out.** Each of the $M$ draws misses a given day with probability $1 - 1/M$, so a day is missing
  from the whole copy with probability $(1 - 1/M)^M$: $(1 - 1/10)^{10} = 34.87\,\%$ for ten days, and about
  $e^{-1} = 36.79\,\%$ for a long range. A bootstrap one day at a time uses about two thirds of the source's days.
- **By weeks.** Eight bars from Friday 2026-01-02 to Tuesday 2026-01-13 have seven moves: five in the week of
  Monday 5 January and two in the next, so $M = 2$. A draw of week 2, week 2 and week 1 lays the moves
  6, 7, 6, 7, 1, 2, 3 and cuts week 1 after its third, so the copy keeps the source's eight dates.

A **twin** of returns whose daily mean is $0.05\,\%$ and standard deviation $1.2\,\%$, normal: with no memory,
$\sigma = 1.2\,\% \cdot \sqrt{261} = 19.39\,\%$ and $\mu = 1.0005^{260.89} - 1 = 13.93\,\%$. With $\varphi = 0.1$,
$K = 318.75$, so $\sigma = 1.2\,\% \cdot \sqrt{318.75} = 21.42\,\%$ and the lift raises $\mu$ to $14.40\,\%$: the
same daily mean, since the memory's share of a year's growth is taken back out.

A pair of two daily legs. Leg $A$ opens at 200, 204 and 206 and closes at 202, 205 and 203 on Monday, Tuesday and
Wednesday; leg $B$ has no Tuesday bar and opens at 100 and 104, closes at 101 and 102 on Monday and Wednesday:

- **The join**: the pair has Monday and Wednesday only. Tuesday is missing in $B$, so it is missing in the pair.
- **The ratio** `A/B`: Monday opens and closes at 2.00; Wednesday opens at $206/104 = 1.9808$ and closes at
  $203/102 = 1.9902$, so its high is 1.9902 and its low 1.9808, the open and the close, not the legs' highs.
- **The spread** `A-B`: Monday opens at 100 and closes at 101; Wednesday opens at 102 and closes at 101.
- **A shekel leg**: a TASE stock closes at ₪37.40 on a day whose own rate is 3.70, after 3.74 the day before. The
  bar takes the rate published before its day, 3.74: $37.40 / 3.74 = 10.00$ dollars. The next day's close of
  ₪38.85 takes 3.70: 10.50 dollars.

## How to read it

- **Only the close of a dwelling symbol carries information**, and only on the month dates (interpolated) or the
  publication dates (causal). Everything between them, the noise, and the range of every bar are invented.
- **Interpolated looks ahead**: fine for looking and comparing, not for testing a rule. For a replay or a backtest,
  use causal: a rule then sees each value only from its publication.
- **The index is smooth**: an average over many sales, adjusted for quality. Its volatility is far below what one
  apartment does, so a chart of it understates the risk of owning one.
- **No rent**: the close is the price alone. As an asset in the Planner's mix it shows what owning without renting
  out would have gained, not the whole return of an apartment ([the apartment's ledger](learn:rent-or-buy)).
- A lab scenario is the learn lab's, so what each one shows is told there; the same seed gives another path here,
  because the bars are built from hours.
- **A parametric symbol's $\mu$ is an average over many paths.** One path of ten years can end far from it: a year's
  return spreads by about $\sigma$. For a path whose own numbers are the targets, pick *Exact in this path*.
- **The family shapes the days, not the years**: summed over a year, fat-tailed days mostly average out, unless
  GARCH keeps big days together. The preview's drawn skewness and kurtosis are the days'; the asked ones are the
  family's, and the layers add their own (negative jumps add negative skewness and kurtosis).
- **A Student-t with $\nu \le 4$ has no finite kurtosis**: the drawn kurtosis grows with the path instead of
  settling, and the preview shows ∞ as the asked value; with $\nu \le 3$ not even the skewness exists ("none").
- **A shuffled copy changes the order, not the days.** The total return, the worst day and the set of gaps are the
  real ones; the drawdowns, the worst year and the streaks are not. A rule that does well on the source and badly on
  most copies was fitted to that one history: try several seeds.
- **The block length sets what survives**: one day breaks every trend and cluster (the days become independent);
  21 days keeps a month's trend; 250 keeps whole years.
- **A bootstrap draws the history's days, not its order or its total.** Each seed is another possible history of
  the same days, some repeated, some left out: its total return spreads around the source's. Blocks keep what runs
  inside them (a month's trend, a cluster); a week or a month as the unit keeps the calendar's rhythm inside it.
- **The rescale keeps the shape and sets the level.** A copy of a 2000s stock rescaled to 7 % and 18 % has its
  crashes and clusters at today's assumed return and risk.
- **A twin has the range's mean, σ, memory and clusters, and a family for the days**, but none of its order: draw
  several seeds. The AIC names the best of five families, not a true one; with jumps left out, a fat-tailed family
  takes up their weight.
- **A copy is not causal against its source**: its 2010 can hold the source's 2020. Testing a rule on the copy alone
  is fine; reading the copy and the source against each other date by date means nothing but at the ends.
- **They line up at 1D and above**: the same dates, the same first bar and the same last close. The copy's hours are
  invented, and it is built from dividend-adjusted prices, so with ADJ off the source no longer ends where it does.
  Its range, order and returns are fixed; its level follows the source's adjustment (a new dividend rescales it).
- **A pair is a line of closes.** Its candles span only the open and the close, so a wick, a high-low range or an
  indicator that reads them (ATR, Stochastic) says nothing true about the pair. Read the close.
- **A ratio's level means little; its direction does.** `AAPL/SPY` rising is AAPL beating SPY, by the ratio's
  return. A spread is in price units and can cross zero: there the log, % and indexed scales are locked, and the
  backtester, volatility, risk and the Trade plan refuse it with the reason.
- **With memory, $\sigma$ is a whole year's spread**: the daily moves are smaller ($\varphi > 0$) or larger
  ($\varphi < 0$) than $\sigma / \sqrt{N}$, and the preview's "daily σ × √year" differs from $\sigma$ on purpose.

## Where it comes from

The scenarios are the learn lab's (`app/analysis/synthetic.py`). The index is the CBS dwelling price index, which the
Bank of Israel republishes (`app/macro`). The bridge is the standard construction of a Brownian motion pinned at both
ends: for a walk $W$ over $\tau$ steps, $W_k - \frac{k}{\tau} W_\tau$ is independent of $W_\tau$, starts and ends at
zero, and has the variance above. The same bridge, at the scale of hours, runs each day from its open to its close.

A shuffled copy is a permutation test of a history's order, in blocks so that what happens inside a few days stays
together: the block bootstrap (H. R. Künsch, 1989) draws blocks with replacement, as the Planner's simulated worlds
do; a permutation draws them without, so its days are exactly the real ones. The bootstraps are the iid bootstrap
(B. Efron, 1979), the circular block bootstrap (D. N. Politis and J. P. Romano, 1992) and the stationary bootstrap
(D. N. Politis and J. P. Romano, 1994). The twin's GARCH is fitted by quasi maximum likelihood (T. Bollerslev and
J. M. Wooldridge, 1992), and its family chosen by Akaike's information criterion (H. Akaike, 1974).

The parametric families and layers are the textbook ones: Student's t (W. S. Gosset, 1908), the skew-normal
(A. Azzalini, 1985), jumps on a diffusion (R. C. Merton, 1976), GARCH(1,1) volatility clusters (T. Bollerslev,
1986) and the AR(1) process. The variance of a year's sum of an AR(1) is the sum of its autocovariances
$\gamma_0 \varphi^{\lvert i - j \rvert}$ over every pair of days, which is $\gamma_0 K$.

## Limits

- A dwelling symbol is no apartment: no rent, no costs, no taxes, and a far smoother path than a single home.
- The causal series assumes one publication lag for every month; the real dates move around it.
- The CBS revises its latest months: the end of a dwelling symbol can change when it does.
- A parametric symbol has the statistics you give it and nothing else: no earnings, no regimes beyond GARCH's
  clusters, no link to any market. Its volume is invented from its moves.
- With memory, $\mu$ holds to second order; Exact makes the path's own numbers the targets but changes every bar
  when the length changes.
- A shuffled copy has no day the source did not have: its worst day is the source's. It tests the order, not the
  distribution; and a joint between blocks breaks whatever ran across it.
- A bootstrap or a rescale can end far below its source: the copy then gets a price digit more for every power of
  ten its lowest close falls below the source's (at most 8), so it never charts as a flat 0.00.
- A bootstrap's days are still only the source's days; a rescale moves them all by one map, so a crash is as many of
  its σ deep as it was. Days the floor caught are no longer the source's shape.
- A twin's fit uses one range: its parameters carry that range's sampling error (a year's mean is uncertain by
  about σ over the square root of its years), and its clamps and left-out jumps are said in the dialog.
- A copy follows its source's data: a dividend after its range rescales its level, and a corrected old bar changes it.
  Without the source's bars (offline and nothing cached) a stored copy is a flat line at 100, marked on the chart as
  a placeholder, until they can be fetched; creating a copy needs them.
- The intraday bars of every kind are invented; a dwelling symbol's hours carry nothing at all.
- The calendar is Monday to Friday, without holidays.
- **A pair** has no volume and no extended hours, and the hours of its leg $A$. Two exchanges' intraday legs (TASE
  against NYSE) share few bars: the pair is honest, not filled. A shekel leg against a dollar leg moves with the
  dollar rate's source (Settings › Market data); other currency pairs are refused. The Planner and the paper accounts
  refuse a pair.
