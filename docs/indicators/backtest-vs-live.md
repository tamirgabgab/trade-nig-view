# Backtest vs live: why they differ

A live paper account and a backtest run the same model, and still their numbers are not the same. This page lists, by
the names the Reconciliation tab gives them, every reason for a difference, with a small number for each, and says
what can be done about it and what cannot.

## What it answers

*"My paper account bought on a day the backtest did not, or at another price, or not at all. Is something wrong?"*

Usually not. The account decides on the bars as they were at the time. The backtest, and ChartLab's own run of the
account on the final data, use the bars as they are today. Between the two, bars get final, a dividend rescales the
history, a halt is recorded, and the market fills an order at a price the engine only assumed. The
[Reconciliation](learn:guide-agents#reconciliation) tab runs the account again on the final data, compares it with
the [journal](learn:guide-agents#the-journal-and-notifications) decision by decision, and gives each difference
**one reason, or none**. A difference without a reason is shown as **Unexplained**, never guessed.

Three kinds of difference are mixed in a live result. **The data**: **Provisional bar revised**, **Missing bar**,
**Corporate action**, **Trading halt**. **The clock**: **Late decision**, a decision written after the open it was for
(the app was closed, or the provider returned the bar late). **The market**: the slippage, and a limit order the
engine filled where the tape would not have; these are not differences in a decision, so they are measured beside
them, in the tables **Fill realism** and **Limit orders on the tape**.

## Formula

### The same decision

Two decisions (an order or a fill, of the same kind, strategy, symbol, bar and action) are the **same** when their
side, reason, place in the bar, order kind, units, price and limit agree. A number $a$ of the journal and $b$ of the
final run agree when

$$
\lvert a - b \rvert \le 10^{-9}\,\max\bigl(\lvert a \rvert,\ \lvert b \rvert\bigr) + 10^{-12}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a$ | the units, price or limit price of the journal's row | shares, price |
| $b$ | the same field of the final run's row | shares, price |
| $10^{-9}$ | the relative tolerance (`SAME`): rounding, not a real difference | ratio |
| $10^{-12}$ | an absolute floor, for numbers at zero | — |

### A rescaled history: Corporate action

A bar the deciding run read, in the final data, is the same bar times one factor $k$ on all four prices:

$$
k_x = \frac{x_{\text{final}}}{x_{\text{read}}}\ \ (x = O, H, L, C), \qquad
\frac{\max_x k_x}{\min_x k_x} - 1 \le 10^{-6}, \qquad \lvert k_C - 1 \rvert > 10^{-6}
$$

and, when both sides have a price, $P_{\text{final}} = k\,P_{\text{journal}}$ to $10^{-6}$. A new dividend $D$, going
ex after a close $C_{e-1}$, rescales every earlier bar by

$$
k = 1 - \frac{D}{C_{e-1}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_{\text{read}}$, $x_{\text{final}}$ | a price of the bar (open, high, low or close) as the run read it, and in the final data | price |
| $k$ | the rescale factor of the bar; below 1 after a dividend | 0.98 to 1.0 for a dividend of 0 to 2 % |
| $D$ | the dividend per share | price |
| $C_{e-1}$ | the close before the ex-dividend date | price |
| $P_{\text{journal}}$, $P_{\text{final}}$ | the price of the two sides' decision on that bar | price |

### The slippage the market charged

For a fill of the final run at the engine's price $P$, the market's price $Q$ is the SIP quote (the ask for a buy, the
bid for a sale) one second after the bar's open, one second before its close, or the second the tape first reached a
stop. The **shortfall** and the slippage that would have given $Q$ are

$$
\mathrm{IS} = s\,\frac{Q - P}{P}\cdot 10^{4}\ \text{bps}, \qquad
m = a + \mathrm{sf}\,(1 + s\,a), \qquad \mathrm{sf} = \frac{\mathrm{IS}}{10^{4}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $s$ | $+1$ for a buy, $-1$ for a sale | — |
| $P$ | the engine's fill price, $p\,(1 + s\,a)$ for the bar's price $p$ | price |
| $Q$ | the SIP quote at the fill's moment, taken to the bars' adjustment | price |
| $\mathrm{IS}$ | the shortfall; positive when the market was worse than the engine assumed | bps, a few |
| $a$ | the slippage the profile assumes | fraction of price, for example 0.0005 (5 bps) |
| $m$ | the slippage that would have priced the fill at $Q$: $Q = p\,(1 + s\,m)$ | fraction of price |
| $\mathrm{sf}$ | the shortfall as a fraction of price | fraction |

The **proposal** is the mean of $m$ over at least 20 fills at the open, the close or a stop with a quote, never below
0. Nothing applies it: you edit the profile's costs yourself.

## Worked example

### Provisional bar revised

Suppose a Swing account reads an hourly bar as Yahoo's provisional bar: close 101.20, volume 40,000. The model
enters when the close is above 101.10, so the journal has an **order** to buy. The SIP's final bar has close 101.05
and volume 52,300. On the final data there is no entry.

The tab shows **Journal only**, reason **Provisional bar revised**, evidence "Read provisional: close 101.20,
volume 40,000; final: close 101.05, volume 52,300". The decision was right for the bars the account had.

### Missing bar

The account read a bar the final data does not have (a provisional bar for an hour with no final one, for example), or
the final data has a bar the account never saw. The decision on it is **Journal only** or **Final only**, reason **Missing bar**: "The run
read a bar the final data does not have" or "The run did not have this bar of the final data". The same reason covers
a decision whose bar is not in the final data at all.

### Corporate action

A dividend of 2 dollars goes ex after a close of 100.00 dollars: $k = 1 - 2/100 = 0.98$. A fill the journal wrote
at 100.50 is, on the rescaled bars, 98.49. With 20,000 dollars committed, the journal bought 199.00 shares and the
final run buys 203.07 (the dollars are the same, the units are $1/k$ times as many):

$$
\frac{98.49}{100.50} = 0.98 = k
$$

The tab shows **Changed**, reason **Corporate action**, evidence "The bar was rescaled by −2.00% since the run read
it". A later decision of the account that differs in units only (the size reads the account's equity) has no
evidence of its own: it **follows** the first ("follows #1") and takes its reason.

In the journal, which is append-only, the same dividend works differently. The next run computes the old fill at
98.49, finds that the row it holds is no longer computed, lists its number as **gone** in its `run` row, appends the
new row, and marks itself **diverged**, once. The old row stays as written, at the price known then.

### Trading halt

A stop to sell at 49.00. A halt falls inside the bar: the last trade before it is at 49.50, the first after it at
47.80. The engine fills a stop that a halt jumped over at the first price after the halt, 47.80, not at the stop.
If the run that wrote the fill did not yet have the halt, its fill is at 49.00 and the difference has the reason
**Trading halt**, evidence "A trading halt was recorded on this bar". The tab looks at the decision's bar and the
bars next to it.

### Late decision

A Swing account's hourly bar closes at 19:00 UTC and the app writes its decision at 19:12, because the provider
returned the bar late (a bar is cached for up to 15 minutes). The grace is 2 minutes, so the decision is late by 12
minutes. At 19:01:30 it is not late. A Position account's daily bar closes at 21:00 UTC and the app, closed overnight,
decides at 14:41 UTC the next day; the open it was for is 14:30, so it is 11 minutes late.

If the final run makes the same decision, the pair is not counted as **the same**: it is **Late**, reason **Late
decision**, evidence "Written 12 min after the open it was for". A late decision that also differs gets its other
reason instead. Lateness moves no number in a paper account (it takes the price it would have had), but a real order
would have been placed late.

### The slippage by kind of fill

A profile assumes 5 bps ($a = 0.0005$). A buy at the open with a bar price $p = 50.00$ is filled by the engine at
$P = 50.00 \cdot 1.0005 = 50.025$. The ask one second after the open is $Q = 50.04$:

$$
\mathrm{IS} = \frac{50.04 - 50.025}{50.025}\cdot 10^{4} = 3.0\ \text{bps}, \qquad
m = 5 + 3.0 \cdot 1.0005 = 8.0\ \text{bps}
$$

So 8 bps would have priced the fill at the quote: $50.00 \cdot 1.0008 = 50.04$. A sale at the close, $p = 80.00$,
engine price 79.96, bid one second before the close 79.90: $\mathrm{IS} = 7.5$ bps and $m = 12.5$ bps.

The tab keeps four kinds of fill apart: **at the open**, **at the close**, **at a stop** and **at a limit**. A limit
pays no slippage, so its row reads assumed 0 and is never part of the proposal. If 20 fills have a mean $m$ of 11.0
bps, the tab says "Proposed: slippage 11.0 bps"; if the mean is negative (the market was better than assumed), the
proposal is 0.

### A limit order on the tape

A buy limit at 99.00. The engine fills it only when the bar trades **through** the price: a bar with a low of
98.99 fills it at 99.00 with no slippage; a bar with a low of 99.00 (a touch) fills nothing, because the queue
is not known. The tape check then reads the SIP trades that set the price, over the bars the order waited:

| Tape | Shown as | Reading |
|---|---|---|
| 1,800 shares traded strictly below 99.00 | **Traded through** | a real order would very probably have filled |
| trades at 99.00 only | **Touched only** | the engine does not fill it; a real order may have, by its place in the queue |
| no trade at the price | **Not reached** | if the engine filled it, its bar had a price the tape does not |
| more than 20 pages of trades in a bar | **Not checked** | the verdict is not given |

## How to read it

- **Start with the summary line.** "To 14:00, made 21:10: 38 the same, 4 different (2 with a cause of their own, 2
  following one), 0 unexplained." The label of the tab counts only the unexplained ones.
- **A cause of its own** names a bar and a piece of evidence. Look at the bar in the chart: a revised or rescaled bar
  is visible there.
- **Following** ("follows #1") means the difference has no evidence of its own and takes the reason of the nearest
  one before it in its sleeve (strategy, symbol, interval); when only its units or price moved, of the nearest in the
  account, because every sleeve is sized on the account's equity. A late decision is never a cause: an identical
  decision moves nothing.
- **Unexplained is information.** The final run uses the same definition and today's code. If a difference has no
  trace in the bars, the engine's determinism is in question, and that is exactly what the tab should show. Unless an
  update of ChartLab changed a formula since: the evidence column then says "Decided before a formula changed", with
  the versions, or that the decision is from before they were recorded (January 2027). It stays unexplained, because
  that is a fact and not a proof.
- **The journal is the record, the final run is the reference.** The journal is append-only and keeps prices as known
  then. The final run is recomputed each time. They are meant to differ, in the ways above.
- **Same does not mean good.** It means the account would have done the same on the final data.

What can be done, and what cannot:

| Reason | What can be done | What cannot |
|---|---|---|
| **Provisional bar revised** | Use a Position or a Long-term profile: they wait 16 minutes for the final bar. | A Day or a Swing account decides at once on the newest bars, as a trader would. |
| **Missing bar** | Read the evidence column: it names the bar. | A provider's gaps and extra bars. |
| **Corporate action** | Nothing: a dividend or a split is known when it happens. | The journal keeps the old price: it is never rewritten. |
| **Trading halt** | Nothing: a halt is recorded when it happens. | The price after a halt. |
| **Late decision** | Keep ChartLab open in market hours, or install the background backend (`install-agents.ps1`). | A bar returned late by a provider. |
| **Slippage** | Edit the profile's costs to the proposed value, once 20 fills are measured. | Slippage varies by moment and by size; the proposal is a mean. |
| **Limit orders** | Read the tape verdict; prefer a level a bar goes clearly through. | The place in the queue is not known. |

## Where it comes from

**Why the final run is the reference.** The tab runs `run_agent` again from the account's start to the earlier of the
last run's cursor and now minus 16 minutes, with the SIP's final bars and no provisional tail. A bar read provisionally
is recorded beside the journal when it is read (`agent_seen`, append-only), so the tab can say what changed in it.

**The order of the reasons.** The first that fits, from the strongest evidence to the weakest: corporate action, halt,
missing bar, revised, late. A late decision is last because it applies to an identical decision only. A dividend
rescales every bar, and the test looks at all four prices and at the decision's price, so it is the strongest
evidence; a revised bar shows only that a bar read provisionally is not the final one.

**The shortfall's exactness.** With $P = p\,(1 + s\,a)$ and $Q = p\,(1 + s\,m)$,

$$
\mathrm{sf} = \frac{s\,(Q - P)}{P} = \frac{m - a}{1 + s\,a}
$$

so $m = a + \mathrm{sf}\,(1 + s\,a)$, with no approximation.

**The quote at a day's prices.** The SIP quote is at the prices of its own day. The bars carry the dividend factor
$f_d$ and the SIP the split factor $F_d$ since that day, so a quote is taken to the bars by $c_d = f_d / F_d$.

**The journal's decisions** are its `order` and `fill` rows known by the final run's cursor, as written when their
bar was new. A row a later run wrote for an earlier bar is the journal's own correction, not a decision taken then.

## Limits

- **Only reasons with evidence.** The tab never guesses. A difference whose cause is outside the bars it holds is
  unexplained, and so is every difference written before AG3 without a record of the bars read.
- **The fills are measured on the final run.** The quote is for the final run's fill, not for a past order the account
  placed. It calibrates the engine; it does not audit a real fill, because there is none.
- **Paper trading has no market impact.** A paper order does not move the price, takes no queue and is never refused.
  A real account would be worse on a thin symbol.
- **Without the Alpaca keys** the comparison still runs, and the tab says "No SIP access": no quote and no tape check.
- **The slippage proposal is a mean**, not a forecast, and nothing applies it by itself.
- **The journal keeps prices as known then.** A backtest of the same days, run today, uses today's adjustment, so its
  prices can differ from the journal's after a dividend, even where the tab shows the same decisions.
- **This page is research, not advice.** See [Backtesting honestly](learn:backtesting-honestly) and
  [Adjusted prices](learn:adjusted-prices) for the data side, and [Risk limits and the kill switch](learn:risk-limits)
  for a difference that is not in the data: a limit that blocked an entry.
