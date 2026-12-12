# Relative volume by time of day (`rvol`)

Is this bar busy for this time of day? RVOL compares each bar's volume with the same time of day in the previous
sessions, so 2 means twice the usual for that minute. It describes volume; it is not evidence of an edge. Paper only;
not investment advice.

## What it answers
How unusual is this bar's [volume](glossary:volume), against what is normal at this time of day for this symbol?
Volume follows a U shape through the session: heavy at the open and the close, light at midday. A raw volume of
100,000 can be quiet at 09:30 and loud at 12:30. Day traders read a high RVOL as interest (news, a breakout) and a low
one as a move nobody joins.

It is the bar's volume over the mean volume of the last $N$ bars that opened at the same wall-clock time, in the
exchange's time zone, before this one: the same minute of the previous $N$ sessions. Today's own bars are not in the
baseline.

## Formula

$$
\textcolor{#26A69A}{\mathrm{RVOL}_t} = \frac{V_t}{\frac1N \sum_{j=1}^{N} V_{t_j}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V$ | the bar's volume | shares |
| $t_1, \ldots, t_N$ | the last $N$ earlier bars at the same time of day | bars |
| $N$ | the sessions | default 20 |
| $\mathrm{RVOL}$ | relative volume | 1 = usual; often 0.3–5 |

The value is empty while fewer than $N$ earlier bars of the same time of day are loaded, and where their mean volume
is 0. On daily and longer bars every bar is its own slot: the baseline is the previous $N$ bars.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Sessions ($N$) | 20 | the indicator's settings (`app/indicators/rvol.py`) |
| Time of day in | By exchange (the symbol's time zone) | the indicator's settings (or New York, Jerusalem, UTC) |
| Level | 1 | drawn in the pane |
| Warm-up | $N$ sessions (on intraday bars, each time of day needs its own $N$ earlier bars) | |

## Worked example
Take $N = 3$ on 5-minute bars of a US stock.

- **The 09:35 bar** traded 150,000 shares. The 09:35 bars of the three previous sessions traded 100,000, 120,000 and
  80,000: a mean of 100,000. RVOL is $150{,}000 / 100{,}000 = 1.5$.
- **The 12:30 bar** traded 40,000 shares. The 12:30 bars of the three previous sessions traded 20,000, 25,000 and
  15,000: a mean of 20,000. RVOL is $40{,}000 / 20{,}000 = 2$.

The midday bar has under a third of the opening bar's volume, yet it is the more unusual of the two: twice its
time's usual against one and a half times.

## How to read it
The pane shows **RVOL** as a histogram, with the level 1.

- **Over 1** (the level): busier than usual for this time. Over 2 to 3 is unusual.
- **Daylight saving time** does not shift the baseline: the time of day is the exchange's wall clock.
- **Half-days and empty minutes** have no bar: the baseline then reaches back to earlier sessions until it has $N$
  bars.
- **On daily bars** every bar is its own slot: RVOL is the day's volume over the mean of the previous $N$ days.
- **Warm-up:** $N$ sessions (on intraday bars, each time of day needs its own $N$ earlier bars).

### Differences vs TradingView
TradingView's "Relative Volume at Time" compares the volume accumulated since the open; ChartLab's compares each bar
on its own (the user's choice, ADR 0152).

## Evidence
There is no published evidence that a rule on intraday RVOL earns a profit after costs.

The closest study is on daily and weekly volume. Gervais, Kaniel and Mingelgrin (2001) found, in US stocks, that
stocks with unusually high trading volume over a day or a week tend to rise over the following month: the
"high-volume return premium". Their measure compares a stock's volume with its own recent history, like ChartLab's
RVOL on daily bars; it is not the time-of-day comparison on intraday bars, which has no published test of its own.

On technical rules in general, Brock, Lakonishok and LeBaron (1992) found that simple moving-average and trading-range
rules beat buy-and-hold on the Dow Jones index from 1897 to 1986, and Sullivan, Timmermann and White (1999), with a
correction for data snooping, found that such rules lost their power after the mid-1980s.

## Decay
There is no study of the decay of intraday RVOL rules. For published predictors in general, McLean and Pontiff
(2016) found returns 26% lower out of sample and 58% lower after publication, over 97 predictors in US stocks, and
Chen and Velikov (2023) found that the average anomaly nets about 4 basis points a month after costs and decay.

## Limits
- **Thin history.** Minute bars reach back only as far as the data source keeps them; with fewer than $N$ sessions
  loaded the line is empty.
- **Events.** An index rebalance or an expiry day lifts every symbol's RVOL at once.
- **A different question.** The published premium is about the next month, on daily or weekly volume; a day trade on
  a busy minute is not what it measured.
- **Costs.** A busy bar is often a fast one: the fill can be well away from the price on the screen.

## Where it comes from
- S. Gervais, R. Kaniel and D. H. Mingelgrin, "The high-volume return premium", *Journal of Finance* 56(3), 2001.
- W. Brock, J. Lakonishok and B. LeBaron, "Simple technical trading rules and the stochastic properties of stock
  returns", *Journal of Finance* 47(5), 1992.
- R. Sullivan, A. Timmermann and H. White, "Data-snooping, technical trading rule performance, and the bootstrap",
  *Journal of Finance* 54(5), 1999.
- R. D. McLean and J. Pontiff, "Does academic research destroy stock return predictability?", *Journal of Finance*
  71(1), 2016.
- A. Y. Chen and M. Velikov, "Zeroing in on the expected returns of anomalies", *Journal of Financial and
  Quantitative Analysis* 58(3), 2023.
- ChartLab: `app/indicators/rvol.py`, ADR 0152, `docs/QB_PLAN.md` (QB6).
