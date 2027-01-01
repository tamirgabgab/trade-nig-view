# Phase TX review: what was read, what was wrong, and what is left (TX4)

> Created by TX4 (2027-01-01), the close of Phase TX (the plan: [TX_PLAN.md](TX_PLAN.md)). Rounds TX1 to TX3 (ADRs 0310 and 0311) were
> read together, on invented ledgers. An estimate, not tax advice.
>
> **Severity:** high = a wrong answer in common use; medium = wrong or misleading in some ledgers; low = a small gap.

## In one paragraph
The split of the year's tax, the gain that adds none, the price that leaves the same and the dates were held against models that share
no code with them, and against sales that were really written in a ledger. **One amount was wrong:** what a loss carried on saves, when a typed yearly
income is near or above the surtax's threshold. It is corrected, with its before and after in [ADR 0312](adr/0312-what-a-loss-carried-on-saves.md). No other amount
moved, on this page or on another. The rest were sentences that said more than the numbers did, or that one kind of ledger made untrue.

## How it was read
Three reviews side by side, by models that did not write the code, each told to find faults and to change nothing:
- **The law, the dates and the engine:** section 92 of the Ordinance read whole ([Wikisource's](https://he.wikisource.org/)), 42,012 lines of a
  bank and 21,006 of the accounts with none withheld rebuilt from raw rows, 14,004 free gains by brute force, 17,547 rooms until the surtax, 3,792 prices that leave
  the same, 2,387 random pasts and 29,040 advances.
- **The API and the seams** between the rounds: 95 random ledgers (342 years) against a calculation of its own, 1,929 sums of "where it comes from", 631 sales really
  written with the clock moved, 412 advances against the tax papers, and 936 writes forced in the middle of a request.
- **The screens and the guide:** every sentence against the number beside it, with real ledgers and with stubs; the keyboard, axe, Hide amounts, the phone, and the widths
  390, 1024, 1280 and 1440.

Every claim of a wrong number was worked out again here before anything was changed.

**The learn page was a fourth check:** each number of its example comes from its own arithmetic, from a year closed a shekel at a time and from the app's two routes
(`tests/api/test_learn_one_tax_year.py`).

## What was wrong

### Numbers

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 1 | medium | The second amount of **Waiting is worth** took a loss carried on at 25 % whatever income was typed. At ₪900,000 a year and a loss of ₪40,000 it said −₪1,200 where it is ₪0, and a price of ₪216 where it is ₪200 | **fixed** (ADR 0312, 1) | `test_later_gains_save_what_they_would_have_paid`, against the tax of two whole years |
| 2 | low | With a buy of the same security typed ahead, the day its loss is no longer near a buy was not shown | **fixed** | `test_a_buy_typed_ahead_ends_its_days_later` |
| 3 | low | Too many units of a holding that is exempt or has no price were answered with an empty list, and not refused | **fixed** | `test_what_is_left_out_or_refused` |

A property of the tests was wrong too: "together never costs more" without losses from abroad. It can (ADR 0312, 3), by section 92(a)(1)'s own order. The case is now worked out by hand.

### Sentences that were not true

| # | Severity | What it said | When it was not so | Now |
|---|---|---|---|---|
| 4 | medium | "If you filed a yearly return for 2026… if not, they ended" | On 1 January nobody has filed it yet | "With a yearly return filed for 2026…; with none…" |
| 5 | medium | **Between the accounts**: one account's losses against another's | With one account: it is an earlier year's loss, which the bank does not know | **Only in a yearly return**, and both causes |
| 6 | medium | **Accounts with no tax withheld**, with an amount | With no such account: it is the surtax alone | **The surtax, which no bank withholds**; beside such accounts, "with the surtax of every account" |
| 7 | medium | "Below 0, more was paid than the year owes" | A tax row of this year that paid last year's tax | That a row counts by its day |
| 8 | medium | "Less what stays of a sale today" | The day a loss is no longer near a buy is held against today's sale with that loss refused | Said above the detail too |
| 9 | medium | Two amounts from the low to the high, and "the price is for the first" | A holding with a gain beside an unused loss: the price was for the second | The one with no later gain is always first |
| 10 | medium | "Doing nothing costs between ₪0 and…", and "the truth is between the two" in the code | With dividends next year and nothing left this year: it can gain | "At most"; next year's dividends are said not to be counted (ADR 0312, 2) |
| 11 | medium | An earlier year's tax "with the surtax when it is counted" | On 1 January the year that ended loses its surtax, and nothing said it | Said on the page and in the guide. See "left" |
| 12 | low | "No holding would lower it by ₪100 or more" | One would, for less than its fee | The fee is named |
| 13 | low | The surtax "is 3 % of it" | 2 % more once gains, dividends and interest pass the threshold alone | Said then |
| 14 | low | "Settled on" a day that has not come; "up to 20.13" units of 20.125; "from -20 to" with a hyphen; the dividends' part with interest in it | | Reworded |
| 15 | low | The guide left out reasons for a dash, **None does**, **Any price**, and the advances in **In your ledger** | | Added |

### Screens

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 16 | medium | With Hide amounts on, the price that leaves the same stayed, and the holding's cost could be worked out of it exactly | **fixed:** hidden with its percent | `NowOrWait.test.tsx` |
| 17 | medium | On the phone the two fields beside **Now, or wait** could be typed in and changed nothing | **fixed:** not shown there, as all that edits | `NowOrWait.test.tsx` (`data-edits`, which the phone's stylesheet hides) |

## Checked and right
- **The split, the free gain, the room, the unused losses, the price, the past and the advance:** no difference to a rounding error, in all of the above.
- **A sale written for real** gives the tax and the unused loss that the page said before it: 631 of 631. January's column is Simulate sale's: 165 of 165.
- **The order of the set-off** is the law's: the year's loss "first" against its gains, then "also" its dividends.
- **The dates** of New York and crypto for 2026 to 2028, and of London for 2026 and 2027. Tax year, Now, or wait, the year-end list and Simulate sale agree on all of 756 last days.
- **Settings:** each field moves only what it says it does. What is typed for a later sale moves no other page.
- **Safety:** `app.db` is byte for byte the same before and after both routes; no Claude tool or skill names them. Some fifty bad requests: no server error.

## Left, and why
- **The user's to decide, and decided on 2027-01-01 ([ADR 0313](adr/0313-an-income-of-its-own-for-each-year.md), TX5):** the yearly income was one number, true
  from the year that runs, so each 1 January the year that ended lost its surtax everywhere (Tax by year, too), while it was still owed.
- **Not verified, and not changed:** the exchanges' own pages are not reachable from the cloud, and what follows rests on search summaries.
  - **The rest of Europe on 31 December**, by weekdays alone: Xetra and others are said to be closed then. It matters to a bank that counts by the trade, and it is
    the unsafe side: the last day shown would be one too late. The page says that Europe's holidays are not checked.
  - **Tel Aviv's Friday** is said to settle on Sunday, and not on Monday as here: 2028's last day may be one day too early, which is the safe side.
  - A few suffixes of other exchanges (.OL, .F, .WA, .HK, .TO) in dollars are taken for New York.
- **Left by the answer "no change on the screen":** **Both sides** opens under the table and can be out of sight; while new units are worked out the old numbers stay with no mark;
  a very long account's name does not wrap, and on the phone it covers the amounts.
- **Outside the phase:** Today's December line says "the last day" on a 31 December that is a Sunday; and with no dollar rate at all, Simulate sale and the year-end list leave the
  year's dollar sales out with a general warning, where the tax year refuses. Both are from RM1 and RM2.
- **A window of milliseconds:** an account deleted in the middle of a request can give one wrong answer, and the next request is right.
- **A simplification:** section 92(b) asks for a return of the loss's year and names no last day for it; "ended on 31 December" is short for that.
