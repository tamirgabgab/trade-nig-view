# ADR 0166 — Expressions: a safe language for the user's mathematics, and strategies as watchers (NT3)

- Status: Accepted (2026-12-13)
- Round: NT3 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-13, before NT3)". Builds on ADR 0165
  (watchers), ADR 0161 (the screener's groups), ADR 0036 (Python strategies) and ADR 0162 (Telegram's outbox).

## Context
The user wants to write their own rules as mathematics (`sma(20) > sma(50) and rising(sma(20), 5)`), in the
screener and in watchers, see one on the chart, and have a Python strategy of `strategies/` tell them when it would
enter. A text typed by the user must never become code, and every number it gives must be the same as the
registry's, with no lookahead.

## Decision
- **Our own grammar, a closed tree.** `app/analysis/expr.py` reads a text character by character into nodes of a
  closed set (numbers, strings, names, calls, an output after a dot, `$name`, unary, binary, n-ary `and`/`or`,
  `not`). `and`, `or`, `not` are words; `**` is right-associative; a comparison does not chain. Nothing calls
  `eval`, `exec`, `compile` or `ast`; a name is only looked up in fixed tables. `test_expr_safety.py` tries
  `__import__`, attributes, dunders, lambda, a huge text and deep nesting, each refused with its column.
- **Limits:** 500 characters, depth 20, 200 nodes (saved expressions included), checked while parsing, before any
  recursion goes deeper (never a `RecursionError`). **The longest window is 250 bars summed along any one path**
  (`mean(mean(x, 200), 100)` is 300 and refused): the reading chosen for "a composed look-back up to 250"; an
  indicator's own warm-up does not count toward it. Every error says the column (1-based) and what is allowed.
- **Compiled to numpy, one value a bar.** `app/analysis/expr_eval.py` turns the tree into closures over arrays,
  with three-valued truth (1, 0, NaN for undecided: Kleene `and`/`or`/`not`, as LP9) and inf read as NaN. An
  indicator is called through `catalog.CATALOG[id].run`, the registry's own function: no second implementation.
  Shorthands: `sma(20)` = `sma(close, 20)`; params by position (the registry's order) or by name; an indicator with
  several outputs needs a dot. Sources are named only (`close`, `hl2`…). Time: `hour`, `minute` (intraday only, an
  error with its column on 1D and longer), `weekday`, `month`, `days_to("holiday" | "early_close")` on the symbol's
  calendar. Functions: lag, change, pct, mean, std (population), zscore, highest, lowest, slope, abs, min, max, log,
  sqrt, rising ($x_t > x_{t-n}$), falling, cross_above, cross_below, each against a scalar golden loop on every bar
  (`rtol=1e-9, atol=1e-12`, `tests/golden/test_golden_expr.py`); hypothesis draws random expressions and checks the
  golden equality, `check_no_lookahead` and that the last `lookback` bars decide the last value.
- **Look-back.** A compiled expression knows the bars a value reads: an indicator's warm-up + 1; a lag adds k, a
  window n − 1, a cross 1. A watcher reads `tail_bars(lookback)` as NT2; `test_expr_tail.py` checks the user's line
  and seven others give on the tail the value they give on the whole history.
- **In rows.** `ScreenOperand.expr` (a fifth kind of side; `ago` is refused: write `lag`) and a row with no `op` and
  no `right`, one true/false expression alone (stored as `eq 1` inside). Both fields are left out when empty, so
  every document and hash saved before reads the same (`test_nt3_unchanged.py`). An expression's values join the
  row's outputs under `=text` keys (`Values`); compiled texts are cached (`lru_cache(512)`). A screen's result shows
  each expression as a column (true/false as words). A watcher's message shows `text value` (a price in the tick),
  a true/false row `text true`; a text over 80 characters is cut with "…". Telegram stays plain text.
- **Saved expressions.** `PUT/GET/DELETE /api/expressions/{name}` in `app.db` (a `DocumentStore` with revisions);
  `$trend` in a text; a cycle is refused. A rule stores the text written out: the client writes `$name`s out through
  `POST /api/expressions/check` when a watcher is created and a screen is run, saved or watched, and the backend
  refuses a `$` in a stored rule. A later change to `trend` changes no rule. `check` always answers 200: `ok`, the
  written-out text, the kind, the look-back, whether it is a price, or the column and the message. `GET` also lists
  the language's functions and names for the editor's completion (one closed list, the compiler's).
- **On the chart.** `expr` (Expression, own pane) and `expr_price` (on the price): a `text` param type (a string of
  1 to 500 characters), compiled on 1m (so `hour` is NaN on daily bars, never an error on a chart), warm-up and
  look-back from the text, `calendar`/`zone` bound from the symbol and passed to the indicators inside; an
  expression indicator inside an expression, OBV and Anchored VWAP (whole history) and a regular-session indicator
  are refused. Full harness: golden loops, `check_no_lookahead`, the learn page. **An exception to "the frontend
  needs no change to add an indicator" (CLAUDE.md §6):** the `text` type is new, so every parameter editor (the
  chart's settings, Try it, my defaults) gained one `text` branch, `ExpressionParam`, and the legend cuts a text
  at 24 characters. It is generic: a later indicator with a `text` param needs no frontend change.
- **Python strategies as watchers.** `WatcherRule.strategy` (`name`, `params`, `side`: long, short or both; the
  filters then empty): it fires on the entry signal on a closed bar with NT2's edge, re-arm and cooldown;
  "long entry rule met" / "short entry rule met", both on one bar two lines of one message, counted as one bar.
  The tail is `SPEC["lookback"]` (new, optional, 1 to 5,000) else 5,000. The lookahead check (`python_signals`)
  runs when the watcher is saved and when the file's mtime changes; otherwise `signals_once`. The file may read
  longer intervals' closed bars (`ind(..., interval="1W")`), not on the research universe (daily bars only). A save
  reads its bars off the check's cache (another thread). A file that raises, reads the future, or runs over 5 s on
  one symbol pauses its watcher with the error as its note; the other alerts go on.
- **The screen.** In a row's left menu, **an expression** (screener and watchers only; the strategies' rule editor
  does not change), with **is true** or an operator; `ExpressionField` checks the text as it is typed (debounced, by
  the backend: no second parser in TypeScript) and a pen opens the full editor (completion, the saved expressions,
  save as, insert, delete). Create watcher's **Rule** offers **A Python strategy**. The Expression indicators' input
  uses the same field. A dialog over a dialog: Esc closes the top one only.

## Consequences
- The timing test (100 symbols × 10 expression watchers on 1m) measures 0.72 s against NT2's 4 s bound.
- A text with `$name` is written out when it is saved, so the screen shows the full text after a reload.
- The strategies' own rule editor and the backtester read no expressions yet; an expression reaches a backtest only
  through the Expression indicator.
