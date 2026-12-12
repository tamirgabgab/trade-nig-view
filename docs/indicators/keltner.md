# Keltner Channels and the squeeze (`keltner`)

A channel around an EMA, as wide as a multiple of the [ATR](learn:atr), with the **squeeze** shaded in the chart's
background: the bars where the [Bollinger Bands](learn:bollinger-bands) sit entirely inside the channel. It describes
the range and the volatility; there is no published evidence of an edge after costs. Paper only; not investment
advice.

## What it answers
Two questions. Is this bar large for the current trend's range (a close outside the channel)? And is the market
unusually quiet right now, with the closes' spread narrow against the bars' typical range (the squeeze)? Traders
expect a quiet spell to be followed by a larger move; the squeeze does not say in which direction. John Carter's TTM
Squeeze made the comparison popular.

- **The basis.** An EMA (or an SMA) of the source, 20 bars by default.
- **The width.** The multiplier times the range: Wilder's ATR (default, 10 bars), the true range itself, or the RMA of
  high minus low.
- **The squeeze.** Both Bollinger Bands (20 bars, 2 standard deviations, by default) strictly inside the channel.

## Formula

$$
\textcolor{#2962FF}{U_t} = B_t + k\,R_t, \qquad \textcolor{#2962FF}{L_t} = B_t - k\,R_t
$$

$$
Q_t = 1 \iff \mathrm{SMA}_b(x)_t + s\,\sigma_t < U_t \ \text{ and } \ \mathrm{SMA}_b(x)_t - s\,\sigma_t > L_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $B$ | the basis, an EMA (or SMA) of the source | price, length 20 |
| $R$ | the range: ATR (default), true range, or RMA of high minus low | price |
| $k$ | the multiplier | default 2 |
| $x$ | the source | price (default close) |
| $b$, $s$ | the Bollinger Bands' length and multiplier | 20 bars, 2 |
| $\sigma$ | the population standard deviation of the source over $b$ bars | price |
| $Q$ | the squeeze (shaded) | 1 or 0 |

### Bollinger inside Keltner
Write $M_t = \mathrm{SMA}_b(x)_t$ for the Bollinger middle. The two conditions of the squeeze together say that the
Bollinger half-width is smaller than the channel's half-width less the gap between the two centres:

$$
Q_t = 1 \iff s\,\sigma_t < k\,R_t - \lvert M_t - B_t \rvert
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $M$ | the Bollinger middle, the SMA of the source over $b$ bars | price |
| $s\,\sigma$ | the Bollinger half-width | price |
| $k\,R$ | the channel's half-width | price |
| $\lvert M - B \rvert$ | the gap between the two centres (an SMA and an EMA) | price, small |

So the squeeze is a ratio test: the closes' spread $\sigma$ against the bars' range $R$. A market whose closes barely
move, while each bar still has its usual high-low range, is in a squeeze.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$, the basis) | 20 | the indicator's settings (`app/indicators/keltner.py`) |
| Multiplier ($k$) | 2 | the indicator's settings |
| Source ($x$) | close | the indicator's settings |
| Basis | EMA | the indicator's settings (EMA or SMA) |
| Bands style | Average True Range | the indicator's settings (Average True Range, True Range or Range) |
| ATR length | 10 | the indicator's settings |
| Mark squeeze | on | the indicator's settings |
| BB length ($b$) | 20 | the indicator's settings (with Mark squeeze) |
| BB StdDev ($s$) | 2 | the indicator's settings (with Mark squeeze) |
| Warm-up | the later of the basis's ($n - 1$), the range's (ATR length − 1 with the ATR style) and, with the squeeze, $b - 1$ | |

## Worked example
A short window ($b = 4$) of closes 99, 101, 99, 101. Their mean is $M = 100$ and their population standard deviation
is 1 (each close is 1 from the mean). With $s = 2$ the Bollinger Bands are 98 and 102.

Say the EMA basis is $B = 100.2$ and the ATR is $R = 1.5$.

- **Multiplier 2:** the channel is $100.2 \pm 3$, from 97.2 to 103.2. The bands 98 and 102 sit inside it: a squeeze.
  In the half-width form, $2 \times 1 = 2 < 3 - 0.2 = 2.8$.
- **Multiplier 1.5** (TTM's): the channel is $100.2 \pm 2.25$, from 97.95 to 102.45. Still inside, but by a margin of
  only $2.25 - 0.2 - 2 = 0.05$.
- **A slightly wider spread**, $\sigma = 1.1$ (Bollinger half-width 2.2): with multiplier 2 it is still a squeeze
  ($2.2 < 2.8$); with 1.5 it is not ($2.2 > 2.05$).

The same bars are a squeeze or not depending on the multipliers: compare settings before counting squeezes.

## How to read it
The chart shows **Upper**, **Basis** and **Lower** (blue) and the **Squeeze** as an orange background on the bars
where it holds.

- **A close outside the channel** is a large move for the current trend's range.
- **The shaded bars** are the squeeze. When the shading ends, the bands have widened past the channel: the quiet
  spell is over.
- **The comparison is against the channel you see.** TTM's squeeze uses a narrower channel (1.5 ATR): with the default
  2, more bars count as a squeeze. Set the multiplier to 1.5 for TTM's.

### Differences vs TradingView
The channel is TradingView's "Keltner Channels" (EMA 20, ×2, ATR 10, the same three band styles). TradingView's script
has no squeeze; it is ChartLab's, against the channel on the screen.

## Evidence
There is no published evidence that Keltner Channels or the squeeze earn a profit after costs. Keltner (1960) and
Carter (2005) are trading books; neither reports a statistical test.

Even where a quiet spell is followed by a larger move, that is about the size of the next move, not its sign:
[volatility](glossary:volatility) alone is not a source of return.

On technical rules in general, Brock, Lakonishok and LeBaron (1992) found that simple moving-average and trading-range
rules beat buy-and-hold on the Dow Jones index from 1897 to 1986. Sullivan, Timmermann and White (1999) widened those
26 rules into a much larger set, tested them on 100 years of the Dow with a correction for data snooping, and found
that the rules lost their power after the mid-1980s. Neither tested a Keltner channel or a squeeze.

## Decay
There is no study of the decay of Keltner Channels or the squeeze. For published predictors in general, McLean and
Pontiff (2016) found returns 26% lower out of sample and 58% lower after publication, over 97 predictors in US
stocks, and Chen and Velikov (2023) found that the average anomaly nets about 4 basis points a month after costs and
decay. Technical rules on the Dow lost their power after the mid-1980s (Sullivan, Timmermann and White 1999).

## Limits
- **No direction.** The squeeze says a move may come, not which way.
- **Thresholds.** Whether a bar is a squeeze depends on both multipliers: compare settings before trusting a count.
- **Tuning.** Lengths and multipliers picked on the history they are judged on are [in-sample](glossary:in-sample).
- **Costs.** A breakout from a squeeze is often a gap or a fast bar: the fill can be well past the band.

## Where it comes from
- C. Keltner, *How to Make Money in Commodities*, 1960 (a channel around an average of the typical price);
  L. Bradford Raschke's version with an EMA and the ATR, the one charting software uses today.
- J. Carter, *Mastering the Trade*, 2005 (the squeeze: Bollinger Bands inside a Keltner channel).
- W. Brock, J. Lakonishok and B. LeBaron, "Simple technical trading rules and the stochastic properties of stock
  returns", *Journal of Finance* 47(5), 1992.
- R. Sullivan, A. Timmermann and H. White, "Data-snooping, technical trading rule performance, and the bootstrap",
  *Journal of Finance* 54(5), 1999.
- R. D. McLean and J. Pontiff, "Does academic research destroy stock return predictability?", *Journal of Finance*
  71(1), 2016.
- A. Y. Chen and M. Velikov, "Zeroing in on the expected returns of anomalies", *Journal of Financial and
  Quantitative Analysis* 58(3), 2023.
- ChartLab: `app/indicators/keltner.py`, ADR 0152, `docs/QB_PLAN.md` (QB6).
