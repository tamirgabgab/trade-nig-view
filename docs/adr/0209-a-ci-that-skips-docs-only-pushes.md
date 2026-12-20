# ADR 0209 — A CI that skips docs-only pushes

- Status: Accepted (2026-12-20)
- Round: OP2 (`docs/OP_PLAN.md`); the user's answers are under "Answers (2026-12-20, before OP2)". Amends ADR
  [0174](0174-fast-steady-ci.md) (what a push to `main` runs). No API, no number and no screen changes.

## Context
Every push to `main` ran the whole CI: 22 jobs, about 25 minutes, Windows included. A quarter of the commits change
only documents (69 of the last 300), most often a round's last commit (`docs(handoff)`), and their run checked code
that the commit before had just checked. Worse, the CI cancels a run of the same branch when a newer push arrives,
so that push cancelled the code commit's run and started over on the same code. Some documents are not documents
to the app: the learn pages (`docs/indicators`) and the guide (`docs/guide`) are served by it, and tests compare
their numbers, anchors and pictures.

## Decision
- **What a document is:** a Markdown file at the root (`README.md`, `HANDOFF.md`, `CLAUDE.md`) and anything under
  `docs/`, except `docs/indicators` and `docs/guide`. 47 of the last 300 commits are documents only by this rule.
- **`ci.yml` on a push** has a `paths` filter, read in order: `'**'`, `'!*.md'`, `'!docs/**'`, then
  `'docs/indicators/**'` and `'docs/guide/**'` again. A push of documents only does not start it, so the last code
  push's run goes on to its end, and the push brings no second run of the same code. A push with code, or with a
  learn page or the guide, runs everything as before. Pull requests, the nightly run and a run by hand are
  unchanged.
- **`docs.yml`** runs on a push that touches `**.md` or `docs/**`: one job on ubuntu, under a minute, with the
  runner's own Python. `scripts/check_links.py` checks that every relative link and picture in the Markdown names a
  file that exists. It skips code, URLs and `#anchor` links, and it skips the learn pages and the guide, whose links
  the app resolves and `test_guide.py` and `test_learn_pages.py` check. Every push therefore gets at least one check.
- **The same check is a static gate** in `scripts/test` (the eighth), so the full CI's static job and a local
  `test.ps1` run it too. The 22 links it found broken, all in `docs/history/handoff-log.md` (moved from the root
  with links still relative to it), were fixed.
- **The end of a round** (`CLAUDE.md` §9, the user's choice): when the last pushed commit is documents only, the
  session checks the Docs run of that commit and the newest full CI run on `main`, which holds the round's code.
  A round closes only when both are green.

## Consequences
- A round's `docs(handoff)` push costs a minute instead of 25, and no longer cancels the run of the code before it.
- A documents-only push gets no Windows check and no tests. Nothing in that set is read by the app or its tests.
- A wrong link in a plan, an ADR or the README now fails a check. Until now nothing read those links.
- GitHub's filter has two limits: a push of more than 1,000 commits always runs CI, and a diff of more than 3,000
  files runs it only when a file it matches is among the first 3,000. A round's push is far below both.

## Alternatives considered
- **`paths-ignore`:** it cannot exclude `docs/**` while keeping `docs/indicators/**` and `docs/guide/**`. Only
  `paths` reads `!` patterns in order.
- **A job that detects the change inside one workflow:** the workflow would still start, and its concurrency group
  would still cancel the code push's run.
- **Every Markdown and all of `docs/`, with the tests that read them:** it saves 22 more commits in 300, but the
  documents' run would need about 20 backend test files and guide-coverage in E2E, which is most of the full run.
- **Always a full run at a round's end (`workflow_dispatch`):** about 25 minutes for the HANDOFF commit, and the
  dispatch also runs the nightly jobs.
