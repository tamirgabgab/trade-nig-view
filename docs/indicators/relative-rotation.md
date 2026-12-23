# Rotation (`rotation`)

The [sector rotation](learn:sector-rotation) map's two numbers, bar by bar under the chart: how strong the symbol is
against a benchmark, and whether that strength is growing. It describes relative performance that has passed. It is not
a rule and not investment advice.

## What it answers
Is this symbol ahead of its benchmark, and is the lead growing or fading? The map shows today's answer for many
symbols; the indicator shows one symbol's answer on every day, so you can see what the price did after each turn.

The benchmark works as in [rolling beta](learn:beta-vs): **Auto** is a US stock's sector ETF, SPY for any other
symbol in dollars, and nothing for a symbol in shekels, a crypto or SPY itself until you choose one.

## Formula

$$
R_t = \frac{P_t}{B_t}, \qquad
\textcolor{#2962FF}{X_t} = 100 \cdot \frac{R_t}{\mathrm{EMA}_n(R)_t}, \qquad
\textcolor{#F57C00}{Y_t} = 100 \cdot \frac{X_t}{\mathrm{EMA}_m(X)_t}
$$

$$
Q_t = \begin{cases}
1 & X_t \ge 100,\ Y_t \ge 100 \quad \text{(leading)} \\
2 & X_t \ge 100,\ Y_t < 100 \quad \text{(weakening)} \\
3 & X_t < 100,\ Y_t < 100 \quad \text{(lagging)} \\
4 & X_t < 100,\ Y_t \ge 100 \quad \text{(improving)}
\end{cases}
$$

With **In the symbol's own moves** on, both distances from 100 are divided by the pair's own typical one-bar move:

$$
\sigma_t = 100 \cdot \mathrm{std}_n\!\left(\ln\frac{R_t}{R_{t-1}}\right), \qquad
X'_t = 100 + \frac{X_t - 100}{\sigma_t}, \qquad
Y'_t = 100 + \frac{Y_t - 100}{\sigma_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$, $B$ | the symbol's and the benchmark's close on the same bar | price |
| $R$ | the relative price | a ratio |
| $n$, $m$ | the strength's and the momentum's length | bars (63 and 21) |
| $X$ | relative strength | around 100; 103 = 3 % above its average |
| $Y$ | relative momentum | around 100, usually closer to it than $X$ |
| $Q$ | the quadrant, numbered clockwise | 1 to 4 |
| $\sigma$ | the population standard deviation of the relative price's last $n$ log returns | % a bar, about 0.5 to 3 daily |
| $X'$, $Y'$ | the same distances in typical one-bar moves | around 100; 102 = two moves above |

## Defaults

| Setting | Default | Where |
|---|---|---|
| Benchmark | Auto (sector ETF, else SPY) | the indicator's settings; any trading-universe symbol |
| Strength over | 63 bars (5 to 252) | as the map's |
| Momentum over | 21 bars (2 to 126) | as the map's |
| In the symbol's own moves | off | as the map's switch |
| Level | 100 | drawn in the pane |
| Warm-up | $X$ from bar $n - 1$ ($n$ in own moves); $Y$ and $Q$ from bar $n + m - 2$ | |

## Worked example
A relative price 3 % above its 63-bar average, with a strength 0.6 % above its own 21-bar average: $X = 103$ and
$Y = 100.6$, so $Q = 1$, leading.

If the pair typically moves 1.5 % a day, then in its own moves $X' = 100 + 3 / 1.5 = 102$ and
$Y' = 100 + 0.6 / 1.5 = 100.4$. A quiet ETF that typically moves 0.5 % a day and stands at $X = 101$ has the same
$X' = 102$: for each, that is two typical days ahead. The quadrant is 1 with the switch on or off, because both
distances are divided by the same positive number.

## How to read it
In its own pane: **Strength** (blue) and **Momentum** (orange) around 100, and the quadrant's number in the legend.

- **Momentum turns first.** It crosses 100 before the strength does. That is the early sign, and the less reliable one.
- **An alert on a quadrant:** the condition reads the output **Quadrant**. "Crosses below 2" is the bar it became leading
  (1) from any other quadrant; "crosses above 3" is the bar it became improving (4). Close to a border the number can
  flip back and forth; a line with a margin, such as **Strength** crossing above 100.5, is calmer.
- **Own moves** are for comparing symbols of different volatility. On one chart they change the scale, and the line
  also moves when the volatility does.

## Limits
- **Our formula, not the Relative Rotation Graph's**, which is not public. The numbers do not compare with other tools.
- **The map can show another number** for the same symbol, for one of three reasons:
  - **Another benchmark.** A watchlist's map is against SPY; Auto here is the sector's ETF. Choose SPY to compare.
  - **Dividends.** The map's default is a total return. The indicator reads the chart's prices: with **ADJ** on it
    is the map's total return, and with it off the map's price return. An index pays no dividend: the map then takes
    both prices without theirs, so with **ADJ** on the indicator's number is another one.
  - **The currency.** The map takes a price in shekels to dollars before it is set against SPY. The indicator divides
    the two prices as they are, so its move leaves the exchange rate out.
- **Moving averages lag.** A symbol that starts to lead crosses 100 only after a while, a part of $n$. The lines
  themselves turn earlier than the relative price does: they fall as soon as its rise slows down, which is not yet a fall.
- **No value** where the benchmark has no bar. The averages pass over such a bar and count the bars both have: a crypto
  against SPY on the 1h chart has values in SPY's hours only, and 63 bars are then about nine sessions.
- **No own moves** for a pair that moved by the same return on every bar of the window: there is no volatility to
  divide by.

## Where it comes from
- The idea of drawing strength against its own rate of change is popular as the Relative Rotation Graph; the formula is
  ours ([Sector rotation](learn:sector-rotation#where-it-comes-from)).
- ChartLab: `app/indicators/rotation.py` over `app/analysis/sectors.py` (`rotation`), ADR 0068 and ADR 0214.
