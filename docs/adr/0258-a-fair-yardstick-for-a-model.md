# ADR 0258 — A fair yardstick for a model: idle cash earns, one account is judged, by a role chosen first

- Status: Accepted (2026-12-24)
- Rounds: BT0 and BT1 (`docs/BT_PLAN.md`). Amends ADR [0050](0050-leaderboard-final-models.md) (what a leaderboard's row must
  do), [0131](0131-calculation-and-backtest-defaults.md) (the risk-free rate's default) and [0238](0238-after-each-sale-and-what-it-costs.md)
  (a fund's fee may have its own date). No `app.db` migration (runs, models and accounts are documents), the settings
  document's version 5, no new route, no new dependency.

## Context
The review before the phase ran the app's own walk-forward on real daily bars: none of 54 rows passed the gate, "beats
buy-and-hold on more than half of the symbols". Three things in the yardstick, not in the rules, stood in the way:

- **Idle cash earned nothing.** A rule in the market 22% of the time left 78% of its capital at 0% a year, and was then
  compared with holding, which has no idle cash.
- **A model was judged symbol by symbol, and lives as one account.** What holding several symbols at once does to a fall
  was not measured anywhere.
- **One question was asked of every rule.** Most of them cut the falls and give up return for it. Asked only whether they
  beat holding, they all fail, and what they do well was not said.

## Decision
**Idle cash earns one fixed rate** (`backtest/cash.py`), Settings › Calculations' **Risk-free rate**, 2% a year at first.
Between two closes $\Delta t$ years apart it grows by $(1+r)^{\Delta t} - 1$. The same rate is the hurdle: every risk-adjusted
number (Sharpe, Sortino, the Deflated and the rolling Sharpe, the choice of a point in a window) reads the return above
it. A rule that never trades has an excess of exactly 0 and no Sharpe, so the interest alone can never rank a row.

- *Who earns:* the engine's cash, what buying and holding did not spend, the shared account of a portfolio, a paper
  account and a paper agent. The proceeds of a short sale are not the account's money and earn nothing. A trade's own profit holds no
  interest.
- *With the interest off* (Settings › Calculations' **Idle cash earns this rate**) a leaderboard run and a paper account
  take no rate at all, so the choice of a point, the ranking and holding's numbers all read the same hurdle, 0.
- *Who does not change:* a run, a model and an account that exist. `Calc.cash_interest` is false on the wire and in the
  hash when it is missing, which is what they all were; a paper account freezes the rate it started with.
- *One fixed rate, not the rate of each year:* the user's choice. It is one number that can be read and changed, and a
  test's result does not depend on a series that would have to be fetched. It is wrong in each single year.
- *The settings of before:* a stored rate of 0 was the default nobody chose, so version 5 of the document moves it to
  2; a rate that was typed stays, and a 0 typed from now on stays too.

**One account is judged** (`backtest/account.py`): the row's symbols in equal parts of one capital, beside the same symbols
bought and held with it, at the same costs and with the same interest. The rank does not move: it is still the median
Deflated Sharpe.

**By a role chosen before the run**, the same for every row, kept in the run's config:

- **Beats the index:** the account returns more a year than holding.
- **Cuts risk:** its Sharpe is above holding's **and** its deepest fall is at most a share of holding's, 50% at first
  (Settings › Calculations). The Sharpe is there because half the fall alone is what half the money in the market gives.

A model passes when it does so out of sample **and** on the holdout. One that passed as "cuts risk" may start a paper
account like any other, and says beside its name, wherever it stands, that it is not expected to beat holding. The share is
read from Settings when the run starts: changing it later judges the next run, never results that were already seen.

**The tax is shown and judges nothing:** 25% of each calendar year's gains and interest, a loss carried forward, paid from the
account; holding pays once, at the end. A partial exit is counted in the year its position closed. It never reads the ledger.

**The script** (`scripts/bt_real_run.py`) runs the four profiles on the user's bars, on the default symbols and on 20
diversified ETFs, on a board of its own that is deleted at the end. It counts its trials, as any run does. Its report has no
number of the holdout, because the user pastes it into a session with Claude (ADR 0043, 0098).

## Consequences
- A run on the old yardstick and one on the new are not comparable. The old ones keep their **Beat** column and their
  names; the results of a new run say what the cash earned.
- **A second run of a board on the same symbols looks at the same holdout again.** The first look was by the old gate and
  chose nothing that is kept, but the holdout is not as fresh as it was. The Deflated Sharpe counts the tries of the walk,
  not looks at the holdout. The forward paper account is what is still unseen.
- The default list of funds grew by EFA, EEM, DBC and VNQ in the universe. Their history is downloaded by the backfill;
  EFA's and DBC's fees are "not known", since their sources disagree.
- The rate is one for all years: where real rates were near zero it gives idle cash more than it earned, and where they were
  high, less. A rule that is mostly out of the market is moved the most by that, which is why **Cuts risk** asks for a better
  Sharpe above the same rate.
