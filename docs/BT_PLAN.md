# Phase BT — Bots that stand up to a test (plan)

- Status: **done and approved by the user (2026-12-26).** **BT0 and BT1 done** (2026-12-24, ADR [0259](adr/0259-a-fair-yardstick-for-a-model.md)); **BT2 and BT3 done**
  (2026-12-25, ADR [0261](adr/0261-one-account-of-many-assets.md) and [0262](adr/0262-a-robustness-check-before-an-account.md)); **BT4 done**
  (2026-12-25, ADRs [0264](adr/0264-a-trend-portfolios-paper-account.md), [0265](adr/0265-a-stop-rule-set-before-the-start.md)
  and [0266](adr/0266-a-bots-stages-and-the-log-of-what-fell.md)). **BT5 done**
  (2026-12-25, ADR [0269](adr/0269-agents-opens-on-what-waits.md)). **BT6 done**
  (2026-12-25, ADR [0271](adr/0271-what-the-phase-review-corrected.md), the review: [BT_REVIEW.md](BT_REVIEW.md)).
- Asked for by the user on 2026-12-24, after a second review of the interface that also ran the leaderboard's walk-forward
  on real data. The goal in the user's words: to earn money, with bots that build strong and reliable rules.
- **Safety, unchanged** (CLAUDE.md §10): paper only. No order, no broker, no credential. Claude never sees a holdout
  (ADR 0043, 0098), so the report of the real-data script leaves the holdout's numbers out.

## What the review measured
The app's own walk-forward, at the default costs, on daily bars from Yahoo: every Position and Long-term family, long only and
long and short, 54 rows with trades; the ten default symbols and 20 diversified ETFs; stopped before each holdout (March 2013
and October 2016). The long rows, with interest on the idle cash:

| Set | Sharpe, rules / holding | Deepest fall, rules / holding | Excess return a year |
|---|---|---|---|
| Default ten, daily | 0.37 / 0.57 | 10% / 57% | 0.5% |
| Default ten, weekly | 0.38 / 0.44 | 60% / 73% | 1.6% |
| 20 ETFs, daily | 0.17 / 0.39 | 15% / 48% | −0.3% |
| 20 ETFs, weekly | 0.60 / 0.52 | 16% / 54% | 2.6% |

- **None of the 54 rows passes today's gate**: above holding on more than half of the symbols, out of sample and on the
  holdout. Position's rules are invested 22% of the time on average, so most of them cannot.
- **No excess return is statistically significant**, by any gate.
- **Idle cash earned nothing in the engine**: about 2.4% a year off Position's results over the period measured.
- **What the rules do is cut the falls.** With a gate of a Sharpe above holding's and at most half of its deepest fall, 5 of
  the 54 rows pass, nearly all of them weekly long rules on the 20 ETFs.
- Day and Swing were not measured: Yahoo has no intraday history that long. BT0's script covers them on the user's machine.

## Rounds

| Round | What | Size |
|---|---|---|
| BT0 | The leaderboard's cut table, and a script that runs the four profiles on the user's real data | small |
| BT1 | A fair yardstick: interest on idle cash, judging the whole account, the result after tax, a declared role for each bot | medium |
| BT2 | A trend portfolio bot: one capital split between assets once a month (today a rule trades one symbol) | large |
| BT3 | A robustness passport for a rule: doubled costs, a bar's delay, shifted parameters and other periods | medium |
| BT4 | A life cycle: idea, tested, paper account, retired; a stop rule set in advance and a log of failures | large |
| BT5 | A home screen for Agents, and the review's other findings about the look | medium |
| BT6 | Close: review, guide, demo | small |

## BT0 and BT1 — the user's answers (2026-12-24)
- **Interest on idle cash:** one fixed rate, from Settings › Calculations (**Risk-free rate**). No series of past rates.
- **Its default:** 2% a year, for every new run: Backtest, Leaderboard and a new paper account. The same rate is what the
  Sharpe is measured above. A saved run and a running account do not change.
- **The role:** one of two, chosen in the Leaderboard's form before Run; every row is judged by it. **Beats the index** or
  **Cuts risk**.
- **Cuts risk:** the deepest fall at most a share of holding's, 50% at first, a field in Settings; and always a Sharpe above
  holding's, after the interest and the costs.
- **Tax:** shown for information, beside the row and beside holding. It does not rank a row and is not in the gate.
- **A paper account on a model that passed as Cuts risk:** opens, with the role beside it everywhere.
- **Symbols:** a ready list of 20 diversified ETFs in the form; the script runs it and the default ten.
- **The board of today:** the script runs on a copy of its own and writes a report. The last run of each profile, the saved
  models and the accounts stay as they are.

Decided while building, and told to the user: the share of holding's fall is read from Settings when a run starts and kept in
the run, so a change of the setting never judges again results already seen.

## What the yardstick is
See ADR 0259. In one line each:
- **Interest.** Idle cash earns $(1 + r)^{\Delta t} - 1$ between two closes, $\Delta t$ in years of 365.25 days. The proceeds of a
  short sale are not the account's money and earn nothing.
- **Risk-adjusted numbers** are read on the return above that interest, so a rule that never trades has an excess of exactly
  zero and no Sharpe.
- **The account.** A row's symbols share one capital, in equal parts, against the same symbols held in equal parts. The gate
  reads that account, out of sample and on the holdout.
- **Beats the index:** the account's return a year is above the basket's in both. **Cuts risk:** the Sharpe is above the
  basket's and the deepest fall is at most the run's share of the basket's, in both.
- **After tax:** 25% of each year's realised gains, losses carried forward, against holding, which is taxed once at the end.

## BT2 and BT3 — the user's answers (2026-12-25)
Asked after a measurement on the 20 diversified ETFs, stopped at October 2016 (the holdout untouched): 810 combinations of one to
four trend times (5 days to 12 months) and five rebalance rhythms.

| Rhythm | Mean Sharpe, four times | Turnover a year |
|---|---|---|
| Every day | 0.42 | 21 times the capital |
| Every week | 0.53 | 9 |
| Every two weeks | 0.69 | 5.5 |
| Every month | 0.59 | 3.2 |
| Every quarter | 0.68 | 1.4 |

Moving the start day alone moves a 21-day rhythm's Sharpe between 0.59 and 0.72, so two weeks, a month and a quarter cannot be told
apart. Choosing again every year gave 0.85, the average of every combination 0.84 and the fixed formula 0.83; the choice jumped from
year to year. (A sketch before the engine, with the real short rate as cash. The engine as built, with cash at 2% and a walk that
begins 19 months earlier: the search 0.53, the average 0.61, fixed 0.65; ADR 0261.)

- **How the times are chosen:** three rows beside each other. **Fixed** (1, 3, 6 and 12 months, monthly), **Search** (chooses how many
  times, which, and the rhythm, again in every window) and **Average** (every combination at once).
- **The search's range:** edited in the form. At first: 5 days to 12 months, one to four together; a week, two weeks, a month or a
  quarter. A day's rhythm can be ticked.
- **Where:** a fifth choice in the Leaderboard, **Portfolio**, with the 20 ETFs and **Cuts risk** at first. The four profiles do not
  change.
- **A paper account on it:** not in this round (BT4).
- **Limits:** none. No cap for an asset and no smallest trade.
- **Passing a passport's test:** at least half of the Sharpe is left (a field in Settings, kept in each passport), and beside it
  whether the model still does what its role asks.
- **A model that failed, or has no passport:** its account opens after a warning that has to be ticked. Nothing is blocked.
- **When the passport runs:** when its button on a row is pressed.

Said and not asked: the bot is judged as BT1 judges a model (holding the same assets in equal parts), and a 60/40 of SPY and IEF
stands beside it for information.

## BT2 — the design
- **Pure engine** (`app/backtest/trend_portfolio.py`), daily bars, one grid: the days on which every symbol that has started trades.
- **Decision**, at the close of the rhythm's last trading day. For each asset with a year of bars: its trend score is the share of
  the times over which it returned more than cash; its base share is $\sigma_i^{-1} / \sum_j \sigma_j^{-1}$ with the deviation of its
  last 63 daily returns; its share is the product. The rest is cash, at BT1's interest.
- **Fills** at the next open, at the commission and the slippage, every difference traded, in fractions of a unit.
- **Average.** Over all the sets of one to $k$ times the mean of the scores is, by symmetry, the mean over the times themselves, so
  the row is every time at once: one equal part of the capital for each rhythm, left alone after the start.
- **The start:** the first close at which half the assets (two at least) have a year of bars. The rows, holding and the scoring
  all start there; an asset that is ready later joins then.
- **The walk:** 5 years in sample, 1 out. The holdout starts where the other boards' does. Each point's run is one pass over the
  history before the holdout; a window's in-sample Sharpe is read on its part of it. Out of sample is one account that follows the
  chosen point and moves to it at the window's first open, so a change of numbers pays its costs.
- **Said on the board:** Fixed counts one try, but its formula and the form's range were set after the 810 combinations above were
  read on the same days, so its Deflated Sharpe is a best case.
- **Deflated Sharpe:** each row by what was tried to get it: the search by every point in every window, the other two by the lists they
  were run on. The top row alone is run on the holdout, as on the other boards.
- **Job:** the boards' background runner, one at a time. Its last run is a document beside theirs; no schema change.

## BT3 — the design
One passport for a row of any board, on its account out of sample, never on the holdout: the same choices traded again.

| Test | What changes | What is read |
|---|---|---|
| Double costs | Every cost twice | The Sharpe |
| A bar late | Every order one bar later | The Sharpe |
| Shifted numbers | Each tuned number by −50% to +50%, one at a time | The middle Sharpe, and the worst |
| Another start | Three later starts, spread over a window (a rule) or a rebalance period (the portfolio) | The middle Sharpe, and the worst |
| Without its best part | The record in four equal parts, the best one taken out | The Sharpe of the rest |
| Shuffled prices | 50 copies, days shuffled in blocks of 21, together for all the symbols | The share of copies it beats, 95% needed |

- The first five pass when at least the set share of the Sharpe is left. The sixth is a test against chance.
- A test that cannot run says why and is not counted: Day and Swing have no shuffled copies (the copies are daily), nor have
  symbols that trade on different days.
- The days are shuffled from the first one traded; those before it, which the first decisions read, stay as they were. The
  numbers are not chosen again on a copy.
- Which shifted number did better is not shown, so nothing can be chosen by it and the trials do not grow.
- It is kept in the row, and in the models saved from it.

## BT4 — the user's answers (2026-12-25)
- **An account on which rows of the Portfolio board:** every row (Fixed, Average, Search), several accounts at once, to compare
  them live. A row whose robustness check failed or was not run shows the warning that must be ticked, as in BT3.
- **What the stop rule checks:** the account is below its expected band, checked every day, only from 60 trading days on.
- **What happens when it fires:** the account is paused: exits and sales go on, nothing is bought (a trend portfolio's
  rebalances only sell); a notification; the user resumes it or retires it.
- **Mandatory?** On by default in a new account and turned off only before it opens. A running account has a button that adds
  the rule from that day, dated in its journal. Once set it is not removed.
- **The failure log:** every rule that fell, one line a rule, side and role: at which stage it fell, why, when, and how many
  times it was tried. A repeated run updates the line; a rule that fell before says so on its board's row.
- **A reason in the user's words:** required, when an account is retired and when a rule or a proposal is dismissed.
- **The research agent's path:** a separate button, **Test as a strategy**, beside Approve and Dismiss: it adds the proposal to
  the Position leaderboard. The alert only, the test only or both; an approved proposal too. It is marked that the agent
  already saw the same period.
- **Conditions on weekdays and months:** they stay on in the research agent; nothing changes.

## What the stop rule's 60 days are worth
The band was checked daily, as the app does, on block-bootstrapped copies of the out-of-sample records (2026-12-25; no
holdout). The share of accounts stopped:

| Record | Checked from | Healthy, year 1 | Healthy, 5 years | No edge, 5 years | Loses 5% a year, year 1 |
|---|---|---|---|---|---|
| Trend portfolio, Fixed | day 1 | 12.7% | 13.9% | | |
| Trend portfolio, Fixed | day 60 | 3.1% | 4.6% | 27.8% | 43.6% |
| Position, two families | day 1 | 11 to 14% | | | |
| Position, two families | day 60 | 3 to 5% | | | 18 to 25% |

- Checked from the first day, one healthy account in eight is stopped in its first year; from 60 days, one in twenty to thirty.
- **The rule catches a bot that loses, not one that merely has no edge**: at most 29% of those are stopped in five years.

## BT4 — the design
- **The account** is one of the live accounts (AG2): the same journal, shekels, band and controls. Its definition holds a
  `trend` block in place of strategies: the way, the symbols that loaded, what it trades (`lines`: one choice, or the average's
  one a rhythm), the last day its row read, and the key of its record. All of it is frozen and hashed when it opens; a new
  Run of the board changes nothing in it.
- **Its run** is `trend_portfolio.follow` from its first session, on the bars closed by the cursor. The decision days come from
  the exchange's calendar, so the last trading day of a month is known at its own close. The first decision is at the last
  close before the first session, so the first purchases are listed before that session opens.
- **The journal** has an `order` row (action `buy` or `sell`) for each asset at each decision and a `fill` row at the next open,
  with the asset's share of the account before and after. A dividend rescales past prices and units but not the shares, so
  two rows are the same decision when their shares agree to 0.05 points.
- **What does not apply to it:** the reconciliation (it trades on final daily bars; what the data changed later is in the run
  rows), the trades and the forecast's calibration of the Evaluation tab, and the risk limits (the user's BT2 answer: none).
- **The band** of a trend account is drawn from its row's own account walked again when it opens: out of sample, and the
  holdout only when the board already read it.
- **The stop rule** is decided by the service, on final bars, after each session: below the band, from 60 sessions, on an account
  that is live. It writes one `pause` row (`reason` `below_band`), so the status, Resume and the notes are the existing ones. After
  Resume it fires again only once the record has been back inside its band. The rule itself is part of the definition, or a
  dated `rule` row for an account that was already running.
- **The existing "below its band" note** waits for 60 sessions too, and so does the state the Evaluation tab shows.
- **The failure log** keeps what a Run erases: each row's tries, and the stage, the reason and the day of its last fall, in one
  document beside the boards (no new table). Retired accounts and dismissed proposals are read from their own journals and
  records. A rule that later passes keeps its line, marked with the day it passed.
- **The life cycle** is read, not stored: an idea waits for a test, a tested rule waits for its holdout, its save, its
  robustness check or an account, a paper account shows its sessions and its rule, and a retired one its reason.
- **Test as a strategy** makes a family with one number, the bars held (the proposal's horizon, moved by half to one and a
  half), on the side the proposal is for, with the proposal's condition as its entry. Its row, and a model saved from it, say
  that the agent already saw these days and how many rules it tried there.

## BT5 — the user's answers (2026-12-25)
- **Home and Stages:** one tab, **Home**, the first of Agents. It takes Stages in: what waits for the user, then the accounts, then
  every rule by its stage, then the failure log. An old link to Stages opens Home.
- **What waits for the user:** four kinds. An account that was stopped (by its stop rule or its kill switch), an account that buys or
  sells at the next open, a proposal of the research agent with no decision yet, and a rule ready for its next stage.
- **An account on Home:** a row of a table with a small curve: its worth, its profit, holding beside it, its state against the
  expected band and how many sessions are left to 60.
- **The research agent** moves from Sectors to Agents, and leaves Sectors. Old links, Today and Ctrl+K lead to its new place.
- **A recommendation's ticket:** the important numbers of its evidence go up beside the expected value (Deflated Sharpe, the record's
  length against the needed one, the holdout). Numbers only: no verdict in words.
- **Empty tables** (Ranking, the Meta-label filter): one line that says what is missing. A table tested in part shows its tested rows
  and one line on the rest.
- **The failure log:** folded, its heading says how many rules fell and when the last one did.
- **The tab Agents opens on:** Home, for the user too. A stored Recommendations or Stages becomes Home once; another stored choice
  stays, and Settings can always change it.

Said and not asked: round numbers on the drawdown's axis and the scale's reason in a tooltip; space between **Start a portfolio** and
the account's title; no number, rule of trading or judgement changes.

## BT6 — the user's answers (2026-12-25)
- **Measure again on real data:** yes, here, on daily bars from Yahoo (Portfolio, Position and Long-term, with the robustness
  checks), before and after, with no number of the holdout. Day and Swing stay for the user's machine.
- **Teaching:** the glossary only, a short entry for each new term. No new learn page.
- **Additions:** none. The review, its fixes, the guide and the demo.
- **The demo:** one route of at most five steps, in the order a bot lives. What an automatic check already covers moves to the
  demo archive.

After the review, on what changes a number or a rule:
- **Capital waiting in cash on the profile boards** (a symbol joins with its first out-of-sample window, in the account and in
  holding alike): the calculation stays. The board and the guide say from which day half of the symbols are in.
- **An asset of a trend portfolio's account that stops trading:** ten days after its last bar (the board's own limit) it is
  sold at its last price, and the account goes on with the others.
- **Five small inaccuracies:** all fixed. A half day counts as a session of its own in a paper account's record; an account
  on a saved model takes its run's interest and costs (one already running keeps its own); the return a year after tax spans
  the same years as the CAGR; no window of Search reads a later window's times; on Long-term the shuffled copies cover the
  row's own days.
- **A buy decided at the close that sets off the stop rule** still fills at the next open, as after the user's own Pause. The
  words say so; the rule stays.
