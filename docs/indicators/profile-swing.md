# The Swing profile

Hours to about ten days, decided on hourly bars, with the daily bars as context; positions are held overnight. This page says what the profile's numbers mean, what it typically costs, and how much history it needs.
The other profiles: [Day](learn:profile-day), [Position](learn:profile-position), [Long-term](learn:profile-long-term); and [Backtesting honestly](learn:backtesting-honestly) and
[Position sizing](learn:position-sizing).

## The profile
| Setting | Value |
|---|---|
| Decision bars | 1h |
| Context | 1D, once its bar has closed |
| Overnight | held |
| Trade cap | 10 a week by default (a parameter) |
| Reversal window $H$ | 70 decision bars (about ten sessions) |

## What the numbers mean
The engine measures every return from the capital, bar by bar; the annual figures scale them by the bars in a year:
seven hourly bars a US session, about 1,760 a year.

$$
\text{annual return} = \left(\frac{E_N}{E_0}\right)^{1/Y} - 1, \qquad
SR_{\text{annual}} = \frac{\bar r}{s_r}\sqrt{B}, \qquad B \approx 1{,}760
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
A round trip (an entry and its exit) costs about 0.1 % to 0.2 % with the commission and a little slippage. At 50 to 150
round trips a year that is about 5 % to 30 % a year before the rule earns anything:

$$
\text{cost a year} \approx n \cdot c_{\text{trip}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | round trips a year on this profile | 50 to 150 |
| $c_{\text{trip}}$ | the cost of one round trip | 0.1 % to 0.2 % |

Research reruns a backtest at no cost, at its own costs and at twice and four times them, and reports the break-even
cost (see [Costs](learn:backtesting-honestly#costs)).

## The history it needs
Yahoo keeps about 730 days of hourly bars; Alpaca's hourly bars reach back to 2016. Two years is a few hundred trades at best.

How precisely the trades pin down the average trade:

$$
\mathrm{SE}(\bar t) = \frac{s_t}{\sqrt{n_t}}, \qquad n_t \approx \left(\frac{2\, s_t}{\bar t}\right)^2 \text{ trades to see } \bar t \text{ at two standard errors}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar t$ | the mean net return of a trade | 0.1 % to 1 % |
| $s_t$ | the standard deviation of a trade's return | 2 % to 10 % |
| $n_t$ | the number of trades | |

A mean of 0.2 % a trade with a spread of 2 % needs about 400 trades. Two years of hourly bars give a few hundred trades: enough to see a strong edge, not a subtle one.

```lab
{"kind": "combo", "scenario": "reversal", "horizon": 7, "on": [0, 1], "interval": "1h", "rules": [{"label": "Close above SMA 50", "left": {"price": "close"}, "op": "gt", "right": {"indicator": {"id": "sma", "params": {"length": 50}}, "output": "ma"}}, {"label": "RSI 14 below 40", "left": {"indicator": {"id": "rsi", "params": {}}, "output": "rsi"}, "op": "lt", "right": {"value": 40}}]}
```

A pullback in an uptrend on hourly bars: each rule alone and both together.

## Pitfalls
- Overnight gaps: a stop does not protect from the open's gap.
- Hourly history is short: a walk-forward of three years in sample does not fit; shorten the windows.
- Earnings and news days move several percent at the open.

## Exercise
Run a walk-forward with 1 year in sample and 3 months out of sample: how many windows are there, and how did the chosen numbers move?
