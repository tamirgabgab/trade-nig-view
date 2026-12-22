# The free screener: filters on the last closed daily bar

The **Screener** page (LP9, ADR 0161; the rail's **Open screener**) filters a watchlist or the trading universe with
rows you write over fields that are already computed: price, change, gap, volume, distance from the 52-week high
and low, ATR, the volatility's percentile, the regime, the sector, and any indicator of the registry. It is not the
strategy screener of the Strategy tab (B5), which runs one strategy's own rules: this one has no strategy, only
your rows.

## What it answers

*"Which of my symbols, on yesterday's close, are up more than 2% on a gap, with volume twice its usual and RSI over
70? And which could not be judged, and why?"*

## Formula

Every value is read on each symbol's **last closed daily bar** $t$, from the bars up to it only (a property test
checks that later bars never change it), on **dividend-adjusted** prices, as the backtester reads them. With
$C, O, H, L, V$ the close, open, high, low and volume:

$$
\text{Change \%} = 100\left(\frac{C_t}{C_{t-1}} - 1\right), \qquad \text{Gap \%} = 100\left(\frac{O_t}{C_{t-1}} - 1\right)
$$

$$
\text{Volume ratio} = \frac{V_t}{\tfrac{1}{20}\sum_{k=1}^{20} V_{t-k}}, \qquad \text{ATR \%} = 100\,\frac{\mathrm{ATR}_{14,t}}{C_t}
$$

$$
\text{From 52w high \%} = 100\left(\frac{C_t}{\max_{0 \le k < 252} H_{t-k}} - 1\right), \qquad \text{From 52w low \%} = 100\left(\frac{C_t}{\min_{0 \le k < 252} L_{t-k}} - 1\right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_t$, $O_t$, $H_t$, $L_t$, $V_t$ | the last closed daily bar's close, open, high, low and volume | price, shares |
| $C_{t-1}$ | the close of the bar before | price |
| $\mathrm{ATR}_{14,t}$ | the registry's ATR with its default 14 bars | price |
| $k$ | bars back from $t$ (the volume's mean leaves $t$ itself out; the 252-bar high and low include it) | bars |

The volatility's percentile and the regime are the strategy screener's same series (`hv_percentile`, `regime`); the
sector is the universe's, one of the eleven GICS sectors, Tel Aviv 35 or No sector.

**A row** is a field or an indicator output, an operator (>, <, crosses above, crosses below, =, is one of) and a
number or another field, as in the strategy editor. A row is **undecided** when a value it reads is missing at $t$
(or at $t - 1$ for a cross, or $n$ bars back with **bars ago**). A group joins its rows $r_1, \dots, r_n$ by
three-valued (Kleene) logic, with $\bot$ for undecided:

$$
\text{AND} = \begin{cases} \text{false} & \text{if some } r_i = \text{false} \\ \text{true} & \text{if every } r_i = \text{true} \\ \bot & \text{otherwise} \end{cases}
\qquad
\text{XOR} = \begin{cases} \bot & \text{if some } r_i = \bot \\ \#\{i : r_i = \text{true}\} \bmod 2 = 1 & \text{otherwise} \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_i$ | row $i$ of the group: true, false or undecided | — |
| $\bot$ | undecided: a value the row reads is missing | — |
| $n$ | the group's rows | 1 to a few |

OR is AND's mirror: true if some row is true, false if every row is false, otherwise undecided.

Two gates count or weigh the rows (LK7, ADR 0217): **at least $k$** is $\#\{i : r_i = \text{true}\} \ge k$, and **a
score** is $\sum_{i : r_i = \text{true}} w_i \ge T$. Each is decided once its undecided rows cannot change it: with two
true rows, "at least 2 of 3" passes whatever the third is.

A row below or above a number $a$ may hold **until** another number $b$ (a Schmitt trigger): "< $a$ until > $b$" is true
from the bar that closed under $a$ to the one that closed over $b$. It reads the last bar outside the two numbers, at
most 100 bars back; with none there it is undecided.

A symbol
**passes** when every group is true, **fails** when a group is false, and is otherwise **left out** with the reason of
the first undecided row. A missing value is never read as false.

## Defaults

| Setting | Default | Why |
|---|---|---|
| The bar | the last closed daily bar, never a live price | no lookahead, one day for every row |
| Prices | dividend-adjusted | as the backtester and the indicators read them |
| The source | a watchlist or the trading universe | the research universe is not offered (the user's answer) |
| Volume ratio | the 20 bars before $t$ | today's volume against its usual, not against itself |
| 52-week high and low | 252 bars, $t$ included | about a year of sessions |
| ATR % | ATR 14 | the registry's default |
| Indicators | daily bars, or 1W and 1M closed bars | as [another interval](learn:higher-interval) on the chart |
| Blocked | `intraday_only` indicators and those drawn to the left of their bar (VWAP, Opening range, Order flow, Pivots) | no honest value on a daily bar |
| Stale | a last bar older than the newest one among the run's symbols on the same calendar | one row never mixes days |

## Worked example

A screen of two groups. Group 1 is **AND** of *Price > 20* and *Change % > 2*. Group 2 is **XOR** of *RSI 14 > 70*,
*Volume ÷ 20-day mean > 2* and *Gap % > 1*: an odd number of the three.

A symbol closed at 105 after 100, opened at 101, traded 3,000,000 shares against a mean of 1,500,000 over the 20
bars before, and its RSI 14 is 72. Then Change % $= 100(105/100 - 1) = 5$, Gap % $= 100(101/100 - 1) = 1$ and the
volume ratio is $3{,}000{,}000 / 1{,}500{,}000 = 2$.

- **Group 1:** 105 > 20 and 5 > 2: true.
- **Group 2:** RSI 72 > 70 is true; the ratio 2 > 2 is false (equal is not more); the gap 1 > 1 is false. One true,
  an odd number: true. It **passes**.

The same day, other symbols of the run:

| Symbol | Group 1 | RSI > 70 | Ratio > 2 | Gap > 1 | Group 2 (XOR) | Verdict |
|---|---|---|---|---|---|---|
| A (above) | true | true | false | false | true (1 true) | passes |
| B | true | true | true | true | true (3 true) | passes |
| C | true | true | true | false | false (2 true) | fails, counted |
| D, 10 bars old | true | undecided (RSI 14 needs 15 bars) | undecided (needs 21) | false | undecided | left out: "too young: RSI 14 needs 15 daily bars, it has 10" |
| E, an index without volume | true | false | undecided | false | undecided | left out: "no volume" |
| F, whose last bar is the day before | — | — | — | — | — | left out: "stale" |

C is counted as failed and not listed. D and E are left out with their reasons, not counted as failures: a missing
RSI or volume is no evidence either way. F is left out whatever its rows say, so the table never mixes two days.

## How to read it

- **A result is a list of yesterday's facts,** not a signal: the screen has no costs, no exits and no test of whether
  its rows ever made money. To test a rule, write it as a strategy and backtest it.
- **The Left out list matters.** A screen that leaves out half the universe for "too young" answers for the other
  half only; a long warm-up (an SMA 200, the regime's 252 bars) shrinks it.
- **XOR is parity,** not "exactly one": three rows true pass, two fail. For "exactly one of two", two rows are the
  same thing; for more, write it as groups.
- **"At least" and a score allow a miss.** A screen of five rows that asks for four lists the symbols one row short too;
  the columns say which row it was.
- **Equal is not more:** a value on the threshold fails `>`. Two decimals on the screen can hide a value just below
  it; the CSV file keeps every digit.

## Limits

- **Daily bars only:** no intraday fields and no live price; a symbol's day is its own exchange's.
- **Adjusted prices:** on an ex-dividend day, Change % and Gap % are against the adjusted previous close, so they
  differ a little from the watchlist's change, which is on raw prices.
- **Survivorship:** the trading universe is today's list, so a screen run "as of" a past day is not possible here.
- **The regime and the volatility's percentile need a year of bars** (253 and 274), so a young symbol is left out of
  a row that reads them.
- **Heavy indicators** (the forecast and the like) are allowed and run inside the job; a large universe takes longer,
  with progress and Stop. Stop keeps the symbols reached, marked stopped.
- **A saved screen's last result** is the last whole run of exactly its filters and source; an edited draft run under
  its name is not stored.

Not investment advice.

## Where it comes from

- `app.analysis.screen` (the fields, `judge` and the Kleene join), `app/api/screens.py` (the run, the left out and the
  stale rule, saved screens), `frontend/src/screener/`; the rows are `app.analysis.conditions.Condition`, shared
  with strategies and alerts.
- ADR 0161 (LP9), building on ADR 0048 (B5's strategy screener) and ADR 0160 (another interval);
  `docs/LP_PLAN.md`, "Answers (2026-12-13, before LP9)".
- Kleene, S. C. (1952), *Introduction to Metamathematics*, for the strong three-valued logic.
- The worked example's arithmetic and the join's table are checked by
  `backend/tests/unit/test_lp_learn_examples.py`.
- Where it is on the screen: the guide's [Screener](learn:guide-chart#the-screener).
