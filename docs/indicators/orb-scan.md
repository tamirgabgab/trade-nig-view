# The ORB scan

The Scan tab (DT6) asks, for each symbol of the open watchlist (or the universe), where today's session stands
against its **opening range**: the high and low of its first minutes (15 at first) on 5m bars. The trigger is the
[Opening range](learn:opening-range) breakout the Trade plan's History tab plays, the same code.

## Two stages

1. **Closes (a necessary condition).** With $\bar C$ the highest close of the range bars (long; the lowest for a
   short), a session can trigger only if a closed bar after the range closed at or above it. The range's high is
   at least every range close, so a close above the high passes this first. A session that fails is never
   searched. The rows that pass are the *candidates*.
2. **Highs and lows: the trigger.** The first closed 5m bar after the range with

$$
C_t > H^{OR} \ (\text{long}),\qquad C_t < L^{OR} \ (\text{short}),\qquad V_t \ge x\,\bar V,\qquad
\tau_t + 5\,\text{min} \le E
$$

($\bar V$ the range bars' mean volume and $x$ the volume multiple, off at first; $E$ the end of the pre-trade
check's entry window, 15:30, moved as much by an early close: 12:30 on a 13:00 close). A close beyond the range
that fails the volume is not a trigger; a later bar may be, and until then the row says "closed beyond, volume
too low".

Shortcut, stated: ChartLab's bars arrive with their highs and lows, so the stages split the work, not the
downloads.

## The states

*Not open yet*, *Range forming*, *Waiting* (with the distance from the last close to the level, in %),
*Matched the rule* (the bar and its close), *Expired* (no trigger by the window's end; the window's last 5m bar lands a few seconds after its close, so a row
waits one bar's grace for it, and the tab scans until no row waits), *No data* (no bar of today:
a halt, a thin stock, or no data; the scan says it is partial). Only bars closed by now count, and each price shows
its age.

## Most traded first

The relative volume: today's volume to the last closed bar over the mean, over the 20 sessions before, of the
volume in the same span from their open. Or today's dollar volume $\sum C_t V_t$ (Settings):

$$
\text{RVOL} = \frac{\sum_{t \le \tau} V_{0,t}}{\frac{1}{N}\sum_{d=1}^{N} \sum_{t \le \tau} V_{d,t}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V_{d,t}$ | the volume of bar $t$ of session $d$ ($d = 0$ today) | shares |
| $\tau$ | today's last closed bar, as its place from the open; every past session is summed to the same place | bars |
| $N$ | the sessions averaged | 20 by default |

An RVOL of 2 means twice the usual volume by this time of day: more people are trading the symbol today, not that
its price will go anywhere. Symbols under the
liquidity minimum (a mean daily dollar volume of $5M over the same days) are left out, as are symbols that are not
US stocks or ETFs.

## Survivorship bias

The universe holds **today's** listed symbols only. Stocks that were delisted, merged or went bankrupt since are
missing from it, and their breakouts that failed with them are missing too. Any count of how often a setup worked
on today's universe therefore looks better than it was. The scan states this with every answer.

## Limits

The bars come through ChartLab's bar service: its cache, then the provider behind its token bucket, backoff and
circuit breaker, one symbol at a time, up to 200 symbols. A row matched a rule; it is not a buy and not advice.
Paper only.

- **A trigger is history, not a forecast.** Whether ORBs on a symbol paid after costs is the History tab's question
  ([Setup history](learn:setup-history)), with the same trigger.
- **Delayed data.** Alpaca's free SIP bars are 15 minutes late; each row's close shows its age, and an old one says
  so.
- **Only closed bars.** A bar beyond the range that has not closed is not a trigger: the state can change at the
  close.

Where it is on the screen: the guide's [Scan](learn:guide-chart#scan); the whole path of a day trade:
[Day trading](learn:day-trading).
