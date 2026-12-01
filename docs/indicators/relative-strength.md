# Relative strength

One symbol against another, as a single line: is the sector beating the market, is the stock beating its sector, and
is that getting better or worse? (This is *not* the RSI oscillator, which compares a symbol with its own past.)

## What it answers

*"Since a given day, how much has this symbol gained on its benchmark, and which way is that going now?"*

A price chart of a strong stock in a strong market says little about the stock. Dividing by the benchmark removes
what the two share and leaves what is the symbol's own.

## Formula

### The line

$$
RS_t = 100 \cdot \frac{P_t / B_t}{P_0 / B_0}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | a day both the symbol and the benchmark traded; $t = 0$ is the first day shown | day index |
| $P_t$ | the symbol's price on day $t$ (adjusted close for total return, close for price return) | its currency |
| $B_t$ | the benchmark's price on day $t$, on the same basis | its currency |
| $RS_t$ | the relative strength: 100 on the first day | around 100; 110 = gained 10 % on the benchmark |

Only the days both have are used. New York trades Monday to Friday; Tel Aviv traded Sunday to Thursday until 2026 and
has its own holidays. The two series are first cut to their common days and only then compared, so a move from
Thursday to Monday is set against the same Thursday to Monday on the other side.

### The trend

$$
\beta_t = \frac{\sum_{k=0}^{W-1} (k - \bar k)\,\ln RS_{t-W+1+k}}{\sum_{k=0}^{W-1} (k - \bar k)^2},
\qquad \bar k = \frac{W-1}{2}, \qquad T_t = e^{\beta_t (W-1)} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $W$ | the window: the number of common days fitted | 63 by default (a quarter); 21 or 126 on choice |
| $k$ | a day's place inside the window, $0$ the oldest | $0 \dots W-1$ |
| $\beta_t$ | the slope of the least-squares line through $\ln RS$ over the window | per day; about $\pm 0.001$ |
| $T_t$ | the fitted line's change from the window's first day to its last | a fraction; up above +1 %, down below −1 %, flat between |

The logarithm makes the slope a rate: a line rising 1 % a week has the same slope at $RS = 80$ and at $RS = 140$.
$T_t$ does not depend on the day the line was rebased at. It is empty for the first $W-1$ common days.

### Two currencies

$$
P^{\text{USD}}_t = \frac{P^{\text{ILS}}_t}{X_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P^{\text{ILS}}_t$ | a Tel Aviv share's price on day $t$ | shekels |
| $X_t$ | the dollar's price in shekels on day $t$ (the symbol USDILS) | about 3 to 4 |
| $P^{\text{USD}}_t$ | the share's price in dollars, used against a dollar benchmark | dollars |

A Tel Aviv share is set against the TA-35 index in shekels by default. Against SPY it is first taken to dollars, on
the days the share, the rate and SPY all have.

## Worked example

XLK and SPY on three days:

| Day | XLK | SPY | XLK / SPY | $RS$ |
|---|---|---|---|---|
| 0 | 200.00 | 500.00 | 0.4000 | 100.0 |
| 1 | 210.00 | 505.00 | 0.4158 | 104.0 |
| 2 | 207.90 | 520.00 | 0.3998 | 100.0 |

On day 1 XLK rose 5 % and SPY 1 %: XLK gained about 4 % on the market, and the line is at 104. On day 2 XLK fell 1 %
while SPY rose 3 %: the gain is gone, and the line is back at 100 although XLK is still above where it started.

A trend over $W = 3$ days with $\ln RS = 0,\ 0.01,\ 0.03$: the slope is
$\big((-1)(0) + (0)(0.01) + (1)(0.03)\big) / 2 = 0.015$ a day, and $T = e^{0.015 \times 2} - 1 = +3.05\ \%$.

## How to read it

- **Above 100** the symbol has gained on its benchmark since the first day shown; **below**, it has lost ground.
- **The slope matters more than the level.** The level depends on where the range starts: change the range and 100
  moves. A rising line is leadership whatever the level.
- **A rising line in a falling market** means the symbol fell less. Relative strength is not a profit.
- **The trend** summarises the last $W$ days in one number. A positive trend after a long decline of the line is an
  early turn; it is also the noisiest moment to read it.

## Where it comes from

The ratio line is one of the oldest tools of sector analysis; indexing it to 100 at a start date is the usual way to
make lines with different price levels comparable. The trend is an ordinary least-squares fit, used here on the
logarithm so that it measures a rate of gain on the benchmark.

## Limits

- **The first day decides the level.** Two ranges give two levels for the same day; only changes are comparable.
- **Against an index it is a price comparison.** An index pays no dividends, so both sides use closes there,
  whichever basis is chosen.
- **In dollars the exchange rate is part of the answer.** A Tel Aviv share can gain on SPY only because the shekel
  rose. The view says when a line was converted.
- **Fewer common days.** Before 2026 Tel Aviv and New York shared four days a week; a 63-day window there spans about
  sixteen weeks, not thirteen.
- **A fitted line lags.** The trend turns after the line does, by roughly half the window.
