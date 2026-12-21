# Sector rotation

A map of the sectors: across, how strong each is against the market; up, whether that strength is growing or
fading; and behind each one, the path it took to get there. Money moves between sectors in a rough cycle, and the map
shows where each one is in it.

## What it answers

*"Which sectors lead the market now, which are losing their lead, and which are starting to come back?"*

A sector can be ahead of the market and already slowing, or behind it and already recovering. One number cannot say
both; the map uses two.

## Formula

ChartLab's own formula. The published *Relative Rotation Graph* uses a proprietary one; this is not it, and the two
will not match number for number.

$$
R_t = \frac{P_t}{B_t}, \qquad
X_t = 100 \cdot \frac{R_t}{\mathrm{EMA}_n(R)_t}, \qquad
Y_t = 100 \cdot \frac{X_t}{\mathrm{EMA}_m(X)_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | a day both the sector and the benchmark traded | day index |
| $P_t$ | the sector's price (its ETF's adjusted close) | dollars |
| $B_t$ | the benchmark's price (SPY's adjusted close; a group's own ETF or index for its members) | dollars |
| $R_t$ | the relative price | a ratio |
| $\mathrm{EMA}_n$ | the exponential moving average of the last $n$ days, the same one the chart draws ([EMA](learn:ema)) | the series' own units |
| $n$ | the strength's length | 63 by default (a quarter); 21 or 126 on choice |
| $m$ | the momentum's length | 21 by default (a month); 10 or 42 on choice |
| $X_t$ | **relative strength**: the relative price against its own average | around 100; 103 = 3 % above its average |
| $Y_t$ | **relative momentum**: the strength against its own average | around 100, usually closer to it than $X$ |

$X$ exists from day $n-1$ and $Y$ from day $n+m-2$; before that there is no point. Each uses only days up to its own.

### The quadrants

$$
\begin{aligned}
\text{Leading:} \quad & X \ge 100,\ Y \ge 100 &\qquad \text{Weakening:} \quad & X \ge 100,\ Y < 100 \\
\text{Improving:} \quad & X < 100,\ Y \ge 100 &\qquad \text{Lagging:} \quad & X < 100,\ Y < 100
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| Leading | stronger than its average against the benchmark, and getting stronger | top right |
| Weakening | still stronger, but the strength is fading | bottom right |
| Lagging | weaker than its average, and getting weaker | bottom left |
| Improving | still weaker, but recovering | top left |

### In each symbol's own moves

A mixed list compares badly: a wild stock stands far from the centre because it is wild. The switch **In each symbol's
own moves** divides both distances from 100 by one number, the pair's typical one-day move:

$$
\sigma_t = 100 \cdot \mathrm{std}_n\!\left(\ln\frac{R_t}{R_{t-1}}\right), \qquad
X'_t = 100 + \frac{X_t - 100}{\sigma_t}, \qquad
Y'_t = 100 + \frac{Y_t - 100}{\sigma_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\sigma_t$ | the population standard deviation of the relative price's last $n$ daily log returns | % a day, about 0.5 to 3 |
| $X'_t$, $Y'_t$ | the distances in typical one-day moves | around 100; 102 = two such moves above |

One positive divisor for both axes moves a point along its own ray from the centre: the quadrant and the direction stay,
only the distance changes. A pair with the same return on every day of the window has no typical move, and no point.

### The trail

The last 8 positions, 5 days apart (about eight weeks), the oldest first. The head is today's.

## Worked example

A sector gains exactly 1 % a day on the market, for ever: $R_t = e^{0.01 t}$. With $n = 20$ the average's weight is
$\alpha = 2 / 21$, and an EMA of a steadily growing series settles a fixed distance behind it:

$$
X = 100 \cdot \frac{1 - (1 - \alpha)\,e^{-0.01}}{\alpha} = 109.5
$$

So $X$ sits at 109.5 and stays there. And because it stays there, it equals its own average: $Y = 100$ exactly.

A steady lead is **strength without momentum**: the point rests on the horizontal line, on the right. Only a lead that
is still *growing* lifts it into the leading quadrant, and the moment the growth slows, the point starts to fall
towards weakening although the sector is still ahead.

## How to read it

- **Clockwise.** The usual path is improving → leading → weakening → lagging → improving. The trail shows which way a
  sector is turning; a trail that runs anticlockwise is unusual and worth a look at the chart.
- **Distance from the centre** is how different from the market the sector is. Points near (100, 100) are moving with
  the market.
- **The length of the trail** is speed: a long trail is a fast move.
- **Momentum turns first.** A sector crossing up through $Y = 100$ while still left of $X = 100$ is the early sign;
  it is also the least reliable one.
- **Not a forecast.** The cycle is a tendency. Sectors turn back half-way, and a long trend can keep one in the
  leading quadrant for a year.

## Where it comes from

Relative-strength analysis of sectors is old; drawing strength against its own rate of change on one map, with
trails, was made popular by the Relative Rotation Graph. The formula here is ours and deliberately simple: two
ratios to two moving averages, both on the same EMA as the chart, so every number on the map can be checked by hand.

## Limits

- **Our formula, not RRG's.** The quadrant names are common usage; the numbers are not comparable with other tools.
- **Daily bars are noisy.** A relative price against its average jitters day to day. The trail's 5-day steps hide some
  of it; lengthen $n$ for a calmer map.
- **A moving average lags.** Both axes turn after the price does, by about half of $n$ and half of $m$.
- **ETFs for sectors.** The default map is the sector ETFs against SPY, which hold what the index held at the time. A
  map of a sector's *members* is of the leading stocks of 2026: stocks that are there because they rose. Over past
  years it looks better than the sector was; see [market breadth](learn:market-breadth#limits).
- **A watchlist is against SPY,** whatever its symbols are; a stock against its own sector's ETF is on that sector's
  map, or on its chart with the [Rotation](learn:relative-rotation) indicator. The list is of what you follow today, so
  its past carries your own choice of winners.
- **A symbol that stopped.** One whose last day is more than 10 days before the benchmark's (delisted, renamed or
  halted) has no point: the table gives its last day instead.
- **Another currency.** A price in shekels is taken to dollars at the day's rate before it is set against SPY: the point
  moves when the rate does, even if neither price did. A crypto is read on SPY's trading days.
- **Against an index it is by price.** The Tel Aviv shares rotate around the TA-35 index, which pays no dividends.
