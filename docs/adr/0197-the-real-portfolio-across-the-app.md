# ADR 0197 — The real portfolio across the app, and Claude behind its switch

- Status: Accepted (2026-12-19)
- Round: XY16 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-19, before XY16)". No number of a
  computation moved: the ledger's holdings, cost, value, allocation, risk and tax are as they were. No new table:
  `app.db` stays at schema version 8; the new settings are fields of the settings document.

## Context
XY12 to XY15 kept the real portfolio on its own page. XY16 brings it where the user already looks: the chart (their
trades and cost), the watchlist (what they hold), the Planner (a plan that starts from it), a net worth with the
apartment, and Claude, behind a switch that is off at first (CLAUDE.md §10, ADR 0190).

## What was checked first
- **The tool catalogue** (`app/tools/catalog.py`, ADR 0179) is the one source of the chat's tools, the MCP server's
  list and their calls, so a gate there covers both. The skills (`.claude/skills`, ADR 0136) call the HTTP API
  directly and stay off the ledger: `test_broker_safety.py` fails on a skill that names `/ledger`.
- **The chart's marks** (LP2, ADR 0150) place candidates on bars through `placeMarks`; a price line is a series'
  `createPriceLine`, re-made when the main series is (a chart type or theme change).
- **The bars** are split-adjusted, and dividend-adjusted when ADJ is on: `adj_close / close` is the day's factor.
- **The watchlists** are documents read by Claude's `watchlists` tool and the skills, so an account's holdings list
  cannot be one of them.

## Decisions
- **The switch** (answers 9 to 12): `privacy.portfolio_tools` (off). `catalog.PORTFOLIO` holds eight read tools
  (accounts, holdings, transactions without their notes or import ids, performance without its day series,
  allocation, risk, income, the rebalancing plan computed and returned). They exist only while the switch is on:
  `catalog.listed`, the chat's `tool_params` and the MCP server's `list_tools` read it, and `catalog.call` asks
  `GET /settings` before running one, so a call with the switch off is "no tool" before any ledger request. No
  proposal touches the ledger. With the switch off, a conversation's earlier portfolio tool results are replaced by
  a line (`chat.withhold_portfolio`) before its next turn; what Claude already wrote from them stays, and the guide
  says to start a new conversation. Claude Desktop reads its tool list when it connects: the guide says to restart it.
- **The chart** (answers 1 to 3): `GET /ledger/chart?symbol=&adjusted=` gives each real account's buys and sells
  (the price over the account's later split ratios, times the day's dividend factor on adjusted bars, in the chart's
  currency at the Bank of Israel's rate of the trade's day) and the first-in-first-out cost of the units held today
  (in the chart's terms, not adjusted). A symbol typed by its display name is the same symbol: the trades are
  resolved through the universe and run as one holding. Settings › Chart › **My real trades and average cost** (on)
  with a box per real account (`ledger_off`), and the Object tree's group. The cost line is a dotted price line per
  account, named by it, kept across a chart type change.
- **The watchlist** (answer 4): `GET /watchlists/holdings` (the screen's read only) gives a read-only
  **Holdings: <account>** list per real account holding symbols with bars; `PUT`/`DELETE` refuse the prefix, and
  `GET /watchlists` hides a saved list of that name. The panel, the quotes, the scan, the live prices and the
  strategy's list read the saved lists and these together (`useShownWatchlists`); **Copy to a new list…** makes an
  editable copy.
- **The Planner** (answers 5 to 7): `GET /ledger/start?accounts=` gives the accounts picked (at first those that
  trade), today's value with the cash, the mix by value (a holding with no bars left out, in the value), and the
  cost share: the lots' shekel cost and the cash over the value; a fund's value counts as its cost with a warning.
  **Start from my portfolio** fills the Market form (one deposit on the plan's earliest day, the series dropped) or
  the Withdraw form (capital and cost share), with the mix in both, an Undo, and the plan's limits (no weight that
  rounds to 0, at most 60 assets).
- **Net worth** (answer 8): the Portfolio page's **Net worth** tab adds the apartment's value less the mortgage's
  balance, as the Planner's `POST /planner/home` simulates it, to every real account's value: the newest saved
  scenario's apartment at first, the Home tab's or none on request; nothing before the purchase, held after the sale.

## Consequences
- The guide's chapters (portfolio, planner, settings, chart) and `controls.json` cover every new control.
- **Known limits:** the cost line is the price paid, not adjusted, so on an old holding with dividends it sits above
  the adjusted bars by those dividends. Net worth's apartment is a simulation, not a valuation. A conversation that
  read the portfolio keeps Claude's own words about it after the switch is turned off.
