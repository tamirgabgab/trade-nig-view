# The event study: what happened after X?

**Sectors › Events** (NT5, ADR 0168) takes a condition X, written as a watcher's rows or an
[expression](learn:expression), and a set of symbols: a list, a watchlist, the trading universe or the research
universe, point in time. It finds every bar where X held at the close, enters at the next open, holds $h$ bars, and
reports the net return after costs against the same symbols on any bar. It gives an interval, a p and a q over the
whole run, a check by random times, splits by year and by regime, and the average path. **Watch this** turns X into
a [watcher](learn:watchers) whose [follow-up](learn:follow-up) trades as the study did. The guide's steps are in
[Events](learn:guide-research#events). An illustration of the past, not a backtest and not advice.

## What it answers

*"On these symbols, after the close of every bar where X held, what did the next $h$ bars give after costs, and is
that more than any bar gave?"*

## Formula

**Occurrences.** A bar $t$ where X's verdict is true at its close (undecided is not an occurrence), inside the time
window and the window around a calendar event when set, and, in the research universe, with the symbol a member of
the index that day. X at $t$ reads only bars $\le t$.

**Forward return**, in at the next open and out at the close $h$ bars on:

$$
E = O_{t+1}, \qquad X_h = C_{t+h}, \qquad g = \frac{s\,(X_h - E)}{E}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $O_{t+1}$, $C_{t+h}$ | the next bar's open and the close $h$ bars after the occurrence | price |
| $h$ | the horizon | 1 to 252 bars |
| $s$ | the side: $+1$ long, $-1$ short | ±1 |
| $g$ | the gross return; the net $r$ adds the [follow-up](learn:follow-up)'s commission, slippage and half spreads | a fraction |

Prices are adjusted for splits and dividends on every set, an indicator's benchmark too, so a dividend inside a window
is not a loss. A window that ends past the last bar is open and not counted. MFE and MAE are the best and the worst
gross return held over the window.

**Baseline.** Every eligible bar of the same symbols, net, the same way. Its mean on symbol $j$ is $\bar b_j$.

**Episodes.** At each horizon an occurrence counts only $h$ bars or more after its symbol's last counted one, so the
counted windows $[t+1, t+h]$ never overlap. The mean, median, quantiles, hit rate (net > 0, Wilson) and MFE and MAE
are on them.

**The test.** Each counted occurrence's excess over its symbol's baseline, $x_i = r_i - \bar b_{j(i)}$; the **edge** is
their mean. Occurrences on one date across symbols are one observation (clustered by the UTC day). A stationary block
bootstrap of the dates in order draws each date's sums $(\sum r, \sum x, n_d)$ together, and a draw's mean is the ratio
$\sum^* r / \sum^* n$. The two-sided p:

$$
p = \frac{1 + \#\{\,b : |\bar x^*_b - \bar x| \ge |\bar x|\,\}}{B + 1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_i$, $x_i$ | occurrence $i$'s net return and its excess over its symbol's baseline | fractions |
| $\bar x$, $\bar x^*_b$ | the edge, and its value in bootstrap draw $b$ | a fraction |
| $n_d$ | the counted occurrences on date $d$ | a count |
| $B$ | the draws (Settings › Calculations) | 1000 |
| $p$ | the chance of an edge this far from zero if the true edge were zero | 0 to 1 |

Beside it, a check on **every** occurrence (no episodes): Newey-West on its date series with at least $h - 1$ lags,
which corrects for the overlap instead of removing it.

**The family.** Every p of the run (the whole set and each symbol with the minimum count, at every horizon and every
swept value) goes through Benjamini-Hochberg (or Benjamini-Yekutieli), and $q \le q^*$ is a finding (see
[Tests on a family](learn:multiple-testing)).

**Random times.** For each symbol and year, as many bars as it has counted occurrences, drawn with replacement from
its eligible bars; the draws' mean, their 5 to 95 % and where the real mean falls among them.

## Defaults

| Setting | Default | Why |
|---|---|---|
| Horizons | 1, 5, 10 and 21 bars | a day, a week, two weeks and a month on daily bars |
| Watch this opens with | 10 bars | the follow-up's horizon |
| Fewest counted occurrences | 20 | under it a rate is "too few" |
| q* and the method | 0.10, Benjamini-Hochberg (Settings › Quant) | the family tests' |
| Bootstrap block | 21 trading days | a month of dependence kept together |
| Draws and seed | 1000, Settings › Calculations' | the same answer on a rerun |
| Costs | Settings › Backtests' commission and slippage, half a spread a side | the follow-up's |

## Worked example

**Episodes.** At $h = 5$, X holds on bars 3, 5, 8, 9 and 14 of one symbol. Bar 3 counts; 5 is two bars on, inside its
window; 8 is five bars on and counts; 9 is one bar after 8; 14 is six bars after 8 and counts. Counted: 3, 8 and 14.

**The forward return.** The next bar opens at 10.20 and the close three bars after the occurrence is 11.50, so
$h = 3$ gives a gross $g = (11.50 - 10.20) / 10.20 = 12.75\,\%$.

**Clustering.** Three counted occurrences: AAPL and MSFT on 2 March 2026 with net +2.00 % and +1.00 %, and AAPL on 9
March with −1.00 %. Their baselines are +0.10 % (AAPL) and +0.20 % (MSFT).

| | Value |
|---|---|
| Mean net | (2.00 + 1.00 − 1.00) / 3 = 0.67 % |
| Excesses | 1.90 %, 0.80 %, −1.10 % |
| The edge | 0.53 % |
| Dates (observations) | 2: 2 March's mean excess 1.35 %, 9 March's −1.10 % |

The bootstrap resamples the two dates, not the three occurrences: two stocks moving on one day are one piece of
evidence.

## How to read it

A positive edge with q at or under q* is a candidate worth watching, on these symbols and in this period. The edge,
not the mean, is the question: a mean net of 1 % in a year when every bar gave 1 % is no edge. A small number of dates
gives a wide interval even with many symbols. Read the random times and the splits too: an edge that only shows in one
year or one regime is fragile. **Watch this** turns the condition into a watcher; its live record is then compared with
the study's interval, and a record outside it is flagged.

The study's trials are counted in their own family ("event-study"). A condition studied here and later found by the
[research agent](learn:research-agent) is counted once in each family: each holdout counts its own looks.

## Limits

- An illustration of the past: survivorship is handled only in the research universe (members as they were);
  other sets are the symbols as they are now.
- A study of the research universe saved before 2026-12-23 read its prices without the dividends: run it again.
- A set of several symbols typed in cannot be watched as is: save them as a watchlist first.
- A window around a calendar event is not a watcher's condition, so Watch this is off for it.
- Every swept value and horizon is one more test: the q counts them, so sweeping widely costs findings.

## Where it comes from

The entry and the costs are DT1's and NT4's (`setup_history`), the episodes G1's (`keep_episodes`), the block
bootstrap and the FDR the family tests' of QB3 (`evaluation`), and Newey-West the ranking's (QB8). The event study as a
method is MacKinlay's (1997); the clustering by date follows from the fact that one day's news moves many stocks.
