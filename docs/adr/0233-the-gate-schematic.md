# ADR 0233 — The gate schematic

- Status: Accepted (2026-12-22)
- Round: LK12 (`docs/LK_PLAN.md`); extends ADR 0166 (expressions), 0217 (gates), 0221 (the Logic analyzer) and 0227 (the
  Phase plane). A view: LK13 edits. No new dependency and no `app.db` change.

## Context
A rule has a waveform (the Logic analyzer), a distance (the Watch board) and a plane, but no picture of how it is
put together. The user, an engineer of digital logic, asked for the rule as gates and wires with live values, 1:1
with its text, so that it can later be edited as one (LK13).

## Decisions
- **The backend cuts, the page draws.** `POST /api/schematic` (`analysis/schematic.py`) answers the rule's text, its
  blocks with their pins, places and values on a window of bars, and which block is the result. The page lays them out
  (`schematicLayout.ts`) and draws them in SVG.
- **A block is a part of the rule with a value on every bar:** a gate, a comparison, a function, an indicator, a price. What
  it reads bar by bar is a wire, or a number written at its pin; what it does not (a length, a weight, an indicator's
  parameters) is in its label. Which is which is the compiler's own answer (`expr_eval.Probes`), so the picture cannot
  differ from how the rule is read.
- **A block's value is its own part's**, never worked out from its inputs: `bars_since(c) > 10` is decided on bars where
  `bars_since(c)` alone is not. An expression's come from one run of the whole that keeps each part's values: on
  1,000,000 bars 0.40 s, as without them, where running each block alone would cost up to six times as much. A form's rows and
  groups take the check's own verdicts (`watch.verdicts`), as the board and the lanes do.
- **Places beside the tree.** The parser notes where each node stands in the text in a table of its own
  (`expr.placed`); the nodes did not change, so equality, hashing and every saved text are as before.
- **The blocks are enough to write the expression again:** a property test rebuilds the tree of random expressions from
  the answer alone. LK13 needs this.
- **One text is one block** (the user's choice) inside one scope: its wire splits, and a click marks all its places. A saved
  expression (`$name`) is a block of its own that starts folded; its parts are not joined to the text around it. A stored
  rule has its saved expressions written out, so `$name` blocks are seen in the editor only. A form writes its numbers
  rounded, so one block there is also one set of numbers behind it: `< 0.10` of 0.099 and of 0.101 are two.
- **Beside the chart and in the editor** (the user's choice): a side panel tab at half the window, opened from the same
  places as the Phase plane, and a drawing under the text of the full editor, tied to the caret. The editor's values are on
  the bars that what is edited reads (a rule's: real prices, adjusted, its extended hours; an indicator's: its own interval
  and clock), up to the chart's last bar; a default for every chart has no bars, so no values. When the symbol has no such
  bars the gates are drawn with no values, and the line under them says why.
- **The bar under the crosshair**, else the last one (the user's choice). The page asks for the rule's bars between two
  of the chart's, 512 of the chart's at a time, so the crosshair moves inside them without a request. It asks by time,
  as a watcher on extended hours has more bars than the chart there (an answer holds at most the last 2,000). In a
  replay a bar's age is counted to the replay's bar, as in the Phase plane. A rule on another interval than the chart's
  shows its last bar that had closed, and offers its own interval: a value of a longer bar under a shorter one's
  crosshair would look like a value of that moment.
- **ANSI symbols** (the user's choice) for AND, OR, XOR and NOT; every other block is a box with its name and pins.
- **Our own layout, no library.** `@xyflow/react` draws but does not lay out; `elkjs` is 8 MB under EPL or GPL; `dagre` lays
  out, but its edges are not right-angled wires on tracks. Here the layout is: columns by the longest way to the result; a
  wire that passes a column has a place in it; the order that crosses fewest wires in a few sweeps; heights by pooling
  neighbours; a track for each turning wire. Tested on random rules: no two blocks overlap, no wire passes a block, no two
  wires share a line, and every wire is in one piece.
- **Folding hides what only the folded block reads.** A rule of more than 30 blocks starts with its deep parts folded.
- Not by colour alone: 1, 0 or x stands over each wire, and an undecided one is dashed. Every block is a button with its text
  and its value as its name; the drawing is one Tab stop, and the arrows follow the wires.

## Consequences
- `POST /api/schematic` takes a `to` bar of the chart's (`ChartBar`, shared with `/api/plane`), so a replay sees no later bar.
- The choice of a rule (`ruleTarget.ts`, `RuleOptions.tsx`) is shared by the Phase plane and the Schematic, and so is the
  request (`useRuleQuery`): in a replay the next step waits for the answer in flight, as it plays faster than a rule is
  read on a long history.
- The labels' digits follow Settings › Numbers, as the board's do.
- LK13 needs the kind each pin takes (a number, a truth); the answer does not tell it yet.
