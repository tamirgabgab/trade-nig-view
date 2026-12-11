# ADR 0148 — The research universe: the S&P 500 since 2016, point in time, daily bars only (QB4)

- Status: Accepted (2026-12-11). Round QB4 of `docs/QB_PLAN.md`; the user's answers are in "Answers (2026-12-11,
  before QB4)". Builds on the backfill queue (E1, ADR 0066), `BarService` and its providers (ADR 0040 for Alpaca),
  and the Sectors view's survivorship warning (E3).

## Context
QB5, QB7 and QB8 need many more stocks than the trading universe's 67: a rank-IC of 0.03 shows in about 9 months on
500 stocks against about 66 on 67. Today's members alone would add survivorship bias (a stock in the index today
mostly rose to get there), so the past members must be there with the days they were in. The chart, the watchlists,
the scans and the live prices must not slow down.

## Decision
- **Two universes.** `config/universe.toml` stays the trading universe (125 symbols: the 25 ETFs below joined it in
  their own group, "Industry, factor and cross-asset ETFs", without a sector field so the Sectors view keeps one ETF a
  sector). The research universe, `app.data.research.ResearchUniverse`, is read from three files under
  `config/research` and is seen only by the backfill's research lane and `/api/research-universe`; QB5 to QB8 read
  it in background runs.
- **The source.** `fja05680/sp500` (MIT; built from Wikipedia's list of changes, CC BY-SA), committed as CSV:
  `sp500_members.csv` (one row per stay, `ticker,first,last`, `last` empty while in the index, from 2016-01-01),
  `sp500_current.csv` (today's members with GICS sector, sub-industry and CIK) and `renames.csv` (`old,new,date`).
  745 members as of 2026-08-18, 503 of them today's. Attribution in `NOTICE` and the licence beside the files. No
  new host in the app: the files are refreshed by `scripts/research-universe` on the user's machine, which also
  asks Alpaca's corporate actions (market data only) for the past members' `name_changes`.
- **Point in time.** `ResearchUniverse.on(day)` is the members whose stays hold that day, from the stays alone; a
  property test checks that adding stays that start after the day changes nothing. A renamed company is one member
  under its newest ticker with the stays of every name. A past member has no sector (the current list alone has
  them) and counts only in index-wide work.
- **Ticker reuse.** A member's bars are taken as its own only if they cover at least 90% (`COVERED`) of the NYSE
  sessions of its stays from the first year; otherwise it is missing with that reason.
- **Loading.** Nothing loads before Sectors › Universe › Load (the user's answer). Load sets `research` in the
  backfill document; the queue then runs a research lane after the trading universe's daily lane: today's members
  round-robin over the sectors (a partial load is balanced), then the past members, except those that left before
  Settings › Quant › **Daily bars from** (2016 at first). `BarService.research_daily` reads a member once a day (a
  series fetched today is read as it is, so a restart downloads nothing), downloads it in full from that year when
  its series starts later (the year moved earlier), and refreshes a series from Alpaca through Alpaca only, so a
  ticker Yahoo now gives to another company is never spliced onto a past member's bars.
- **Who has no bars.** A provider answering "no such ticker" is an empty answer, not a fault: Tiingo's 404 now returns
  an empty frame as Yahoo's missing ticker already did, and `BarService` raises `NoDataError` (a
  `DataUnavailableError`) when every provider answered empty and none failed or was paused. Only then the research
  lane asks Alpaca's adjusted daily bars (`adjustment=all`, background calls), which keep many delisted stocks;
  their bars are stored with Alpaca as the source. A member still without bars is stored as missing with the reason
  (`research_missing` in the backfill document, keyed by the membership's date, the first year and whether Alpaca was
  asked) and is not asked again until one of them changes, so adding Alpaca's keys later retries them; a provider
  fault stays a retry with the queue's back-off, counted apart as failing so the load can end.
- **Survivorship stated.** `/api/research-universe` gives the share of past members missing once nothing is queued;
  the Universe tab states it with the missing members and their reasons.

- **No file lock.** Research jobs are not in `LOCKED`, like the daily lane: locking would hold the whole queue while
  `scripts/backfill` runs, and their Alpaca calls are a few hundred, once.
- **Cboe BZX.** Eight iShares ETFs are listed on Cboe BZX: their exchange is "Cboe BZX" (now in `US_EXCHANGES`, the
  NYSE calendar), so their auctions come from venue Z; "CBOE" stays the VIX's.

## Consequences
- About 750 daily downloads on first Load, behind the chart's, then the daily lane's upkeep.
- The past members' sector is unknown; QB5's sector work uses today's members only and says so.
- The membership is Wikipedia's record of changes: a missed change or a wrong date moves a stay; the 90% rule and
  the missing list make the worst case (another company's bars) visible instead of silent.
- Not in QB4: the Nasdaq-100 (most of it is in the S&P 500), a leaderboard on the research universe, liquidity
  ranking of the load order.
