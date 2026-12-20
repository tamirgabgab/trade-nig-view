# Simulated worlds

History happened once. "Simulate" runs the same plan through a thousand histories that *could* have happened, and
shows how the two options are spread across them. This page explains how such a world is made.

## What it answers

*"I have one past. How bad, and how good, could the next twenty years be for each option?"*

A **world** is one possible history of everything the plan depends on: the market, the apartment's value, the
consumer price index and the Bank of Israel rate, month by month. Both options live through the same world, so in
every world there is a winner. The Planner offers two ways to make worlds:

- **Block bootstrap:** cut real history into blocks and paste them in a new order.
- **Monte Carlo:** replace the market by a simple model with two numbers, a mean and a volatility.

One rule holds for both: a series its tab marks "historical" is resampled from history, and one marked "assumed" is
drawn from its model. The method decides only what the **market** is.

## Formula

### A modelled series

A modelled series (the market under Monte Carlo, an apartment's assumed value) moves by one random step a month:

$$
\begin{aligned}
x_k &= \frac{\ln(1 + \mu)}{12} - \frac{\sigma^2}{24} + \frac{\sigma}{\sqrt{12}}\, z_k \\[4pt]
G_k &= G_{k-1}\, e^{x_k}, \qquad G_0 = 1
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $k$ | the month | — |
| $x_k$ | the log step of month $k$: the series is multiplied by $e^{x_k}$ | log growth, about ±5 % for a stock index |
| $G_k$ | the level of the series, as a multiple of where it started | ratio |
| $\mu$ | the **expected** yearly growth: the average of $G_{12} - 1$ over many worlds | per year, 4 % to 10 % for a stock index |
| $\sigma$ | the yearly volatility: the standard deviation of a year's log growth | per year, about 16 % for a stock index, 5 % for dwelling prices |
| $z_k$ | the shock of month $k$: a standard normal draw (mean 0, standard deviation 1), independent between months | — |

The three terms are the drift, a correction that keeps the average growth at $\mu$ whatever the volatility (see the
derivation), and the month's noise.

### What the model implies for a year

$$
\begin{aligned}
\mathbb{E}[G_{12}] &= 1 + \mu \\[4pt]
\operatorname{median}(G_{12}) &= (1 + \mu)\, e^{-\sigma^2 / 2}
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathbb{E}[G_{12}]$ | the average growth over a year, across all worlds | ratio |
| $\operatorname{median}(G_{12})$ | the growth of the middle world: half the worlds do better, half worse | ratio |

The median is below the mean: a few very good worlds pull the average up, and a typical world sees less.

### Estimating the market from its history

With "Estimate the market from the mix's history" ticked, $\mu$ and $\sigma$ are fitted to the mix's own monthly
growth in shekels (dividends included, the weights restored every month):

$$
\begin{aligned}
\sigma &= \operatorname{sd}(x) \sqrt{12} \\[4pt]
\mu &= e^{\,12\,(\bar x + \operatorname{sd}(x)^2 / 2)} - 1
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar x$ | the mean of the mix's monthly log growths | per month, about 0.5 % |
| $\operatorname{sd}(x)$ | their standard deviation (the sample one, dividing by the count less one) | per month, about 4 % |

### Two series that move together

A modelled apartment can be tied to a modelled market by a correlation:

$$
z_k^{\text{home}} = \rho\, z_k^{\text{market}} + \sqrt{1 - \rho^2}\; z_k^{\text{own}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\rho$ | the correlation between the apartment's monthly shocks and the market's | −1 to 1; the field's default is 0 |
| $z_k^{\text{market}}$ | the market's shock in month $k$ | — |
| $z_k^{\text{own}}$ | a shock of the apartment's own, independent of the market | — |
| $z_k^{\text{home}}$ | the shock that drives the apartment's value | — |

### A block-bootstrap world

History is laid out as a table: one row a month, one column for each series being resampled. A world is built from
blocks of $\lambda$ consecutive rows:

$$
\text{world months} = \underbrace{h_1,\ h_1 + 1,\ \dots,\ h_1 + \lambda - 1}_{\text{block 1}},\ \underbrace{h_2,\ \dots,\ h_2 + \lambda - 1}_{\text{block 2}},\ \dots
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\lambda$ | the block length (the field "Block length (months)") | months, 12 by default |
| $h_1, h_2, \dots$ | the month of history each block starts at, each drawn evenly from all the months a whole block fits in | — |

A month of the world is one whole row of history: every series takes its growth from the **same** real month.
Growth rates are pasted (the price of an asset, the CPI, the dwelling index); the Bank of Israel rate is pasted as
a **level**, so a month of high inflation comes with the high rate it really had.

### One apartment is not the index

An apartment that follows a dwelling index can get a volatility of its own:

$$
V_k = V_0 \cdot \frac{J_k}{J_0} \cdot \exp\!\left(\sum_{j=1}^{k} \Big(-\frac{\sigma_{\text{own}}^2}{24} + \frac{\sigma_{\text{own}}}{\sqrt{12}}\, z_j^{\text{own}}\Big)\right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V_k$ | the apartment's value in month $k$ of the world; $V_0$ is the price | ₪ |
| $J_k$ | the dwelling index in that month of the world | index |
| $\sigma_{\text{own}}$ | the field "Own volatility % a year" | per year, 5 % to 10 % |

It is a modelled series with $\mu = 0$: on average the apartment still follows its index, but it wanders around it.

### More ways to draw a world (TY6)

The method select has four more ways, each beside the two above.

**Stationary blocks.** A block starts afresh each month with probability $1/\lambda$, at a month drawn evenly, and
runs on past history's last month into its first:

$$
j(k) = \begin{cases} h_{\text{new}} & \text{with probability } 1/\lambda \\ \big(j(k-1) + 1\big) \bmod n & \text{otherwise} \end{cases}
$$

Block lengths are geometric with mean $\lambda$, so no month is more likely than another to start or end one.
**Single months** is the same with $\lambda = 1$: every month drawn on its own, so nothing lasts longer than chance
makes it.

**History rescaled to a typed mean and volatility.** With the mix's monthly log growth $L_j$, mean $\bar L$ and
yearly volatility $s_L = \operatorname{sd}(L)\sqrt{12}$, every month of history is moved by one map:

$$
L'_j = \frac{\ln(1 + \mu^*)}{12} - \frac{\sigma^{*2}}{24} + \frac{\sigma^*}{s_L}\,\big(L_j - \bar L\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mu^*$ | the field "Rescaled mean % a year" | per year, 0 % to 10 % |
| $\sigma^*$ | the field "Rescaled volatility % a year" | per year, 10 % to 25 % |

The estimate of the section above, applied to $L'$, gives exactly $(\mu^*, \sigma^*)$. The months keep their order
of size and the companions they had (the CPI, the shekel), only the mix's growth is moved; one world, a few
dozen months, does not hit the targets exactly.

**K2's family on each asset.** Each asset $i$ of the mix is drawn at its own yearly mean $\mu_i$ and volatility
$\sigma_i$, measured on the months the assets share ($\mu_i = (1 + \bar r_i)^{12} - 1$ and
$\sigma_i = \operatorname{sd}(r_i)\sqrt{12}$ of its monthly simple returns $r_i$), from K2's family of shocks and its
layers (memory, volatility clustering, jumps). The assets move together through a Gaussian copula:

$$
u = R^{1/2} w, \qquad x_i = F^{-1}\big(\Phi(u_i)\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $w$ | independent standard normals, one per asset a month | — |
| $R$ | the correlation of the assets' monthly returns over their shared history | −1 to 1 |
| $\Phi$ | the standard normal's distribution function | — |
| $F^{-1}$ | the family's standardised quantile (normal, Student-t, uniform, Laplace, skew-normal) | — |
| $x_i$ | asset $i$'s shock that month, before memory, GARCH and jumps scale it | — |

So each asset keeps its family's tails, and two assets that rose together in history still tend to. Unticking
"Estimate the market from the mix's history" draws one market at the typed mean and volatility instead.

**Two regimes.** One market in shekels whose month is in a bull or a bear state $s_k$, each a lognormal of its own
(the formula of "A modelled series" with that state's $\mu_s$ and $\sigma_s$). A month stays in its state with
probability $p_s$, and the first month's state is drawn by the chain's long-run share:

$$
\pi_{\text{bull}} = \frac{1 - p_{\text{bear}}}{(1 - p_{\text{bull}}) + (1 - p_{\text{bear}})}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mu_s, \sigma_s$ | "Bull mean / volatility % a year", "Bear …" | 14 % / 14 % and −20 % / 25 % by default |
| $p_s$ | "Bull stays % a month", "Bear stays % a month" | 98 % and 92 % by default |

A state that stays with probability $p$ lasts $1/(1 - p)$ months on average: 50 months of bull and 12.5 of bear by
default, a bull market 80 % of the time.

**A crisis first.** The months of a historical crisis are every world's first months for each series the plan uses
(each asset in shekels, the CPI, the shekel, the dwelling index, the Bank of Israel rate), then the same world from
its own first month, its end cut to the plan's length:

$$
\text{world}^{\text{crisis}}_k = \begin{cases} \text{history}_{c_0 + k} & k < C \\ \text{world}_{k - C} & k \ge C \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c_0$ | the crisis's first month in history (or "Crisis starts") | a month, 1973 to today |
| $C$ | its length (or "Crisis months") | months, 2 to 132 in the list |
| $\text{world}_k$ | month $k$ of the same world drawn without the crisis | — |

Without the crisis the same world starts on the plan's first day, so the table "With and without the crisis"
compares the same draws.

### Model risk: the same plan on every method (TY11)

The Withdraw tab's **Model risk** button runs one plan on each ticked way of drawing the worlds (every start of
history, then the six methods above) with the same seed and number of worlds, and sets them side by side. Each
method $m$ that runs gives its share of realizations that last, $P_m$; the spread is over the methods that ran:

$$
\Delta P = \max_m P_m - \min_m P_m, \qquad \text{the answer depends on the assumption if } \Delta P > 10 \text{ points}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P_m$ | P(success) of method $m$: the share of its realizations whose last month is paid | 0 % to 100 % |
| $\Delta P$ | the largest less the smallest, the table's "Spread" row | percentage points, 0 to 100 |

The same spread is shown for the objective's median, for "Goal met" when the objective is a goal, and for the
median real money left. A method the plan cannot run (history's months on an assumed return, say) is a row with
why, and is left out of the spread. K2's family on a form whose family is normal runs Student-t with the form's
degrees of freedom (5 by default), so the row differs from the lognormal model; its note says so.
K2's family and the two regimes run on their typed fields whatever the form's method. A rescale moves only
history's months, so the modelled methods run without it; every start of history plays neither a crisis first nor
a rescale, so with either it is left out of the spread. Each row's note says so.

The spread is not a confidence interval: each $P_m$ has its own sampling error (a few points at a thousand
worlds), and the spread says how much the answer moves when only the assumption behind the worlds changes.

## Worked example

**One step.** A market with $\mu = 7\,\%$ and $\sigma = 16\,\%$:
$\ln(1.07)/12 = 0.005638$, $\sigma^2/24 = 0.001067$, $\sigma/\sqrt{12} = 0.046188$.

| Shock $z$ | Log step $x$ | The month's growth |
|---|---|---|
| −1 (a bad month) | −0.04162 | −4.08 % |
| 0 (an ordinary month) | +0.00457 | +0.46 % |
| +1 (a good month) | +0.05076 | +5.21 % |

**A year.** Twelve ordinary months ($z = 0$) compound to +5.64 %, not +7 %. That is the median year:
$1.07 \cdot e^{-0.0128} - 1 = 5.64\,\%$. The mean over many worlds is still 7 %; in a check of 40,000 simulated
years it came out at 6.85 %, within its sampling error.

**An estimate.** Six monthly log growths of +3 %, −2 %, +5 %, +1 %, −4 % and +2 % have $\bar x = 0.833\,\%$ and
$\operatorname{sd}(x) = 3.312\,\%$. So $\sigma = 3.312\,\% \cdot \sqrt{12} = 11.47\,\%$ and
$\mu = e^{12(0.008333 + 0.000548)} - 1 = 11.25\,\%$.

**A tied shock.** With $\rho = 0.5$, a market shock of +1 and an own shock of −0.4 give the apartment
$0.5 \cdot 1 + 0.866 \cdot (-0.4) = +0.154$: pulled up by the market, held back by its own bad month.

**Stationary blocks.** With $\lambda = 12$ a block starts afresh in any month with probability
$1/12 = 8.33\,\%$, and blocks last 12 months on average. With $n = 5$ months of history (0 to 4), a block that starts
at month 3 and does not end reads months 3, 4, 0, 1, 2, 3: past history's last month into its first. With
$\lambda = 1$ every month starts a block of its own: single months.

**Rescaled history.** The six months of the estimate above, moved to $\mu^* = 7\,\%$ and $\sigma^* = 16\,\%$:
$s_L = 11.472\,\%$, so $\sigma^*/s_L = 16 / 11.472 = 1.3947$, and the first month, +3 %, becomes
$L'_1 = 0.4572\,\% + 1.3947 \cdot (3\,\% - 0.833\,\%) = 3.48\,\%$; the fifth, −4 %, becomes $L'_5 = -6.28\,\%$. The
estimate of the six moved months is 7 % and 16 % exactly, and they keep their order of size.

**Two assets by the copula.** Monthly returns of 1.5 %, −0.5 %, 1.5 %, −0.5 % for one asset and
1.9 %, 0.7 %, 0.3 %, −0.9 % for the other have a correlation of exactly 0.6, and each has
$\mu_i = 1.005^{12} - 1 = 6.17\,\%$ and $\sigma_i = 4.00\,\%$. The square root of their $R$ is
$R^{1/2} = \begin{pmatrix} 0.949 & 0.316 \\ 0.316 & 0.949 \end{pmatrix}$, so a month with $w = (1, 0)$, a shock
to the first asset alone, gives $u = (0.949,\ 0.316)$: the second asset is pulled up by the first. With the normal
family $x_i = u_i$; another family maps each through its quantile.

**Two regimes.** With the defaults a bull month stays with probability 98 % and a bear one with 92 %: a bull market
lasts $1/(1 - 0.98) = 50$ months on average and a bear one $1/(1 - 0.92) = 12.5$, and
$\pi_{\text{bull}} = 0.08 / (0.02 + 0.08) = 80\,\%$ of the months are bull, the first month's state drawn the same
way.

**A crisis first.** A crisis of $C = 2$ months, −10 % then −20 %, before a world that grows 10 % a month, on a plan
of three months: the levels are 1, 0.90, 0.72, 0.792. The world's own first month follows the crisis, and its last
two are cut.

**Model risk.** A plan lasts in 90 % of history's starts, 75 % of the block bootstrap's worlds and 60 % of two
regimes' worlds. The spread is $90\,\% - 60\,\% = 30$ points, above 10, so the table says the answer depends on
the assumption: read the plan's own row beside the others before trusting its 75 %.

## How to read it

- **The histogram** shows, for each option, how many worlds ended in each range. The two handles count the worlds
  between them; see [Risk metrics](learn:risk-metrics).
- **"History resampled: N months"** and **"Independent terms in it"** say how much real history the thousand
  worlds were cut from. A thousand worlds made from 25 years of data are still 25 years of data
  ([Overlapping windows](learn:overlapping-windows)).
- **"Modelled market: 7 % a year, σ 16 %"** is the Monte Carlo market, with whether it was estimated or typed in.
- **Choose the method by what you trust.** The bootstrap keeps what really happened together (crashes, dividends,
  the rate that came with each inflation) but cannot show anything history did not contain. The model can, but it
  knows nothing of crashes or of calm years following calm years.
- **The same seed gives the same worlds**, so two simulations differ only by what you changed.
- **Model risk's spread** is how far P(success) moves between methods. Under 10 points the methods agree; above
  it, the plan's answer is as much a choice of method as a fact about the plan.

## Where it comes from

**Why the $-\sigma^2/24$.** A year's log growth is the sum of twelve steps: $X = \sum_{k=1}^{12} x_k$. The sum of
independent normal shocks is normal, so $X$ is normal with

$$
\begin{aligned}
\text{mean} &= \ln(1 + \mu) - \frac{\sigma^2}{2} \\[4pt]
\text{variance} &= 12 \cdot \frac{\sigma^2}{12} = \sigma^2
\end{aligned}
$$

The growth itself is $G_{12} = e^{X}$. For a normal $X$, the average of $e^{X}$ is
$e^{\text{mean} + \text{variance}/2}$ (the mean of a lognormal). So

$$
\mathbb{E}[G_{12}] = e^{\ln(1 + \mu) - \sigma^2/2 + \sigma^2/2} = 1 + \mu
$$

Without the correction the average growth would be $(1 + \mu)\,e^{\sigma^2/2}$: a more volatile market would earn
more on average just for being volatile. With it, "7 %" means the same thing at any volatility, and the same thing
for the market as for an apartment's assumed growth.

**Why the median is lower.** The median of $e^{X}$ is $e^{\text{median}(X)} = e^{\text{mean}}$, because the exponential keeps
the order of values and a normal's median is its mean. With the mean $\ln(1 + \mu) - \sigma^2/2$ this is $(1 + \mu)e^{-\sigma^2/2}$.

**Why the estimate inverts it.** From monthly log growths with mean $\bar x$ and variance $\operatorname{sd}(x)^2$, a year has mean
$12\bar x$ and variance $12 \operatorname{sd}(x)^2$. Matching the two lines above: $\sigma^2 = 12 \operatorname{sd}(x)^2$ and
$\ln(1 + \mu) - \sigma^2/2 = 12\bar x$, which gives $\mu = e^{12(\bar x + \operatorname{sd}(x)^2/2)} - 1$.

**Why $\sqrt{1 - \rho^2}$.** The tied shock must still have variance 1, or the apartment's volatility would change
with $\rho$. The two parts are independent, so their variances add: $\rho^2 + (1 - \rho^2) = 1$. And its covariance
with the market's shock is $\rho$, which with unit variances is the correlation.

**Why blocks.** Drawing single months at random would destroy everything that lasts longer than a month: a crash
and its recovery, a run of rising rates. A block keeps twelve consecutive months as they were, so anything shorter
than a block survives. The price is a jump where two blocks meet, most visible in the Bank of Israel rate.

## Limits

- **The lognormal model has no crashes and no memory.** Real markets have fat tails and volatility that comes in
  bursts; a lognormal with independent months has neither (K2's family can have both, at the price of parameters
  typed by you). A modelled market pays no dividend tax: its growth is the total return.
- **K2's family measures each asset on the months the assets share.** A mix with a young asset is measured on its
  short history only, and the copula ties the assets only by their correlation, not by their joint crashes.
- **The regimes are typed, not measured.** The defaults are a plausible market, not an estimate.
- **A crisis is one history.** It shows what that path did to this plan; it is not the worst that can happen, and
  the next crisis will not repeat it.
- **The bootstrap cannot leave history.** Its worst world is made of the worst blocks that really happened.
- **The rate jumps between blocks.** A world can step from a 10 % rate to a 0.25 % rate in one month.
- **The correlation ties only two modelled series.** With a resampled market the months are history's own, and
  the field has no effect; the page says so.
- **The simulation's interval is not your uncertainty.** It shrinks with more worlds, and says nothing of how
  little history there was to draw them from.
