# The Position profile

Days to weeks, decided on daily bars with the weekly trend as context: the profile most rules on these pages are written for. This page says what the profile's numbers mean, what it typically costs, and how much history it needs.
The other profiles: [Day](learn:profile-day), [Swing](learn:profile-swing), [Long-term](learn:profile-long-term); and [Backtesting honestly](learn:backtesting-honestly) and
[Position sizing](learn:position-sizing).

## The profile
| Setting | Value |
|---|---|
| Decision bars | 1D |
| Context | 1W, once its week has closed |
| Overnight | held |
| Trade cap | 10 a month by default (a parameter) |
| Reversal window $H$ | 20 decision bars (about a month) |

## What the numbers mean
The engine measures every return from the capital, bar by bar; the annual figures scale them by the bars in a year:
about 252 daily bars a year.

$$
\text{annual return} = \left(\frac{E_N}{E_0}\right)^{1/Y} - 1, \qquad
SR_{\text{annual}} = \frac{\bar r}{s_r}\sqrt{B}, \qquad B \approx 252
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
A round trip (an entry and its exit) costs about 0.1 % with the commission and a little slippage. At 10 to 40
round trips a year that is about 1 % to 4 % a year before the rule earns anything:

$$
\text{cost a year} \approx n \cdot c_{\text{trip}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | round trips a year on this profile | 10 to 40 |
| $c_{\text{trip}}$ | the cost of one round trip | 0.1 % |

Research reruns a backtest at no cost, at its own costs and at twice and four times them, and reports the break-even
cost (see [Costs](learn:backtesting-honestly#costs)).

## The history it needs
Daily bars reach decades back (often 20 years or more), so a walk-forward of 3 years in sample and 1 out has many windows.

How precisely the trades pin down the average trade:

$$
\mathrm{SE}(\bar t) = \frac{s_t}{\sqrt{n_t}}, \qquad n_t \approx \left(\frac{2\, s_t}{\bar t}\right)^2 \text{ trades to see } \bar t \text{ at two standard errors}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar t$ | the mean net return of a trade | 0.1 % to 1 % |
| $s_t$ | the standard deviation of a trade's return | 2 % to 10 % |
| $n_t$ | the number of trades | |

A mean of 0.2 % a trade with a spread of 2 % needs about 400 trades. At 20 trades a year, the 400 trades that pin down a small edge take twenty years: test on the whole history, and on the watchlist.

```lab
{"kind": "combo", "scenario": "uptrend", "horizon": 20, "on": [0, 1], "rules": [{"label": "Close above SMA 50", "left": {"price": "close"}, "op": "gt", "right": {"indicator": {"id": "sma", "params": {"length": 50}}, "output": "ma"}}, {"label": "SMA 50 above SMA 200", "left": {"indicator": {"id": "sma", "params": {"length": 50}}, "output": "ma"}, "op": "gt", "right": {"indicator": {"id": "sma", "params": {"length": 200}}, "output": "ma"}}]}
```

Two trend filters on daily bars, alone and together. Change the scenario to Random walk: a trend rule has nothing to
follow there.

## Pitfalls
- A rule that worked in one decade: look at the years table of a research, not only the total.
- Adjusted prices move past levels with every dividend: a fixed price level in a rule is not what traders saw.
- Few trades a year make the Sharpe ratio noisy: compare with the Deflated Sharpe.

## Exercise
Run the example strategy's research, then its walk-forward: did the out-of-sample annual return keep half of the in-sample one?
