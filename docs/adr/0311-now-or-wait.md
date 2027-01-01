# ADR 0311 — Now, or wait: a sale today beside one on the next day that changes its tax

- Status: Accepted (2027-01-01); corrected by [ADR 0312](0312-what-a-loss-carried-on-saves.md) (§2: what the second amount is, and that the two are no bounds) and by [ADR 0313](0313-an-income-of-its-own-for-each-year.md) (§5: next year's income is a row of the list of years)
- Round: TX3 of Phase TX ([TX_PLAN.md](../TX_PLAN.md)). On ADR 0194 (tax by year), 0218 (Simulate sale), 0222 (a loss bought back), 0225 (the
  half-year advance) and 0310 (the tax year). No change of `app.db`, no new dependency. No amount shown before moved.

## Context
Simulate sale sets a sale today beside the same one in January, for one holding at a time, and says nothing of how far the price may move
meanwhile. The user asked for every holding at once, on the days when its tax really changes, and eight questions settled how
([the answers](../TX_PLAN.md#the-answers-for-tx3)).

## Decisions
### 1. The next day of each kind, each against a sale today
- **1 January:** the next tax year, with its own losses, threshold of the surtax and income.
- **1 July,** for an account with no tax withheld: the tax is the same and its advance is due half a year later.
- **The first day on which no part of a loss is near a buy** (Settings › Tax's days): held against today's sale with that loss refused, as
  that is what the wait removes. For a whole holding this happens through a buy in another account alone.

A day is shown when it changes what stays, the interest or the advance by **Smallest saving listed** or more, and when the wait until the day before it is no
longer than the days of Settings › Tax (365 at first, so a leap year's January is in). The day of the CPI's publication is not one of them: an index
that nobody knows cannot be computed, so the inflation until the later day is typed (0 at first, and the page says so).

### 2. What waiting is worth
With $N = \text{gross} - \text{fee} - \text{tax}$, a loss's saving in it,

$$W = N_\text{later} - N_\text{now}$$

at today's price and dollar. Simulate sale's "what stays" leaves a saving out, so two sides of a loss looked the same there.

A loss that its year does not use is given as **two ends**, as in ADR 0310: worth nothing, and worth the gains' rate once a later gain uses it (only
when the loss rules carry it on). No chance is put on either.

### 3. The price that leaves the same
$p^\ast$ with $N_\text{later}(p^\ast) = N_\text{now}(p)$, by bisection on the same engine. $N_\text{later}$ never falls with the price, as a shekel more
of proceeds adds less than a shekel of tax. When waiting loses, the price has to rise by so much. Of a holding's own daily closes, the page
says what share of the periods of as many days moved that far or farther, and from which day; with fewer than five periods that do not overlap,
with typed prices, or with bars in another currency, it says nothing. It is the past and not a chance.

### 4. An advance put off is interest, on a line of its own
- The advance is paid on account of the year's tax, so its later date is worth its interest alone:
  $A\,((1+i)^{n/365}-1)$, with $n$ the days between the two due dates and $i$ typed, or the Bank of Israel's last rate.
- $A$ is the part that both sales have. When only one of them has an advance (a loss of the same half covers it, or it takes another's off), the two are said as they
  are, and no interest is counted: what one alone has returns with the yearly report, on a day nothing here knows.
- It is never inside what waiting is worth, and the advance is always by the law, as the tax papers count it, whatever base Settings › Tax has.
- `half_results` of the tax papers takes sales that are not in the ledger, so the advance of a sale tried out is theirs under each setting of the losses it counts.

### 5. What is typed moves this table alone
Income next year, the rate, the inflation and the longest wait are four fields of Settings › Tax, and the rate and the inflation also stand beside
the table. None of them is read by another page.

### 6. No Claude tool reads it, and it recommends nothing
`POST /ledger/wait` writes nothing and is not in the tool catalogue, with the switch of Settings › Keys & privacy on either
(`test_broker_safety.py`). The page says what each side leaves, and not which to choose.
It is the fifth `POST` of the phone's closed list (ADR 0320, `app/phone/door.py`): it computes from its body and keeps nothing, and the phone's Income & tax shows the table.

## What it does not count
What the money would earn meanwhile; a fund's own selling terms; a change of the law or of the rates; and the spread of the dollar. Exempt accounts are not in it: no
day changes their tax. A holding with no price, or with a lot of no shekel cost, is named and left out.

## Tests
`test_wait.py` (the price against its closed form, the past counted by hand, the interest), `test_ledger_wait.py` (a loss worked out by hand; each side is Simulate
sale's; the advance is what the tax papers say once the sale is made, under both bases and each of the loss settings; the loss bought back under its three rules;
leap years; that the income of next year moves no other page), `NowOrWait.test.tsx`, `e2e/demo-tx.spec.ts` (2462 to 2465) and the demo day (2466).
