# The decision journal: how sure against how often right

The Trade plan's **Journal** tab (DT13, ADR 0133) keeps your own decisions and scores your confidence. A decision is
recorded in **Check** with **Record as entered** or **Record as skipped**, and with your probability, a whole
percent from 1 to 99, that the drawing's target comes before its stop within its holding time. Both kinds are
scored: a skipped decision is played as if it had been taken, so the journal measures the judgement, not only the
trades.

Paper only: nothing is sent anywhere, and the journal never writes to the agents' journal or to today's entries.

## What is frozen with a decision

The server stamps the moment with its own clock and keeps, as they were then:

* the drawing: side, entry, stop, target, the holding time in bars, the flat-by on intraday bars, and whether the
  entry is *now* or a *resting* order (and the price at that moment, which says whether a resting order is a limit
  or a stop entry);
* your probability, the units you took (empty: the size), and a note;
* the size (DT4) and its evidence level, and the pre-trade check (DT5) with every reason, computed again by the
  server at that moment;
* DT11's calibrated probability, only from the Odds tab's last Run on the same drawing and the same last bar, and
  only when the drawing's entry is the last closed bar (the model's p *now*; DT16); else none, with the reason (not
  run, the drawing changed, a new bar since, the drawing's entry is not the last closed bar);
* the regime and the volatility's percentile (G1) and the minutes into and left in the session (DT2);
* which of your rules it broke: entered against a BLOCK, or with more units than the size.

A recorded decision never changes. A note adds a line; **Void it** marks a mistake with its reason, keeps it in the
list and takes it out of the scores. A change of settings or of the model later changes nothing that was recorded.

## The outcome

The outcome is DT1's own walk ([Setup history](learn:setup-history)), not a copy, on the bars that open after the
decision:

* an entry **now** fills at the open of the first bar that opens after the decision;
* a **resting** order fills on the first bar of the window that reaches it, at its price, or at the bar's open when
  the open is already past it; no fill by the window's end is **Not filled**;
* from the fill, the target or the stop, whichever comes first (a bar touching both counts as the stop), or
  **Neither** at the window's close (on intraday bars at most the session's last bar, or the flat-by).

R is gross, over the risk at the fill. The outcome is joined once, when it is known, and never computed again. It
reads only the bars from the decision to its exit: what came later cannot reach it.

## The scores

On the decisions closed at the target ($o_i = 1$) or the stop ($o_i = 0$), not voided. Neither and Not filled are
counted in the rules table, not scored: they say nothing about the target before the stop.

The **Brier score** of forecasts $f_i$ is

$$
B = \frac1n \sum_{i=1}^{n} (f_i - o_i)^2 ,
$$

0 for a perfect forecast, 0.25 for a constant 50%. It is shown for you on every scored decision, for you and for
DT11 on the decisions that hold DT11's probability (the same decisions, so the two compare), and for a **constant**:
for decision $i$, $c_i = (w + 1)/(k + 2)$ (Laplace), where $w$ of $k$ decisions had hit the target among those whose
outcome was known before decision $i$ was made. A forecast that cannot beat $c$ adds nothing to the share so far.

The **reliability diagram** bins the forecasts, $\min(\lfloor b f \rfloor, b - 1)$ for $b$ bins, and puts each bin's
mean forecast against the share that hit the target. A calibrated forecaster's points lie on the diagonal: of the
decisions you called 70%, about 70% hit. Each bin carries the Wilson interval of its share at the History tab's
confidence:

$$
\frac{\hat p + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat p(1-\hat p)}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}} .
$$

Under the minimums (Settings, Day trading, Journal: 5 decisions a bin and 20 a Brier score by default) a bin or a
score says **Not enough yet** and shows no number. A few decisions say little: the intervals are wide.

## Your rules

The rules table puts the entered decisions that broke a rule beside the ones that kept them, and the skipped ones:
how many hit the target, the stop, neither, did not fill or are still open, the share of the target among the
target and the stop with its Wilson interval, and the mean R. A small group says little; a rule broken that paid
off once is not evidence that breaking it pays.

## The lessons

The **Lessons** section (LP4, ADR 0153) reads the outcomes the journal already stored; it computes none again and
changes no number above. It counts the decisions that were **entered** and closed with an R (the target, the stop
or neither), not void; open, void and skipped decisions are left out (the skipped ones are summed apart, as if
taken), and so is a fill past a level, which has no R.

**By tag.** For each tag $T$, its decisions against the decisions without it: the count, the share of the target
first among the target and the stop with its Wilson interval (as above), the mean R $\bar x_T$ and the total R
$\sum_T x_i$, what the tag made or cost.

**The family test.** A tag looks worse on a few decisions by chance alone, and with a dozen tags one of them will.
For each tag the difference $\Delta = \bar x_T - \bar x_{\bar T}$ is tested by permutation: the R values are
shuffled among the decisions $B$ times (Settings, Calculations: draws and seed, so the same journal gives the same
p), and

$$
p = \frac{1 + \#\{b : |\Delta^*_b| \ge |\Delta|\}}{B + 1}
$$

(two-sided; one set of shuffles serves every tag, so adding a tag moves no other tag's p). The p of every tag of the
three groups then goes through Benjamini-Hochberg (or Benjamini-Yekutieli, when Settings, Quant says so) at its q: with $m$ p-values in ascending order,
$q_{(i)} = \min_{j \ge i} \min(1, m\,p_{(j)}/j)$. Only a tag with $q \le q^*$ is called **worse** or **better**;
one that looks worse alone and does not survive the family gets no word. A tag, or the decisions without it, under
**Decisions a tag needs** (Settings, Day trading, Journal; 5 by default) says **too few**, shows no number and is not
tested.

**When.** The mean R by weekday and hour of the decision, and each day's total R, the day its outcome closed: both in
the exchange's clock (New York for American stocks, Tel Aviv's for its own), never the display's, so a result
closing after midnight UTC on an American evening stays on its American day. A cell under the minimum says too few.

**Paper trades** are a separate table: each paper account's closed entries and exits of a strategy on a symbol, a
strategy being its setup. They have no stop, so no R: the return $s\,(P_{exit}/P_{entry} - 1)$ of a trade of side
$s$, a win when the exit is on the right side of the entry, ranked with their own family test. A trade two accounts
running the same model made alike counts once.

**A worked example.** Twelve closed decisions, with the defaults (5 decisions a tag needs, 1000 draws, seed 0,
Benjamini-Hochberg at $q^* = 0.10$, 95% intervals). The R of each, the target (T), the stop (S) or neither (N)
first, and its tags:

| # | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R | −1 | −1 | −1 | −0.5 | −1 | 2 | −1 | 1.5 | 2 | −1 | 2 | 0.5 |
| First | S | S | S | N | S | T | S | T | T | S | T | N |
| Moved the stop | ✓ | ✓ | ✓ | ✓ | ✓ | | | | | | | |
| Breakout | | | ✓ | | ✓ | ✓ | ✓ | ✓ | | | ✓ | |
| FOMO | ✓ | | | | | | ✓ | | | ✓ | | |

- **Moved the stop** (5 decisions): the target first in 0 of the 4 that reached a level, 0% with a Wilson interval
  of 0% to 48.99%; the mean R is −0.9 and the total −4.5. The 7 without it: 4 of 6, 66.67% (30.00% to 90.32%), a
  mean of 0.857 and a total of 6. So $\Delta = -0.9 - 0.857 = -1.757$.
- **Its p.** Of the $\binom{12}{5} = 792$ ways to pick 5 of the 12 R values, 30 give a $|\Delta^*|$ at least as
  large: the exact p is $30/792 = 0.0379$. The app draws 1000 shuffles instead, and 34 of them are that far:
  $p = (1 + 34)/1001 = 0.0350$.
- **Breakout** (6 decisions, mean 0.417 against −0.167 without it): $p = 0.5445$.
- **FOMO** has 3 decisions, under the 5 a tag needs: **too few**, no number, no test, out of the family.
- **The family** is the two tags tested, $m = 2$. Sorted, $q_{(2)} = \min(1, 2 \cdot 0.5445/2) = 0.5445$ and
  $q_{(1)} = \min(2 \cdot 0.0350/1,\ q_{(2)}) = 0.0699$. Moved the stop has $q = 0.0699 \le 0.10$ and a negative
  $\Delta$: it is called **worse**. Breakout gets no word.

On a real journal the p of a tag on five decisions sits near the edge: one decision more or less can move it past
$q^*$. Read the count beside the word.

These say what happened, not what to do: no advice and no score.

## Limits

- **The fill is a cautious guess.** Inside one bar the order of the high and the low is unknown: a bar that touches
  both the stop and the target counts as the stop, and a resting order fills only when a bar reaches its price.
- **A decision waits for its bars.** Until the symbol's bars after the decision are read, its outcome stays Open
  and it is out of the scores.
- **Only what you record.** Trades you did not record, and the agents' decisions, are not in it; Today's entries are
  not imported (they carry no probability).
- **Your calibration is about you, on few decisions.** Twenty decisions give a Brier score with a wide error; read
  the bins' Wilson intervals before the dots.

Not investment advice.

Where it is on the screen: the guide's [Journal](learn:guide-indicators-and-analysis#journal); the whole path of a
day trade: [Day trading](learn:day-trading).
