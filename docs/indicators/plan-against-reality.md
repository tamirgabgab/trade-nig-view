# The plan against reality

The Track tab keeps a withdrawal plan as it was simulated, with its fan: the percentiles of the balance after each
month's withdrawal over its worlds. Each month the actual balance is put down, typed or read from the portfolio, and
the tab says where it falls on that fan, how likely the plan is to last from today, and what its rule says now.

## What it answers

*"I retired on a plan a year ago. Is the account where the plan expected it, or below most of its worlds? Given what
the market actually did, how likely is the money to last now, and is my withdrawal rule about to cut or raise the
amount?"*

One account only: a capital of its own with one rule. A plan from the Market tab, with an apartment, or with a target
decided every month cannot be tracked.

## Formula

### A balance on the fan

On month $m$ the fan holds the percentiles $q_0 \le q_1 \le \dots \le q_{100}$ of the balance over the plan's worlds.
A balance $x$ between two of them reads

$$
p(x) = k + \frac{x - q_k}{q_{k+1} - q_k}, \qquad q_k \le x < q_{k+1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $q_k$ | the $k$-th percentile of the balance on month $m$, as saved (whole shekels, nominal) | ₪ |
| $x$ | the balance put down for month $m$, after that month's withdrawal | ₪ |
| $p(x)$ | its percentile: 50 is the median world, 5 is below nineteen worlds in twenty | 0 to 100 |

A run of equal percentiles (many worlds already empty at ₪0) reads as its middle; a balance below $q_0$ reads 0 and
one above $q_{100}$ reads 100.

### The actual months

Only balances are known, so the plan's rule is assumed kept and what a balance does not explain is put down to the
market. Between two balances (the capital on the first day, then each month put down) every asset grew by the same
factor $g$ a month, and the rule ran as it would. For a fixed amount with no tax and no fees:

$$
B_k = g \, B_{k-1} - a, \qquad B_n = g^{\,n} B_0 - a \, \frac{g^{\,n} - 1}{g - 1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $B_k$ | the balance after month $k$'s withdrawal; $B_0$ the capital or the last balance put down | ₪ |
| $a$ | the month's withdrawal | ₪ |
| $g$ | the market's growth a month between the two balances | 0.2 to 5 |
| $n$ | the months between them | months |

With tax, fees, a guardrail or a target the balance has no closed form: the engine runs the months for 64 values of
$g$ at a time, keeps the bracket where the balance minus the one put down changes sign, and narrows it eight times.
When several brackets do (a guardrail cut that a smaller fall would not have made), the one nearest no growth is
taken; when none does, the month is refused: money was added or taken off the plan.

### From today

Each world's months after the last one put down, $m$, go on from the actual ones: its unit price, its cost level and
its CPI are scaled to meet them, and the plan resumes from the actual state (the rule's memory included) in every
world.

$$
u'_{i,k} = u_{i,k} \, \frac{\hat u_m}{u_{i,m}}, \qquad
S_{\text{now}} = \frac{1}{N} \, \#\{\, i : \text{no short month in } m+1, \dots, T \,\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $u_{i,k}$ | world $i$'s unit price on month $k$, made again from the plan's seed | ₪ |
| $\hat u_m$ | the actual unit price on month $m$, read back from the balances | ₪ |
| $u'_{i,k}$ | world $i$'s unit price from month $m$ on, joined to the actual months | ₪ |
| $S_{\text{now}}$ | the share of the worlds that pay in full to the end from today | 0 to 1 |
| $N, T$ | the worlds and the plan's months | count |

The cost level and the CPI are scaled the same way.

### Guardrails now

$$
r = \frac{12 \, a \, I_m}{B_m}, \qquad \text{rails} = r_0 \, (1 \pm w)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a$ | the month's amount in shekels of the first day | ₪ |
| $I_m$ | the CPI on month $m$ over the first day's (1 when the amount is not indexed) | 1 to 2 |
| $B_m$ | the last balance put down | ₪ |
| $r$ | the yearly withdrawal rate now | 3 % to 8 % |
| $r_0, w$ | the plan's initial rate and its rails' width either side | 5 %, 20 % |

Above the upper rail the next decision cuts the amount by the step; below the lower rail it raises it.

## Worked example

A capital of ₪1,000,000 in one fund, no tax and no fees, with ₪4,000 a month not indexed. A year later the balance
put down is ₪1,000,000: unchanged. From $B_{12} = B_0$,

$$
g^{12} \Big( B_0 - \frac{a}{g - 1} \Big) = B_0 - \frac{a}{g - 1}
\quad \Rightarrow \quad g = 1 + \frac{4{,}000}{1{,}000{,}000} = 1.004
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $B_0$ | the capital, ₪1,000,000 | ₪ |
| $a$ | ₪4,000 a month | ₪ |

so the market grew **0.40 %** a month, **4.91 %** a year: just what the withdrawals took.

On the saved fan of month 12, say $q_{47} =$ ₪990,000 and $q_{48} =$ ₪1,020,000. The balance reads
$p = 47 + 10{,}000 / 30{,}000 =$ **47.33**, shown as 47: a little below the median world.

Had it been a Guardrails plan at an initial rate of 5 % with rails of 20 %, an amount of ₪5,000 a month, a CPI 2 %
higher and a balance of ₪900,000: $r = 12 \times 5{,}000 \times 1.02 / 900{,}000 =$ **6.80 %**, above the upper rail
of 6.00 %. The next decision cuts the amount.

## How to read it

- **The dots against the bands.** A dot inside the middle band is a year like half of the worlds; below the lower
  band, a year worse than nineteen in twenty. One bad year is no verdict: watch the trend of the percentile.
- **Lasts from today against at the save.** The same worlds, joined to what actually happened. A fall means the
  market so far was worse than the plan's middle; the plan itself did not change.
- **The rule now.** Guardrails' rate against its rails says whether the next decision cuts or raises the amount; the
  next decision's date is shown for a rule that decides once a year.
- **Read from my portfolio** takes the portfolio's value on the last day on or before the month's date, for one
  account or all of them. Put it down after the month's withdrawal.

## Where it comes from

- Monitoring a retirement plan against its Monte Carlo fan is the usual follow-up of a plan made by simulation:
  a plan is not run once and forgotten.
- The rules are the Withdraw tab's ([withdrawals](learn:withdrawals),
  [how much can be taken](learn:sustainable-withdrawals)), and the worlds are the same
  [simulated worlds](learn:simulated-worlds), made again from the plan's seed.

## Limits

- **The rule is assumed kept.** Money added or taken off the plan is read as the market; a balance no market could
  make is refused.
- **Every asset grew alike between two balances.** The mix's weights are kept, and no dividend is reinvested: the
  balance alone cannot tell them apart.
- **The worlds are made again with today's data.** Their history and fitted market may have moved since the save;
  the saved fan has not.
- **The CPI after its last publication is held there**, and a cost linked to the exchange rate assumes the rate
  unchanged since the save.
- **The fan is saved in whole shekels**, nominal: about 400 kB for a fifty-year plan.
