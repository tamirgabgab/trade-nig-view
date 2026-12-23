# Lane F — Agents, chat, Desk, Planner, Portfolio

Read `lanes/F-sites.md`; map-names.md (defaults); map-menu.md (design B, G and defaults); map-find.md (marks in agents/); map-notes.md (the
Planner's four files and `agents/Reviews.tsx`).

You own every file of `agents/`, `chat/`, `desk/`, `planner/`, `portfolio/` under frontend/src (code, CSS modules, tests) and the new
`components/SymbolButton.tsx` (+ test, + CSS module if needed).

1. **Names** in agents, chat, desk as the sites list says (`keyLine` in ticketText.ts, the proposals' titles, the Desk's steps once each).
   Portfolio and Planner show what the user TYPED: no name changes there.
2. **`SymbolButton`**: `{ symbol, text? }`: a table's symbol that charts on click (`setSymbol` + `setView('chart')`), carries `data-symbol-menu={symbol}`, looks as
   the app's other symbol buttons in tables do (reuse the class or the look that exists; no pill), text `text ?? symbolName(symbol)`, at least
   24 px high without making the table's rows taller. Used in Portfolio › Holdings (text as typed, acting on `chart_symbol`; plain text
   when the row has no bars: `has_bars` false) and in the positions, orders and closed trades tables of AccountDetail and AgentDetail.
   Privacy: no amount, holding size or account name enters the button's name or the menu.
3. **`data-symbol-menu`** on Recommendations' ticket button.
4. **Marks** with `Term`: TicketView `Deflated Sharpe`, `Track record`; FilterCard `Deflated Sharpe`; CalibrationCard the word `Brier` in its sentence
   (`EvaluationTab.test.tsx` then asserts with `toHaveTextContent` on the paragraph).
5. **Shorter notes** (map-notes.md, exact lists): PlannerWithdrawResults, PlannerExplain, PlannerRunCharts, PlannerSimulation, agents/Reviews. Every warning
   and every number stays; `PlannerCompare.test` and `PlannerRanking.test` read phrases that must stay. Portfolio's own paragraphs are left alone.
6. Tests: SymbolButton (click, no bars, the attribute, the typed text), a name in the ticket's line and in a proposal, the marks. The folders'
   tests must pass.

`needs`: E2E and guide lines; `docs/guide/controls.json` patterns for the new buttons (exact accessible names).
