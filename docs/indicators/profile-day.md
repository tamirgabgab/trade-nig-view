# The Day profile

In and out within the session: minutes to hours, flat at every close. Decisions on 5-minute (or 15-minute) bars, with the hourly and daily bars as context. This page says what the profile's numbers mean, what it typically costs, and how much history it needs.
The other profiles: [Swing](learn:profile-swing), [Position](learn:profile-position), [Long-term](learn:profile-long-term); and [Backtesting honestly](learn:backtesting-honestly) and
[Position sizing](learn:position-sizing).

## The profile
| Setting | Value |
|---|---|
| Decision bars | 5m (default) or 15m |
| Context | 1h and 1D, each once its bar has closed |
| Overnight | never: flat at each session's own close (13:00 on a half day) |
| New entries | none in the last 15 minutes of the session |
| Trade cap | 10 a day by default (a parameter) |
| Reversal window $H$ | 12 decision bars |

## What the numbers mean
The engine measures every return from the capital, bar by bar; the annual figures scale them by the bars in a year:
78 five-minute bars a US session, about 19,600 a year (6,550 on 15-minute bars).

$$
\text{annual return} = \left(\frac{E_N}{E_0}\right)^{1/Y} - 1, \qquad
SR_{\text{annual}} = \frac{\bar r}{s_r}\sqrt{B}, \qquad B \approx 19{,}600
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E_0$, $E_N$ | the equity at the start (the capital) and at the end | currency |
| $Y$ | the years from the first bar traded to the last | years |
| $\bar r$, $s_r$ | the mean and the standard deviation of the bar returns | per bar |
| $B$ | bars a year on this profile's decision interval | bars |

The same rule on shorter bars has more bars a year: its per-bar edge must be smaller to give the same annual figure, and
its costs come more often.

## Typical costs
A round trip (an entry and its exit) costs about 0.1 % to 0.3 % with the commission and a little slippage. At 250 to 1,000
round trips a year that is about 25 % to 300 % a year before the rule earns anything:

$$
\text{cost a year} \approx n \cdot c_{\text{trip}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | round trips a year on this profile | 250 to 1,000 |
| $c_{\text{trip}}$ | the cost of one round trip | 0.1 % to 0.3 % |

Research reruns a backtest at no cost, at its own costs and at twice and four times them, and reports the break-even
cost (see [Costs](learn:backtesting-honestly#costs)).

## The history it needs
Minute bars are collected day by day (and, with Alpaca, back to 2016). Yahoo keeps only about 60 days of 5-minute bars, so the depth depends on what was collected.

How precisely the trades pin down the average trade:

$$
\mathrm{SE}(\bar t) = \frac{s_t}{\sqrt{n_t}}, \qquad n_t \approx \left(\frac{2\, s_t}{\bar t}\right)^2 \text{ trades to see } \bar t \text{ at two standard errors}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar t$ | the mean net return of a trade | 0.1 % to 1 % |
| $s_t$ | the standard deviation of a trade's return | 2 % to 10 % |
| $n_t$ | the number of trades | |

A mean of 0.2 % a trade with a spread of 2 % needs about 400 trades. A few hundred trades come in months; the risk is the opposite one: so many trades that costs, not the rule, decide the result.

```lab
{"kind": "event", "indicator": "rsi", "output": "rsi", "op": "lt", "value": 30, "range": [5, 50], "horizon": 7, "scenario": "range", "interval": "1h"}
```

Hourly bars in sessions (seven a session): the nearest the labs come to a day trader's bars. Watch how small the edge is next to a round trip's cost.

## Pitfalls
- Slippage dominates: a few basis points a fill is the whole edge of many intraday rules.
- The open and the close are special: gaps at the open, and a forced exit at the close.
- Minute bars of a symbol may be few: check the bars count of the run before trusting it.

## Exercise
Run a backtest of an intraday rule at 0.05 % and at 0.2 % a fill (with 5 bps of slippage): what is left?
