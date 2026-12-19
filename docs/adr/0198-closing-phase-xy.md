# ADR 0198 — Closing Phase XY: the review, the portfolio's learn pages, a real-data run and its known limits

- Status: Accepted (2026-12-19)
- Round: XY17 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-19, before XY17)". No indicator id,
  parameter name or default changed; no golden model was touched. `app.db` stays at schema version 8.

## Context
Phase XY added reports and saved runs (XY1 to XY4), seven classic indicators (XY5, XY6), Claude inside the app (XY7
to XY11b) and the real portfolio (XY12 to XY16). XY17 closes it: one review per track and one of the seams between
them, learn pages for the portfolio's numbers, a script that runs the phase on the user's real data, the guide
against the screen and one demo of the phase.

## The review
Five read-only reviewers: A (reports), B (indicators), C (Claude), D (the portfolio), and the seams (the catalogue
against the chat and the MCP server, the ledger against the Planner's tax, saved runs against the trial count). Each
finding was fixed with a test that fails without the fix:

- **Indicators:** MFI on a negative typical price (a spread) now follows its docstring and golden model (any
  non-zero flow sum counts) instead of NaN, and is NaN where the flows cancel (Pine's division by 0), never an
  infinity; Ichimoku's warm-up is the longest of its three lengths (a base longer
  than span B started later than `warmup` said); the aroon worked example had lows above the highs.
- **The portfolio:** a deposit typed after the shortfall it paid for gave the shortfall back (it was counted as cash
  a second time: the value, the TWR and MWR and the plan's cash were wrong from that day; only a deposit fills it, and
  only what the book's cash lacked before it); a CSV number's decimal mark is its last mark, a leading `0,` is never
  thousands, and a file whose number columns write more decimal commas than decimal points (or a semicolon file where
  no mark tells) reads `12,345` as 12.345; a holding's exposure in
  the currency dimension is its security's currency, as a fund's member and the risk read it, not the currency the
  trade was typed in; deleting an account deletes the account dimension's targets that name it (kept by name; without
  its line they no longer sum to 100 and a plan on them would sell the rest; the delete's confirmation says so); a
  pension, study or provident fund that has not traded takes no new money in a plan (an investment provident fund,
  self-directed, does).
- **Claude and the seams:** `GET /ledger/income` takes `fetch` (default true, the screen), and the
  `portfolio_income` tool always sends `fetch=false`, so a read from the chat or the MCP server no longer asks the
  calendar to download the held symbols; the allocation's weights, targets, drift and drift value are written
  unsigned, as the Allocation tab writes them; the chat's in-process transport answers a failing route with the
  app's 500 problem (`raise_app_exceptions=False`), as over HTTP; the whole prompt, the `<research>` lines with a
  run's error text included, passes the key guard; the MCP server lists the catalogue's tools when another program
  answers on the port; a conversation past Claude's context window says to start a new one instead of Claude's raw
  400; a card state that could not be kept (409, a network or server failure) is retried after the next answer, the
  newest state of each card only, and said in the panel; an Undo right
  after a Redo removes the alert or the paper-agent variant the Redo made (the id is a promise); the tests that check
  no tool writes cover the portfolio's tools, and a skill that reads `GET /journal` (which settles outcomes without
  `settle=false`) must be a writing skill.
- **Reports:** Compare compares the requests' values as sent, so 0.005 against 0.008 is a difference (written as
  typed when the screen's two decimals would hide it); a reopened saved run of the strategy on screen shares its
  object, so the chart's trade boxes and the Strategy tab show it at once, as after a reload.

## Known limits (documented, left as they are)
- **PSAR and where the history starts:** the SAR depends on its whole path; a window computed from 250 bars before
  it meets the full history within a few flips at the defaults, but with very small factors (0.002 / 0.02) about 600
  bars are needed (`docs/indicators/parabolic-sar.md`).
- **A weekly run's drawdown before 1990:** outside the calendar's known range a period counts the run's own bar days,
  so on 1W or 1M bars those are weeks or months (`docs/indicators/drawdowns-rolling.md`, ADR 0172).
- **Stop while a research run is proposed:** cancelling the answer does not stop the worker thread that starts the
  run, so in that short window a run can start with no card (it shows in Sectors › Agent and counts in the day's ten).
- Those of the earlier rounds stay as their ADRs say (the cloud ahead only when scrolled right, ADR 0177; the cost
  line not adjusted for dividends, ADR 0197; a split missing from the ledger, ADR 0190; the plan's tax not seeing
  earlier sales, ADR 0194).

## The rest of the round
- **Learn pages:** `portfolio-returns` (the basket's day, TWR, MWR, prices against the dollar) and
  `portfolio-risk-tax` (component VaR, a lot's taxable gain by the law, a year's set-offs), each with worked examples
  that `tests/unit/test_xy17_learn_examples.py` recomputes; the guide's Portfolio chapter links them.
- **`scripts/xy_real_run.py`** (ChartLab running): every catalogue tool with an example call (the portfolio's only
  with the switch on), the seven indicators against TA-Lib on real bars (MFI without the windows TA-Lib's documented
  quirks touch, PSAR as an agreement share, Ichimoku's tenkan against its formula), the newest saved run reopened, and
  the ledger (performance, allocation against the last value, risk, tax). Read only; it writes
  `data/xy-real-run.txt`, not in git.
- **The demo:** one walk of the phase in screen order in `HANDOFF.md`; the rounds' steps moved to
  `docs/history/xy-demo-steps.md`.
- **The guide:** `guide-coverage.spec.ts` passed and no control changed, so no screenshot was retaken.
