# ADR 0065 — Review 3, V7 and V8: tests in any order, a round closes on its CI run, an install tried again until it succeeds

- Status: Accepted (2026-11-30)

## Context
Review 3's V7 (tests and CI) and V8 (docs and scripts) rounds ran in one session (the user's decision). V7 ran the
backend four times (two shuffled orders, three time zones), Vitest four times (two shuffled), E2E three times in a
row, 48 sampled mutations of the critical modules, a static scan for tests that check nothing, and read the CI
history of `main`. V8 checked the README, `ARCHITECTURE.md`, the roadmap, the ADR index, `CLAUDE.md` and every script
and its twin. Findings V7-1 to V7-8 and V8-1 to V8-8 are in `docs/REVIEW3.md`. The ones that shape how the project
works:
- **The Windows CI job had been red for 113 commits (V7-1)**, on two tests that hold on Linux only, while every
  round closed on the Linux gates.
- **A test depended on the order of its file (V7-2):** `React.lazy` keeps a page once any test loaded it.
- **`update.ps1` and `update.sh` never tried a failed install again (V8-5):** they installed only when a lock file
  changed in the pull, or the folder was missing.

The user's decisions: the CI rule in `CLAUDE.md`; no coverage in `test.ps1`; no `pytest-xdist`; Vitest shuffled for
good; directed tests for the mutations caught only end to end; tests for `useWatchlistEditor`; a full refresh of
`ARCHITECTURE.md`; all the `CLAUDE.md` changes; V0-4 closed without a change; the learn page's formulas fixed.

## Decision
- **A round closes on the CI run of its pushed commit** (`CLAUDE.md` §9, the end of a round in one ordered list):
  every job green, the Windows gates included, or the user is told why one is red.
- **Tests hold on every platform:** a body nested 1,000 levels deep for the 422 (CPython 3.13's C recursion limit is
  about 3,000 on Windows, 10,000 on Linux), a new test that 100,000 levels are a 400 everywhere, and a 100 MB memory
  bound for the regime bootstrap (66.9 MB on Windows, 58.6 on Linux, 336 unchunked).
- **Tests run in any order:** Vitest shuffles every run (`sequence.shuffle`, the seed printed on a failure); a test
  that needs modules no other test loaded has a file of its own (`AppLazy.test.tsx`).
- **No Hypothesis deadline anywhere:** a `chartlab` profile in `tests/conftest.py` (a slow runner is not a bug).
- **A test at each boundary a mutation reached only end to end (V7-3):** a sale slipped past zero, an open exactly at
  the stop, equity of exactly zero, a carried loss in a sale's tax, session offsets in the exchange's zone.
- **`test.ps1` runs pytest without coverage** (a third of its time); `test.sh`, the Ubuntu job, still reports it.
- **An install leaves a stamp** of its lock files' SHA-256s (`.venv/.chartlab-lock`,
  `node_modules/.chartlab-lock`), written by `setup` and `update` only once the install succeeds, in one format for
  both shells. `update` installs whenever the stamp is missing or stale. CI checks the retry in both shells.
- **The collector's log** (`data\collect-intraday.log`) is UTF-8 and keeps stderr (merged under a `Continue`
  preference, Python in UTF-8 mode); CI checks it on Windows. `lint.ps1` exits 1 on what it cannot fix.
- **A wide formula is re-marked on each `loadingdone` of the document's fonts** (V7-7): KaTeX's fonts widen it after
  the first pass while the article keeps its size.
- **The ADR index lists what amended each ADR** ("Accepted; amended by ADR …"); no ADR has been superseded whole.
- **Whole-unit sizing no longer loses a unit to float rounding (V7-8):** `floor(money / price)` with a ratio within
  1e-12 of a whole number counted as that number, in the engine and the golden model alike (the user left the
  choice to the session). Before, about 4.6 % of prices bought a unit less than asked (`3p / p` is
  2.9999999999999996 for some `p`), and the two sides disagreed on `--hypothesis-seed=1`.

## Consequences
- A backtest in whole units can now buy one unit more than before on some prices: its results change there.
- The first start after this update reinstalls the libraries once: no stamp exists yet. Offline at that moment,
  `npm ci` fails and the app waits for the network.
- A random Vitest order can show a new order dependency on any run; the printed seed reproduces it
  (`npx vitest run --sequence.seed=<seed>`).

## Alternatives considered
- **`pytest-xdist`** (about 3× faster on CI's four cores): declined by the user; one new tool and a scoreboard file
  written once.
- **`vmThreads` for Vitest (V0-4):** about 10 % faster and breaks a `location` stub; not taken.
- **`vi.resetModules` for the lazy test:** a later test in the same file could then load a second copy of the
  stores; a file of its own is simpler.
- **Observing each formula with the `ResizeObserver`:** a formula's box does not resize when its content widens.
- **mutmut or Stryker:** not installed (a new tool needs the user's approval); 48 mutations were applied by hand.
