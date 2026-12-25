# Phase BT review: before and after (BT6)

> Created by BT6 (2026-12-25), the close of Phase BT (the plan: [BT_PLAN.md](BT_PLAN.md)). Rounds BT0 to BT5 (ADRs 0259,
> 0261, 0262, 0264, 0265, 0266, 0269) were read together against the review that opened the phase, and the boards were run
> again on real bars. What changes a number or a trading rule is in ADR [0271](adr/0271-what-the-phase-review-corrected.md).
>
> **Severity:** high = a paper account stops or records wrong; medium = wrong or misleading in common use; low = a small gap.

## In one paragraph
The phase began with bots that traded one symbol at a time, were judged by a yardstick most of them could not pass, and earned
nothing on their idle cash. It ends with a fair yardstick, one portfolio that holds up to its tests, and paper accounts with a
stop rule set in advance. **On real bars no rule beat holding.** The trend portfolio returned a little less a year than holding
the same 20 funds and fell about a sixth as far. That is a reason to follow it on paper, not evidence that it will earn.

## How it was read
- **The code of the phase, four reviews side by side:** the engine and the boards; the accounts and the life cycle; the
  screens and the guide; and the seams, where two rounds meet and each round's own review could not see.
- **The boards on real bars**, by `scripts/bt_real_run.py`: daily bars from Yahoo, 2% a year on idle cash, the default costs,
  out of sample. Every number stops where its holdout starts (2013 on the default ten symbols, 2016 on the 20 ETFs), and none
  of the holdout is in this file.
- **Not measured:** Day and Swing. They read years of 5-minute and hourly bars, which only the user's machine has.

## The boards on real bars

### Portfolio, the 20 Diversified ETFs, to 24 October 2016

| Row | Return a year | Sharpe | Deepest fall | Deflated Sharpe | Cuts risk | Robust |
|---|---|---|---|---|---|---|
| Fixed: 1, 3, 6 and 12 months | 5.99% | 0.65 | −6.99% | 0.99 | yes | 6 of 6 |
| Average: every choice at once | 5.43% | 0.61 | −6.74% | 0.98 | yes | 6 of 6 |
| Search: chosen again in every window | 5.44% | 0.51 | −14.90% | 0.02 | yes | 5 of 6 |
| *Holding the same funds* | 7.03% | 0.40 | −42.43% | | | |
| *60% SPY and 40% IEF* | 6.78% | 0.48 | −32.52% | | | |

- After tax (an estimate): Fixed 4.59% a year, holding 5.69%.
- **Search is the weakest of the three.** It tried 7,776 choices, which its Deflated Sharpe charges it for, and it failed the
  shuffled prices: too many histories without a trend did as well. It is also the only one that moved when the same bars
  were downloaded again on the same day (5.52% and a Sharpe of 0.53): a small change of a price can change what it chooses.

### Position and Long-term, 14 rows on each list

| Board and list | Rows that beat holding | Rows that cut risk | Holding: return a year, Sharpe, fall |
|---|---|---|---|
| Position, the default ten | 0 | 1 | 12.25%, 0.53, −58.16% |
| Position, 20 ETFs | 0 | 1 | 6.06%, 0.39, −42.24% |
| Long-term, the default ten | 0 | 5 | 10.15%, 0.54, −45.13% |
| Long-term, 20 ETFs | 0 | 0 | 7.00%, 0.61, −11.39% |

The seven rows that cut risk, all long only:

| Row | Return a year | Sharpe | Deepest fall | Robust |
|---|---|---|---|---|
| Position, ten: channel breakout, by a stop | 4.54% | 0.60 | −9.49% | 6 of 6 |
| Position, ETFs: moving-average trend | 3.31% | 0.55 | −3.86% | 5 of 6 (a later start) |
| Long-term, ten: hold above the monthly average | 8.46% | 0.70 | −13.32% | 6 of 6 |
| Long-term, ten: weekly trend, by a limit | 7.60% | 0.68 | −13.58% | 6 of 6 |
| Long-term, ten: weekly moving-average cross | 7.80% | 0.65 | −16.67% | 5 of 6 (shuffled prices) |
| Long-term, ten: weekly trend | 7.67% | 0.65 | −15.59% | 5 of 6 (shuffled prices) |
| Long-term, ten: weekly channel breakout | 7.04% | 0.60 | −16.01% | 5 of 6 (shuffled prices) |

- **No row survives the test on its family**, and no row's Deflated Sharpe is above 0.30. The seven are the best of 56 tries,
  and their numbers are no surprise among so many.
- **The default ten are today's winners.** Rules and holding alike look better on them than they were for someone who chose
  symbols then.

### Against the phase's opening

| | At the opening (2026-12-24) | Now |
|---|---|---|
| The yardstick | above holding on more than half of the symbols, each apart | one account of all the symbols, by a role chosen before the run |
| Idle cash | earned nothing | 2% a year, and every Sharpe is above it |
| Rows that beat holding | 0 of 54 | 0 of 56 |
| Rows that cut risk | 5 of 54, nearly all weekly on the ETFs | 7 of 56, five of them weekly or monthly on the default ten |
| One portfolio of many assets | none | three rows, all cut risk; two pass all six tests |

The two columns are **not the same measurement**. The opening's walked each rule point by point with windows of its own (4
years and 1 on daily bars, 6 and 2 on weekly ones) and compared averages over the symbols. The boards walk with the app's
defaults and judge one account. The rows that cut risk moved from the ETFs to the default ten, and the money that waits in cash
(below) is most of the reason: with the money split only between the symbols that already trade, 5 of the ETFs' 14 Long-term
rows cut risk, and with windows of 6 and 2 years, 2 do.

### Money that waits in cash
A board gives each symbol an equal part from the first day, and a symbol trades once it has the history its windows need. On
Long-term's ETFs only SPY traded until February 2009, when the nine sector funds joined; three more came in 2012 and the last seven
in 2015. So 59% of the money waited in cash on average, in the rule's account and in holding alike (default ten 68%; Position 54%
and 40%), and holding, a twentieth in stocks in 2008, fell only 11%. The user's decision: the calculation stays, and the row says
from which day half of its symbols are in.

## The review's findings

### Paper accounts

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 1 | high | An asset of a trend portfolio that stops trading stopped its account for good | **fixed** (the user's choice): sold at its last price, the account goes on | `test_trend_account.py`, `test_trend_accounts.py` |
| 2 | high | A run that failed in one account stopped the ones after it | **fixed** | `test_accounts.py` |
| 3 | medium | A saved model could be deleted, or its rules changed, while an account traded it: its band was lost or was another model's | **fixed:** refused, with what to do | `test_accounts.py` |
| 4 | medium | An account traded at that day's Settings and its profile's costs, its band at the run's | **fixed:** at its run's | `test_accounts.py` |
| 5 | medium | Half a trading day was not a session of an account's record | **fixed** | `test_evaluation.py` |
| 6 | medium | A residue of a sale (0.00000000000001 units) counted as a held asset | **fixed** | `test_trend_account.py` |
| 7 | medium | Opening an account on a row that failed on the holdout said that it cuts risk | **fixed:** it says that it did not, there | `PortfolioBoard.test.tsx`, `AccountDetail.test.tsx` |
| 8 | medium | A symbol that an account trades could be removed from the universe | **fixed:** refused | `test_added_symbols.py` |
| 9 | low | What an account decided at the close at which its stop rule paused it still fills, and the texts said that it buys nothing | **fixed** (the user's choice): the texts | `AccountDetail.test.tsx` |
| 10 | low | A profile with a live account let you fill the form of another one and refused at the end | **fixed:** the button says why | `StartAccountPanel.test.tsx` |
| 11 | low | Today said Entry and Exit of a trend portfolio's parts; a retired one read as if it had never bought; a stopped account was offered a stop rule | **fixed** | `TodayPage.test.tsx`, `AccountDetail.test.tsx` |

### The boards and their checks

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 12 | medium | A number that a field refused did not hold **Run**: the run started on the old one | **fixed**, and **Defaults** clears it | `Leaderboard.test.tsx`, `PortfolioBoard.test.tsx` |
| 13 | medium | A Portfolio run was read again on a holdout computed anew, so an account or a check could read other days than the row's | **fixed:** the run keeps its day, and asks for a new run when its bars moved | `test_trend_portfolio.py`, `test_passport.py` |
| 14 | medium | A new run left the last run's robustness check on its board | **fixed** | `test_passport.py` |
| 15 | low | **Search** with a trend time above a year: an early window waited for what a later one chose | **fixed** (the user's choice) | `test_trend_portfolio.py` |
| 16 | low | The return a year after tax was over one bar less than the CAGR beside it | **fixed** (the user's choice) | `test_account.py` |
| 17 | low | Long-term's shuffled copies ended days before the row's last week | **fixed** (the user's choice) | `test_passport.py` |
| 18 | low | Nothing said that most of a board's money may wait in cash | **fixed** (the user's choice): said beside the row | `leaderboardText.test.ts` |

### The life cycle and the guide

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 19 | medium | A rule on paper under one role was listed as waiting for an account under the other | **fixed** | `test_lifecycle.py` |
| 20 | low | A research agent's proposal whose family was removed from the board stayed "tested" | **fixed** | `test_lifecycle.py` |
| 21 | low | The failure log said "Never run" of an account, and "passed" of a run that passed out of sample only | **fixed** | `AgentsHome.test.tsx` |
| 22 | medium | A saved run that Claude reads carried its model's description, with the holdout's result in it (ADR 0043: Claude never sees one) | **fixed:** left out, as is an account's own mark | `test_catalog.py` |
| 23 | low | Eight places in the guide and the README: the research agent's old place, the default rate, a stopped account that "resumes", which test chooses its numbers again | **fixed** | read against the screens |

### The review of the fixes themselves
| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 24 | medium | Retire, or a run by hand, could sell an asset as one that stopped trading only because its downloads had failed for ten days | **fixed:** it stopped only when a provider answered after them | `test_trend_accounts.py` |
| 25 | medium | **Clear the bars cache** took the daily bars of a stopped asset, which no provider has any more: the account stood still again | **fixed:** they stay, also of an asset the universe no longer has | `test_bar_cache.py`, `test_data_settings.py` |
| 26 | low | A run that failed after an asset stopped sent the note about it again at every check | **fixed:** the note comes with the run | `test_trend_accounts.py` |
| 27 | low | An account whose reconciliation failed on a bug was tried again every 30 seconds, and its stop rule was not checked | **fixed:** checked all the same, and tried at the next session | `test_accounts.py` |

**What the five corrected calculations moved,** on the same bars: Portfolio nothing; the return a year after tax of Position
and Long-term by about 0.01 points; no row's verdict and no robustness result.

## Known limits, left as they are
- **A saved model's name says whether it passed, the holdout included.** Claude reads names, so it learns that one bit of the
  holdout, not a number.
- **A row whose board was run again in parts** keeps the day of its first run in the failure log, and a fall in the robustness
  check has its run's day, not the check's.
- **A dismissed proposal that was already on the board** keeps its family there until you remove it.
- **An asset that stopped trading is sold at its last price.** What its holders got in the end is not known to the app.
  When **Update now** or **Retire** is the first to meet it, no note is sent: the account's page still names the asset.
- **A model deleted under a running account before this round** has no band.
- **An account is judged from 60 sessions on**, about three months. Until then nothing says whether it does what it promised.
