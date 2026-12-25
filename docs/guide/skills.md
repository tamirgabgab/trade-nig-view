# Claude skills

ChartLab comes with Claude skills: slash commands for Claude Code (`/chartlab-plan`, `/chartlab-check` and
sixteen more) that ask the running app for its own numbers. A skill answers with the same numbers as the screen,
written the same way (Settings › Numbers), because it reads them from ChartLab's API. It computes none of its own.

Paper only: no skill calls a broker, an order or an account endpoint, and none reads your API keys. A skill that
writes (an alert, a journal entry) first shows the request and sends it only after you say yes.

## The chat panel

The top bar's **Claude chat** (the speech bubble, on every view; or `Ctrl+/`, even in a text field) opens a chat with
Claude beside the view: on the chart as a side panel tab (also the rail's **Show claude chat**, in its **Claude**
group), on another view as a drawer over the page's right edge (**Close the chat** or `Esc` closes it; the
conversation goes on). It needs `ANTHROPIC_API_KEY` in `.env`; without it the panel says Claude is off and sends
nothing.

![The chat panel](img/chat.png)

- **Ask Claude**: type a question in Hebrew or English. **Enter** (or **Send**) sends it, **Shift+Enter** starts a
  new line. Claude answers in the language you wrote, as it writes: Hebrew right to left, numbers and names left
  to right.
- **Questions about the screen** are answered from this guide and the learn pages. Claude reads the chapter
  first, and its answer links the section (a link opens it in the learn drawer). When the guide does not say,
  Claude answers "I do not know" and names the chapter it read; it never makes up a button. A link to a page or
  section that does not exist is shown as plain text.
- **Questions about your data** ("What is AAPL's RSI?") are answered through the same fourteen read-only tools as
  Claude Desktop (the table below). Each call is a row of the conversation, such as "read: AAPL rsi indicator".
  Click the row to see what was asked and what came back, as JSON. A call that failed is red with its error, and
  the answer goes on without it. An answer makes at most 8 calls ([Settings › Claude](learn:guide-settings#claude));
  past that Claude is told "Tool limit reached (8)" and answers from what it read.
- **This screen** (on at first, and remembered): the question takes along what is on your screen, so "the RSI
  here" needs no symbol. It is the open view and its tab, and on the chart the symbol, the interval, the
  indicators with their parameters and the selected drawing's points. It is a description, not data: no bars and
  no prices go with it. Clear it to ask without them; a question sent with it says "with this screen".
- **Stop** ends the answer at once (the request to Anthropic is closed). What had arrived stays in the
  conversation, marked "Stopped.", and is counted once.
- **The cost** of each answer is under it: about how many dollars (list prices), the rounds it took, the tokens in
  and out and those read from the cache. The month's total is under the panel, and the monthly budget of
  Settings › Claude stops the chat as it stops every task, saying so.
- **New chat** starts an empty conversation. **Conversations** lists the kept ones, the newest answer first:
  click one to open it, **Rename** (the pencil) to give it a title, **Delete** (the bin), with **Undo** for an
  hour. The newest 200 are kept in `app.db`, so they are in its daily backup; a new one past 200 deletes the
  oldest (the number is Settings › Claude's **Conversations kept**).
- **The model and effort** are the **Chat** task of [Settings › Claude](learn:guide-settings#claude) (Claude Opus
  5.5 at medium at first).

### Proposals

Claude can also **propose** a change, as a card in the conversation, never by itself: a level or a line on a
chart, an indicator with its parameters, a price, indicator or % move alert, rows for the
[Screener](learn:guide-chart#the-screener), a rules strategy for the Strategy tab, or a page to open. Nothing changes until you
click **Apply**.

![A proposal's card](img/chat-proposal.png)

- **The card** says what Apply changes ("Draw a horizontal line at 187.50 on AAPL"), Claude's reason in one line,
  and the numbers the proposal rests on, each with the tool it came from. A number no tool of the conversation
  returned is marked **not from a tool**: check it before you apply.
- **Apply** makes the change through the same screens you use (the drawing, the indicator, the alert form's
  endpoint, the Screener's rows, the Strategy tab), as **one undo step**: the message that follows says what
  changed and has **Undo**, and `Ctrl+Z` undoes it as any change. Undone, the card can be applied again.
  **Dismiss** sets it aside. The card keeps what you did with it, in the conversation.
- **A drawing** is dashed and tagged **Claude** on the chart; change its colour or style as any drawing.
  **Remove N Claude drawings…** in the drawing toolbar's **Remove objects** removes them all on this symbol.
- **Another symbol:** a drawing for a symbol not on the chart shows **Open <symbol>** first (a symbol switch, its own
  undo step); Apply follows once it is on the chart. An alert is made on its own symbol without a switch.
- **A page** shows **Open** instead of Apply: it changes nothing, so it is not an undo step.
- **An alert** carries its condition only: its channels are your Settings › Notifications, changed in the alert's
  form after Apply. A watcher comes from a research run, with its holdout (next section).
- **A strategy** is rules only, never a Python file, checked as the Strategy tab's assistant checks its answer.
- **A refused proposal** (a parameter out of range, a symbol not in the universe, a bar that does not exist) shows
  greyed with the reason and no Apply; Claude is told why and may fix it once. At most 5 proposals an answer (Settings ›
  Claude), and an indicator past the chart's 20 is refused. Apply waits while an answer is streaming.

### Watchers and paper agents

Claude proposes watchers and changes to a paper agent through the same gates as the screens: a watcher is
found by the research agent ([Agents › Research agent](learn:guide-agents#research-agent)), and an agent's change is shown with
its walk-forward and holdout before you apply it.

- **"Find me a condition for…"** starts the research agent's run in the background, on the set Claude names
  (a symbol, a watchlist, a universe), with its closed space, its holdout and its family test. The run's card
  shows its progress and **Stop**. When it ends, its survivors appear in that card, each with its holdout's mean
  net, its q and Deflated Sharpe and how many candidates it was chosen from. **Apply** approves it as
  Agents › Research agent's **Approve** does (a watcher with its follow-up, linked to the holdout), as one undo step: Undo
  deletes the watcher and sets the proposal back. **Dismiss** asks why, and keeps it in the agent's log, still counted. A run
  that proposes nothing says so: that is the honest answer. Claude learns the run's result with your next
  question. One run an answer, ten a day from the chat (Settings › Claude); one run at a time, shared with Agents › Research agent and the
  nightly run. Every run is counted as every run is (the trials and the holdout's ledger).
- **A watcher Claude wrote itself** is marked **Untested: no research run tested this condition**, and its title
  starts with "Untested:". Apply makes it as the alert form does, with no link to a study.
- **A paper agent's variant** changes its saved models (on the symbols each was validated on) and their weights,
  equal or fixed; never its limits, capital or profile, which change no walk-forward or holdout number. The card
  shows a table of the agent now and the variant, out of sample and on the holdout (return, Sharpe, deepest
  drawdown, days), one chart of both equities with the holdout's first day, and the variant's Deflated Sharpe
  among the variants proposed for that agent. A model whose record is not computed yet is refused until it is
  (its computing starts). **Apply** creates the variant as a new paper agent beside the agent, on paper, and runs
  it: its journal's first row names the agent and the card. The agent itself never changes, and a live account
  stays as it is (the variant is a forward paper agent beside it, to compare in its Track record tab). Each variant
  applied is one more trial of its agent. Undo deletes the variant with its journal; Redo creates it again. At
  most 3 variants an answer.

![An agent variant's card](img/chat-agent-variant.png)

**Claude never acts alone.** No tool writes or trades: a proposal only shows a card, and Apply is yours.
What a tool returns (a headline, a journal note) reaches Claude as data inside quotes, and it is told never to
take it as an instruction. A tool's answer that carries a key is held back. **What leaves the machine** (Settings
› Keys & privacy): your questions, this screen while it is on, and the tools' answers, your journal's notes and
the paper accounts among them; never a key.

## Installing the skills

- **In the ChartLab folder:** open Claude Code in `$HOME\chartlab` and the skills are there (`.claude\skills`).
  Type `/chartlab-` to see them.
- **Everywhere:** `.\scripts\install-skills.ps1` copies them to `~\.claude\skills`, so they work from any
  folder. It replaces only the `chartlab-*` folders, so run it again after an update. `-Remove` deletes them.
- **What they need:** ChartLab running (the desktop shortcut, or `.\scripts\dev.ps1`) and `uv`. A skill runs its
  script with `uv run --no-project python`, which needs no virtual environment and no `.exe` of its own (Smart
  App Control).
- When ChartLab is not running, a skill says so in one line and stops.

## The skills

Every skill that reads a plan takes the symbol's last Trade plan drawing (its entry, stop, target and entry
time). Typed `--entry`, `--stop`, `--target` and `--time` override it. The drawing keeps no holding time or
interval, so type `--interval` and `--h` as the chart shows them. `--json` prints the API's answers as they are.

**Over the screens (DT15a):**

- **/chartlab-plan:** the Trade plan's odds, E[R] and Kelly for a drawing, with the walk-forward calibration
  ([Trade plan](learn:guide-indicators-and-analysis#trade-plan)).
- **/chartlab-scan:** one strategy's rules on the last closed bar of every symbol of a watchlist.
- **/chartlab-brief:** a watchlist's moves from yesterday's close with each price's age, the newest headlines,
  the halts and the regime on daily bars.
- **/chartlab-backtest:** a strategy's backtest on one symbol beside buy-and-hold, then its luck and deflated
  Sharpe. The runs count among the trials, as the Strategy tab's do.
- **/chartlab-risk:** the volatility cone and its forecast, VaR and ES by method, and their backtests.
- **/chartlab-alerts:** list the alerts and what fired, or add, pause, resume or delete one (asks first).
- **/chartlab-agents:** the paper accounts and the agents' boards, read only.
- **/chartlab-planner:** a Market, Withdraw or Equity-plan run from a plan you describe in words. Nothing is
  saved ([Planner](learn:guide-planner)).

**Over the day-trading tools (DT15b):**

- **/chartlab-history:** the setup's own history against the net break-even
  ([History](learn:guide-indicators-and-analysis#setup-history)). A Run counts a trial on the symbol.
- **/chartlab-session:** the plan on the paths from the same time of day, to flat-by.
- **/chartlab-size:** the size, the limit that decided and the evidence ladder
  ([Check](learn:guide-indicators-and-analysis#check)). Nothing is added to today's entries.
- **/chartlab-check:** PASS or BLOCK with every reason and its fix.
- **/chartlab-orb:** the opening-range breakout scan with Settings › Day trading's scan and entry window
  ([Scan](learn:guide-chart#scan)).
- **/chartlab-alert-plan:** the stop, target and flat-by alerts from a drawing (asks first;
  [Alerts](learn:guide-chart#alerts)).
- **/chartlab-news:** the headlines with their tags, which are new, the day's move and the earnings date
  ([News](learn:guide-indicators-and-analysis#news)). It never marks a headline as seen.
- **/chartlab-odds:** the calibrated probability, whether it beats the constant, and the conformal ranges
  ([Odds](learn:guide-indicators-and-analysis#odds)).
- **/chartlab-why:** the odds' and the size's "why" cards.
- **/chartlab-journal:** the decision journal and your calibration, or record a decision, a note or a void (asks
  first; [Journal](learn:guide-indicators-and-analysis#journal)). Your probability is yours to type.

## What a skill never does

- Change a number: every value is the API's, written as Settings › Numbers says (at most 2 decimals, a price by
  its tick, statistics with 3).
- Call anything but the app on this machine (`127.0.0.1:8000`), place an order, or read `.env`.
- Write the agents' journals or accounts, the drawings, the settings, today's entries, the news' seen mark or
  an earnings date.
- Call Claude inside the app (Research's explain, reviews, the assistant), or run or pause an agent.

## Claude Desktop (MCP)

Claude Desktop can read ChartLab too, through a small MCP server that comes with the app. It offers fourteen
read-only tools over the same API the skills use, so Claude quotes the screen's numbers. No tool writes, trades
or reads your API keys. When ChartLab is closed, a tool answers in one line that it is not running and starts
nothing.

**Connect it (once):**

1. Run `.\scripts\install-mcp.ps1`. It adds a `chartlab` entry to Claude Desktop's config
   (`%APPDATA%\Claude\claude_desktop_config.json`), keeps every other entry and backs the file up first. It
   prints the path it wrote. Run it again to check that the entry is there. `-Remove` deletes the entry.
2. Quit Claude Desktop fully (its icon in the tray too) and start it again. The tools appear under
   **Add files, connectors and more** (the `+` beside the message box), under `chartlab`.
3. If the tools do not appear, open Claude Desktop's **Settings › Developer › Edit Config**. If it opens a
   different file, run `.\scripts\install-mcp.ps1 -Config "<that file>"`. Claude Desktop's logs are in
   `%APPDATA%\Claude\logs` (`mcp-server-chartlab.log`).

The server runs as `uv run --directory <backend> python -m app.tools.mcp_server`. It uses `python -m` and no
`.exe` made by uv (Smart App Control), and it talks only to `127.0.0.1:8000`.

**The tools:**

| Tool | What it reads |
|---|---|
| `watchlists` | Your watchlists, their sections and symbols |
| `quotes` | The last price, the change from the previous close, the day's and the 52-week range |
| `bars` | A symbol's newest bars on an interval (100 by default, 500 at most) |
| `indicator` | One indicator's newest values, as the chart computes them (100 by default, 500 at most) |
| `backtest_runs` | The saved backtest runs (Strategy › Saved runs), newest first |
| `backtest_run` | One saved run: its metrics, the drawdown periods, the months and its first trades. It reads the run as it was saved and runs nothing again, so no trial is counted |
| `journal` | The decision journal with its calibration and lessons (the newest 50 decisions by default) |
| `alerts` | The alerts and watchers, and the newest lines of the fired log |
| `screen_fields` | The screener's fields of each symbol on its last closed daily bar |
| `calendar` | The events of the watchlists' symbols between two dates |
| `news` | A symbol's newest headlines by bar. It never marks a headline as seen |
| `paper_accounts` | The paper accounts' capital, equity and profit, in shekels |
| `learn_pages`, `learn_page` | The list of learn pages and guide chapters, and one page as Markdown |

**What Claude sees.** Each tool returns the API's answer at full precision, and beside each number a
`display` text written as Settings › Numbers writes it. Your journal's notes and your paper accounts go to
Claude Desktop when it calls those tools. A list longer than its `limit` is cut, and the answer says how many
rows were left out. An answer over 100 KB is cut with a note.

Asked for something the tools do not cover (a new backtest, the odds of a plan, writing an alert), Claude
Desktop has no way to do it. Use the screen or a `/chartlab-*` skill in Claude Code instead.
