# Phase LK — the combined review (LK16)

- Date: 2026-12-23. Range: `4852bc80..cc8c4882`, the commits of LK1 to LK15 (the FL, RM and ER commits in the same
  range left out). ADR 0246.
- How: one scoreboard first, then five focused passes on what a round's own review cannot see. The scoreboard
  (`backend/tests/api/test_rule_readers.py`) writes random watchers and holds every reader of a rule to one answer on
  the same bar: the check that fires, the Watch board, the Logic analyzer, the Phase plane, the Schematic and the
  log. The passes: the readers of a rule, the Phase plane and the rotation map, the state machine with its alerts,
  the drawing and its editing, and the 23 indicators in every screen that reads them. Every finding below was
  reproduced before it was fixed, and every fix of code has a test that failed before it.
- The user's answers before LK16 (`LK_PLAN.md`): a finding that moves a number is fixed here with an ADR; one that
  would move a golden model or a `test_*_unchanged` snapshot goes to a round of its own. **No golden model and no
  snapshot was changed**; LK-K7 was the one finding left for such a round (ADR 0252).

## Fixed

| # | Finding | Rounds | A number moves? | Commit |
|---|---|---|---|---|
| LK-1 | The field Age (days since the bar closed) was read on past bars as today's, so the Logic analyzer, the Phase plane's trail and Held for judged an old bar as stale. A past bar's age is now the one it had when it closed | LK9, LK10 × NT2 | Yes, on past bars only; the newest bar is as before | `8b3e956e` |
| LK-2 | An intraday watcher on the rolling Sharpe read 1,280 bars, measured the year on them and got another number than the chart. It reads 5,000: no error on 1h and 30m, a smaller one on 15m and shorter (ADR 0246's table) | LK4 | Yes, intraday watchers only | `70fa51e9` |
| LK-3 | The Phase plane drew a Schmitt band as one threshold, a `rose()`/`fell()` as a level, and a threshold with arithmetic (`sma(20) * 1.02`) at the wrong place | LK10 × LK7, LK11 | The region's edge | `dda24042` |
| LK-4 | The Watch board: a condition on a longer interval against a number, and a flag (a direction, a state), were given a σ or an ATR that measured something else, and now have none; a machine's row was counted on the bar that moved it; a score with an undecided row showed a partial sum as whole; `not rose(c)` said it would clear at a distance and not on the next bar; volume was written as a plain number | LK8 × LK3, LK7, LK11, LK14 | The board's distances; no verdict | `1417ac7c` |
| LK-5 | The page on relative rotation said the map and the indicator agree on an index with **ADJ** on; they do not, the index pays no dividend | LK5 | Text only | `93cde9a7` |
| LK-6 | In the drawing of an expression, a block's fields were rebuilt by the answer to the change before: the focus jumped, a click was lost, and Save could write the text from before the last change | LK13 | No | `d2367aca` |
| LK-7 | Undo of a deleted watcher brought it back without its lanes' names, colors and bus; a rewritten expression kept the folds of the old one; a refusal was asked for again and again | LK9b, LK10 | No | `bc2b7ac5` |
| LK-8 | A machine's drawing kept a removed row marked, had no box for a row of Idle, and a copy of a machine turned to rows kept the trigger `every` | LK15 | No | `180b0de8` |
| LK-9 | An undecided bar looked like a false one on the Phase plane; it is a broken ring, and the word is said | LK10 | No (a mark) | `d8f61687` |
| LK-10 | Squeeze raised an error on a symbol with no closed bar (a stock listed this month, on 1M): the screener's whole run failed, and a watcher over a list never reached the symbols after it. `hurst_dfa` returned one value for no bar; the same test found it | LK2 (QB6) | No | `07bf0e0c` |
| LK-11 | Stochastic RSI did not load the history K's and D's averages read: with a long smoothing the first bars were blank although they had bars before them | LK3 | Only those bars, no longer empty; the defaults do not move | `f06172b6` |
| LK-12 | A new watcher offered an indicator's marks (the Chandelier Exit's Buy / Sell, a cross) as a number. A mark has a value on its own bar only, so the row was never false in between: the watcher fired once and did not re-arm. A rule that reads one already keeps it | LK3 × NT2 | No | `aa130901` |
| LK-13 | Five sentences of the learn pages were wrong: the Klinger page's expression was one the language refuses, the Chaikin Oscillator above 0 is not "rising faster", both lines of the rotation do not turn after the price, a gap does count in the Vortex's movements, and Choppiness can pass 100 by more than a little | LK1, LK2, LK5 | Text only | `abbde4c8` |
| LK-14 | A machine that goes from state to state without Idle and reads a value from a state's start (a stop and reverse, limits of 250) stayed "Not known yet" and never rang, on 299 of 299 daily checks, while the Logic analyzer knew it on each of them; Pause and Resume lost a state that was known. A check's bars do not tell such a machine, so it is asked once of the whole history | LK14 × LK15 | No; such a watcher now fires | `42393b78` |
| LK-15 | The other way round: a machine with limits of 250 was not known on any of 6,500 daily bars in the Logic analyzer and in the coverage, while the Watch board, on its tail, knew it. The ways followed were capped at 1,000 over all the bars; the cap is 5,000 | LK15 × LK14 | No; the lane and the coverage are no longer empty | `beacbeda` |
| LK-16 | **Edit a copy**, and Undo of a deleted watcher, dropped the symbols paused and muted on the Watch board, so a paused symbol began to ring. A copy keeps them while it watches the same symbols, and the form names them | LK13 × NT6 | No | `bc08170e` |

## Kept, with the reason

| # | Finding | Why it stays |
|---|---|---|
| LK-K1 | A point of the Phase plane exactly on a threshold stands on the region's edge | The rule's own `>` or `>=` decides, and the plane says true or not true beside the point |
| LK-K2 | A number held beside an axis that itself reads the axis stands at its last bar's value | It is written under "Held as on the last bar"; a region for it would need a third axis |
| LK-K3 | `@high_since` and `@low_since` have no σ until 60 bars after the entry | ADR 0219's rule: no σ from fewer than 60 moves |
| LK-K4 | `within`, `if`, `change` and `zscore` over an axis are held and not drawn | Their value on a bar depends on other bars, so a point of the plane has no one answer; the sentence now says so |
| LK-K5 | The Logic analyzer's and the Phase plane's buttons stay on for an expression that is a number | The refusal says why at once, and the Schematic does draw it |
| LK-K6 | A second value typed in the drawing while the first is refused is not sent | The refusal is on the screen, and the first value is still in the field |
| LK-K7 | On a price that stopped moving, Stochastic RSI stretched the rounding of the RSI (about $10^{-14}$) to 0..100 instead of being empty | **Fixed after the phase (ADR 0252).** The golden model did the same, so it had a round of its own: five of its bars moved (AAPL, lengths 5 and 3; this row first said one), and none at the default lengths |
| LK-K8 | Klinger counts a bar whose `hlc3` did not change as a fall when the three prices' sum rounds differently (16 of 195 such bars) | The golden model compares the same doubles; a tolerance moves the KVO, and TradingView's own rounding could not be checked here |
| LK-K9 | A/D, the Chaikin Oscillator, the Force Index and Klinger read 0 on a symbol without volume, where CMF reads nothing | A sum of signed volume is 0, as OBV's is; the pages say it, the chart says why, and the registry's comment now does too |
| LK-K10 | The Chandelier Exit's side can differ between two histories at a multiple of 10 and more | The side depends on where the history starts, as Supertrend's does; the page's Limits say it |

## Outside Phase LK (reported, not fixed here)

- `hv` (the annualised historical volatility) had LK-2's limit in an intraday watcher. **Fixed after the phase (ADR 0252)**,
  with three ways to a rule that LK-2 had missed. This line first said that the fix moves the Volatility tab; it does not, the
  tab reads the whole history.
- LP9 and XY7: a flag output of an overlay (a direction, a state) is written as a price in the screener's column
  (`backend/app/api/screens.py`) and in the tool catalogue (`backend/app/tools/catalog.py`).
- NT3: the check of an expression in an indicator's settings (`ExpressionParam.tsx`) can answer late and put back the
  text from before what was typed since.
- NT4: an exit expression with a `$name` in a follow-up plan (`PlanFields.tsx`) is refused with a message, where a
  row's is written out.
- RM: two property tests that failed in the nightly search are open in `docs/FLAKES.md`.

## The round's own review

`code-review` at high over LK16's own commits (`3821aa93..79a34b74`) found five things, all in its fixes, and each has a
test: a value given in the drawing right after another one could go to another block when the first made two blocks equal
(LK-6); after such a value, another text showed the fields of an old block for a moment (LK-6); the price against a weekly
average lost its σ and its ATR with the weekly RSI's (LK-4); a machine's row was read again on every turn until its next
bar (LK-4); and a copy for other symbols kept the pauses of the original's (LK-16). `ponytail` before it changed two
comments, and `simplify` did not run: there was no duplication to remove.

The whole suites and the browser tests then found three more, which the review had not:

- LK-1's fix took the replay's bar out of what the Schematic tab asks with, and a state machine's counts and **Measure
  what followed** in a bar replay read bars after it. It is back for the machine (a test of LK15 caught it).
- The fix of LK-6's second finding lost a block's fields when the drawing of one value came while the next value was on
  its way: the buttons moved, and a click on **Use expression** fell beside it. A block's place is now remembered in
  each drawing on the way.
- What was typed in a parameter while the drawing of the value before it was read was put back to that value (since LK13).

A second `code-review` at high, over what was written after the first one, found three more in that last repair, each with
a test: the second of two quick values of one field was shown as the first; what was typed in one parameter could go to
another when a value given to a left-out one moved it (a parameter's change now carries its name, `role`); and after a
refused value, an emptied field had the refused text again and not the block's value.

## What was checked and is sound

- The scoreboard: 160 random watchers on four bars each agreed in every reader before the last fixes and 80 new ones
  after them; six run in CI.
- `then` and `within` against a plain loop on 5,454 random cases; the plane's region against a point-by-point answer
  on 828; about 45 expressions through the schematic and back to their text; the rotation map against its indicator.
- The 23 indicators: 920 random sets of parameters (the warm-up the registry states is exact, except Stochastic RSI at
  length 2); 22 agree to $10^{-6}$ between the chart's history and the readers' tail at their defaults, and the
  rolling Sharpe as in LK-2; the worked examples of 19 pages were computed again and match.
- The checks of the alerts: 11 watchers of before the phase over 130 days (200 firings, the same as before it); 110 random
  watchers (738 firings, each a mark of the Logic analyzer); about 800 random machines, the state kept from check to
  check against the whole history's; restarts, closed days and a watchlist that changes; the demo day's six checks of
  the phase on 5m, 15m, 1h, daily and weekly bars. Not covered: extended hours, and a machine on an intraday history
  that is still being filled.
- Editing a copy, undo and redo, two windows, the limits, switching while a request is on its way, the keyboard.
