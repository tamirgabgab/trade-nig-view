# ADR 0074 — Official auctions: each session's official open and close, fills there as an option, and their share of the day (E7)

- Status: Accepted (2026-12-01)

## Context
A US stock's session opens and closes with an auction at its listing exchange: one print at one price, the
official open and close. A market-on-open or market-on-close order fills there, with no spread to cross, and a
growing part of the day's volume meets at the close. The backtester filled a session's ends at the bar's open and
close, paying half the measured spread (ADR 0055). E7 of `docs/SECTORS_PLAN.md` asks for the auctions from
Alpaca's market data (the same host as ever, `data.alpaca.markets`: `test_alpaca_safety.py` is unchanged). The
user chose (2026-12-01): the opening and the closing auction, at every interval, as a cost setting whose default
leaves every run as it was; the listing exchange's official price; a session whose auction is missing falls back
to the regular fill (half spread included when on), counted with its reason in the run's note; an indicator of
the opening and closing auctions' share of the day's volume, in its own pane, on daily bars, with the full DUT
harness and no frontend change; and the history in the backfill queue from 2016, for every US symbol,
automatically, with a column in the Backfill table like the daily bars.

## Decision
**The official price** (`app/data/auctions.py`)
- **Alpaca's `/v2/stocks/auctions`** (feed `sip`) lists a day's opening and closing prints of every venue, each
  with its venue (`x`), condition (`c`), price and size. The official open is the **listing exchange's** (the
  universe's `exchange`, mapped to Alpaca's venue code: NYSE `N`, Nasdaq `Q`, NYSE Arca `P`, NYSE American `A`,
  Cboe BZX `Z`): its official price (condition `Q` at the open, `M` at the close), else its auction print (`O`,
  `6`); the size is the print's. Another venue's print is never the official one. A price of 0 is none.
- **Unverified against real responses here** (the cloud reaches no Alpaca host).
  `scripts/alpaca_auctions_probe.py` checks the rule on the user's machine: the condition codes over 60 days,
  four candidate rules against Yahoo's and Alpaca's daily open and close, the depth (2016 on), the paging, and
  the auctions' share of the volume. The constants above change with its output if it disagrees.
- **Split-adjusted like the bars**: prices divided by the later splits' factor of their day (Alpaca's daily
  bars, as the seconds and the order flow), sizes multiplied, the factor stored with the row; once a run of the
  app each stored day's factor is read again before a symbol's next download, and a changed one rescales it.

**What is downloaded** (`app/data/auction_service.py`, `app/data/cache/auction_cache.py`)
- **Every US stock and ETF on a known listing exchange**, from 2016 (`HISTORY_START`) to the last session closed
  the SIP delay ago: the newest year first, then each new session, then a year further back a step to 2016. What
  was asked is one unbroken span a symbol (`auction_spans`); a day inside it without a row had none.
- **A job of the backfill queue** (ADR 0066), kind `auctions`, a year a job: after the corporate actions,
  whether or not the intraday backfill runs (like the daily bars), as background calls behind the charts, under
  the queue's lock, with its back-off and its error on the row. The app's queue wakes for each new session's
  close plus the delay (with the order flow's wake, now one function); `scripts/backfill` ends when nothing is
  left. The Backfill table has an **Auctions** column: the year reached, complete at 2016.
- **Stored in the bar cache's file**, a row a session (official open and close, their sizes, the factor): about
  10,000 rows a symbol for ten years.

**What a bar carries** (`BarFrame.auction`, `app/data/auctions.place`)
- **One optional column on the frame** (open price, open size, close price, close size), attached by
  `BarService` after the window is cut, to every interval's bars (the daily path now attaches too, as the
  intraday one did for the order flow), so the chart, the backtest, replay and Python strategies read the same
  numbers.
- **Where a bar meets an auction**: a daily or longer bar opens at its first session's opening auction and closes
  at its last session's closing one; an intraday bar opens at one when it starts at its session's open, and
  closes at one when it ends at its session's close (the NYSE calendar, half days included). Any other bar
  meets none. The sizes are given on daily bars only.
- **Dividend-adjusted like the bars** where they are (the backtest's and the chart's default, `app/data/adjust`):
  the prices times their day's dividend factor (the day's daily `adj_close / close`), the sizes unchanged. (Found
  by the round's review: placed split-adjusted only, they sat a price level away from the bars before a later
  dividend.)

**The auction fills** (`Settings.auction_fills`, `BacktestSettings.auction_fills`, default off)
- **A fill at a session's open takes its official opening price and one at its close its official closing
  price**, in place of the bar's, and pays **no half spread** there; the marks, the gap stops, the decisions and
  the end-of-run close read the same prices. Commission and slippage are as set. Buy-and-hold follows the
  setting.
- **A session end without a stored auction** fills at the bar's own price, as without the setting, and is
  counted by why: the symbol has no auctions (not a US stock or ETF), the day is before 2016, or it is not
  downloaded yet, once the fill is made (an entry that opens nothing is none). The response's `auction_note`
  says how many and why (null when none did); the watchlist run says it of each symbol.
- **Off, nothing moves**: every existing run, capture and golden is unchanged.

**The indicator** (`auction_volume`, a registry entry; the frontend draws it with no change)
- $\text{open}_t = 100\,O_t/V_t$ and $\text{close}_t = 100\,C_t/V_t$: the opening and closing prints' sizes over
  the day's volume, in percent, in its own pane. `NaN` on bars that are not daily, where a day is not stored,
  and where the volume is 0. No parameters, no warm-up.

## Verified
- **Hand vectors:** the official price among several venues and conditions (a lone-string condition, a price
  without a print, a zero price, two prints), a day's parse, the split scaling; where a bar meets an auction on
  every intraday interval, a half day, a holiday, a week opening on a Tuesday; what a bar carries.
- **Golden scalar models** sharing no code (`tests/golden/auction_models.py`): the official price, the ends of
  1m to 4h bars over two weeks with Thanksgiving and its half day, of daily, weekly and monthly bars over four
  months of holidays; the indicator on every bar, `rtol=1e-9, atol=1e-12`.
- **Properties** (Hypothesis): the share is the golden model's, never negative, unchanged by a split, `NaN`
  exactly where a size or the volume is missing, and unchanged in replay.
- **The engine** by hand: a fill at the official open and close without the half spread, the marks at the
  official close, each fallback counted by its reason, and a run whose auctions are all missing identical to
  the run without the setting.
- **The service and the queue on fakes:** the order of the years, a new session after its delay, a split
  before and after the download, the jobs after the daily bars without a start, the wake, a failure's back-off.
- **Through the API** with the cache filled by the test: the fills at the stored official open times the day's
  dividend factor, the note's counts, the indicator, the watchlist run.

## Consequences
- + A backtest can fill where a market-on-open or market-on-close order would, at the price it would get, and
  say where it could not.
- + Liquidity at the two ends of the day as a chart pane.
- − **The download is light but long**: a year of a symbol's auctions is a few pages; every US symbol back to
  2016 is a few hundred calls in the background, newest first.
- − **A split on the day it takes effect**: the bars may be rescaled before the stored auctions are (once a run,
  before the next session's download), so for a few hours a run can mix the two.
- − **The official-price rule is unverified** until the probe runs on the user's machine (above).
- − The e2e bars are synthetic weekdays: their holidays are bars without a session, which fill at their own
  price, as a real symbol's never-listed days would.

## Alternatives considered
- **The bar's open and close as the auction's** (no download): Yahoo's daily open is often the official open,
  but not always, and an intraday bar's is the first trade, not the auction.
- **The largest print of any venue**: simpler, and wrong where another venue's cross is the larger.
- **An option per side** (open, close): more settings for a difference nobody asked for.
- **Paying a fraction of the half spread** at an auction: an auction's price is the same for both sides; none.
