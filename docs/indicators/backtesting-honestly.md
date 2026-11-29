# Backtesting honestly

A backtest answers one question: *what would these rules have done, net of costs, if they had been followed on these
bars?* It is easy to get an answer that is too good. This page lists the five ways a backtest flatters a strategy
(lookahead, survivorship, costs, overfitting and luck), what ChartLab does against each, and what it cannot do. The
tools are in the Strategy tab: **Run backtest**, **Research**, **Evaluate** (sweep, walk-forward, luck and skill) and
**Watchlist**.

## What it answers
*"I have a rule that made money on this chart. How much of that would I have kept?"*

Each flaw below inflates the result in its own way, and they add up: a rule that peeks one bar ahead, tested on
symbols that survived, before costs, after trying a hundred variants, can show a smooth curve on pure noise. An honest
backtest takes each away in turn and reports what is left.

## Lookahead
A decision at bar $t$ may use only what was known at the close of $t$: the bars up to $t$, the indicators computed on
them, and a context interval's last *closed* bar (the week that has ended, not the one in progress). The order it
produces fills at the next bar's open:

$$
\text{signal}_t = f(\text{bars}_0, \dots, \text{bars}_t) \quad\Longrightarrow\quad \text{fill at } O_{t+1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\text{signal}_t$ | an entry or an exit decided at bar $t$'s close | true or false |
| $f$ | the strategy's rules (or a Python file's `signals`) | |
| $O_{t+1}$ | the next bar's open, where the order fills (plus slippage and commission) | price |

Every indicator is tested to give the same value at bar $t$ whether later bars exist or not (see
[Lookahead and replay](learn:lookahead-and-replay)); a Python strategy file is run on truncated histories and refused
if its signals change. Calendar rules (the first trading day of the month, a weekday) may fill at the open or the
close of their own bar, because the calendar is known in advance.

Two checks you can do yourself: run a backtest in **Replay** (the results panel shows only what is known at the replay's
bar, and an open trade grows with it), and trade the same bars by hand with **Practice**: what you would have done
without the future is the honest benchmark.

```lab
{"kind": "replay", "symbol": "SPY", "date": "2020-02-19", "indicators": [{"id": "sma", "params": {"length": 50}}],
 "steps": ["Pick a strategy in the Strategy tab and run its backtest on SPY.",
           "Step the replay forward through March 2020 and watch the results panel: only the trades closed so far count.",
           "Start Practice and trade the same weeks by hand, then End practice."],
 "reveal": "A crash looks obvious on the whole chart. Bar by bar, each down day looks like the one that might be the bottom."}
```

## Survivorship
The universe of symbols is today's: companies that were delisted, merged or went bankrupt are not in it. A strategy
tested only on survivors is tested on the winners of a race it did not know the result of. Buying dips works well on
stocks that recovered; on the ones that did not, there is no chart left to test on.

ChartLab cannot correct this with the data it has (no delisted histories). What it does: it compares every result with
**buy-and-hold of the same symbol over the same bars**, which shares the survivor's luck, so a strategy must beat the
survivor, not only make money. Treat a strategy that only beats cash with suspicion.

## Costs
Each fill pays the commission (a % of its value, so much a unit, so much a fill) and slippage (a few basis points, or
a share of the previous bar's range); a short pays its borrow each bar it is held. A round trip costs about

$$
c_{\text{trip}} \approx 2\,(c + s), \qquad r_{\text{net}} \approx r_{\text{gross}} - n\,c_{\text{trip}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c$ | the commission a fill | 0.05 % by default |
| $s$ | the slippage a fill | 0 to 0.2 % |
| $c_{\text{trip}}$ | the cost of one entry and its exit | 0.1 % and up |
| $n$ | trades a year | 2 (Long-term) to 500 (Day) |
| $r_{\text{gross}}$, $r_{\text{net}}$ | the annual return before and after costs | % a year |

The higher the turnover, the more costs matter: 250 round trips a year at 0.1 % each take about 25 % a year. The
research of a backtest (**Research**) reruns it at no cost, at its own costs, twice and four times them, and reports
the **break-even cost**: the cost a fill at which its profit is gone. A thin edge on a busy rule is usually gone well
before four times the default.

```lab
{"kind": "event", "indicator": "rsi", "output": "rsi", "op": "lt", "value": 30, "range": [5, 50], "horizon": 5,
 "scenario": "range"}
```

The event study above has **no costs**: an edge of a few tenths of a percent over five bars is about what one round
trip costs.

## Overfitting
Try enough variants and one of them will look good by chance. The best of $N$ strategies with no skill at all has an
expected Sharpe ratio of about

$$
\mathbb{E}\bigl[\max_N \widehat{SR}\bigr] \approx \sqrt{V}\left((1-\gamma)\,\Phi^{-1}\!\left(1-\tfrac{1}{N}\right)
+ \gamma\,\Phi^{-1}\!\left(1-\tfrac{1}{N e}\right)\right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $N$ | the number of variants tried on the same rules and symbol | 1 to thousands |
| $V$ | how much their Sharpe ratios vary | per bar |
| $\gamma$ | Euler's constant | 0.5772 |
| $\Phi^{-1}$ | the inverse of the standard normal distribution | |

With 100 variants whose annual Sharpe ratios vary by 0.5, the best one is expected near 1.25 with no skill at all.
The **[Deflated Sharpe](glossary:deflated-sharpe)** is the probability that the true Sharpe is above that bar, given
the run's length, skew and fat tails. ChartLab counts **every** configuration tried on the same rules and symbol,
across sessions: every backtest, every variation of a research, every idea, every sweep point and every walk-forward
window's points. Deleting an idea does not delete its trials.

Three more defences, in the **Evaluate** section:

- **A sweep's neighbours**: a good point among good neighbours (a plateau) is more believable than a lone peak.
- **The probability of backtest overfitting** (CSCV): the bars are split into 10 blocks; for every half of them, the
  best point of that half is ranked in the other half. If the in-sample best usually lands below the median out of
  sample, the choice did not carry over.
- **[Walk-forward](glossary:walk-forward)**: choose the numbers on the years before each window, trade the window, and
  stitch the windows. Nothing the choice saw is in the result.

See also [Overfitting and multiple testing](learn:combinations#overfitting-and-multiple-testing).

## Luck
A single history is one draw. **Luck and skill** redraws it 1,000 times: the trades in a new order (with replacement),
and the bar returns in blocks of about a month, and shows the 5 %, median and 95 % of the annual return and the deepest
drawdown, and the share of draws that lost money. The **Probabilistic Sharpe** is the chance the true Sharpe is above
zero. Research also runs the strategy on 50 shuffled copies of the symbol (the days it traded, in another order): a
rule that beats most of them found structure that the shuffle destroys.

On a random walk, about 5 % of strategies with no skill pass a test at the 5 % level, which is what the test promises;
ChartLab's tests check that this holds for its own numbers.

## A routine
1. **Run backtest** on the dates you care about, at realistic costs.
2. **Research**: years, costs, each number moved, the watchlist, regimes, volatility terciles, shuffled copies.
3. **Evaluate**: a walk-forward (the honest number), then a sweep to see how fragile the numbers are, then luck and
   skill.
4. **Watchlist**: does it work on symbols it was not designed on?
5. **Practice** a few periods by hand in replay.

## Pitfalls
- **Reading the in-sample number.** The backtest you tuned on is the most optimistic number you will ever see.
- **Forgetting the trials.** The 50th variant you tried is not your first idea; the Deflated Sharpe remembers.
- **A few trades.** With 15 trades, the [standard error](glossary:standard-error) of the average trade is large; a
  confident conclusion needs dozens.
- **Costs at zero.** The default is 0.05 % a fill; slippage on a busy rule is often more.
- **The past is not a promise.** All of this is research on past data, not advice.

## Exercise
1. In the event study above, move the threshold from 30 to 20 and back, then change the scenario to Random walk: how
   many of the thresholds look like an edge there?
2. Run a sweep of a strategy's main number in **Evaluate**, then a **Luck & skill**: how did the trials count and the
   Deflated Sharpe change?
