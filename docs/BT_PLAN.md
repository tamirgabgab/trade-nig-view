# Phase BT — Bots that stand up to a test (plan)

- Status: **BT0 and BT1 done** (2026-12-24, ADR [0258](adr/0258-a-fair-yardstick-for-a-model.md)). BT2 to BT6 are proposals: each starts only when the user asks for it.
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
See ADR 0258. In one line each:
- **Interest.** Idle cash earns $(1 + r)^{\Delta t} - 1$ between two closes, $\Delta t$ in years of 365.25 days. The proceeds of a
  short sale are not the account's money and earn nothing.
- **Risk-adjusted numbers** are read on the return above that interest, so a rule that never trades has an excess of exactly
  zero and no Sharpe.
- **The account.** A row's symbols share one capital, in equal parts, against the same symbols held in equal parts. The gate
  reads that account, out of sample and on the holdout.
- **Beats the index:** the account's return a year is above the basket's in both. **Cuts risk:** the Sharpe is above the
  basket's and the deepest fall is at most the run's share of the basket's, in both.
- **After tax:** 25% of each year's realised gains, losses carried forward, against holding, which is taxed once at the end.
