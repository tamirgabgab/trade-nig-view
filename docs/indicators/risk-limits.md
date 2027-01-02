# Risk limits and the kill switch

A paper account does not simply take every entry its model signals. Five limits sit between the signal and the
money, and one of them stops the account for good. This page gives the exact rule of each, the order they apply in,
and why an account's result can differ from the model's backtest because of them.

## What it answers

*"A recommendation says buy, but the account bought less, or nothing. Which limit cut it, and when does the account
stop trading altogether?"*

The model decides what to trade. The limits decide how much money an entry may get and whether the account may
enter at all. They act on **new entries only**: a position already held is never cut, and an exit is never blocked.
Every cut is counted and written in the journal. Nothing is cut silently.

The same rules size the **Capital split** under a profile's recommendations ("how would 100,000 split over these
five recommendations?") and gate a live account's entries. The first is a plan, the second is what happens.

## Formula

### The weights

An entry asks for a share $w$ of the equity. With $N$ the number of symbols the account (or the five recommendations)
trades:

$$
w_{\text{equal}} = \frac{1}{N}, \qquad
w_i^{\text{parity}} = \frac{\tau}{N\,\sigma_i}, \qquad
w_{\text{fixed}} = \frac{W_m}{100\,n_m}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $N$ | the number of symbols: 5 for the recommendations, the number of sleeves (symbols of every model) in an account | 5 for the recommendations |
| $\tau$ | the target volatility of **Risk parity** (**Target volatility %**) | 10 % a year at first |
| $\sigma_i$ | the volatility forecast a year of symbol $i$ at the close before the entry (a HAR forecast); none yet: no allocation | 10 % to 60 % a year |
| $W_m$ | **Fixed**: the weight of model $m$, in % of the equity; the weights add up to 100 % at most | 0 to 100 |
| $n_m$ | the number of symbols of model $m$, which share its weight equally | 1 or more |

### The three gates of an entry, in order

For the entries of one bar, in the order of the models, then of the symbols, with $E$ the equity at the last close
and $A_j$ the dollars entry $j$ asks:

$$
\begin{aligned}
&1.\ \text{positions:}\quad \text{a new symbol is blocked when } m \text{ symbols are already held} \\
&2.\ \text{per symbol:}\quad A_j \le \frac{p}{100}\,E - H_j \quad (\text{else trimmed to the room}) \\
&3.\ \text{exposure:}\quad \sum_j A_j \le \text{cash} - \Bigl(1 - \frac{x}{100}\Bigr) E \quad (\text{else all scaled by the same factor})
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m$ | **Positions**, the most symbols held at once | 8 to 12 by default |
| $p$ | **Per symbol %**, the most of the equity in one symbol | 25 % (Long-term 30 %) |
| $x$ | **Exposure %**, the most of the equity in the market; 100 is no leverage | 100 % |
| $E$ | the account's equity at the last close, in dollars | USD |
| $H_j$ | the dollars already in entry $j$'s symbol, at their marks (and the earlier entries of the bar) | USD |
| $A_j$ | the dollars entry $j$ asks, $w\,E$ | USD |
| $\text{cash}$ | the cash the account holds | USD |

With **Exposure** off, the cash goes to the first entry to ask, as with no limits at all.

### The daily loss stop

With $E_t$ the equity at a close and $E_{\text{day}}$ the equity at the last close before the session opened, the account
is stopped for the rest of the session at the first close where

$$
\frac{E_t}{E_{\text{day}}} - 1 \le -\frac{L}{100}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E_t$ | the account's equity at a close of the session | USD |
| $E_{\text{day}}$ | the equity at the last close before the session's open | USD |
| $L$ | **Daily loss %** | 2 % (Day), 3 % (Swing), off for Position and Long-term |

### The kill switch

The drawdown of the account's equity in dollars, from its peak (the starting capital counts as a peak):

$$
d_t = \frac{E_t}{\max(C,\ E_0,\ \dots,\ E_t)} - 1, \qquad \text{kill at the first close with } d_t \le -\frac{K}{100}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$ | the starting capital, in dollars | USD |
| $E_0, \dots, E_t$ | the equity at each close so far | USD |
| $d_t$ | the fall from the peak; 0 or below | ratio, 0 to −0.25 |
| $K$ | **Kill switch %** | 10, 15, 20, 25 % by profile |

### The defaults

A new account starts with its profile's limits. Each can be turned off in the start panel.

| Profile | Exposure | Per symbol | Positions | Daily loss | Kill switch |
|---|---|---|---|---|---|
| Day | 100 % | 25 % | 8 | 2 % | 10 % |
| Swing | 100 % | 25 % | 10 | 3 % | 15 % |
| Position | 100 % | 25 % | 12 | off | 20 % |
| Long-term | 100 % | 30 % | 12 | off | 25 % |

## Worked example

### Capital split

A Swing model's recommendations with 100,000 dollars. Four of its five recommendations leave a position (A, B, C, D);
the fifth has nothing to do. The limits are Swing's: exposure 100 %, 25 % a symbol, 10 positions.

**Equal.** A fifth each, $w = 1/5 = 20\,\%$: 20,000 dollars each, 80,000 in all, **cash left 20,000**. No limit cuts.

**Risk parity** with $\tau = 10\,\%$, so $w_i = 0.10 / (5\,\sigma_i)$:

| Symbol | $\sigma$ a year | Weight asked | Amount asked | Amount given | Cut by |
|---|---|---|---|---|---|
| A (a bond fund) | 6 % | 33.3 % | 33,333 | 25,000 | per-symbol limit |
| B | 12 % | 16.7 % | 16,667 | 16,667 | |
| C | 20 % | 10.0 % | 10,000 | 10,000 | |
| D | 40 % | 5.0 % | 5,000 | 5,000 | |

**Cash left 43,333** of 100,000. A calm symbol gets more than a wild one, until the per-symbol limit cuts it. The
divisor stays 5 even though four recommendations hold: the fifth's share is cash.

**The exposure limit.** If all five recommendations had $\sigma = 5\,\%$, each would ask 40,000. The per-symbol limit
trims each to 25,000 (125,000 in all). The exposure room is 100,000, so each is scaled by
$100{,}000 / 125{,}000 = 0.8$ to 20,000. The **Cut by** column says "per-symbol limit, exposure limit": both cut it,
in that order, and the amount is after both.

### An account's entries

**Positions.** A Day account (limit 8) holds 7 symbols and has 30,000 dollars in cash. On one bar three new symbols
ask 10,000 each, in the order A, B, C. A is the 8th position and is admitted; B and C are **blocked** ("positions"),
although the cash would have covered them.

**Per symbol.** The account has equity 100,000 and holds 20,000 of symbol A. A new entry in A asks 15,000. The room is
$0.25 \cdot 100{,}000 - 20{,}000 = 5{,}000$, so the entry is **trimmed** to 5,000.

**Exposure.** Equity 100,000, cash 30,000, two entries of 20,000. With exposure 100 %, the room is 30,000 and each
is scaled to 15,000. With exposure 80 %, the room is $30{,}000 - 0.2 \cdot 100{,}000 = 10{,}000$, and each gets 5,000.

**Daily loss.** A Swing account's equity at the last close before the session was 100,000. At the 11:00 close it is
96,800: $96{,}800 / 100{,}000 - 1 = -3.2\,\%$, which is below $-3\,\%$. The stop trips. Every entry whose bar opens
at or after that close, in the same session, is **blocked** ("daily loss") and written as a `block` row; the exits go on. The next session
starts fresh. A stop is written once a session.

**Kill switch.** A Swing account starts with 100,000, rises to a peak of 112,000 and falls. The kill level is
$0.85 \cdot 112{,}000 = 95{,}200$. At a close of 95,000 the fall is $95{,}000 / 112{,}000 - 1 = -15.18\,\%$: the
switch trips. A `kill` row is written with that drawdown, each sleeve exits at its next open, and the account is
**Stopped**. An account that never rose above its capital is killed at 85,000.

## How to read it

- **The Risk card** shows, for an account, each measure against its limit: the exposure, the largest symbol, the
  positions, today's change, the fall from the peak, and how many entries were blocked or trimmed, by limit.
- **A `block` row** in the journal names the limit and the dollars asked and given. A given of 0 is "blocked"; a
  given above 0 is "trimmed". A daily loss `stop` row shows the day's change.
- **Cut by** on the **Capital split** is the same idea for a plan: every limit that cut a recommendation's share. An
  account's `block` row and the Risk card's counts name the first one only.
- **The kill switch is for good.** After it the account enters nothing and holds nothing. It cannot be paused or
  resumed. **Reset** retires it (it stays in the history) and starts a new account; **Retire** ends it.
- **Notes.** A daily loss stop and the kill switch each make a note, shown as a message and, with the page hidden,
  as a browser notification.
- **It looks at final bars.** A provisional bar may be revised, and a kill cannot be undone, so only a close of final
  bars can trip it. A Day account that fell on a provisional bar is killed by the first run on the final one.
- **Dollars, not shekels.** The switch measures the trading alone, in dollars: the dollar's move against the shekel
  does not trip it ([Profit and loss in shekels](learn:guide-agents#profit-and-loss-in-shekels)).

### A profile's limits and a portfolio's

A **portfolio** runs models of several profiles on one account. Its limits start at the strictest of the profiles':
each limit's smallest value, and a limit is off only where it is off for all. A Day and a Long-term model give
exposure 100 %, per symbol 25 %, positions 8, daily loss 2 % and kill switch 10 %: the daily loss stop of the Day
profile applies to the Long-term model's entries too. The portfolio also takes the costliest profile's costs and the
quickest profile's clock. All of it can be edited in the
[start panel](learn:guide-agents#starting-a-portfolio). A paper agent takes the weights and limits the same way.

### Why a limit can change a result

A model's backtest has no limits: every signal gets its full share. An account with limits takes smaller entries,
skips some, and may stop for good. Its equity then differs from the backtest of the same model, and that is not a
data difference. Reconciliation runs the account again with the same limits, so a cut is in both sides and is
not shown as a difference. To see the effect, look at the Risk card and the `block` rows.

## Where it comes from

**Why the divisor is $N$.** Suppose each of $N$ symbols is held with weight $\tau / (N\,\sigma_i)$. If all moved
together (correlation 1), the portfolio's volatility would be $\sum_i w_i \sigma_i = \sum_i \tau / N = \tau$. Real
symbols are not perfectly correlated, so the portfolio's volatility is lower than $\tau$: the rule is conservative.
The weights add up to $(\tau/N)\sum_i 1/\sigma_i$, which can be above or below 1; the limits and the cash cap it at no
leverage.

**The room, and the pro rata factor.** With cash $S$, equity $E$ and exposure $x$, the account keeps $(1 - x/100)\,E$
out of the market, so the entries may use $R = S - (1 - x/100)\,E$. If the entries ask $T = \sum_j A_j$ in all and
$T > R$, each is scaled by $f = R/T$ (0 when $R \le 0$), so that the entries together use exactly $R$. The example
above: $R = 100{,}000$, $T = 125{,}000$, $f = 0.8$. With exposure off, the entries take the cash in order, each
$\min(A_j, \text{cash left})$, as before the limits existed.

**The order of the three gates** is the order of `portfolio.admit` and of the user's answers 67 and 68 (ADR 0094):
the positions in the order of the models, then of the symbols; the per-symbol room; then the exposure. Before them,
a daily loss stop that is on has already blocked the bar's entries.

**The peak includes the capital.** The drawdown divides by $\max(C, E_0, \dots, E_t)$, so the peak is never below the
starting capital: an account that falls from its start is killed at $(1 - K/100)\,C$.

## Limits

- **Entries only.** A held position that grows past the per-symbol limit is not cut, and exposure may drift above its
  limit as positions gain. Exits are never blocked.
- **No cash is not a limit.** An entry with no cash left is skipped and counted, as without limits: it has no `block`
  row.
- **The limits measure dollars given to a sleeve**, at their marks, not what a position's units are worth now.
- **The daily loss stop follows the equity at each close**, so an intraday loss between closes is seen at the next
  close. A Day or Swing account decides on provisional bars too, so a stop can be tripped by a bar that is revised
  later.
- **A kill ends the account.** There is no way back but a new account, and the new one starts flat with no memory of
  the old one's peak.
- **The Capital split is a plan.** It does not look at the positions you hold elsewhere, and it uses the
  profile's default limits, not an account's edited ones.
- **Weights are not a forecast.** Risk parity assumes the volatility forecast is right; a forecast a year is
  uncertain ([Realized volatility](learn:realized-volatility)).
- This page is research, not advice. See [Position sizing](learn:position-sizing) for the size of one entry, and
  [Backtest vs live](learn:backtest-vs-live) for the other reasons an account's result differs from a backtest.
