# ADR 0294 — The whole net worth: assets and loans outside the accounts, and what it is made of

- Status: Accepted (2026-12-29)
- Round: DH4 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0020 (the mortgage's engine), 0191 (the portfolio's daily values), 0197 (the Net worth tab), 0218 (if all were sold)
  and 0232 (Stress). `app.db` goes to version 21; no new dependency.

## Context
The Net worth tab knew the accounts, one apartment as the Planner simulates it, and the employer's vested shares. It had no place for another loan, a car, a second apartment or money lent; no
place for the mortgage's balance as the bank has it; and its chart had two lines, which do not say what the net worth is made of.

The user chose (2026-12-29): a short list of kinds (real estate, vehicles, money lent, gold and valuables, other); a loan with a schedule that a typed balance corrects; a yearly pace, if
wanted, for an asset between two typed values; and the apartment stays the Planner's, with the bank's balance of its mortgage typed beside it.

## Decisions
- **An asset is its typed values** (`app/ledger/worth.py`): from the last one its value moves by a yearly pace, 0 at first. Before the first it is not there; a value of 0 is the day it was sold.
- **A loan runs on the Planner's engine** (fixed, prime or variable, linked or not), with the published rates and index. **A balance typed from the bank scales the schedule from its day on.** With
  the same rates and months left every payment is proportional to the balance, so this is the loan taken again on that day; a property test holds it against exactly that. Nothing is
  restarted, and 0 is a loan repaid.
- **The bank's balance of the Planner's mortgage is the same scale.** It is kept by the choice, the mortgage's first day and its amount: the Planner's tab is one choice whatever it holds, and a
  scenario may be saved over. Another mortgage does not take it, and a warning says so.
- **One request gives every part by day** (`POST /api/ledger/net-worth`), so the parts, the table and Stress cannot disagree. It takes the Planner's request in its body and writes
  nothing. The browser no longer adds the apartment itself.
- **What cannot be computed is left out and said**: a loan or a dollar asset with no rate to read, an apartment the Planner refuses. The rest stays on the screen.
- **A transaction typed ahead** makes the portfolio's days longer, as before. The assets, the loans and the apartment stay there as they are today.
- **The chart** stacks what is owned up from 0 and what is owed down from it, with the net worth as a line. It begins with the accounts' first day: before it only a debt would be known.
- **No Claude tool reads any of it**, XY16's switch on or off, as the goals and the employer's shares.

## Not done
- **A return of the net worth**: an asset added and a debt repaid move it. The returns stay Performance's, whose numbers did not change.
- **A tax or a cost of selling a typed asset**: it is counted whole, and said.
- **A payment taken from an account**, or the price of a car: the app does not guess which withdrawal it was.
- **A grace period of a loan**, though the engine has it: a typed balance corrects it.
- **A balance by track.** A mortgage of several tracks shares a typed balance between them as they were. After one of them is repaid early this is rough (in the review's example, ₪25,000 off
  after a year), so the window and the guide say to type the balance again.

## The review
Nine findings, each mended with a test that fails without it, but for the tracks above, which are said and not mended:
- An apartment's balances could be saved over another's while the second was being read, as the first one's numbers stayed on the screen under its name.
- They were kept by the choice alone, so whatever apartment came to the Planner's tab took them.
- An apartment that could not be computed, or one dollar asset with no rate, took the whole tab with it.
- A transaction typed two months ahead showed the loans two payments later.
- Stress had a column of ₪0.00 for a user with no asset and no loan, as a sum of fractions less its parts is not exactly 0.
- A balance from before the purchase was saved and never used, and a loan was refused for a field that was no longer on the screen.
