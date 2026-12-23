# ADR 0242 — A thesis for a holding, rules of your own, and what breaking one cost

- Status: Accepted (2026-12-23)
- Round: RM9 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0234 and 0238 (the Decisions tab). `app.db` is at schema version 17
  (`ledger_theses`, `ledger_rules`, `ledger_answers`). No new dependency, no Claude tool.

## Context
RM7 and RM8 say what the choices did, and not whether they were the ones the user meant to make. That needs the user's
own words, written before the price moves, and rules set before the trade. The user's eight answers are in the plan: a thesis
is offered and never required; a broken rule is marked and asked about, and never stops a row; the trades from before a rule
are shown apart; what breaking a rule cost is measured against the index; a review is due after a year, in Today.

Measured before writing: over 600 simulated ledgers a case, with trades spread and in bunches, the interval below holds the
truth in 94.5% to 100% of the runs.

## Decision
- **A thesis is a symbol's**, over all the real accounts: why, what would make the user sell, and a day to look again. An edit
  or **Still holds** writes a new version; the ones before it stay with their days, which are the server's and never typed. It
  can be written before anything is bought, and one first written after the first buy says so.
- **A trade** is what an account bought, or sold, of a symbol on a day, as in ADR 0238. An order filled in three rows is one.
- **Eight rules** (`app/ledger/rules.py`), each with a switch and a limit, **all off at first**: a rule nobody chose is not a
  personal one. The share after a buy (20%), buys a month (3), days held before a sale (90), days before a buy back (30), a
  thesis by the day of a buy, the commission's share of the trade (0.5%), the rise in the month before a buy (20%), and SPY's
  fall in the month before a sale (10%).
- **A number that cannot be read** (no close near a day) neither keeps nor breaks its rule: it is counted as not known. A row
  with no commission is one that paid none, as in the rest of the ledger.
- **A rule has a history.** A trade is judged by the limit of its own day, so changing a limit does not rewrite the past. One
  from before the rule, or from days it was off, is judged by today's limit and counted apart: a rule chosen after seeing the
  trades looks better than it is, and the screen says so.
- **What it cost** is the mean of the trades that broke a rule less the mean of those that kept it, 1, 3, 6 and 12 months on,
  each trade against the index: a buy's symbol less the index, a sale's index less the symbol. From 10 trades on each side,
  with one interval over both groups, ADR 0238's weights for overlapping months, and Student's t on the fewer of the two
  sides' windows that do not overlap. A trade of the index itself, and units bought and sold in one day, are not in it.
- **The commission rule costs what was paid above its limit**: a commission does nothing to the later price.
- **The answers are kept by the trade** (account, day, symbol, side), in a table of their own. They stay when a file is undone
  and imported again, and go with the account.
- **Claude does not read them.** `GET /ledger/transactions`, `/holdings` and the other routes behind XY16's switch have no
  field of a thesis, a rule or a reason, and a test fails if one gets there. No Telegram message names one.
- **One request saves a trade with its words** (`POST /ledger/trades`), in one write of the database: all or none. A trade with
  nothing said is saved as before, by `POST /ledger/transactions`.
- **A row typed ahead has not happened yet**: it is in no rule's count and buys nothing for the theses until its day.
- **Where**: theses in Holdings, the rules in Decisions, the marks in the transaction form and in the sale simulator, the review
  in Today, its length in Settings › Portfolio.

## Consequences
- The cost since a rule was set reads "Not enough yet" for a long time: ten trades on each side, some months old, take a
  person years. The one before it can come at once, and is hindsight.
- With eight rules and four lengths, one in twenty ranges leaves 0 out by luck. The screen says it.
- A Model portfolio has no thesis and keeps no rule.

## Alternatives considered
- **A rule that stops a trade**, or asks for a confirmation: the ledger records what was already done elsewhere, so stopping
  the row would only leave the ledger wrong.
- **Judging old trades by the new limit as one group**: it mixes discipline with hindsight.
- **The thesis in the transaction's note**: the note is read by Claude behind XY16's switch, a file's import writes it, and it
  has no versions.
- **A link to the Trade plan's journal** (addition 25): left out by the user for now; it is on the list of proposals.
