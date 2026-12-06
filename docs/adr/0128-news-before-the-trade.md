# ADR 0128 — News before the trade (DT8)

- Status: Accepted (2026-12-06). Round DT8 of `docs/DT_PLAN.md`; the user's answers are in "Answers (before DT8)".
  Builds on ADR 0080 (news, E9), ADR 0078 (halts), ADR 0126 (the pre-trade check), ADR 0127 (the % move alert's
  "yesterday's close") and ADR 0119 (the settings document). Runs in parallel with Phase DEF.

## Context
E9's News tab counts a symbol's headlines per bar and studies its unusual news days, but a day trader reading it
before a trade still had to work out what each headline was about, which ones came since the last look, how far the
price had moved on the headline's day, and whether a report fell inside the trade drawn on the chart. The headlines
are already collected from Alpaca (E9); no other source is added (no SEC EDGAR, no 8-K, no House Clerk: question 9,
later).

## Decision
- **Tags by keyword** (`app/data/news_tags.py`): ten tags (earnings, analyst, legal, deal, capital, people, risk,
  halt, regulatory, macro), each a list of words and phrases matched as whole words in any letter case, a space in
  a phrase also matching a hyphen. A headline may have several tags or none. No sentiment and no direction. The
  rules are printed on the Learn page (`news-before-the-trade`), and a test fails when the page and the code differ.
  Tags are computed when the headlines are read (`GET /api/news`, each headline's `tags`); nothing is stored.
- **One "yesterday's close"** (`app/data/day_move.py`): the last unadjusted daily close dated before the day, for
  the % move alert (DT7, its `_reference` now calls it) and for the News tab. Each headline belongs to its NYSE
  trading day (`session_of`: the session it came out in, or the next after a close, a weekend or a holiday, as E9's
  bars count it); that day's move is `100 (P_d / C_{d-1} - 1)` with `P_d` the day's own close once closed, the
  fresh price while open (DT4's `fresh_price`, regular hours only, with its age), and nothing before the open or
  before the first price of the session. A Saturday is never a 0 % day. In a replay the move stops at the cursor.
  `GET /api/news` returns `moves` (one per day of the headlines shown); MOVING is the frontend's: `|m| >= moving_pct`.
- **New since you looked** (`POST /api/news/seen`, the `news_seen` document store in `app.db`): per symbol, the
  time of the newest headline the News tab showed; a later post keeps the larger time. The tab reads it once as it
  opens on a symbol (`GET /api/news` → `seen`), marks the headlines after it within `days_back` days as New, and
  posts the newest. Marks stay until the tab opens again or **Mark all seen**. A replay or a picked bar neither
  reads nor stores it. It survives a restart and a cleared browser (not localStorage).
- **The earnings date is entered by hand** (question 10): Alpaca's corporate actions list no earnings, so the News
  tab has a date and when in the day (before the open, after the close, unknown by default) per stock
  (`GET/PUT/DELETE /api/earnings/{symbol}`, the `earnings` document store). An ETF, a coin, a future or an index
  has none (`none`).
- **Earnings inside the trade** (`app/data/earnings.py`, `POST /api/earnings/check`): the trade runs from the
  drawing's entry bar to the end of its last bar on the exchange's sessions (early closes included), or with Same
  time of day to the earlier of that and flat-by. Before the open is inside when `t0 < O <= t1`; after the close
  when `t0 <= C < t1`; an unknown time when the trade touches the date at all. With no date, a date before the
  trade, or a calendar not modelled the answer is **unknown**, never a silent pass. The Trade plan's Plan tab
  shows it; DT5's pre-trade check (`SizeRequest.trade`) lists it as a **Warning** (`earnings`), never a block. The
  agents' tickets are unchanged.
- **Settings** (`day_trading.news`, DEF0's mechanism): `moving_pct` (3 %), `tags` shown (all) and `days_back` (7).
  Hiding a tag changes only what the tab shows, never a count, the News indicator or the event study.
- **Wording:** a headline is information, not a recommendation; paper only.

## Consequences
- E9's counts, unusual marks, the event study and the News indicator do not change (a regression test); the
  response only gains fields, and a body without them reads as before.
- A stored settings document from before DT8 reads the News defaults.
- The earnings date is only as good as what the user enters; the warning says where it comes from.
- Keyword tags are blunt ("Insider sales" is earnings and people); the Learn page says so.
