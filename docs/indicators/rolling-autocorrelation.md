# Rolling Autocorrelation (`autocorr`)

The lag-1 autocorrelation asks whether a bar's move says anything about the next one. Above 0, a rise tended to be
followed by a rise and a fall by a fall; below 0, moves tended to reverse. On liquid stocks it is usually inside the
noise, and the band shows it. It is not evidence of an edge. Paper only; not investment advice.

## What it answers
Did the moves of the last quarter carry into the next bar, or bounce back?

## Formula
The correlation of the last $n$ pairs of neighbouring log returns, each side about its own mean:

$$
\rho_t = \mathrm{corr}\big(r_{t-k},\; r_{t-1-k}\big)_{k = 0 \dots n-1}, \qquad \text{band} = \pm\frac{1.96}{\sqrt n}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_t$ | the log return $\ln(C_t / C_{t-1})$ | about ±0.02 a day |
| $n$ | the window, in pairs | bars (default 63) |
| $\rho_t$ | the line | −1 to 1, mostly within ±0.3 |
| band | where 95 % of the values fall when the returns are independent | ±0.25 for 63 |

## Defaults

| Setting | Default | Where |
|---|---|---|
| Window | 63 (at least 3) | the indicator's settings (`app/indicators/autocorr.py`) |
| Band | 95 % | two dashed lines, following the window |
| Warm-up | from bar $n + 1$ (64) | a pair needs three closes |

## Worked example
With $n = 3$ and returns of 1, 2, 4 and 3 %: the pairs (now, before) are (2, 1), (4, 2) and (3, 4). The deviations are
−1, 1, 0 and −4/3, −1/3, 5/3, their products sum to 1 and their squares to 2 and 14/3, so
$\rho = 1/\sqrt{2 \cdot 14/3} = 0.33$. The band is ±1.13: three pairs say nothing.

## How to read it
In its own pane: the **Autocorrelation** line (blue), a zero line and the two dashed lines of the band.

- **Above the upper line:** moves carried on; following the last move worked in that window.
- **Below the lower line:** moves reversed; fading the last move did.
- **Inside the band:** noise, however the line wiggles.

In an alert the band can be read as well: `autocorr(63).autocorr > autocorr(63).upper`.

## Limits
- **One window in twenty is outside the band by luck,** and neighbouring windows share almost all their bars, so an
  excursion lasts for weeks.
- **A large move weighs a lot:** two big days in a row are enough to pull the line.
- **A slight lean below 0:** with independent returns the average is about $-1/n$, not 0.
- **Only the next bar.** Momentum over months does not show here; see the
  [variance ratio](learn:market-regime), which tests several horizons at once.
- **No value** where the returns did not vary, and while a price that is not positive is in the window.

## Where it comes from
- M. S. Bartlett, *On the theoretical specification and sampling properties of autocorrelated time-series*, 1946: the
  $1/\sqrt n$ of the band.
- ChartLab: `app/indicators/autocorr.py`, ADR 0213; checked against pandas' `rolling(n).corr`.
