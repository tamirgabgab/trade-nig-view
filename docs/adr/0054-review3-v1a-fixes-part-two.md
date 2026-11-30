# ADR 0054 — Review 3, V1a fixes (part two): the opening range's last bar, windows at midnight, the CAGR's last bar, a week's year

- Status: Accepted (2026-11-29)

## Context
Review 3 (`docs/REVIEW3.md`) found ten more issues in the backtester, V1a-6 to V1a-15. Four of them change an
indicator or a number, so the user chose each fix (2026-11-29):
- **V1a-6:** publish the opening range on its last bar.
- **V1a-8:** the CAGR's years over the N bars its returns span.
- **V1a-13:** keep the late monthly context on weekly bars, and document it.
- **V1a-15:** keep the conservative trial count, and document it.

The other six had no open choice: V1a-7, V1a-9, V1a-10, V1a-11, V1a-12 and V1a-14.

## Decision
- **V1a-6, `opening_range` version 2.**
  - **The rule:** the range is known at the close of its last bar, so that bar gets it. A close above it on the very
    next bar is then a cross. Before, the range reached that next bar with `NaN` on the bar before it, so the
    opening-range breakout missed every breakout on the first bar after the range.
  - **The bar length:** it is known causally, as the shortest step between two bars of one session so far. A bar
    closes the range when its start plus that length reaches the range's end.
  - **When no bar closes it:** on the data's first bar (no length known yet), or with a bar missing at the range's
    end, the first bar after the range closes it, as in version 1.
  - **The golden model** follows the new spec. This is the user's decision, not a fix to pass a test. The learn
    page's edge table is recomputed, and it is still within noise.
  - **The id and the parameters:** unchanged. The id stays `opening_range`, and `minutes` keeps its default of 30
    and its range of 1 to 390.
- **V1a-7, the leaderboard's calendar.**
  - **The boundaries:** each window's in-sample start, out-of-sample start and end, and the holdout's start, go
    down to midnight UTC (`leaderboard.midnight`). That is between two sessions of US intraday bars.
  - **The windows:** a window ends where the next begins.
  - **Before:** on 5m bars a window began mid-session. That gave an exit and a new entry inside one day, and the
    daily trade cap restarted mid-session.
  - **A run saved before** keeps its holdout as it was stored.
- **V1a-8, the CAGR.**
  - **The formula:** $(E_N/E_0)^{1/Y_N} - 1$ with $Y_N = Y \cdot N/(N-1)$. $Y$ is the years from the first bar to the
    last, and the $N$ returns from the capital span one bar more than that.
  - **Where:** every caller already passes $Y$, so the change is in `metrics.compute` only.
  - **What moves:** 0.02 % on 25 years of days, 2 % on a year of weeks (a walk-forward window). The Calmar ratio
    moves with it.
  - **Two hand vectors:**
    - The single-drawdown vector moves to $1.3^{0.8} - 1$.
    - The constant-return vector passed 2.25 years for 9 bars at 4 a year, which made up for the missing bar. It now
      passes the 2 years every caller gives, and still compounds to $1.01^4 - 1$.
- **V1a-9, a cursor where it would be ignored.**
  - **The endpoints:** `/research/run`, `/evaluate/sweep`, `/evaluate/walk-forward` and `/evaluate/luck`.
  - **The change:** they take a `WholeHistoryRequest`, whose validator refuses `cursor` with a 422 that points to
    `until`. Before, they ignored it.
  - **The frontend** sends a cursor to `/backtest` only.
- **V1a-10, the cost sweep's text.**
  - **What the sweep moves:** only the commission. Slippage, per-unit, per-fill and borrow stay.
  - **The text:** with any of them set, the summary says "even without commission (the other costs kept)". The
    research view says "without commission", which is true either way.
- **V1a-11, a week's year and month.**
  - **The problem:** a weekly bar is stamped with its first trading day. So the week of Mon 2024-12-30, which closes
    on Fri 2025-01-03, closed 2024, and nearly every month boundary moved a week into the month before.
  - **The fix:** the research's year rows and the backtest's month heat map now key a week by its last trading day.
    It comes from the week's daily bars (`row_days`, `last_days`). A Friday rule would be wrong when Friday is a
    holiday: the week of 2020-12-28 closes on 2020-12-31.
  - **Monthly bars** are unchanged: a month's first and last days share a month.
- **V1a-12, a sweep without a best point.**
  - **The case:** no point has the metric, for example a rule that never traded.
  - **The result:** there is no best point, no idea and no Deflated Sharpe, and the panel says why. Before, the
    first point was saved as an idea.
- **V1a-13, a month on weekly bars (kept, documented).**
  - **The rule:** on weekly decision bars, a monthly context bar is used from the first week that starts after its
    month. So the week that spans a month's end still reads the month before: up to a week late, never early.
  - **Where it is documented:** ADR 0036, the Long-term profile's learn page and the strategies README.
- **V1a-14, the evaluation's tests.**
  - **CSCV:** checked against a scalar loop over every split, exactly, with ties and a configuration with no
    deviation, on blocks of equal and unequal length.
  - **The stationary bootstrap's indices:** now `stationary_index`, with the same draws in the same order, so the
    numbers are identical. Its blocks have the mean length, and every bar is as likely at every place.
  - **Both bootstraps:** the median and the 5–95 % spread of their log growth match the sum of their draws.
- **V1a-15, the trial count (kept, documented).** ADR 0047 now says plainly that the Deflated Sharpe is a lower
  bound: $N$ counts overlapping windows, and $V$ mixes their regimes.

## The round's code review (2026-11-29)
- **The bootstraps' CAGR** (`/evaluate/luck`): both bootstraps now get the same $Y_N$ as the run's CAGR
  (`metrics.span_years`). A bootstrap path equal to the run then compounds to the run's CAGR. Before, they got $Y$,
  and their CAGR spread sat one bar's length above it.
- **A session that spans midnight UTC** (futures from 18:00 ET, FX from 17:00 ET): every boundary moves on to the
  next session's first bar when it falls inside a session (`signals.session_opening`). That covers the
  leaderboard's windows and holdout, and the walk-forward's out-of-sample spans too. The walk-forward split
  mid-session on intraday bars before (the same issue as V1a-7). On US cash sessions, midnight UTC is already
  between two sessions, and nothing moves.
- **The opening range in the data's first session:** documented. With a gap in it before any step of one bar, the
  known bar length is too long, and the range closes a bar early, without its last bar.
- **A saved research with a cursor** still opens: `SavedResearch` drops the cursor.

## Consequences
- **What moves:**
  - The opening range's values: one bar earlier at each session's range end. With them, the Day family's signals and
    every number built on them.
  - Every CAGR and Calmar ratio, by one bar's length, and the luck check's CAGR spread with them.
  - A leaderboard's window boundaries and holdout, by under a day (to a session's first bar where a session spans
    midnight UTC), and a walk-forward's out-of-sample starts on intraday bars.
  - A weekly run's year and month rows.
  - A sweep's result when no point has the metric.
- **Refused:** a request with a cursor to the four endpoints above (the app sends none).
- **What does not move:**
  - No indicator id, parameter or default.
  - The bootstraps' draws (only the years their CAGR reads).
  - The alignment of context bars.
  - The trial count.
