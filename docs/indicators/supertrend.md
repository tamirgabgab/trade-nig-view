# Supertrend (`supertrend`)

A trailing line a multiple of the [ATR](learn:atr) away from the price: below it in an up trend (green), above it in a
down trend (red), flipping sides when the close crosses it. Traders use it as a trailing stop and as a
[trend filter](glossary:trend-filter). It has no published evidence of an edge of its own. Paper only; not investment
advice.

## What it answers
Which way is the trend, and where would it end? The colour gives the side; the line's level is the price at which a
close would flip it. In an up trend the line only rises; in a down trend it only falls. When the close crosses it,
the line jumps to the other side. A long position held "while the line is green" would be closed at the first close
under it. Like every trailing stop, it gives back part of each move and [whipsaws](glossary:whipsaw) in a range.

- **The bands.** The source (hl2, the bar's midpoint) plus and minus $k$ times the ATR.
- **The ratchet.** The lower band may only rise while the close stays above it, the upper band only fall while the
  close stays below it.
- **The flip.** A close above the upper band starts an up trend (the line is the lower band); a close below the lower
  band starts a down trend.

## Formula

$$
L_t = \begin{cases} x_t - k\,ATR_t & \text{if it is above } L_{t-1} \text{ or } C_{t-1} < L_{t-1} \\
L_{t-1} & \text{otherwise} \end{cases}
$$

$$
U_t = \begin{cases} x_t + k\,ATR_t & \text{if it is below } U_{t-1} \text{ or } C_{t-1} > U_{t-1} \\
U_{t-1} & \text{otherwise} \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | the source | price (default hl2) |
| $ATR$ | Wilder's average true range | price, length 10 by default |
| $k$ | the factor | default 3 |
| $L$, $U$ | the lower and upper bands | price |
| $C$ | the close | price |

The direction, with the line drawn at $L_t$ in an up trend and at $U_t$ in a down trend:

$$
\text{up}_t = \begin{cases} C_t > U_t & \text{if the line was } U_{t-1} \text{ (a down trend)} \\
C_t \ge L_t & \text{if the line was } L_{t-1} \text{ (an up trend)} \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\text{up}_t$ | true in an up trend (the green line, `Up trend`), false in a down trend (the red one, `Down trend`) | true or false |
| $C_t$ | the close | price |
| $L_t$, $U_t$ | the bands above, after the ratchet | price |

The line breaks where the trend flips: each of the two outputs is empty where the other is drawn. The first bar with
an ATR starts as a down trend.

## Defaults

| Setting | Default | Where |
|---|---|---|
| ATR length ($n$) | 10 | the indicator's settings (`app/indicators/supertrend.py`) |
| Factor ($k$) | 3 | the indicator's settings |
| Source ($x$) | hl2 | the indicator's settings |
| Warm-up | $n - 1$ bars (the first bar with an ATR) | |

## Worked example
Take $k = 2$ and, to keep it short, an ATR of 1 on every bar. The bar before bar 0 closed at 100.

| Bar | $x$ | $C$ | $L$ | $U$ | Trend | Line |
|---|---|---|---|---|---|---|
| 0 | 100 | 100.5 | 98 | 102 | down (the start) | 102 |
| 1 | 101 | 101.5 | 99 | 102 | down | 102 |
| 2 | 103 | 103.5 | 101 | 102 | up (103.5 > 102) | 101 |
| 3 | 102 | 101.8 | 101 | 104 | up | 101 |
| 4 | 100 | 100.5 | 101 | 102 | down (100.5 < 101) | 102 |

- **Bar 1:** the raw upper band is $101 + 2 = 103$, above 102, and the previous close 100.5 was under 102: the upper
  band stays at 102. The raw lower band 99 is above 98, so the lower band rises.
- **Bar 2:** the close 103.5 is above $U = 102$: the trend flips up, and the line jumps to $L = 101$.
- **Bar 3:** the raw lower band is 100, under 101: the lower band holds at 101 (the ratchet). The previous close 103.5
  was above the old upper band, so the upper band resets to its raw value, 104.
- **Bar 4:** the close 100.5 is under 101: the trend flips down. The raw upper band 102 is under 104, so the line is
  102.

A long held from the flip on bar 2 (close 103.5) and closed on the flip on bar 4 (close 100.5) gave back 3: a
whipsaw.

## How to read it
- **Green under the bars** (`Up trend`): an up trend, and the line is where it would end. **Red over the bars**
  (`Down trend`): a down trend.
- **A larger factor** flips less often and later; a smaller one sooner, with more false flips.
- **The first bar** with an ATR (bar $n - 1$) starts as a down trend, as in TradingView.

### Differences vs TradingView
The same as Pine's `ta.supertrend` (ATR by RMA, the same ratchet and flips), drawn as two coloured lines, with no flip
markers.

## Evidence
Supertrend has no academic source and no published test of its own. It is attributed to Olivier Seban, a trader, and
spread through charting software.

The nearest evidence is on technical rules in general. Brock, Lakonishok and LeBaron (1992) found that simple
moving-average and trading-range rules beat buy-and-hold on the Dow Jones index from 1897 to 1986. Sullivan,
Timmermann and White (1999) widened those 26 rules into a much larger set, tested them on 100 years of the Dow with a
correction for data snooping, and found that the rules lost their power after the mid-1980s. A trailing ATR stop like
Supertrend was not among the rules they tested.

## Decay
There is no study of Supertrend's decay; there is no published edge to decay from. For published predictors in
general, McLean and Pontiff (2016) found returns 26% lower out of sample and 58% lower after publication, over 97
predictors in US stocks, and Chen and Velikov (2023) found that the average anomaly nets about 4 basis points a month
after costs and decay. Technical rules on the Dow lost their power after the mid-1980s (Sullivan, Timmermann and
White 1999).

## Limits
- **Ranges.** In a sideways market it flips back and forth, each flip a small loss.
- **Gaps.** A stop at the line is not a fill at the line: a gap jumps past it.
- **Tuning.** A length and factor picked on the same history they are judged on are [in-sample](glossary:in-sample);
  try them on later data before trusting them.
- **Costs.** Every flip is two trades; the costs and slippage of a fast setting can exceed what it catches.

## Where it comes from
- Attributed to Olivier Seban; no paper describes it. The bands use Wilder's ATR (J. W. Wilder, *New Concepts in
  Technical Trading Systems*, 1978).
- W. Brock, J. Lakonishok and B. LeBaron, "Simple technical trading rules and the stochastic properties of stock
  returns", *Journal of Finance* 47(5), 1992.
- R. Sullivan, A. Timmermann and H. White, "Data-snooping, technical trading rule performance, and the bootstrap",
  *Journal of Finance* 54(5), 1999.
- R. D. McLean and J. Pontiff, "Does academic research destroy stock return predictability?", *Journal of Finance*
  71(1), 2016.
- A. Y. Chen and M. Velikov, "Zeroing in on the expected returns of anomalies", *Journal of Financial and
  Quantitative Analysis* 58(3), 2023.
- ChartLab: `app/indicators/supertrend.py`, ADR 0152, `docs/QB_PLAN.md` (QB6).
