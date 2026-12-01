# ADR 0069 — Backtests by sector: one run split by sector, a sector's own portfolio, the leaderboard read on a sector (E4)

- Status: Accepted (2026-12-01)

## Context
E4 of `docs/SECTORS_PLAN.md`: watchlist runs (B5, ADR 0048) split by sector with a one-capital portfolio per sector,
the leaderboard (B7, ADR 0050) by sector, and the measured spread (A4b) where a symbol's table is sampled; tested by
"the split adds up to the whole run" and "a symbol's result does not change with the sector it is grouped in".
The user chose (2026-12-01): a sector's ETF is the sector's benchmark and keeps its own row; the split shows both the
one portfolio attributed to each sector and a separate portfolio per sector on the full capital; the leaderboard is
filtered by sector with no new run, with a button that fills the symbol list with a sector's stocks; the split lives
in a "Sectors" tab of the Strategy results.

## Decision
**One run, read twice.** `/watchlist/run` runs each symbol once, as before, and builds everything else from that
list: nothing runs again for a sector, so a symbol's row, its trial count and its Deflated Sharpe cannot depend on its
sector, and the watchlist's own portfolios (B5) are unchanged to the last digit (checked against the response before
the round).

**A symbol's sector** is its group in the universe (`app.api.sectors.placed`, from the Sectors watchlist of E0): the
eleven GICS sectors, each with its ETF, and Tel Aviv with its index. A Tel Aviv share belongs to Tel Aviv, not to its
GICS sector; a symbol in no group is under "No sector".

**Attribution** (`app/backtest/portfolio.py`). Each mark changes an allocation's value; the sum of a sleeve's changes
is what the sleeve added to the capital, `P_i`. Cash only moves between the account and the allocations, so at every
close `E_t − C = Σ_i P_{i,t}`, and a sector added the sum of its sleeves' `P_i`. `combine` returns `added`, `taken`
(allocations made) and `skipped` by sleeve. A sector's **share** is `Σ P_i / C`: the shares add up to the portfolio's
total return, for either weighting and any grouping (a property test). Only additive numbers are attributed (the
share, the allocations, the entries not taken): a Sharpe or a drawdown of a part of a portfolio is not defined, so
those belong to the sector's own portfolio. The sector's ETF is in the watchlist's portfolio like any symbol, so its
own allocations count in its sector's share (the view says so).

**A sector's own portfolio** is the same engine on the sector's symbols alone, without its ETF, on the full capital,
in equal weight (`1/n` of the sector's `n`) and in risk parity: it equals a watchlist run of those symbols (a test).
Its benchmark:
- the sector's **ETF** (Tel Aviv: its index) when it is in the watchlist and ran: bought on the portfolio's first
  bar, at the run's costs (`app.backtest.runs.hold` from that bar), when the ETF's own run starts earlier; when the
  ETF's bars start later, the benchmark holds cash until its first bar, as buy-and-hold of the watchlist does. (The
  first version rebased the ETF's older curve, which cancelled its entry cost; found in review.)
- its **symbols held in equal weight**, as the watchlist's portfolio, when the ETF did not run. "No sector" always.
A sector whose ETF alone ran has a share and no portfolio. A watchlist all in one sector reuses the watchlist's
portfolio (not combined again).

**Curves.** A sector portfolio's curves are thinned to about 2,000 points in the response (the first and last bar and
each stretch's low and high of both curves, so the chart draws the same peaks, troughs and deepest drawdown); its
numbers read every bar. The watchlist's own portfolios are sent whole, as before.

**The measured spread** needs no new number: each symbol's row already says whether its fills paid it. The Sectors
tab counts, a sector, on how many of its symbols it was charged (intraday runs with the measured spread on).

**The leaderboard read on a sector.** `GET /leaderboard/{profile}?sector=` narrows every stored row to the sector's
symbols (`narrowed`): the same result a symbol, with the medians, the counts, the worst drawdown and the holdout's
numbers over those symbols, ranked again by the median Deflated Sharpe. It is a pure function of the stored rows:
nothing runs, nothing is deflated again and nothing is written. A row's note stays the whole run's (a family not
ranked on all its symbols, for too few trades, is not ranked on a part of them), and Save stores the model as it ran
on all the symbols. The view says the numbers of each model were chosen on all the run's symbols: a sector's order
is a description of that run, not a selection made for the sector. The board lists the universe's sectors with their
stocks (`sectors`): a sector is offered to read on only when the run's symbols are in more than one, and "Fill with a
sector's stocks" only edits the symbol list; the run starts when the user clicks Run, with a note that it replaces
the profile's last run and adds to each symbol's count of configurations tried.

## Consequences
- The portfolio step of a watchlist run costs about twice what it did (each sleeve is combined once more, in its
  sector), for the whole run whether or not the Sectors tab is opened: 0.07 s of 0.43 s on nine daily symbols. On a
  large intraday watchlist the pure-Python `combine` is the slow part already (ADR 0048); computing the sectors on
  request would mean a second request that runs every symbol again.
- `Combined.skipped` is by sleeve (an array); the portfolio's count is its sum.
- The sectors are the universe's of today: a sector's past results are those of the five stocks chosen in 2026
  (survivorship, ADR 0068), and the view compares them with an ETF that held the sector as it was.
- Not done: a per-sector weighting inside the watchlist's portfolio (equal by sector instead of by symbol), sector
  neutrality, and a leaderboard run per sector in one click.
