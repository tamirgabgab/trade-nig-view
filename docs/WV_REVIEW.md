# Phase WV review: the eight rounds read together (WV9)

> Created by WV9 (2026-12-26), the close of Phase WV (the plan: [WV_PLAN.md](WV_PLAN.md)). Rounds WV1 to WV8 (ADRs 0258,
> 0260, 0263, 0267, 0268, 0270, 0272, 0273) were read together, above all where two of them meet. What changes a number is in
> ADR [0274](adr/0274-one-number-on-every-screen.md).
>
> **Severity:** high = a wrong number, or a promise broken, in common use; medium = wrong or misleading in a case that will come;
> low = a small gap.

## In one paragraph
The phase set out to find things faster, show the whole picture on one page and say where a number comes from. It holds: on a
ledger with a row of every kind, the headline, the days, the way to the value, a day's page and every explanation give one
number. The review found 27 gaps, many of them where two rounds meet: a page that said what a replay hides, an amount that
stayed while amounts were hidden, one `Esc` that closed two things. Seven were in the portfolio's numbers, in ledgers that
are not ordinary. All are fixed but one, which is a known limit.

## How it was read
- **The code of the phase, four reviews side by side:** the chart (WV1, WV2); Ctrl+K, picking and the wall (WV3, WV4); the
  portfolio's numbers (WV5, WV6, WV8); and the seams, where one round's screen shows another's.
- **The numbers:** 24 random ledgers, each asked for the same number on every screen. Then 143 answers of 20 endpoints on a
  ledger with a row of every kind, field by field, before and after the fixes: none moved.
- **The look:** each new screen at 1440, 1280 and 960 px, in Dark and in Light.
- **The guide:** every control and shortcut it names, against the app; and all its 137 pictures taken again, of which the 52 whose
  screen had changed were replaced.

## Findings

### The portfolio's numbers (ADR 0274)

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 1 | medium | A fund opened by a deposit had two values: Performance, Decisions and a day's page left out the dollar's move of its first day, the headline did not (₪96,526.78 against ₪97,850.13) | **fixed:** ₪97,850.13 on all | `test_ledger_one_number.py` |
| 2 | medium | A Model portfolio's row dated ahead moved the headline (₪933,431.71 to ₪933,400.14: a fund's fee up to that day; Day's change ₪5,601.55 to ₪5,527.54) and the explanation of what is left after a sale failed | **fixed** | `test_ledger_one_number.py` |
| 3 | medium | A row typed for next January made "Year to date" next year's | **fixed** | `test_ledger_one_number.py` |
| 4 | medium | With no Bank of Israel rate at all, Performance, Decisions and a day's page counted a dollar as a shekel, beside a warning | **fixed:** refused, as the headline refuses | `test_ledger_one_number.py` |
| 5 | low | After midnight in Israel half the screens were still on yesterday, and Net worth's rows did not add up | **fixed:** Israel's day everywhere | `test_ledger_one_number.py` |
| 6 | low | When an explanation found that a number had moved, Net worth read only some of its rows again | **fixed** | `explain.test.tsx` |
| 7 | low | A first trade dated ahead already stops a fund from being valued by its balances | **known limit** (below) | |

### Where two rounds meet

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 8 | high | The wall drew the days a bar replay hides, of the very symbol being replayed | **fixed:** its card waits until the replay ends | `WallPage.test.tsx` |
| 9 | medium | While amounts are hidden, a note's amounts still showed in Ctrl+K and in the Journal's note of a day | **fixed** | `CommandPalette.test.tsx`, `DayNote.test.tsx` |
| 10 | medium | `Ctrl+K` did nothing on a Hebrew keyboard layout | **fixed:** by the key's place, as the other shortcuts | `CommandPalette.test.tsx` |
| 11 | medium | One `Esc` closed the explanation and the thing under it | **fixed:** one `Esc`, one thing | `explain.test.tsx` |
| 12 | low | An explanation stayed open over another day, symbol or tab | **fixed:** it closes with its page | `explain.test.tsx` |
| 13 | low | The arrow of a transaction dated ahead led to a day that has no page | **fixed:** to the holdings | `test_ledger_explain.py` |
| 14 | low | A click on a wall's card during a replay of another symbol opened that symbol on the replay's interval | **fixed:** its daily chart | `WallPage.test.tsx`, `chartStore.test.ts` |
| 15 | low | `#/day` with no date, or an impossible one, opened an empty page | **fixed:** today | `routes.test.ts` |
| 16 | low | The day's arrows stop on a transaction of an account that is not shown, and the page said there was none that day | **fixed:** it says "of the accounts shown" | `DayPage.test.tsx` |
| 17 | low | The keyboard's place was lost after Explain mode ended and after the last picked row was let go | **fixed** | `explain.test.tsx`, `Picks.test.tsx` |
| 18 | low | A browser whose settings were saved before WV6 deleted notifications after 30 days, so an older day said "Not kept" | **fixed:** 365 for who had not changed it | `appearanceStores.test.ts` |

### The chart, Ctrl+K and the wall

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 19 | medium | In a grid, a chart that became active jumped to the bar Find had asked of another chart | **fixed** | `ChartArea.test.tsx` |
| 20 | medium | A page of older bars that failed was asked for again without end | **fixed:** once for each step | `ChartArea.test.tsx` |
| 21 | low | Play paused where a condition became true, on a bar out of view | **fixed:** the chart goes with it | `ChartArea.test.tsx` |
| 22 | low | Find took the keyboard back while you were typing elsewhere | **fixed:** only when it is called | `FindBar.test.tsx` |
| 23 | low | The calculator showed a sum that is nothing as a very small number | **fixed:** 0 | `calculator.test.ts` |

### The look, the guide and the tests

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 24 | low | The zero line crossed the names of the steps in the way to the value; the gaps between a day's cards were uneven; the **Download PNG** icon of the charts of the Planner and of Markets took the chart's size | **fixed** | read on the screen |
| 25 | low | Nine sentences of the guide: a button's old name, what Ctrl+K lists, where a day opens from, where the symbol menu works | **fixed** | read against the app |
| 26 | low | Three random tests of the nightly run failed on the rounding of their own numbers | **fixed** in the tests alone | the tests, at their failing examples |
| 27 | low | An address typed while a window was open, or in the quarter second it takes to close, only closed the window (older than the phase, UX9) | **fixed:** the window closes and the address is shown | `routes.test.ts` |

### The review of the fixes themselves
Read again before the push; the six below were made by the fixes, or stood beside them, and none reached the user.

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 27 | medium | With the days one day longer, a period's benchmark counted the index's move before the first money came in | **fixed:** from the first day's close, as its line | `test_ledger_one_number.py` |
| 28 | medium | A Model with a row dated ahead had one value in the headline and another on Performance | **fixed:** the real accounts and the Models are read apart | `test_ledger_one_number.py` |
| 29 | medium | The explanation of a day's percent left out a value below zero the day before | **fixed** | `test_ledger_one_number.py` |
| 30 | medium | Going to an old bar while the chart read its bars again did nothing | **fixed:** the older page is asked for after them | `ChartArea.test.tsx` |
| 31 | low | The calculator's 0 took a real difference of two very large numbers too | **fixed** | `calculator.test.ts` |
| 32 | low | In Explain mode, `Esc` on a question ended the mode and left the question open | **fixed** | `explain.test.tsx` |

**Added by the user's choice:** the result of [a day's page](guide/chart.md#a-day), in money and in percent, says where it comes from (step 2202 of
the demo); and the guide has a table of [what is new and where](guide/getting-started.md#phase-wv-whats-new-and-where).

## Proposed, not made
Each changes what a screen shows or how it works, so it waits for the user.
- **Ctrl+K:** "port" lists eight learn pages before **Open portfolio**. A page of the app could come before a page about it.
- **The headline's Day's change and the page of that day** can differ by the dollar's move, each right by its own rule (ADR 0268): the
  first counts each price and the rate from its own last session, the second one calendar day. A few words beside the headline
  could say so.

## Known limits, left as they are
- **A fund valued by its balances** stops being valued by them once it has a trade (ADR 0191), and one dated ahead does that already today.
  The same step comes on that day itself, so the rule would have to change and not the date.
- **A real account's row dated ahead** moves the last day of every account's own headline, as one calendar serves them all.
- **Amounts typed into the title of an alert or of a watcher** are shown as they are typed, also while amounts are hidden.
- **The calculator during a replay** uses the symbol's price today, as the watchlist does, and says its date.
- **A sum in words** needs its sign: `100*aapl in ₪` and not `100 aapl in ₪`.
