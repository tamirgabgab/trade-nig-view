# Watchers: a rule on every closed bar, and when it fires

A **watcher** (NT2, ADR 0165) is an alert whose rule is a set of rows, the [screener](learn:screener)'s own: groups of
conditions on indicators, fields and [expressions](learn:expression), joined by AND, OR, XOR, "at least so many of
these" or a weighted score. It is checked on
every closed bar of its interval, for one symbol, a watchlist, the trading universe or (once a night) the research
universe, and it fires only when its rule *becomes* true. A strategy can be a watcher too (NT3): its entry rule,
read the way the backtester reads it. Every watcher can open a paper [follow-up](learn:follow-up), and every
watched symbol is a row on the [watch board](learn:guide-chart#the-watch-board). Paper only: a firing is a
condition met, not a recommendation, and nothing is sent to any account. The other ways to see the same rule: [Rules
and logic](learn:rules-and-logic).

## What it answers

*"Tell me when this condition starts to hold on a closed bar, on any of these symbols, without telling me again on
every bar it stays true."*

## Formula

Each bar $t$ gets a **verdict**, the screener's three-valued answer on the bars up to $t$:

$$
v_t \in \{1, 0, -1\} \quad \text{(true, false, undecided)}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $v_t$ | the rule's verdict at the close of bar $t$; undecided when a value it reads is still warming up | 1, 0 or −1 |
| $t$ | a closed bar of the watcher's interval (1m to 1M) | an index |

A row is undecided when a value it reads is missing at $t$ (or at $t-1$ for a cross, or `ago` bars back). Groups join
their rows by AND, OR, XOR, "at least $k$ of them" or a score of weights that reaches a number, in three-valued logic,
and every group is required. A row that is below or above a number may hold **until** another one (a Schmitt trigger:
`RSI 14 < 30 until > 35` stays true at 33 on the way up, not on the way down). Bar $t$ reads bars $\le t$ only.

The **firing** runs over the closed bars not checked yet, in order, per symbol:

- $m$, *met*, is the last **decided** verdict. An undecided bar changes nothing: it neither fires nor counts as
  false.
- An **edge** is a true bar after a decided false one: the rule becomes true.
- **Re-arm** (the default trigger): an edge fires only while the symbol is *armed*. A firing disarms it, and $N$
  false bars in a row arm it again (a true bar restarts the count). **Every**: each edge fires.
- **Held for** $k$ (LK7): $m$ is then "the rule was true on each of the last $k$ bars", so an edge is the $k$-th true
  bar in a row. The false bars that re-arm are still the *rule's* own: one false bar inside a long state starts the
  $k$ again, and does not arm the symbol. With $k = 1$ nothing changes.
- **Cooldown** $K$: no firing on the $K$ bars after one. Their edges are swallowed, and an undecided bar still counts
  down.

$$
\text{fires}_t = [\,v_{t-k+1} = \dots = v_t = 1\,] \wedge [\,m_{t^-} = 0\,] \wedge [\,c_t = 0\,] \wedge (\text{armed}_t \vee \text{every})
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m_{t^-}$ | the last decided verdict before bar $t$ | 0 or 1 |
| $c_t$ | bars left in the cooldown at bar $t$ | 0 to $K$ |
| $N$ | false bars in a row that re-arm the symbol | 1 to 50, default 3 |
| $K$ | the cooldown | 0 to 500 bars, default 0 |
| $k$ | bars in a row the rule must be true | 1 to 250, default 1 |

A new or resumed watcher replays its last bars with firing off: it takes the state history gives it, and history
never fires.

**The tail.** A check reads the newest bars only: twenty times the rule's longest look-back (each indicator's
warm-up plus its `ago`), at least 500 and at most 5000. A window (an SMA) is exact on the last bar; a recursive
indicator (an EMA, Wilder's ATR) has forgotten its seed to well under $10^{-9}$ of it after twenty lengths. OBV and
the anchored VWAP read the whole history whatever the tail, so a watcher refuses them.

**A state machine** (LK14) replaces the rows with named states. It is in *Idle* until a start is true. At the close of a
bar after the one it was entered on, a state reads the machine's cancel, then its own rows in their order, then its
time limit, and takes one step at the most:

$$
s_t = \begin{cases}
\text{Idle} & \text{cancel}_t \\
\text{the target of the first row that is true} & \text{else} \\
\text{after}(s) & \text{else, if } t = e + L_s \\
s_{t-1} & \text{else}
\end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $s_t$ | the state at the close of bar $t$ | one of up to 9 names |
| $e$ | the bar the state was entered on | an index |
| $L_s$ | the state's time limit | 1 to 250 bars, default 20 |

It fires when it enters a state marked to ring. What a state remembers is one number of bar $e$, and `@high_since` is
$\max(H_e, \dots, H_t)$. The state at $t$ depends on all the bars before it, so a check follows every way the machine could
have gone from the first bar it reads, and takes the state as known only from the first bar on which they have all come
together, in *Idle* or in one state entered on the same bar. The guide has [how to write one](learn:guide-chart#state-machines).

## Defaults

| Setting | Default | Why |
|---|---|---|
| Trigger | Re-arm | one message when the rule becomes true, not one a bar |
| Re-arm after | 3 false bars (Settings › Notifications) | a flicker around a level does not fire twice |
| Held for | 1 bar | the rule's first true bar, as before LK7 |
| Cooldown | 0 bars | re-arm already spaces the firings |
| Interval | 1D | a closed daily bar is the steadiest signal |
| Scope | one symbol | a watchlist or a universe is chosen when wanted |
| Most watcher × symbol pairs | 1000 (the research universe's nightly check not counted) | a check stays inside its time |
| The research universe | once a night at 06:00, NYSE trading days, on daily bars | 500 symbols are read when the closes are in |

## Worked example

One symbol, ten closed bars with the verdicts false, true, true, false, undecided, true, false, false, false, true
(bars 0 to 9):

| Trigger | Re-arm after | Cooldown | Fires on bars |
|---|---|---|---|
| Re-arm | 3 | 0 | 1, 9 |
| Every | — | 0 | 1, 5, 9 |
| Every | — | 3 | 1, 5, 9 |
| Every | — | 4 | 1, 9 |
| Re-arm, held for 2 | 3 | 0 | 2 |

Bar 1 is an edge and fires. Under Re-arm, bar 5's edge comes while the symbol is disarmed (only one false bar, bar 3,
since the firing; bar 4 is undecided and does not count), so it is quiet; bars 6, 7 and 8 re-arm it and bar 9 fires.
Under Every with a cooldown of 4, bars 2 to 5 are inside the cooldown (bar 4 counts down although undecided), so bar
5's edge is swallowed. Held for 2, bar 1 is the first true bar and bar 2 the second: it fires there, and bars 5 and 9
are each true for one bar only so far.

## How to read it

A firing says the rule became true at that bar's close, nothing more. The [follow-up](learn:follow-up) answers the
next question, whether firings like it were worth acting on, with a paper trade per firing and the watcher's
record. The [event study](learn:event-study) answers it for the past before you make the watcher.

On the board, *met* and *not met* are the last decided verdict, *cooling down* is $c > 0$, and a disarmed symbol says
how many more false bars it needs. A rule that is true and has not held long enough is *not met* with the true bars it
still needs.

**What is missing** (LK8). Every way to join conditions is a sum against a number: with $p_i \in \{0, 1\}$,

$$
\sum_i w_i\, p_i \ge k
$$

is an AND of $n$ rows for $k = n$, an OR for $k = 1$, "at least $k$ of them" and a score as written. The board looks for
the smallest set $S$ of conditions that have to turn (one with the fewest undecided ones), and among those the one
whose farthest condition is nearest:

$$
\min_S \Big( |S|,\ \max_{i \in S} d_i \Big), \qquad d_i = \frac{|g_{i,t}|}{\sigma_{i,t}}, \qquad
\sigma_{i,t} = \sqrt{\tfrac{1}{60} \sum_{j=0}^{59} (g_{i,t-j} - g_{i,t-j-1})^2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $g_{i,t}$ | the gap of condition $i$: how far its left side is from its right side | the condition's own units |
| $\sigma_{i,t}$ | a typical one-bar move of that gap, over 60 bars | the same units |
| $d_i$ | the distance, in typical moves | 0 to a few tens; under 1 is within an ordinary bar |

The farthest condition of $S$ is the one that *blocks*. RSI 36 against 30, with a typical move of 4 a bar, is
$6 / 4 = 1.5\sigma$ away; a price 3.10 under its average, with a typical move of 3.88 against it, is $0.8\sigma$. A rule that
needs both is blocked by the RSI, and one that needs either waits for the price. It is a distance, not a probability:
conditions move together, and a condition can turn on one large bar or stay $0.1\sigma$ away for a month.

**Why it fired, or did not** (LK9). The [Logic analyzer](learn:guide-chart#the-logic-analyzer) draws every condition
as a lane of 1 and 0 under the chart, with the machine above run over all of them: ▲ a firing in the log, △ a bar that
fires by these rules and is not in the log, × an edge the re-arm, the cooldown or Held for swallowed. In the worked
example's first line, bar 1 and bar 9 are firings and bar 5 is an × ("re-arm, 1 of 3 false bars in a row").

A muted row still fires and is still logged; only its Telegram messages, the
follow-up's check-ins and exit included, are held.

## Limits

- Closed bars only: a watcher never fires on a bar that is still forming.
- An undecided verdict (a warm-up, missing data) is never treated as false, so a symbol with a gap re-arms only on
  decided bars.
- `until` looks back 100 bars for the last bar outside its band; with none there the row is undecided.
- A check that missed more bars than its tail reads (the app was closed for long) takes the state from the tail and
  says so; it does not fire on what it missed.
- A watcher reads its own symbol's bars: an indicator that reads other symbols or daily bars inside intraday bars is
  refused in an expression.

- A state machine whose start is true on every bar starts again whenever it can, so where it is depends on when it began, and
  its state may never be known. Write a start that happens on a bar: a crossing, a new high. One that goes round its states
  without *Idle* while a condition reads a value from its start may not be known either.

## Where it comes from

The rows are LP9's screener filters, and the expressions NT3's language, both with LK7's gates (ADR 0217): the same functions the chart, the screener
and the backtester run, one implementation. The re-arm rule is a price alert's re-arm (Settings › Notifications' re-arm %) counted in bars,
and the edge is the backtester's entry on a rule turning true.
