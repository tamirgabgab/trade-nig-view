# Phase LK — Looking differently: new indicators, gates and the conditions seen (plan)

- Status: **done** (2026-12-23): LK1 to LK16 (`docs/ROADMAP.md`); the review is `docs/LK_REVIEW.md`. Approved by the user on 2026-12-24: the phase is closed.
- Asked for by the user on 2026-12-21: more indicators that look at a stock another way and can be followed, and
  better alerts on several indicators at once (logic gates and mathematics over indicators, numbers and a visual
  that shows when the conditions cross). Of 19 proposals the user picked 13: 1, 2, 3, 4, 6, 8 (indicators), 9, 10,
  12 (the language and the gates), 14, 15, 16 and 18 (the conditions seen).
- **Every existing number stays as it is.** New indicators are additions to the registry; new functions are
  additions to the expression language (NT3, ADR 0166); a watcher saved before LK reads and fires as before.
- Each indicator gets the full harness (`CLAUDE.md` §6): hand vectors, a golden scalar loop on every bar
  (`rtol=1e-9, atol=1e-12`), TA-Lib on the converged region where it has the indicator, hypothesis properties with
  `check_no_lookahead`, a registry entry and a learn page. Each round's demo follows `CLAUDE.md` §9 step 6: its UI
  steps in `frontend/e2e/demo-lk.spec.ts`, its real-data checks in `scripts/demo_day.py`, at most 5 steps for the eye.

## Rounds
The model is the one recommended for the session of the round: **Opus** for rounds that design something new (a
language change, a schema change, a new screen, a definition with no public reference), **Sonnet** for rounds that
add well-defined indicators on the existing harness or close the phase. The effort is the reasoning effort recommended for that
session (low, medium, high, xhigh, max): **medium** for indicators on the existing harness, **high** for a new
definition, language function or screen, **xhigh** where a schema migration or a text ↔ graph round trip must keep
every saved rule unchanged.

| Round | What (proposal) | Main risk | Model | Effort | Size |
|---|---|---|---|---|---|
| LK1 | **Money flow** (1): Chaikin Money Flow, Accumulation/Distribution line, Force Index, Klinger Volume Oscillator | Volume conventions (a bar with high = low); A/D and ADOSC against TA-Lib | Sonnet | medium | M |
| LK2 | **Squeeze and trend quality** (2, 3): Squeeze (Bollinger inside Keltner, with its momentum, on/off dots), Choppiness Index, Vortex, Efficiency Ratio | Squeeze has several public variants: one definition chosen and written in the learn page | Sonnet | medium | M |
| LK3 | **Classic momentum** (8): Stochastic RSI, TRIX, KST, Coppock Curve, Chande Momentum Oscillator, Ultimate Oscillator, Chandelier Exit | Seven indicators in one round; TA-Lib for STOCHRSI, TRIX, CMO, ULTOSC | Sonnet | medium | L |
| LK4 | **Rolling statistics** (4): skew, kurtosis (excess), lag-1 autocorrelation, volatility of volatility, rolling Sharpe, drawdown from the running peak | The estimators (sample or population, bias correction, log or simple returns) stated and fixed in the docstrings | Opus | high | M |
| LK5 | **Relative rotation** (6): RS-Ratio and RS-Momentum against SPY or the sector ETF as an indicator, and a quadrant view of a watchlist (leading, weakening, lagging, improving) with each symbol's trail | The JdK formulas are not public: our own documented normalisation; a new view | Opus | high | L |
| LK6 | **Time and sequence in the language** (9): `bars_since(c)`, `count(c, n)`, `within(c, n)`, `a then b within n`, `if(c, a, b)`, `percentile_rank(x, n)`, `sign(x)`, `clip(x, lo, hi)` | Look-back of a sequence, three-valued truth, the 250-bar limit, the safety tests; golden loops for each | Opus | high | L |
| LK7 | **Gates and hysteresis** (10, 12): `at_least(k, c1, …, cn)` and a weighted score `score(w1*c1 + …) >= T` in the language; per-condition Schmitt trigger (fire above, re-arm below) and "held for k bars" in a watcher's rule | A watcher rule's new fields: an `app.db` schema version with its migration and fixture (AB3); every saved watcher unchanged | Opus | xhigh | L |
| LK8 | **What is missing to fire** (18): on the Watch board, each condition's margin in its own units and in ATR or σ, the condition that blocks the firing marked, and the score of a k-of-n or weighted gate | A margin is defined only for a comparison; what an `and`/`then` shows | Opus | high | M |
| LK9 | **Logic analyzer** (14): under the chart, one 0/1 lane per sub-condition of an expression or watcher and a lane of its gate, aligned to the bars, the firings marked, the values on hover | Lanes drawn as pane primitives (`CLAUDE.md` §7); one evaluation of every sub-tree, no second implementation | Opus | high | L |
| LK10 | **Phase plane** (15): indicator A against B over time, the region where the condition is true shaded, today's point and its trail | The region is exact only when the condition reads A and B alone; otherwise shade by the bars it was true on, and say so | Opus | high | M |
| LK11 | **Memory and events in the language** (added 2026-12-22): the flip-flops `latch(set, reset, n)` (SR; JK with `"toggle"`), `toggle(c, reset)` (T) and `value_when(c, x)` (D with an enable), `highest_since(c, x)` / `lowest_since(c, x)`, `count_since(c, reset)`, `rose(c)` / `fell(c)`, a delay range in `then … within`, and `while c`, a guard that must hold through the sequence | Finite memory: a watcher reads a tail, so a latch or a value held for ever would differ from the chart's (`schmitt`'s rule, ADR 0217); three-valued truth when the event is not in the memory; the grammar of `then` stays readable by every saved text; golden loops for each | Opus | high | L |
| LK12 | **The gate schematic, a view** (16): an expression drawn as blocks (indicator, comparison, gate, memory) and wires, each block with its live value, folding and zoom, a click on a block marks its part of the text and back | Round-trip text ↔ graph for every expression the language accepts; `$name` kept as a block of its own (the parser expands it today); 200 nodes and 20 levels that can be read | Opus | xhigh | L |
| LK13 | **The gate schematic, editing** (16): blocks added, removed, connected and changed, with undo; the text stays the source of truth | An unfinished graph has no text: the text changes only when it is whole; a wire joins only the same kind (number, truth); a rule that can be edited carries the places its lanes' names are kept by (ADR 0224) | Opus | xhigh | L |
| LK14 | **State machines, the engine** (added 2026-12-22): named states, transitions with a condition each, a time limit per state, prices remembered on the way, a cancel; a watcher that fires when a state is entered, and each symbol's state on the Watch board | The state depends on all the bars before: one engine over the history and a state kept with the watcher must agree on every bar; an `app.db` schema version with its migration and fixture (AB3); no saved watcher changes | Opus | xhigh | L |
| LK15 | **State machines, seen and checked** (added 2026-12-22): the diagram with the live state, the states as a lane under the chart, and the coverage over the history: how often each state and transition was reached, how long it lasted, what followed, with the number of cases | Few cases in the late states: the count stands beside every number, and no verdict under the event study's least; a diagram that is edited and one that is read | Opus | high | L |
| LK16 | **The close**: the learn pages and the guide, the guide's screenshots, the phase review (code-review high), the walkthrough `demo-lk.spec.ts` whole, one combined demo | — | Sonnet | medium | M |

Order: the indicators first (LK1 to LK5, each stands alone), then the language (LK6, LK7), then what shows it
(LK8 to LK10, which read LK6 and LK7's functions), then the memory (LK11), so that each of its functions is a block of
the schematic (LK12, LK13), then the state machines (LK14, LK15), then the close. LK1 to LK5 can run in parallel
sessions; LK8 on need LK7, LK13 needs LK12, LK15 needs LK14.

On 2026-12-22 the user added the memory functions and the state machines, asked for as "flip-flops" and "state
diagrams". The gate editor, one round of size XL until then (LK11), became LK12 and LK13, and the close LK12 became
LK16.

## Questions to ask before each round
- **LK1:** Klinger's default lengths (34, 55, 13) and Force Index's EMA (13), as TradingView's?
- **LK2:** which Squeeze (Bollinger 20/2 inside Keltner 20/1.5, momentum as the linear regression of the close
  against the Donchian–SMA midline, as the common public script) and Choppiness's length (14)?
- **LK3:** Chandelier Exit's ATR length and multiple (22, 3), and on the price or in a pane?
- **LK4:** returns simple or log; Sharpe yearly or a bar's, with a risk-free rate or none; the window (63)?
- **LK5:** the benchmark per symbol (SPY, or the sector's ETF from the universe), the trail's length, weekly or daily?
- **LK6:** the exact words (`then … within`), and how `count` and `within` treat an undecided bar.
- **LK7:** the score's form (weights in the text or in the form), a Schmitt trigger per condition or per rule.
- **LK8:** the margin's unit by default (ATR or σ of the indicator), and the board's sort with a score.
- **LK9:** under the chart only, or also on the board and in the event study; how many lanes at most.
- **LK10:** where it lives (a side panel tab or the alert's editor), which pairs are offered first.
- **LK11:** which wins when a latch's set and reset are true on one bar; what a latch is before any event in its
  memory; the words of a delay range; in the text only or in the form too.
- **LK12:** where it opens (beside the text in the full editor); the layout (left to right, like a schematic); a graph
  library or our own drawing; one indicator read twice as one block or two.
- **LK13:** a watcher's rule: edited in place, or as a copy; what a block taken out leaves behind.
- **LK14:** how a machine is written (a form or a text); whether a new start replaces one under way; what fires.
- **LK15:** where the diagram lives; what "what followed" measures, and over which horizon.

## Answers (2026-12-22, before LK12)
All four as recommended.

1. **Where:** beside the chart and in the editor. A **Schematic** side panel tab at half the window, for a watcher's
   whole rule or an Expression indicator, opened from the same places as the Phase plane; and a drawing under the text of
   the full expression editor.
2. **Whose values:** the bar under the crosshair, as a waveform tool annotates its schematic. With no crosshair, and in
   the editor, the last bar; in a Bar replay the replay's.
3. **Symbols:** ANSI's: AND flat at the back, OR curved, XOR with a second line, a small circle for NOT. `at_least`,
   `score` and the memory functions are boxes with a name and pins (S, R, Q).
4. **One indicator read twice:** one block whose wire splits; a click on it marks all its places in the text.

## Answers (2026-12-22, before LK13)
All five as recommended.

1. **Where:** in the full expression editor, where the text and the drawing stand together. The Schematic tab gets an
   Edit button that opens it on the same expression. The chart changes at Use expression only; Cancel undoes everything.
2. **A watcher that exists:** a copy. **Edit a copy** opens the watcher's form filled with its whole rule and settings, and
   saves a new watcher; the first keeps its log and its follow-ups' results, with a check box to pause it.
3. **What of a watcher's rule is edited in the drawing:** its expressions. Its rows and groups are edited in the form, as
   today, and the drawing of the whole rule stays a view.
4. **A block taken out** leaves an empty pin where it was read, and what went into it stays in the drawing as a loose part.
   The text does not change until the drawing is whole.
5. **How a block is added:** from the pin. A click on an empty pin or a wire opens a searched list of what fits its kind; on a
   wire the block goes in between. A wire is also dragged from a block to a pin, and everything works from the keyboard.

## Answers (2026-12-23, before LK14)
Seven of the eight as recommended; the sixth is wider.

1. **How it is written:** a form. A new kind in Create watcher: a list of named states, each with rows "when <expression>
   go to <state>", the conditions written in the ordinary expression field and its full editor. The diagram is LK15's.
2. **The start condition true again on the way:** the machine goes on; the start is read in Idle only. A restart is a row
   that the user adds to a state. Where the bars that are read do not tell the state, it is **not known** until every state
   that it could be in has become one.
3. **What fires:** entering a state that is marked **Ring on entering**; more than one may be. The message has the state's
   name, the way to it and the remembered prices. No Re-arm and no Held for.
4. **A time limit is required** on every state but Idle: 20 bars at first, up to 250, and the state it goes to at its end
   (Idle at first).
5. **Cancel:** one optional condition for the whole machine, read first in every state but Idle; then the state's rows in
   their order, then the time limit. At most one transition a bar. A cancel of one state is a row that goes to Idle.
6. **Remembered prices, both kinds:** values with a name, taken on entering a state (`level = highest(high, 20)`, read as
   `@level`), and automatic ones: the close, high and low of the bar it entered on, and the high and the low since.
   After a split or a dividend they are worked out again from their bar.
7. **Templates:** three, as examples of writing: a breakout, a pullback and its continuation; a squeeze, its release and a
   confirmation; oversold, steadying and back over an average.
8. **Where it is kept:** in its watcher. Used again or changed through **Edit a copy**; LK15 reads it from there.

## Answers (2026-12-23, before LK15)
Nine of the eleven as recommended; the third and the fifth are wider.

1. **Where the diagram is:** the Schematic tab there is. When the rule is a machine it draws states instead of gates: the
   same button in the Watch board and in Alerts, the same list of rules, the same following of the crosshair.
2. **Its look:** a column of states. Each is a box with its conditions written in it and how often each happened; an arrow
   goes from the row to the state it leads to, dashed for a time limit; the cancel is written once, under them. It is read
   in a narrow panel with 8 states too.
3. **Editing in the drawing too:** states added, arrows dragged and conditions changed, as in an expression's Schematic.
4. **The lane:** the state's name on every bar, X where it is not known, and a mark on each entry that rings. The conditions
   are the diagram's.
5. **All of it in LK15**, no LK15b: tests, guide and demo once, at the end.
6. **Edited in the watcher's form:** the diagram stands over the fields; a click on a state or a row opens its fields, a
   dragged arrow changes where a row goes; both are the same draft. The tab leads there through **Edit a copy**: a running
   watcher never changes.
7. **What followed, as the Event study:** in at the next bar's open, out at the close a fixed number of bars on, net of
   costs, against every other bar of the symbol. Its horizons and its least number of cases are Settings › Quant's.
8. **The returns behind a button, each version recorded as a trial** in the Event study's count. The plain counts are
   always shown.
9. **The chart's symbol at once, and a button for all the watcher's symbols** (its watchlist or universe), added up.
10. **Before saving too:** the counts are written on the form's drawing, a moment after each change, on the chart's symbol.
11. **The form shows the fields of what is picked** in the drawing and nothing else; **Add a state** is under it.

## Answers (2026-12-23, before LK16)
All four as recommended. LK16 started once FL1's code was on `main`, before FL1's own close (the user's decision).

1. **A finding that moves a number** is fixed in the round, with an ADR and a test that fails without it. One that would
   move a golden model or a `test_*_unchanged` snapshot goes to a separate round.
2. **A learn page to start from**, over the indicators, the language and the screens (the Phase plane and the Schematic
   are in no learn page today), and in the guide a table of what is new and where, as Phase LP's.
3. **No lab and no picture** in the 23 indicators' learn pages: they stand by the template, and it is now enforced.
4. **About 8 steps for the eye** in the phase's demo, one a screen: the videos are one step, the four comparisons with
   TradingView are one step. What a test already asserts is closed in the archive, with the test's name.

## Design (LK12)
- **The server cuts, the page draws.** `analysis/schematic.py` turns a rule into blocks and pins, `POST /api/schematic`
  answers them with their values on a window of bars, and the page lays them out. The parser is not written twice.
- **A block's value is its own part's**, from one run of the whole, never worked out from what goes into it.
- **The round trip:** the parser keeps each node's place in the text beside the tree, and a property test writes a random
  expression again from its blocks alone. LK13 stands on this.
- **`$name`** is a closed block that opens on its parts. A saved rule has it written out already, so it is seen in the
  editor only.
- **The layout is the page's** (`schematicLayout.ts`, no library): columns by the longest way to the output, a wire that
  passes a column has a place in it, heights by pooling neighbours, a track for each turning wire.
- **A rule of more than 30 blocks** starts with its deep parts folded.
- ADR 0233 has the reasons.

## Design (LK13)
- **The page never writes the language.** `POST /api/schematic/edit` takes a draft and one change and answers the texts
  after it; `analysis/schematic_edit.py` changes the blocks and writes the expression from them.
- **A draft is texts:** the expression, with `_number` and `_truth` for the empty pins, and one text for each loose part. No
  other compile knows those names, so nothing unfinished can be saved.
- **The pin's list** is `GET /api/schematic/blocks` (`analysis/blocks.py`): texts with empty pins, so what each gives and takes
  is the compiler's answer.
- **One undo** over the typing and the drawing (`useExpressionDraft.ts`).
- **A watcher is copied** through its own form, which can pause the original.
- ADR 0237 has the reasons.

## Design (LK14)
- **The machine is a rule of a watcher** (`models/machines.py`): up to 8 states and Idle, up to 6 rows and 4 remembered
  values in each, a limit of 1 to 250 bars. A machine that cannot be right is refused with its state's name: a state
  that nothing goes to, limits that never lead back to Idle, no state that rings, a `@name` that some way has not set.
- **The engine** (`analysis/machine.py`): at a bar's close the cancel, the rows, then the limit, one step at the most. Its
  golden model is a scalar loop over the whole history.
- **Known or not:** a run follows every way the machine could have gone until all have come together (`settle`). LK15's
  coverage reads the same run over the whole history.
- **The watcher keeps the last bar in Idle,** and a state it entered long ago with its entry's bar and its values
  (`analysis/machine_watch.py`): it walks from the first while the bars read hold it, else from the second.
- **The form** (`MachineFields.tsx`) holds the states by number; the names a condition may read reach the ordinary expression
  field and its full editor through a React context (`rememberedNames.ts`).
- ADR 0240 has the reasons.

## Design (LK15)
- **One run, three readers.** `analysis/machine_history.py` runs LK14's engine over a symbol's closed bars (the newest
  200,000) and keeps the last few runs by what they read. The lane, the diagram and the counts are cut from that run, so
  they agree with each other and with the Watch board.
- **A bar's state is the one after its close.** The bar still forming has none: the diagram then stands at the last closed
  bar and says so. A row that moved the machine is marked on the bar it moved it on: it belongs to the state before.
- **Counted from the steps, never from runs of equal bars:** a row may lead to its own state, which is a new entry. The
  state that a run is found in was entered on a known bar, by one of several rows: it is an entry that no row counts. The
  stay that has not ended has no length and is told apart. A state's entries are its exits and the open stay.
- **`POST /api/machine`** takes a saved watcher or a draft (the whole rule, so its bars and its symbols are read alike) and
  answers a window of bars with the state of each, and the counts over the history up to a replay's bar.
- **What followed** is a job on the Event study's engine as it is: one variant a state, its signal the bars that entered it,
  its baseline the bars on which the state is known. Entries and counted cases stand side by side: an entry whose window
  overlaps the one before, or that has no bar left in its session, is not counted.
- **The lane** says a state by its number and lists the names, so no name is read as "not known", and it lists the bars on
  which a state is entered again.
- **The diagram** (`MachineDiagram.tsx`) is boxes in HTML with the arrows in one drawing beside them, laid out by arithmetic
  (`machineLayout.ts`, no library): a line's height is fixed, so nothing moves as the crosshair does. The tab and the form
  draw it from the same draft (`machineDraft.ts`).
- **The form** (`MachineFields.tsx`) has the drawing over the fields of what is picked in it. Its counts are the draft's
  (`useDraftMachine.ts`): the whole rule goes to `POST /api/machine` a moment after a change.
- ADR 0243 has the reasons.
