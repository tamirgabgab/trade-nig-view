# The Long-term profile

Weeks to months, decided on weekly (or monthly) bars, with the monthly bars as context: few trades, each held long. This page says what the profile's numbers mean, what it typically costs, and how much history it needs.
The other profiles: [Day](learn:profile-day), [Swing](learn:profile-swing), [Position](learn:profile-position); and [Backtesting honestly](learn:backtesting-honestly) and
[Position sizing](learn:position-sizing).

## The profile
| Setting | Value |
|---|---|
| Decision bars | 1W (default) or 1M |
| Context | 1M, once its month has closed: from the first week that starts after it (a week that spans a month's end still reads the month before) |
| Overnight | held |
| Trade cap | 12 a year by default (a parameter) |
| Reversal window $H$ | 12 decision bars |

## What the numbers mean
The engine measures every return from the capital, bar by bar; the annual figures scale them by the bars in a year:
52 weekly bars a year (12 monthly).

$$
\text{annual return} = \left(\frac{E_N}{E_0}\right)^{1/Y} - 1, \qquad
SR_{\text{annual}} = \frac{\bar r}{s_r}\sqrt{B}, \qquad B \approx 52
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
A round trip (an entry and its exit) costs about 0.1 % with the commission and a little slippage. At 2 to 12
round trips a year that is about 0.2 % to 1.2 % a year before the rule earns anything:

$$
\text{cost a year} \approx n \cdot c_{\text{trip}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | round trips a year on this profile | 2 to 12 |
| $c_{\text{trip}}$ | the cost of one round trip | 0.1 % |

Research reruns a backtest at no cost, at its own costs and at twice and four times them, and reports the break-even
cost (see [Costs](learn:backtesting-honestly#costs)).

## The history it needs
Weekly bars from decades of daily history: 20 years is about 1,000 weeks, but only some tens of trades.

How precisely the trades pin down the average trade:

$$
\mathrm{SE}(\bar t) = \frac{s_t}{\sqrt{n_t}}, \qquad n_t \approx \left(\frac{2\, s_t}{\bar t}\right)^2 \text{ trades to see } \bar t \text{ at two standard errors}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar t$ | the mean net return of a trade | 0.1 % to 1 % |
| $s_t$ | the standard deviation of a trade's return | 2 % to 10 % |
| $n_t$ | the number of trades | |

A mean of 0.2 % a trade with a spread of 2 % needs about 400 trades. Tens of trades cannot separate skill from luck; lean on the comparison with buy-and-hold, the watchlist and the shuffled copies.

```lab
{"kind": "combo", "scenario": "uptrend", "horizon": 20, "on": [0], "rules": [{"label": "Close above SMA 200", "left": {"price": "close"}, "op": "gt", "right": {"indicator": {"id": "sma", "params": {"length": 200}}, "output": "ma"}}]}
```

The classic long-term filter on daily bars: the time above the line and the return after it.

## Pitfalls
- Buy-and-hold is a hard benchmark: few long-term rules beat it after costs and taxes.
- A weekly bar forms all week: the screener and the replay use the last closed week.
- The trade cap counts a calendar year.

## Exercise
Run a strategy on weekly bars over the watchlist: on how many symbols did it beat buy-and-hold?
