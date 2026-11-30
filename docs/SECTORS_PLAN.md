# Phase E — Equities by sector (plan)

- Status: **planned** (asked for by the user on 2026-11-30, after Phase A).
- Rounds: E0 → E1 → E2 → E3 → E4. Sizes: E0 S, E1 M, E2 M, E3 M, E4 M. One round per session.

## Goal

More symbols to learn from and research: the eleven S&P sectors, their leading stocks and the leading Tel Aviv
shares, with the data and the research views to compare them. Today the universe holds ten large technology stocks
and four broad ETFs.

## The user's answers (2026-11-30)

| Question | Answer |
|---|---|
| How many symbols | The 11 sector ETFs and about 5 leading stocks in each sector (about 56 new US symbols) |
| Israel | Yes: the leading TA-35 shares (about 12), daily bars from Yahoo (Alpaca has no Tel Aviv data) |
| Intraday depth | Daily for every symbol; 1h and 5m from 2016 for every US symbol; 1m from 2016 only for the symbols the user marks |
| What to build | Sector research views, and backtests by sector |
| Not now | Adding any ticker from a search; fundamentals (market cap, P/E) |

## The proposed symbols (confirmed in E0, each checked on the user's machine)

| Sector | ETF | Stocks (existing ones in bold) |
|---|---|---|
| Information technology | XLK | **AAPL**, **MSFT**, **NVDA**, **AVGO**, **AMD** |
| Communication services | XLC | **GOOGL**, **META**, **NFLX**, DIS, TMUS |
| Consumer discretionary | XLY | **AMZN**, **TSLA**, HD, MCD, NKE |
| Financials | XLF | JPM, BRK-B, V, MA, GS |
| Health care | XLV | LLY, UNH, JNJ, ABBV, MRK |
| Industrials | XLI | GE, CAT, RTX, HON, UNP |
| Consumer staples | XLP | WMT, PG, COST, KO, PEP |
| Energy | XLE | XOM, CVX, COP, SLB, EOG |
| Utilities | XLU | NEE, SO, DUK, CEG, AEP |
| Materials | XLB | LIN, SHW, APD, FCX, NEM |
| Real estate | XLRE | PLD, AMT, EQIX, SPG, O |
| Tel Aviv (TA-35) | TA35.TA (index) | TEVA.TA, LUMI.TA, POLI.TA, DSCT.TA, MZTF.TA, NICE.TA, ESLT.TA, ICL.TA, BEZQ.TA, TSEM.TA, NVMI.TA, AZRG.TA |

Sectors follow GICS as the sector ETFs hold them. Yahoo quotes Tel Aviv shares in agorot; E0 decides how they are
shown (the planner already converts them, `app/planner/data.py`).

## Rounds

### Models
The model is chosen at the start of each round's session (`/model`); switching mid-session pays for the whole
context again. Prices and the effort notes are as in [REVIEW3_PLAN.md](REVIEW3_PLAN.md#the-rounds).

| Round | Size | Recommended | Economical | What the economical option gives up |
|---|---|---|---|---|
| E0 | S | Sonnet 5.5, high | Sonnet 5.5, medium | Almost nothing: mostly the symbol list, one model field and a script |
| E1 | M | Opus 5.5, xhigh | Opus 5.5, high | Some depth on resume, rate limits and concurrency; not lower than Opus here |
| E2 | M | Opus 5.5, high | Sonnet 5.5, high | Little: the golden harness checks the math; aligning NYSE and TASE calendars needs care |
| E3 | M | Opus 5.5, xhigh | Opus 5.5, high | Some care in the design (the rotation formula, survivorship in breadth) |
| E4 | M | Opus 5.5, xhigh | Opus 5.5, high | Little: the split is checked against the whole run; backtest numbers stay on Opus |

- **The mixed choice** (recommended to save tokens): the economical column in every round; `code-review` at high in
  every round's cleanup pipeline whatever the model.
- **Not used:** Haiku 5.5: too much of each round is design, not typing.

### E0 — The sector universe (S)
- `sector` (one of the 11 GICS sectors, or none) and `industry` on `SymbolInfo`; the symbols above in
  `config/universe.toml`; the existing ten stocks get their sectors.
- A "Sectors" watchlist with one section per sector (the user's own watchlists are left alone); the search and the
  legend show the sector.
- `scripts/check-universe.ps1` (the user's machine): for every symbol, Yahoo's first date, last close, currency and
  whether Alpaca serves it; a symbol that fails is dropped before the round closes.
- Tests: every stock has a known sector, every sector has its ETF, no duplicate; no network.
- Risks: the agorot unit; TASE's holidays and hours for intraday bars (daily only here); the live snapshot covers
  every watchlist symbol every 5 s (one batched call), the IEX stream stays at 30 symbols.

### E1 — Data at scale (M)
- A background backfill queue: one symbol at a time, rate-limited, resumable after a restart, the newest data first.
  Daily for all; 1h and 5m from 2016 for the US symbols (about 20 MB each at 5m, about 1 GB in all); 1m from 2016
  for the symbols the user marks (about 100 MB each), with the disk estimate shown before it starts.
- A "Backfill" section in Data quality: progress, depth and the last error of each symbol; start, pause, mark for 1m.
- The corporate-actions check (A4b) for every symbol in one table; the collector (`install-collector.ps1`) covers the
  new watchlist.
- Tests: the queue's order, resume and back-off on fakes; no network.

### E2 — Sector research I: returns and relative strength (M)
- A "Sectors" view in the Research area: returns by sector and period (1W, 1M, 3M, YTD, 1Y, 3Y, total return) as a
  heatmap; each sector's members against their ETF.
- Relative strength against SPY (the ratio of closes, rebased) and its trend, for a sector or a stock.
- `app/analysis/sectors.py`, pure numpy, formulas in docstrings; golden scalar models, hand vectors and properties
  (including no lookahead); learn pages.

### E3 — Sector research II: correlation, rotation and breadth (M)
- A correlation matrix of daily log returns over a chosen window (rolling, by sector or by member).
- Sector rotation: relative strength against relative momentum, a quadrant chart with each sector's recent trail
  (an RRG-style chart; the published RRG formula is proprietary, so a documented formula and an ADR).
- Breadth inside the universe: the share of members above their 50- and 200-day averages, and an advance/decline line.
- Same test harness and learn pages as E2.

### E4 — Backtests by sector (M)
- Watchlist runs (B5) on a sector's watchlist, with results split by sector; a one-capital portfolio per sector.
- The leaderboard (B7) filtered by sector; the measured spread (A4b) where a symbol's table is sampled.
- Tests: the split adds up to the whole run; a symbol's result does not change with the sector it is grouped in.

## Out of scope (for now)
- Adding any ticker from a Yahoo search inside the app (`config/universe.toml` stays the list).
- Fundamentals (market cap, P/E, earnings): Yahoo's fields change without notice and have no history.
- Intraday bars of Tel Aviv shares.
