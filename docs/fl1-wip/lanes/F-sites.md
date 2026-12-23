# Lane F: what the maps ask of each file (full text)


## frontend/src/agents/AccountDetail.tsx
- [names :127,299,328,369,426] The account's symbols, positions, orders, trades and journal.
- [menu :299] Decision 1, second option: also 328 (orders) and 369 (closed trades)

## frontend/src/agents/AgentDetail.tsx
- [names :151,251,290,325] The symbol select's text (its value stays), positions, orders, journal.
- [menu :251] Decision 1, second option: also 290 (orders)

## frontend/src/agents/BoardPortfolio.tsx
- [names :55] Allocation rows.

## frontend/src/agents/CalibrationCard.tsx
- [find :17] 7: the word 'Brier' in the sentence. 1 mark

## frontend/src/agents/EvaluationTab.test.tsx
- [find test :98] BREAKS: getByText(/Brier 0.241 against 0.248/) reads one element's own text, and the marked word splits the sentence. Assert with toHaveTextContent on the paragraph

## frontend/src/agents/FilterCard.tsx
- [names :187,222] Left out list, trades.
- [find :138] 7: 'Deflated Sharpe' (34). 1 mark

## frontend/src/agents/NewAgentPanel.tsx
- [names :197] Its symbols (N): ... .

## frontend/src/agents/Recommendations.tsx
- [names :268,288] Not read: ..., the ticket's name in the list.
- [menu :278] data-symbol-menu on the ticket's button

## frontend/src/agents/ReconciliationTab.tsx
- [names :187,222,261] Row, fill and lot symbols.

## frontend/src/agents/ReviewCard.tsx
- [names :14] symbol A: ... .

## frontend/src/agents/Reviews.tsx
- [notes :83] 3 lines to 2. Keep "Last review ...", "never symbols, dates or the holdout", "It changes nothing" and that its hypotheses count as the profile's trials. Cut the list of records it reads (docs/guide/agents.md:736-745).

## frontend/src/agents/RiskCard.tsx
- [names :39] The largest symbol.

## frontend/src/agents/TicketView.tsx
- [names :128] The ticket's heading.
- [find :48] 7: Row's dt through Term: 'Deflated Sharpe' (262) and 'Track record' (277). 2 marks

## frontend/src/agents/ticketText.ts
- [names :99,103,106] keyLine: Buy 0.01235 BTC at the next open.

## frontend/src/agents/ticketText.test.ts
- [names test :93-97] Expects 'Buy 0.01235 BTC-USD at the next open' with no names set: passes. Add the same line with BTC once the names are set.

## frontend/src/chat/ProposalCard.tsx
- [names :115] Open {symbol}.

## frontend/src/chat/proposals.ts
- [names :127,141,156,171] The proposals' titles and their set of symbols.

## frontend/src/desk/DeskPanel.tsx
- [names :37] The Desk's heading.

## frontend/src/desk/DeskTrigger.tsx
- [names :104] No scan row for ... .

## frontend/src/desk/deskSteps.ts
- [names :151,153,155,167] The steps' sentences.

## frontend/src/planner/PlannerCompare.test.tsx
- [notes test :108] "add up to the return, to the rounding shown".

## frontend/src/planner/PlannerExplain.tsx
- [notes :80] 3 lines to 2. Keep "add up to the return, to the rounding shown" and "The mortgage's share can be negative even when borrowing pays". Cut the averaging over orders and why it is negative (docs/indicators/what-the-answer-depends-on.md:41 and :163-166; the link is at planner/PlannerExplain.tsx:69).

## frontend/src/planner/PlannerRanking.test.tsx
- [notes test :44] ONLY IF MIXED PARAGRAPHS ARE SPLIT (options B and C). With the default Shown nothing breaks, but a split across one of these phrases would: planner/PlannerRanking.test.tsx:44; planner/PlannerBreakevenMap.test.tsx:75, :95; planner/PlannerCompare.test.tsx:105-106, :319; portfolio/PerformanceTab.test.tsx:118, :129; portfolio/NetWorthTab.test.tsx:120; portfolio/StressTab.test.tsx:266; portfolio/SaleDialog.test.tsx:148, :164; portfolio/TaxPapers.test.tsx:204; portfolio/MyRules.test.tsx:152; portfolio/YearEndList.test.tsx:158; markets/Movers.test.tsx:60, :88, :104; research/SectorTabs.test.tsx:174, :257, :261; agents/Ranking.test.tsx:140, :152, :200, :204; e2e/planner.spec.ts:999; e2e/agents.spec.ts:206; e2e/portfolio.spec.ts:226; e2e/demo-rm.spec.ts:103, :348, :613; e2e/sectors.spec.ts:111.

## frontend/src/planner/PlannerRunCharts.tsx
- [notes :62] 3 lines to 2. Keep where the steps start and end, that they add up exactly, and what Real and Inflation mean. Cut the list of steps and "the principal repaid being no cost" (docs/guide/planner.md:319-326; the link is at planner/PlannerRunCharts.tsx:69).

## frontend/src/planner/PlannerSimulation.tsx
- [notes :256] 3 lines to 1. Keep "Net worth on the way is before any exit cost or tax" and what uses the real end values. Cut the Sharpe and Sortino details (docs/indicators/risk-metrics.md:128, :168 and :217; the link is at planner/PlannerSimulation.tsx:262).

## frontend/src/planner/PlannerWithdrawResults.tsx
- [notes :243] 3 lines to 2 (4 to 3 with an apartment). Keep that the cost share stands in for unknown purchases and what 0 % and 100 % mean. Cut the sentences on a fixed amount and on a percent (docs/indicators/cost-basis.md:131-132). Keep the target's sentence and the apartment's: I found no document that holds them. The learn link is already in the form (planner/PlannerWithdraw.tsx:426).

## frontend/src/portfolio/PortfolioPage.tsx
- [menu :407] Decision 1, second option: Holdings' symbol as SymbolButton with h.chart_symbol; text when !h.has_bars

## frontend/src/components/SymbolButton.tsx  (NEW)
- [menu :1] Decision 1, second option: new button for a symbol in a table
