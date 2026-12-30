# ADR 0222 — The year-end list, and a loss bought back

- Status: Accepted (2026-12-22)
- Round: RM2 of Phase RM ([RM_PLAN.md](../RM_PLAN.md), "Answers (2026-12-22, before RM2)"). Extends ADR 0218 (a sale's
  tax is what it adds to its year) and ADR 0216 (a year's losses). `app.db` stays at its schema version. The default
  marks a loss and moves no number; **Strict** no longer counts a loss bought back, so a user of Strict may see an
  earlier year's tax rise.

## Context
Before 31 December the question is which losses on paper would lower this year's tax, and by how much. Two things make
the obvious answer (25% of what is down) wrong. A loss saves only what the year has to save, so two losses together may
save less than their sum. And a loss sold and bought again a few days later may be refused: section 86 lets the
assessing officer disregard a transaction when improperly lowering tax is one of its main purposes. No official text
found names a number of days, and no text was found that says whether the trade's day or the settlement's decides the
year.

## Decisions
- **The saving is the simulator's own number**, below 0 turned over: `-Taxed.added(year, sold)`. One line is a whole
  holding of one account; a part of it is tried in the simulator.
- **A line is listed** when it saves at least the user's smallest amount (Settings › Tax, ₪100 at first) and more than
  its fee. Every other holding that is down is listed apart with its reason: a fall that is not a loss by the law, a
  year with nothing to save, a saving below the threshold or the fee, a loss not counted, a cost or a price not known.
- **Together** is its own computation over the checked lines, never the sum of the lines: what it saves, how much of the
  loss is used this year and how much is carried on. A check box is in the request alone: nothing is kept.
- **A loss bought back** is a sale at a loss of a symbol of which units were bought within some days before or after it
  (7 at first, the user's own caution), in any of the user's accounts, an exempt one included. A lot bought and sold
  inside the days is not a purchase that stays, so it buys nothing back; what is left of the sold lot's own purchase
  (its day's buys in its account) was not bought again; and a smaller repurchase puts only its share of the units at
  risk. Three rules: **counted**; **counted and marked**, with the tax without it beside; **not
  counted**. The mode of the loss rules sets it (Lenient, By the law, Strict) until the user picks one.
- **One entry point:** every sold piece passes `BuyBacks.counted` before it reaches the year (`Taxed`), so Income & tax,
  the simulator, the value if sold, the rebalancing plan and the list agree. A sale tried out is counted with the ones
  recorded: when it sells the units that had replaced a loss not counted, that loss counts again, as it does once the
  sale is written. A table with no column for the risk names the symbols in a warning. The Planner's plans do not have it: they
  simulate, and buy back on no real day.
- **The lots go first in, first out.** Regulation 5 of the 2002 regulations (the computation of a capital gain on traded
  securities), read at the National Insurance Institute's copy, says so for identical securities unless the seller
  proves to the assessing officer which were sold; `capital_gains.RULES["fifo"]` is verified by it. A holding whose
  newer lots hold a loss says what they alone would save, and that it takes that proof. Lots sold alone have a risk of
  their own: the units kept may be the ones bought again.
- **The tax year is the trade's day's**, as before, and today is the date in Israel (`israel_today`), whatever the
  ledger has typed ahead. The screen names the last day that is safe by the settlement too (the
  business day before the year's last one: 30 December in 2026), and marks a later sale. `late` is a field of the
  answer and not a warning.
- **Where:** Portfolio › Income & tax all year; one line in Today in December, only when a holding would save, with the
  number of holdings and of days, no amount. Its query is apart from `/today`, so a ledger read never slows that page.
  No Telegram message.
- **Claude** gets `portfolio_year_end`, read only, behind XY16's switch (off at first). `POST /ledger/year-end` computes
  and writes nothing.
- **It is a list to read.** It never says to sell, and names no replacement security: a swap is where section 86 bites,
  and a suggestion would be advice.

## How it is checked
- The oracle: a line's saving is the simulator's, and a sale written in the ledger moves the year by it. The demo day
  (step 1773) checks the same on the user's own ledger.
- Hypothesis: with no loss carried in, holdings that save nothing alone save nothing together, and together never save
  more than the sum. With a carried loss the first is false (two losses may pass it only together), so the list says so
  when it happens.
- The shares bought back: a unit-by-unit golden model over random buys and sells in two accounts, and hand vectors (a
  round trip, a smaller repurchase, two sales sharing one repurchase, another account, the edge of the days); the three
  rules; 31 December and January, by Israel's clock.
- The learn page's example is computed by the app's code (`test_xy17_learn_examples.py`).

## Not done, and said on screen
- A later repurchase cannot be known today: the simulator says in words that buying again within the days puts the
  loss at risk too.
- A Tel Aviv district ruling on listed securities sold and bought back was reported in December 2026 and was not read:
  nothing here or on screen says what it held.
- The settlement takes one business day, as in New York; Tel Aviv's holidays are not modelled, and which day decides
  was not found: ask the bank. **Corrected on 2026-12-30:** a sale in London, the EU or Switzerland takes two until 11 October
  2027 ([FCA](https://www.fca.org.uk/markets/about-t1-settlement)), so its last safe day of 2026 is 29 December and not the 30th; the
  list and the simulator say so by the symbol's exchange. No amount changed.
- A split between a sale and its repurchase is not adjusted.
- The ledger has no hours: units bought again on their lot's own day, in its account, are taken as that lot's.
