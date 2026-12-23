# ADR 0237 — An expression changed as a drawing

- Status: Accepted (2026-12-22)
- Round: LK13 (`docs/LK_PLAN.md`); extends ADR 0233 (the gate schematic) and 0166 (expressions). No new dependency and
  no `app.db` change.

## Context
LK12 draws an expression as gates and wires, 1:1 with its text. The user wants to change it there too: add, connect and
remove blocks. The text stays the source of truth: it is what a rule stores and the only thing the compiler reads.

## Decisions
- **The page never writes the language.** Every change is `POST /api/schematic/edit`: a draft, a block and what to do with it
  in; the texts after it out. The backend draws the draft, changes the blocks and writes the expression again from them
  (`analysis/schematic_edit.py`), so the parentheses and the canonical form are the language's own, and what comes back has
  passed the compiler. An edit that it refuses changes nothing and says why.
- **A draft is texts.** The expression, with a name for each empty pin (`_number1`, `_truth2`), and one text a loose part. The
  server keeps nothing between two calls. An empty pin is a name that only a draft's compile knows: in the check, in a
  watcher, on the chart it is an unknown name, so nothing unfinished can be saved.
- **The text changes when the drawing is whole.** Until then the editor's text, and Use expression, are the last whole one,
  and a line says so. The other way round, a text that is not an expression leaves the last drawing, which cannot be changed
  until the text is right: two halves are never merged.
- **One history** over the typing and the drawing (`useExpressionDraft`): an undo goes back over the last of either. A burst
  of typing is one step. While a change is on its way nothing else is taken, and Use expression waits for it.
- **A block is added from the pin** (the user's choice). A pin's list has only what fits it, a number or a truth: on a wire,
  the blocks that go in between; the blocks already drawn, the loose ones first, never one that the pin feeds; then the
  language by group, every readable indicator and the saved expressions; and what is typed, as it is. The list is the
  backend's (`GET /api/schematic/blocks`): each entry is a text with empty pins, so its kind and its pins are the
  compiler's answer, and a test fails when the language gets a function that has no entry.
- **What a block can become** is what takes the same inputs: `<` to `>=`, `mean` to `std`, an indicator's one output to
  another. What it cannot is done from the pin (**Instead**).
- **A block taken out** (the user's choice) leaves its pin empty and what fed it as a loose part. A drawing keeps at most 30.
- **A block that is read twice is one block**, so a change to it is a change in both places, as the drawing shows it.
- **A saved expression** (`$name`) is one closed block: it is removed or replaced whole, and **Write it out** puts its parts
  in its place. A number that is `$name` keeps the name, also under a minus: the parser folds `-$n` to one number, so its
  place now remembers the name.
- **A watcher is copied, not changed** (the user's choice). **Edit a copy** fills the Create watcher form with the whole rule
  and settings and, after the copy is created, pauses the original unless told not to: its log and its follow-ups' results
  are of the rule that it has. Only the expressions in its rows are changed as drawings; the drawing of the whole rule stays
  a view.
- **From the Schematic tab**, **Edit rule** opens the full editor on the chart's expression. The chart changes at Use
  expression only, and a text that is refused stays in the open editor.
- **The keyboard does all of it:** the arrows go to a block, Delete takes it out, and the line under the drawing has the
  marked block's operator, inputs and parameters as ordinary fields. The pins in the drawing and the dragged wire are the
  mouse's.

## Consequences
- The editor always asks for a draft, which has a **Result** block at the end: with nothing written yet it is what there is
  to click.
- Property tests make random changes on random expressions: every answer is a draft that draws, what is whole compiles, and
  taking a block out and wiring it back gives the text there was.
- A changed expression is written in canonical form: spaces and needless parentheses that were typed are gone after the
  first change in the drawing.
- LK9's lane names stay with an expression whose shape did not change (ADR 0224); a changed shape, and a watcher's copy,
  start plain.
