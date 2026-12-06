# Bull flag

A built-in daily rule (DT6): a pole (a rise), a tight flag (closes in a narrow range), then a close above the flag.
Read on closes only.

## The rule

With the pole's $p$ bars (10), the flag's $f$ bars (5), the rise $r$ % (10) and the flag's range $w$ % (5):

$$
\frac{C_{t-f}}{C_{t-f-p}} - 1 > \frac{r}{100}, \qquad
\frac{\max_{1 \le j \le f} C_{t-j}}{\min_{1 \le j \le f} C_{t-j}} - 1 \le \frac{w}{100}, \qquad
C_t > \max_{1 \le j \le f} C_{t-j}
$$

The pole runs from $C_{t-f-p}$ to the flag's first close $C_{t-f}$; the flag is the $f$ closes before $t$, and the
breakout is a close above the flag's highest close. It is false for $t < f + p$ and on a missing close. Every
value uses closes up to $t$ only.

## Shortcuts, stated

- Closes, not highs and lows: a flag whose wicks poke out of the range still counts.
- The pole is one ratio, not a straight run: a pole that rose, fell and rose again counts the same.
- The rule fires on every bar it holds; a close above the flag that keeps rising fires again only while the five
  closes before it stay inside the range.

A matched rule is not a buy and not advice. Paper only.

Parameters: **Pole bars**, **Flag bars**, **Rise %**, **Range %**.
