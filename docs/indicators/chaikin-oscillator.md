# Chaikin Oscillator (`chaikin_osc`)

Marc Chaikin's oscillator is a fast [EMA](learn:ema) of the [A/D line](learn:accdist) minus a slow one: the A/D
line's momentum, as [MACD](learn:macd) is the price's. It describes the volume within the bars; it is not evidence
of an edge. Paper only; not investment advice.

## What it answers
Does the A/D line stand above its slightly longer average (above 0: money came in lately) or below it (below 0)?

## Formula
$$
\mathrm{CO}_t = \mathrm{EMA}_f(\mathrm{AD})_t - \mathrm{EMA}_s(\mathrm{AD})_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{AD}_t$ | the A/D line | shares |
| $\mathrm{EMA}_n$ | the exponential average, $\alpha = 2/(n+1)$, seeded by the SMA of its first $n$ values | shares |
| $f$, $s$ | the fast and the slow length | bars (defaults 3 and 10) |
| $\mathrm{CO}_t$ | the oscillator | shares, around 0 |

The A/D line's level depends on where the history starts, but that constant cancels in the difference, so the
oscillator does not depend on it (only the averages' seeds do, and they fade).

## Defaults

| Setting | Default | Where |
|---|---|---|
| Fast length ($f$) | 3 | the indicator's settings (`app/indicators/chaikin_osc.py`) |
| Slow length ($s$) | 10 | |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $\max(f, s) - 1$ | |

## Worked example
The A/D line of the A/D page, 100, −100, −100, −100, −50, with $f = 1$ (the line itself) and $s = 2$
($\alpha = 2/3$, seeded on bars 0 and 1 by their mean, 0):

| Bar | A/D | EMA 2 | Oscillator |
|---|---|---|---|
| 1 | −100 | 0 | −100 |
| 2 | −100 | −66.67 | −33.33 |
| 3 | −100 | −88.89 | −11.11 |
| 4 | −50 | −62.96 | 12.96 |

## How to read it
In its own pane: the **Chaikin Osc** (pink), with a zero line.

- **Crossing above 0:** the A/D line turned up against its recent average; **below 0**, down.
- **A divergence** from the price is read as in A/D, but sooner and noisier.
- Its scale is shares, so compare a symbol's oscillator only with its own past.

## Limits
- **It inherits A/D's blind spots** (gaps, volume quality) and adds the averages' lag.
- **The seeds.** TA-Lib's `ADOSC` seeds both averages with the first A/D value where ChartLab (as TradingView's EMA
  here) seeds with an SMA: the two agree once the seeds have faded, after a few dozen bars.
- **Costs.** Judge any rule built on it after costs and slippage.

## Where it comes from
- M. Chaikin's Chaikin Oscillator.
- TradingView's built-in "Chaikin Oscillator" (`ta.ema(ta.accdist, 3) - ta.ema(ta.accdist, 10)`); TA-Lib's `ADOSC`.
- ChartLab: `app/indicators/chaikin_osc.py`, `docs/LK_PLAN.md` (LK1).
