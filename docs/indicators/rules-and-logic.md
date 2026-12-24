# Rules and logic, page by page

Phase LK's tools take one condition from an idea to a watcher you understand: write it, see it as lanes, as a map and
as a circuit, learn how far each symbol is from it, and ask how often it happened. They all show **the same rule on
the same closed bars**, so what one of them says of a bar, the others say too. Every step is paper only: a condition
that is met is not a recommendation, and ChartLab sends no order anywhere.

## The path

| Step | The question | Learn page | On the screen |
|---|---|---|---|
| 1. Numbers | What do I measure: money flow, momentum, how much of a trend there is, how the returns behave? | [The new indicators](#the-new-indicators) | [By family](learn:guide-indicators-and-analysis#reading-the-indicators-by-family) |
| 2. A condition | How do I write "this, and then that, within 10 bars, unless"? | [Expression](learn:expression) | [Expressions](learn:guide-chart#expressions) |
| 3. A rule | Which conditions together, how many of them, and until when do they hold? | [Watchers](learn:watchers) | [Watchers](learn:guide-chart#watchers) |
| 4. A story | What if the order matters: a breakout, a pullback, a continuation? | [Watchers: a state machine](learn:watchers#formula) | [State machines](learn:guide-chart#state-machines) |
| 5. How far | Which symbol is nearest to firing, and which condition holds it back? | [Watchers: what is missing](learn:watchers#how-to-read-it) | [The watch board](learn:guide-chart#the-watch-board) |
| 6. When | On which bars was each condition true, and why did it not fire there? | [Watchers: how to read it](learn:watchers#how-to-read-it) | [The Logic analyzer](learn:guide-chart#the-logic-analyzer) |
| 7. Where | Where do two of its numbers stand now, and where would the rule be true? | [The phase plane](#the-phase-plane) | [Phase plane](learn:guide-indicators-and-analysis#phase-plane) |
| 8. How it is built | Which gate is false on this bar, and what goes into it? | [The schematic](#the-schematic) | [Schematic](learn:guide-indicators-and-analysis#schematic) |
| 9. How often | How many times did it get there, and what did the price do next? | [The event study](learn:event-study) | [Schematic](learn:guide-indicators-and-analysis#schematic), [Events](learn:guide-research#events) |

[Rotation](learn:guide-research#rotation) is a way in from the other side: it shows which sectors are gaining on the
market and how fast ([Relative rotation](learn:relative-rotation)), before there is a rule at all.

## One rule, four pictures

Take *"RSI under 30, and the price over its 200-day average"*:

- **The Watch board** has one line for a symbol: *not met*, 1 condition missing, blocked by the RSI, which is
  $1.5\sigma$ away. It answers *how far, now*, for many symbols at once.
- **The Logic analyzer** has a line for each condition under the chart, high where it is true. It answers *when*: the
  price was over its average for months, and the RSI came under 30 on three bars of them.
- **The phase plane** has the RSI across and the distance from the average up. The corner under 30 and over 0 is
  shaded, and the last bars are a trail. It answers *which way it is going*.
- **The schematic** has two comparisons and an AND gate, with 1 or 0 on every wire. It answers *why*, on the one bar
  under the crosshair.

None of them judges the rule again: a bar is true, false or undecided by one calculation, the one that the watcher's
check makes when the bar closes.

## Three values, not two

A condition is true (1), false (0) or **undecided**: an average that has not enough bars yet, a price that is missing.
Undecided is not false. A rule of `and` is false as soon as one part is false, whatever the undecided ones are; a rule
of `or` is true as soon as one is true. Only a rule that the undecided part could still turn is undecided, and then a
watcher neither fires nor counts the bar as false. The pages: [three-valued
logic](learn:expression#three-valued-logic) and [the watcher's machine](learn:watchers#formula).

## Memory, and how to choose it

A plain condition reads one bar. The language has four ways to remember, from the shortest to the longest:

| You want | Write | What it remembers |
|---|---|---|
| To stop a threshold from flickering | `schmitt(rsi(14), 30, 35)`, or a row's **stays true until** | Which side of the band it was on last |
| "It must last" | `held(c, 5)`, or a watcher's **Held for** | The last 5 bars |
| "This, then that" | `a then b within 10`, `latch(set, reset)` | That an event happened, until it is too old or reset |
| A story with a level in it | A [state machine](learn:guide-chart#state-machines) | The state, since when, and the prices you named |

Each one looks back a stated number of bars and no further. So a rule reads the same on every screen, however much
history is loaded, and a check can read only the newest bars.

## The phase plane

Two numbers of a rule, $x$ and $y$, are a point on each bar; the last bars are a path. The name is from control
theory, where a system's state and its speed are drawn against each other: a rule that compares one number is drawn
against that number's own change over 5 bars.

The shaded region is every place $(x, y)$ on the **last bar** at which the rule would be true, if everything else
stayed as it is:

- a comparison with a number is a straight edge, and its place is exact;
- a condition that reads neither $x$ nor $y$ is held at its value on the last bar, and is listed under the plot. When
  nothing is shaded, the one that prevents it is marked **blocks**;
- a condition that looks back over earlier bars (`then`, `within`, `held`) is held too: moving today's point does not
  change what happened before.

So an old point may be true outside the region: on its bar, the other conditions were not today's. And a trail that
points at the region is no forecast.

## The schematic

Any expression is a tree: `a and (b or c)` is an AND gate that reads `a` and an OR gate. The schematic draws the tree
from left to right as a logic circuit, with the shapes that hardware engineers use. A part that is written twice is
one block with two wires.

A gate has no memory: its output is decided by its inputs on the same bar. A block that remembers (`latch`, `then`,
`within`, `schmitt`) is a flip-flop: it can be 1 while everything that goes into it now is 0. When a rule surprises
you, look for such a block first.

The drawing and the text are one thing written two ways: change a block in the full editor, and the text follows.

## The new indicators

| Family | Pages |
|---|---|
| Money flow | [Accumulation/Distribution](learn:accdist), [Chaikin Money Flow](learn:cmf), [Chaikin Oscillator](learn:chaikin-oscillator), [Elder's Force Index](learn:efi), [Klinger](learn:klinger) |
| Momentum | [TRIX](learn:trix), [KST](learn:kst), [Coppock](learn:coppock), [Ultimate Oscillator](learn:ultimate-oscillator), [Chande Momentum](learn:chande-momentum), [Stochastic RSI](learn:stochastic-rsi) |
| Is there a trend | [Vortex](learn:vortex), [Choppiness](learn:choppiness), [Efficiency Ratio](learn:efficiency-ratio) |
| Volatility and exits | [Squeeze](learn:squeeze), [Chandelier Exit](learn:chandelier-exit), [Volatility of volatility](learn:volatility-of-volatility) |
| How the returns behave | [Skewness](learn:rolling-skewness), [Kurtosis](learn:rolling-kurtosis), [Autocorrelation](learn:rolling-autocorrelation), [Rolling Sharpe](learn:rolling-sharpe), [Drawdown](learn:drawdown) |
| Against a benchmark | [Relative rotation](learn:relative-rotation) |

Many of them measure the same thing. Six momentum lines that agree are close to one opinion counted six times: a rule
gains more from one line of each family than from all of one.

## What every step shares

- **Closed bars only.** A bar still forming is drawn faint and decides nothing.
- **No bar reads a later one.** In a bar replay every picture stops at the replay's bar.
- **One calculation.** The indicator on the chart, in a rule, on the board and in the backtester is the same function.
- **A rule that fits the past is not yet a rule that pays.** Count how often it happened before you believe it, and
  read [the event study](learn:event-study) on how many tries a finding costs.
