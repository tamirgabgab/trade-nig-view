# Anchored VWAP (`avwap`)

The volume-weighted average price from a bar you choose: an earnings day, a breakout, a low. It is the average price
paid by everyone who traded since then. It describes where volume traded; it is not evidence of an edge. Paper only;
not investment advice.

## What it answers
What is the average price paid since a moment that mattered, and is the price above or below it now? Above it, those
who bought since the anchor are on average in profit; below it, they are under water. Traders watch it as
[support](glossary:support) or [resistance](glossary:resistance). Brian Shannon popularised it.

It is the sum of price times volume since the anchor, over the volume since the anchor: the same average as
[VWAP](learn:vwap), which starts again at every session, but from one bar you pick.

## Formula

$$
\textcolor{#E91E63}{\mathrm{AVWAP}_t} = \frac{\sum_{i=a}^{t} p_i V_i}{\sum_{i=a}^{t} V_i}, \qquad t \ge a
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a$ | the anchor's bar | bar |
| $p$ | the source | price (default hlc3) |
| $V$ | the volume | shares |

The line is empty before the anchor and while the volume since it is 0. The sums start from zero at the anchor's
bar.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Anchor ($a$) | not placed (nothing is drawn until you pick a bar) | the drawing toolbar's tool, or the indicator's settings (`app/indicators/avwap.py`) |
| Source ($p$) | hlc3, $(H + L + C)/3$ | the indicator's settings |
| Warm-up | none: the line starts at the anchor's bar | |
| History loaded | all of it, back to the anchor | |

## Worked example
Four bars; the anchor is bar 1.

| Bar | H | L | C | $p$ (hlc3) | $V$ | $\sum pV$ | $\sum V$ | AVWAP |
|---|---|---|---|---|---|---|---|---|
| 0 | 12.5 | 11.6 | 11.9 | 12 | 500 | | | (before the anchor) |
| 1 | 10.5 | 9.6 | 9.9 | 10 | 100 | 1,000 | 100 | 10 |
| 2 | 11.4 | 10.6 | 11 | 11 | 300 | 4,300 | 400 | 10.75 |
| 3 | 9.5 | 8.6 | 8.9 | 9 | 100 | 5,200 | 500 | 10.4 |

Bar 2's heavy volume pulls the average toward 11; bar 3's light volume moves it only from 10.75 to 10.4. Bar 0 is
not in the sums at all: an anchor on bar 0 would start the line at 12, and it would stand at 11.2 on bar 3.

## How to read it
The chart shows one line, **AVWAP** (pink), from the anchor's bar on.

- **Price above the line:** the average buyer since the anchor is in profit. A pullback to the line often finds buyers.
- **Several anchors** (one from the low, one from the high) show where each group stands.

### How to place it
- Pick **Anchored VWAP (click a bar to anchor it)** in the drawing toolbar, then click a bar: the line starts there.
  Esc cancels.
- To move it, open its settings: the anchor shows as a date and **Pick on chart** chooses its bar again.
- **On another interval** the line starts at the first bar at or after the anchor (an anchor placed on daily bars starts
  at that day's first intraday bar). Before the first loaded bar there is no line: the sums from it are not known.

"At or after", never the bar before: a bar's value then never changes when later bars arrive (no
[lookahead](glossary:lookahead)).

## Evidence
There is no published evidence that a rule on the anchored VWAP earns a profit after costs. Shannon's book teaches it
from trading practice, without a statistical test.

The plain VWAP has a different, well-studied role: it is a benchmark for the cost of executing an order. Berkowitz,
Logue and Noser (1988) used the day's volume-weighted average price to measure how much institutions paid to trade on
the New York Stock Exchange. That makes VWAP a yardstick for a fill, not a forecast of the price.

On technical rules in general, Brock, Lakonishok and LeBaron (1992) found that simple moving-average and trading-range
rules beat buy-and-hold on the Dow Jones index from 1897 to 1986, and Sullivan, Timmermann and White (1999), with a
correction for data snooping, found that such rules lost their power after the mid-1980s.

## Decay
There is no study of the anchored VWAP's decay; there is no published edge to decay from. For published predictors
in general, McLean and Pontiff (2016) found returns 26% lower out of sample and 58% lower after publication, over 97
predictors in US stocks, and Chen and Velikov (2023) found that the average anomaly nets about 4 basis points a month
after costs and decay.

## Limits
- **The anchor is a choice.** Pick the bar before looking at what happened after it, or the line will seem to work.
- **No volume, no line** (indices and forex have no volume here).
- **Support is a story.** A "bounce" off the line is easy to see in hindsight and hard to count fairly; test it on
  anchors chosen by a fixed rule (every earnings day, every 52-week high) before trusting it.

## Where it comes from
- B. Shannon, *Maximum Trading Gains with Anchored VWAP*, 2023.
- S. A. Berkowitz, D. E. Logue and E. A. Noser, "The total cost of transactions on the NYSE", *Journal of Finance*
  43(1), 1988 (VWAP as an execution benchmark).
- W. Brock, J. Lakonishok and B. LeBaron, "Simple technical trading rules and the stochastic properties of stock
  returns", *Journal of Finance* 47(5), 1992.
- R. Sullivan, A. Timmermann and H. White, "Data-snooping, technical trading rule performance, and the bootstrap",
  *Journal of Finance* 54(5), 1999.
- R. D. McLean and J. Pontiff, "Does academic research destroy stock return predictability?", *Journal of Finance*
  71(1), 2016.
- A. Y. Chen and M. Velikov, "Zeroing in on the expected returns of anomalies", *Journal of Financial and
  Quantitative Analysis* 58(3), 2023.
- ChartLab: `app/indicators/avwap.py`, ADR 0152.
