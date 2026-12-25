# The research agent: a search that cannot buy a finding

**Agents › Research agent** (NT7, ADR 0170) searches a closed space of conditions on a set of symbols for one that would
have beaten the symbols' own bars after costs, tests its finalists once on a **holdout** the search never read, and
proposes the few that pass every gate. A proposal is a condition to watch, never an order: **Approve** makes a
[watcher](learn:watchers) with a [follow-up](learn:follow-up), **Dismiss** keeps it in the log. Most runs propose
nothing, and that is a correct result. The guide's steps are in [Research agent](learn:guide-agents#research-agent). Paper research,
not advice.

## What it answers

*"Among a thousand simple conditions, is there one whose edge survives a period it was never fitted to, at double
costs, after counting every condition this holdout has ever judged?"*

## Formula

**The space.** Atoms are true/false [expressions](learn:expression) on daily bars from six templates: a level
(`rsi(14) < 30`), one output against another (`close > sma(200)`), a cross (`cross_above(close, sma(50))`), a z-score
(`zscore(close, 20) < -2`), a trend (`rising(sma(50), 5)`) and a time (`weekday == 1`), plus, when asked, QB8's 12-1
momentum and 52-week high as conditions. The parameters sit on a coarse grid of round values. A **candidate** is one
to three atoms joined by AND (Settings › Quant › Research agent: one to four), at most one atom per indicator family.
Every single atom comes first, then pairs (60 % of the budget left, Settings' **Pairs**) and the larger ones drawn by a
seeded generator until the budget is spent, so a rerun tries the same list.

**The split.** A day $\tau$ splits the history: the bars before it are **discovery**, the bars from it on the
**holdout**, the last share of the set's bars pooled over its symbols. The first run on a set, side and horizon fixes
$\tau$, and later runs keep it (new days join the holdout).

**Discovery.** An occurrence is a bar where the candidate *becomes* true (a watcher's firing), counted in episodes
(the [event study](learn:event-study)'s rule), with its net return $r$ and its excess $x = r - \bar b$ over its symbol's
baseline. An occurrence whose window would end past $\tau$ is not counted (the embargo of the horizon). Each date's
mean excess $m_d$ gives the score:

$$
t_{NW} = \frac{\bar m}{\widehat{\mathrm{se}}_{NW}(\bar m)}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m_d$ | the mean excess of the candidate's occurrences on date $d$ | a fraction |
| $\bar m$ | the mean of $m_d$ over the dates with an occurrence | a fraction |
| $\widehat{\mathrm{se}}_{NW}$ | its Newey-West standard error, at least $h - 1$ lags | a fraction |
| $t_{NW}$ | the score; a finalist needs $t_{NW} > 0$ | about −3 to 5 |

The discovery dates are cut into 4 equal folds, and the last $h$ dates of each fold but the last are purged (their
windows reach the next fold). A **finalist** has the minimum count of occurrences, $t_{NW} > 0$, a positive mean in at
least 3 of the 4 folds, and is among the 20 best by $t_{NW}$.

**The holdout** judges the finalists only. Each finalist's series is $D_{d} = m_d$ (0 on a holdout date without an
occurrence). The bootstrap gives each a one-sided $p$, Romano-Wolf's StepM and Hansen's SPA. Benjamini-Hochberg's $q$
runs over the $p$ of **every candidate this holdout has judged**, the earlier runs' included:

$$
q_{(i)} = \min_{j \ge i} \min\!\left(1, \frac{M\,p_{(j)}}{j}\right), \qquad M = M_{\text{earlier}} + M_{\text{now}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p_{(j)}$ | the $j$-th smallest p among all the candidates this holdout has judged | 0 to 1 |
| $M$ | how many there are: the earlier runs' finalists and this run's | 20 a run |
| $q_{(i)}$ | the q of the $i$-th smallest p | 0 to 1 |

The Deflated Sharpe reads the holdout with the set's true $N$, every candidate ever tried there.

**A survivor** passes every gate on the holdout: the minimum count, $q \le q^*$, kept by StepM, a positive mean net
at **double costs** (commission, slippage and spread twice) and a positive edge in more than half of the holdout's
years. A survivor whose occurrences mostly (above 70 %) coincide with a better one's is a near-duplicate. At most 5
are proposed; the others stay survivors in the log, with the reason.

## Defaults

| Setting | Default | Why |
|---|---|---|
| Holdout | the last 30 % of the set's bars | enough years to judge, enough to search |
| Candidates a run | 1000 | the space's singles and a sample of pairs and triples |
| Finalists | 20 | the holdout's family stays small |
| Proposals a run | at most 5 | a short list to read |
| Horizon | 10 bars | the follow-up's |
| Side | long | chosen per run |
| q*, StepM's level, the block | 0.10, 0.05, 21 days (Settings › Quant) | the family tests' |
| Nightly run | off (its set: the research universe) | a run is a choice |
| Telegram | one message when a nightly run proposes something | a run with none is silent |

## Worked example

**The split.** Two symbols with the same ten days of bars and a 30 % holdout: the twenty bars pooled, the 15th of
them (index 14) falls on day 7, so days 7, 8 and 9 are the holdout and the search sees days 0 to 6 only.

**The folds.** Twenty discovery dates, 4 folds of 5, $h = 2$: dates 3 and 4, 8 and 9, 13 and 14 are purged; the last
fold keeps all of its dates.

**The family across runs.** This run's two finalists have $p = 0.02$ and $p = 0.20$. Alone, their $q$ would be 0.04
and 0.20, and the first would be a finding at $q^* = 0.10$. But earlier runs have already sent six finalists to this
holdout, with p of 0.30, 0.40, 0.50, 0.60, 0.70 and 0.80. Over all eight, the q are 0.16 and 0.80: no finding.
Rerunning the agent until something passes cannot work, because every look is counted.

## How to read it

A proposal says: this condition beat its symbols' own bars after costs in a period nobody fitted it to, at double
costs, in most years, after every look this holdout has had. It does not say the edge will last. After Approve, the
watcher's live record is compared with the holdout's interval, and a record that falls out of it is flagged for review
on the card and in Follow-ups. The card also says how many runs have looked at this holdout: the more looks, the
higher every new q.

The agent's trials are a family of their own ("agent"), apart from the [event study](learn:event-study)'s: a condition
studied by hand and then found here is counted once in each.

**Claude** (when its key is set) can narrow the space from a goal you type. It receives the goal's text only, never a
price, a bar or a symbol's data, and it can only keep or drop templates of the space.

## Limits

- The space is closed and simple by design: a condition outside the six templates is never found.
- The holdout is fixed per set, side and horizon: it grows with new days, and an old holdout that has judged many
  finalists makes every new q harder.
- A run on the research universe before 2026-12-23 read its prices without the dividends. Its proposals keep the numbers
  they were made with, and what it tried stays counted.
- A set of several symbols typed in cannot be watched as is; the agent refuses it with the event study's text.
- The search runs in a worker process and can take minutes on the research universe.

## Where it comes from

The occurrences, costs and baselines are the [event study](learn:event-study)'s, the bootstrap, StepM (Romano and Wolf,
2005), SPA (Hansen, 2005), Benjamini-Hochberg (1995) and the Deflated Sharpe (Bailey and López de Prado, 2014) the
family tests' of QB3, and the purged folds follow López de Prado's purging and embargo (2018).
