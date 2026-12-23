# ADR 0170 — The research agent: a closed space searched, a holdout it never sees, survivors proposed as watchers (NT7)

- Status: Accepted (2026-12-14). Amended 2026-12-23 with ADR 0168: the research universe's prices are adjusted for
  dividends (below)
- Round: NT7 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-14, before NT7)". Builds on ADR 0168
  (NT5's event study: the reading of a set, the costs, episodes, the bootstrap), ADR 0167 (NT4's follow-ups and the
  research link), ADR 0165 and 0166 (watchers and expressions), ADR 0149 and 0155 (QB3's family tests, QB8's
  features), ADR 0039 (Claude through `checked`) and ADR 0162 (Telegram).

## Context
The user asked for an agent that searches for conditions, tests them honestly and proposes them as alerts. A search
over many conditions finds something in pure noise, so the agent's design is mostly about what it may look at and
what it must count.

## Decision
- **The space is closed and countable** (`app/analysis/agent_space.py`): atoms from five templates on the registry's
  indicators (an output against a level, against another output, a cross, a z-score, rising or falling) on a coarse
  grid, plus time filters (weekday, month) and, on request, QB8's features. A candidate joins up to three atoms of
  distinct groups. The budget (Settings › Quant, 1,000) takes the singles, then pairs and triples drawn by the seed
  plus the runs already made on the set, side and horizon; a budget under the space takes the singles from every
  template in turn. Each atom is one NT3 expression, and its verdicts are the watcher's own (`watch.verdicts`), so
  the condition proposed is exactly the condition watched.
- **Claude narrows, never reads data**: a goal in words is sent with the catalogue of templates and groups, never a
  symbol, a date, a bar or a result (`app/assistant/agent_goal.py`); its answer is intersected with the templates
  checked. No key: a goal is refused with a 503, the plain space runs without one.
- **The holdout**: the newest share of the pooled bars (Settings › Quant, 30 %; a quantile of every symbol's bars, so
  unequal histories do not hand most of them to the holdout). Its first day is stored in the ledger of the set, side
  and horizon on the first run and kept: later runs never search bars that judged a finalist, and new days join the
  holdout. The worker gets the discovery slice first (`discovery_slice`; `discover` raises `HoldoutReadError` on a
  later bar) and the whole frames only for the finalists' stage.
- **The test** (`app/analysis/agent_search.py`, formulas in the docstring): on discovery, the date-clustered t of the
  edge over each symbol's baseline, 4 purged folds (3 positive needed), net of NT5's costs and at double costs;
  the best 20 go to the holdout. There, Benjamini-Hochberg over every candidate this holdout has ever judged (the
  ledger), Romano-Wolf's StepM and Hansen's SPA against "no rule" on each date's edge, and the Deflated Sharpe with
  the true N (every candidate ever tried on the set, side and horizon: `trials.record`). A survivor has enough
  holdout occurrences, q under the FDR, StepM's keep, a positive mean at double costs and a positive edge in most
  holdout years; a near-duplicate of a better one (70 % of its firings shared), a rule already proposed on the set,
  side and horizon, and those past the run's most proposals (5) are not proposed.
- **The run is a job** (`/planner/jobs`: progress and Stop) in `app/api/agent.py`: the bars in the job's thread,
  both stages in a spawned worker process; the progress and Stop travel through a Manager's queue and event (no
  module state in the worker), and Stop reaches both stages. A symbol that fails is a note. Runs, proposals and the
  ledgers are one `DocumentStore` (`app.db`'s `agent_runs`, in shutdown's close list); the oldest runs and proposals
  past 200 and 500 go, never an approved proposal.
- **The proposal card**: the rule in words and as an expression, discovery and holdout side by side, the tests, the
  double-cost mean, the stability, what an NT4 follow-up would have recorded over the holdout, how many it was chosen
  from and "why this may be luck". Approve makes an NT2 watcher (every turn) on the run's set with an NT4 follow-up at
  the horizon and a `ResearchLink` to the holdout's interval of the mean net; a set of several typed symbols must be
  a watchlist first. Dismiss keeps it (still counted).
- **The flag**: the log asks the follow-ups for each approved proposal's record; one that fell out of the holdout's
  interval (`research.decayed`) is flagged on the card, and the watcher's follow-up record says so already (NT4). The
  board (NT6) is not changed.
- **Nightly** (off by default): a thread looks every 15 minutes for a new closed session in SPY's cached bars and
  runs once a session on Settings › Quant's set; its proposals go to Telegram as one message, counted toward the daily
  cap.
- **Paths**: `POST /api/research/agent` (202, a job), `GET /api/research/agent/jobs/{id}`, `GET
  /api/research/agent/log` (not `/research/agent`: C2's `/research/{name}` holds that path) and `PUT
  /api/research/agent/proposals/{id}`.

## Consequences
- Most runs propose nothing, and the screen says that this is the honest answer.
- Rerunning cannot buy a finding: every candidate stays counted in the trials and in the holdout's family, and a
  fixed holdout cannot be searched later. Changing Settings › Quant's holdout share applies to a set, side and
  horizon's first run only.
- Only daily bars; one horizon per run; no stops or targets in the follow-up the card shows.
- Additions only: `test_nt7_unchanged.py` (every alert kind, the NT2/NT3 watchers, the follow-ups, NT5's study, NT6's
  board, the trials and the settings document) reads as before; no indicator, golden model or number changed.

## Amendment (2026-12-23, the user's decision)
The agent reads its set through NT5's reader, so ADR 0168's amendment holds here: on the research universe the search
and the holdout now read prices adjusted for dividends, as the watcher Approve makes does. The runs and the proposals
made before keep their numbers, and every candidate they tried stays counted in the trials and in the holdout's family:
nothing is reset, since a holdout that was read cannot be unread.
