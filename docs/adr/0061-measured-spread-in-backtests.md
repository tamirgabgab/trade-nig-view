# ADR 0061 — The measured spread in backtests, and indicators over the provisional bars (A4b)

- Status: Accepted (2026-11-30); the corporate-actions part is added when the user's recording is in

## Context
A2b measures each symbol's bid-ask spread by time of day (ADR 0055) and left the backtester alone; B3's cost model
charges a fixed slippage (ADR 0046), which is too little at the open and too much at midday. A4b connects the two.
The user chose (2026-11-30): which spread is charged is a setting of the run (quoted by default, or what trades
paid); a fill in the session's first bar is a market order and pays the 09:30 slot (ADR 0055: the market right after
the opening auction); an earlier year is charged the recent shape of the day scaled to that year; and indicators run
over the provisional bars.

## Decision
**The measured spread**
- **A cost setting**, `settings.spread`: `off`, `quoted` (the bid-ask gap, what a market order crosses) or `paid`
  (the median of what price-setting trades paid against the mid, lower). The API's default is `off`, so a stored
  research, idea, practice or leaderboard run means what it meant; the Strategy tab sends `quoted` for a new run.
- **The curve** (`SpreadCurve`, `app/data/spread_profile.py`). At an instant :math:`\tau` of year :math:`Y` inside
  a regular session the spread is :math:`s(\tau) = b(\mathrm{slot}(\tau)) \cdot m_Y / m_{recent}` bps: :math:`b` the
  median of the 20 recent sessions at each of the 23 marks, linear between marks (an instant's slot is a mark's: its
  distance from the open, or to the close in the last half hour, so a half day uses the closing slots);
  :math:`m_Y` the median of every sample of year :math:`Y` (one session a quarter since 2016) and :math:`m_{recent}`
  that of the recent sessions :math:`b` came from, not of the latest calendar year (in January that year holds one or
  two sessions). A year without samples takes the nearest year's ratio.
- **A fill pays half of it**, against the order, a fraction of its price, on top of the other costs. It is evaluated
  at the fill's instant, not the bar's start: the bar's open for a fill at the open, the bar's end for a fill at the
  close, and for a stop or a target hit inside the bar the wider of the two ends (when it was hit is not known). A gap
  through a level fills at the open and pays the open's.
- **Only intraday bars, only with a ready table.** Daily and longer bars pay none: their fills are the auctions.
  A symbol's table is ready when every mark of a full day has a value of the chosen column on 5 of the recent
  sessions; until then its fills pay none, the run says so, and the symbol is queued to be sampled (the A2b worker,
  about 25 minutes), so a later run finds the table.
- **Frozen for a request.** A symbol's curve is read once per request (or leaderboard job) and kept, so the runs of a
  sweep or a walk-forward are charged alike although the table is filling meanwhile. The run's answer carries what
  was applied: the column, the number of recent sessions and the newest of them (`spread`; null when none), per
  symbol in a watchlist run.
- **Everywhere the engine runs:** the single run, the sweep, the walk-forward, the luck check, research, ideas,
  practice, watchlist runs and the leaderboard take the same setting. Buy-and-hold pays it at its two fills.
- **Not in the decisions.** The reversal and conflict decisions and the hindsight price a fill at its proportional
  fixed costs, as with the slippage by range (ADR 0046): the measured spread needs the trade's bar.
- **Verified:** the golden model has the term, written apart, and the engine equals it on 400 random cases with and
  without a spread; four mutants of the engine's term are caught (the narrower end for a level, a gap charged as a
  close, an entry at a close charged as an open, the sign). Hand vectors of each kind of fill and of the curve; the
  property that a dearer cost never raises the final equity covers a wider spread too.

**Indicators over the provisional bars**
- A compute request names the chart's last bar as its end (`before`), and the provisional tail was attached only to
  a request without `before`: on an Alpaca minute chart the lines stopped at SIP's last bar, about 15 minutes back,
  since A1. Now a request that reaches past the stored bars gets the tail too; a page of older bars does not. The
  values on provisional bars are recomputed as SIP replaces them (each new bar is a new request).

## Consequences
- A Day backtest pays a spread that follows the day: wide at the open, narrow at midday. Results of intraday runs
  from the tab change once a symbol's table is sampled, and the run's note says what was charged.
- **Results move with the table.** The 20 recent sessions roll forward every day, so the same run can differ a
  little from one day to the next; the answer names the sessions behind it.
- **The first run of a symbol pays none** (no table yet) and starts its sampling; the note says to run again.
- **A level inside a bar pays the wider end**, a deliberate overcharge of at most the difference between the bar's
  two ends.
- The leaderboard's own defaults stay as they were (a fixed slippage). Its configuration accepts the setting through
  the API; the board has no control for it yet.
