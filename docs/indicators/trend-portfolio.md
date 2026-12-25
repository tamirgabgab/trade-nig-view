# A trend portfolio, and is a model robust?

One paper account that holds many assets at once: more of the ones that rise and of the calm ones, and cash for the
rest. The Leaderboard's **Portfolio** runs it three ways beside each other. The second half of this page is the
**robustness check** that any row of the Leaderboard can take: six ways to break a result before it is believed.

## What it answers

*"If I spread one amount over stocks, bonds, gold and commodities, and leave each asset while it falls, do I get a
better return for the risk than by holding all of them? And if a table says yes, how easily does that answer break?"*

A rule of the other boards trades each symbol by itself. Here the assets share one account, so what one of them loses
another may cover, and the cash of the ones that fall waits at interest.

## Formula

### The trend score

At the close of the last trading day of each period (a week, a month: the **rhythm**), each asset gets the share of
its trend times over which it returned more than cash:

$$
s_i = \frac{1}{|L|}\sum_{\ell \in L}\mathbf 1\!\left[\frac{C_{i,t}}{C_{i,t-\ell}} > \frac{G_t}{G_{t-\ell}}\right]
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $s_i$ | the trend score of asset $i$ | 0 to 1; with four times: 0, 0.25, 0.5, 0.75 or 1 |
| $L$ | the trend times | trading days; 21, 63, 126 and 252 are 1, 3, 6 and 12 months |
| $C_{i,t}$ | the asset's adjusted close on day $t$ | its currency |
| $G_t$ | what one unit of idle cash has grown to by day $t$ | 1 and above; always 1 without interest |

### The shares

A calm asset gets more of the account than a wild one, then the score scales it:

$$
b_i = \frac{1/\sigma_i}{\sum_j 1/\sigma_j}, \qquad w_i = b_i\,s_i, \qquad \text{cash} = 1 - \sum_i w_i
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\sigma_i$ | the deviation of the asset's last 63 daily returns | 0.3 % to 3 % a day |
| $b_i$ | its share before the trend; they add up to 1 | 0 to 1 |
| $w_i$ | its share of the account | 0 to $b_i$ |

An asset needs a year of daily bars behind it (more when a trend time is longer) before it is held. There is no cap on
an asset and no smallest trade.

### The orders

They fill at the next session's open, each side paying the commission and the slippage. The account's worth after them,
$V'$, solves

$$
V' = V - \beta\sum_i\bigl(w_i V' - u_i O_i\bigr)^+ - \varsigma\sum_i\bigl(u_i O_i - w_i V'\bigr)^+
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V$ | the account's worth at the opens, before the orders | USD |
| $u_i$, $O_i$ | the units held of asset $i$ and its open | units (fractions), USD |
| $\beta$, $\varsigma$ | what buying and what selling cost, a dollar traded | 0.06 % each at the default 0.05 % commission and 1 bps |
| $(x)^+$ | $x$ when it is above 0, else 0 | |

### The three ways

- **Fixed:** 1, 3, 6 and 12 months, every month. Nothing is chosen by the data of the run.
- **Search:** in each window, the times (how many and which) and the rhythm whose Sharpe was the best in the years
  before it, traded in the year after it. When the choice changes, the account moves to it and pays for the move.
- **Average:** every choice at once. Over all the sets of one to $k$ times the average score is the average over the
  times themselves, so it is one part of the account for each rhythm, with every time in it. No choice, so no lucky one.

### The robustness check

The row's account is traded again with one thing changed. With $S$ its Sharpe and $S'$ the changed one's:

$$
\text{kept} = \frac{S'}{S}, \qquad \text{passed} \iff \operatorname{median}(\text{kept}) \ge \frac{k}{100}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S$, $S'$ | the account's Sharpe out of sample, before the holdout: as it is, and with the change | a year; above 0 |
| $k$ | the share that must be left (**Robustness check: Sharpe left** in Settings › Calculations) | 50 at first |

| Test | What changes | Runs |
|---|---|---|
| Costs doubled | every commission and slippage is twice as large | 1 |
| A bar late | every order goes out one bar later | 1 |
| Its numbers moved | each number the row chose, 10, 25 and 50 % down and up, one at a time | 6 a number |
| A later start | every trading day of the rhythm a quarter, a half and three quarters of a period later (none to move when it trades every day). On the other boards, the windows start that much later and choose their numbers again | 3 |
| Without its best part | the days are split into four equal parts and the one that made the most is taken out | 1 |
| Against shuffled prices | the days come in another order, in blocks of 21, the same order for every symbol | 50 |

The last test reads chance, not the share left: a shuffled history has the same days without the long trends, so the
row passes when its Sharpe is above at least 95 % of the copies' (a tie counts half).

## Defaults

| Choice | At first |
|---|---|
| Symbols | the 20 **Diversified ETFs** |
| What the models are for | **Cuts risk** |
| Trend times to choose from | 5, 10, 21, 42, 63, 126, 189 and 252 days, one to four together |
| Rhythms | a week, two weeks, a month, a quarter (a day can be ticked) |
| Costs | 0.05 % commission, 1 bps slippage |
| Windows | 5 years in sample, 1 year out of sample |

## Worked example

Three assets at a month's end, four trend times, 100,000 dollars in cash:

| Asset | $\sigma$ a day | Times above cash | $s$ | $b$ | $w$ |
|---|---|---|---|---|---|
| A | 1 % | 4 of 4 | 1 | 25 % | 25 % |
| B | 0.5 % | 2 of 4 | 0.5 | 50 % | 25 % |
| C | 1 % | 0 of 4 | 0 | 25 % | 0 % |

The inverse deviations are 100, 200 and 100, so the shares before the trend are 25 %, 50 % and 25 %. Half of the
account stays in cash: C's whole share, and half of B's.

The next open buys A and B. With $\beta = 0.0006$ the worth after the orders is $V' = 100{,}000 / (1 + 0.5\,\beta) =
99{,}970.01$: 24,992.50 dollars of each, and 29.99 dollars of costs.

A row with a Sharpe of 0.65 whose Sharpe is 0.62 at doubled costs keeps 0.62 / 0.65 = 95 % of it: passed. One that
falls to 0.20 when it acts a bar late keeps 31 %: not passed, and what it earned came from being exactly on time.

## How to read it

- **Read Fixed and Average first.** They choose nothing, so there is little to doubt. When **Search** is far below them,
  the "best" times of the past did not stay the best, which is the usual result.
- **The Deflated Sharpe** (DSR) charges **Search** with every choice in every window. **Fixed** counts as one try, but
  its times are the ones studies of the last decades found, and the range on the form was set after a look at the same
  years of the 20 ETFs: read its DSR as a best case.
- **It gives up return in good years.** A portfolio that leaves what falls holds less when everything rises. Judge it by
  its fall and its Sharpe beside holding, which is what **Cuts risk** does.
- **A robustness check only lowers trust.** Six passes do not prove a rule; one fail says where it is fragile. Costs or a
  bar late: it lives on trading fast and cheap. Its numbers: only one setting works. Without its best part: one lucky
  period. Shuffled prices: the order of the days, which is all a trend rule reads, did not matter.
- **A few percent above 100 % is normal:** a change can help by luck as well as hurt.

## Limits

- The 20 funds exist today. The ones that closed are not on the list, so the past looks a little better than it was.
- The newer funds join when they have a year of bars; the early years hold fewer assets.
- The account buys fractions of a unit, and trades at the open's price whatever the size.
- Tax is shown for information and judges nothing. Rebalancing realises gains earlier than holding does.
- The check moves the row's numbers one at a time, not together, and does not choose again on the shuffled copies.
- Shuffled prices need daily or longer bars and symbols that trade on the same days. Where they cannot run, the test says
  why and is not counted.
- An estimate for study, not advice. To see it on days that have not happened yet, open [a paper
  account](learn:guide-agents#a-trend-portfolio) on a row.

## Where it comes from

- Holding an asset by the sign of its own past return is **time series momentum**: Moskowitz, Ooi and Pedersen, *Time
  Series Momentum*, Journal of Financial Economics 2012, on 58 futures; the simple monthly form for a few funds is
  Faber, *A Quantitative Approach to Tactical Asset Allocation*, Journal of Wealth Management 2007.
- Shares by the inverse of the deviation are the simplest risk parity ([Portfolio
  optimization](learn:portfolio-optimization)).
- The Deflated Sharpe and why tries must be counted: [Backtesting honestly](learn:backtesting-honestly).
- The screens: [the Portfolio board](learn:guide-strategies#the-portfolio-board) and [the robustness
  check](learn:guide-strategies#the-robustness-check).
