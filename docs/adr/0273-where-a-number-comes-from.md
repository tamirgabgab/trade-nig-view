# ADR 0273 — Where a number comes from

- Status: Accepted (2026-12-26)
- Round: WV8 (`docs/WV_PLAN.md`). Builds on the Portfolio's face (ADR [0253](0253-a-portfolio-that-opens-on-its-number.md)), its tax (ADR
  [0218](0218-a-sale-tried-out.md)) and the quotes (ADR [0105](0105-numbers-page-header-page-state.md) for their digits). One new endpoint,
  `GET /api/ledger/explain`; three fields on a quote. No calculated number moves, no `app.db` migration, no new dependency.

## Context
A number on screen is the end of a computation nobody sees: the portfolio's value rests on units, closes, the Bank of Israel's rate and balances typed by
hand, some of them old. The danger of a window that explains one is an explanation that is not what was computed: a text written beside the code, which
drifts from it. The user's answers before the round are in `docs/WV_PLAN.md`.

## Decision
**An explanation is a tree of numbers, not a text.** A `Fact` (`app/explain.py`) is a number with its name. One that was computed holds its parts and how
they make it (a sum, a difference, a product, a quotient, a percent, a chain of returns), and its value is computed from those parts, so a step cannot show
inputs that give another number. One the law or a fee makes (`rule`) is computed by its own function and says in words what that does. A source says
where it is from: the transaction, the provider's close, the Bank of Israel's rate, a setting.

**It is built from the engine's own state.** `ledger_explain` and `ledger_explain_tax` read what `/ledger/overview` and `/ledger/if-sold` read (`Face`, `Desk`): the
same lots, paths, prices, rates and tax. The engine now keeps what it used to drop on the way (the two closes of a move, the day a lot was bought, the
year of a tax). The numbers of a rich ledger were recorded before that change, and a test holds the new code to them.

**An explanation that does not make the number is not shown.** The endpoint compares its result with the number the page shows and answers 500 (`explanation_mismatch`) when
they differ. The tests compute every step of every number again with their own arithmetic, under four tax settings and five loss rules, and the demo day does
it on the user's own ledger.

**What the page adds up, the page explains.** A total of Holdings and Today's largest mover are sums made in the page, so their fact is made there, of the rows
on screen; each row then asks the server for its own. A symbol's price and change are facts of the quote itself, which now says the close before it, that close's day
and the provider; a live trade is explained against the close its change is from, and the daily bar of a session still open is its last price so far, not a close.

**`Alt`+click, and a mode.** `Alt`+click opens the window beside the number before what the number lies in hears the click. For keys and touch, `Alt+W` makes each
explained number a button. Nothing marks them on the page: a dotted line shown while `Alt` is held or the mode is on was built and taken out (it did not look good; the user's decision,
2026-12-26), and the pointer over one is what tells. A step down replaces the window's content, with
Back; Esc closes the window, then the mode.

**The window follows the app's rules.** Two decimals, and Copy at full precision; Hide amounts hides its amounts and turns Copy off; a long sum shows its
five largest rows and one line for the rest, so what is shown always adds up; what is old, typed by hand or left out is marked with the reason. In a bar replay
the replayed symbol's price has no explanation, since its quote is of today.

- *Not chosen:* a backtest's results and the indicators' values (the user's choice); a formula's text beside each number (it drifts); a tooltip (it cannot be
  walked through or reached by keys); the market strip and the quick look, whose numbers are explained on the symbol's card and page; sending the whole tree with
  the page (a return's chain by day is hundreds of rows).

## Consequences
- The endpoint is personal, so it is not in Claude's catalogue (a test names it).
- A new number of the headline or of Holdings needs its explanation: a test lists the fields of both answers.
- When the page's number is older than the explanation's (a price came in between), the page is read again.
- The numbers with an explanation are listed in the guide (*Where a number comes from*).
