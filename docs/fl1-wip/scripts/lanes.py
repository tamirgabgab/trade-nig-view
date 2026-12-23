"""One owner for every file the maps ask to change; per lane, the full text asked of each file."""
import json, os, re, sys

ROOT = '/home/user/trade-nig-view'
S = '/tmp/claude-0/s/485016263033/scratchpad/fl'
F = 'frontend/src/'
C = F + 'components/'

def names(prefix, text):
    return [prefix + n for n in text.split()]

LANES = {
 'core': [F+'api/market.ts', F+'api/accounts.ts', F+'api/alerts.ts', F+'api/inbox.ts', F+'api/leaderboard.ts',
          F+'api/shownQuotes.test.tsx', F+'api/alerts.test.tsx', F+'store/uiStore.ts', F+'store/uiStore.test.ts', F+'test/setup.ts',
          *names(C, 'symbolName.ts symbolName.test.ts copyText.ts useSymbolItems.ts activityPolling.test.tsx')],
 'F1': [*names('backend/app/', 'api/markets.py api/screens.py api/today.py data/follow_ups.py data/universe.py main.py models/screens.py notify/service.py ui.py'),
        *names('backend/tests/', 'api/test_markets.py api/test_nt3_unchanged.py api/test_pair_symbols.py api/test_screens.py api/test_today.py api/test_xy4_unchanged.py unit/test_follow_up_service.py unit/test_notify_service.py unit/test_ui.py unit/test_learn_pages.py'),
        F+'api/markets.ts', F+'api/markets.test.ts', F+'api/schema.ts'],
 'F3': [*names(C, 'Tabs.tsx Tabs.module.css Tabs.test.tsx DatePicker.tsx DatePicker.test.tsx GlossaryTerm.tsx GlossaryTerm.module.css GlossaryTerm.test.tsx Term.tsx learnLinks.ts learnPages.test.tsx LearnDrawer.test.tsx'),
        'docs/indicators/glossary.md'],
 'A': [*names(C, 'Watchlist.tsx Watchlist.test.tsx WatchlistColumnsMenu.test.tsx WatchlistTabs.test.tsx WatchlistHeatmap.tsx WatchlistKeys.tsx keyTarget.ts keyTarget.test.ts shortcuts.ts shortcuts.test.ts useRovingToolbar.ts useRovingToolbar.test.tsx SymbolNoteDialog.test.tsx'),
       F+'store/watchlistStore.ts', F+'store/historyStore.ts', F+'store/historyStore.test.ts', F+'drawings/manager.ts', F+'drawings/manager.test.ts'],
 'B': [*names(C, 'RuleRow.tsx StrategyPanel.module.css Button.module.css'),
       *names(F+'screener/', 'RuleGroups.test.tsx ScreenResults.tsx ScreenerPage.tsx ScreenerPage.test.tsx')],
 'C': [*names(C, 'SettingsDialog.tsx SettingsDialog.module.css SettingsDialog.test.tsx settingsIndex.ts settingsIndex.test.ts DatesSettings.test.tsx')],
 'D': [*names(C, 'WindowTitle.tsx WindowTitle.test.tsx GeneralSettings.tsx CommandPalette.test.tsx CommandPaletteSearch.tsx commands.ts commands.test.ts usePaletteCommands.ts'),
       F+'routes.ts', F+'store/layoutSync.ts', F+'store/layoutSync.test.ts', F+'store/notify.ts',
       'frontend/index.html', 'frontend/public/manifest.webmanifest', 'scripts/_common.ps1', 'scripts/dev.ps1', 'scripts/install-shortcut.ps1', '.github/workflows/ci.yml'],
 'E1': [*names(F+'today/', 'TodayPage.tsx TodayPage.test.tsx Today.module.css'),
       *names(F+'markets/', 'IndexTiles.tsx MarketMap.tsx MarketsPage.tsx Movers.tsx Movers.test.tsx NewsCard.tsx'),
       F+'calendar/CalendarPage.tsx'],
 'E2': [*names(F+'research/', 'AgentTab.tsx BreadthTab.tsx CorrelationTab.tsx EtfLabTab.tsx EtfLabTab.test.tsx EventResults.tsx PortfolioTab.tsx PortfolioTab.test.tsx RelativeStrength.tsx ResearchPage.tsx ResearchPage.test.tsx ResidualsTab.tsx RotationTab.tsx SectorMap.tsx SectorReturns.tsx SectorTabs.test.tsx SectorTreemap.tsx')],
 'F': [*names(F+'agents/', 'AccountDetail.tsx AgentDetail.tsx BoardPortfolio.tsx CalibrationCard.tsx EvaluationTab.test.tsx FilterCard.tsx NewAgentPanel.tsx Recommendations.tsx ReconciliationTab.tsx ReviewCard.tsx Reviews.tsx RiskCard.tsx TicketView.tsx ticketText.ts ticketText.test.ts'),
       *names(F+'chat/', 'ProposalCard.tsx proposals.ts'), *names(F+'desk/', 'DeskPanel.tsx DeskTrigger.tsx deskSteps.ts'),
       *names(F+'planner/', 'PlannerCompare.test.tsx PlannerExplain.tsx PlannerRanking.test.tsx PlannerRunCharts.tsx PlannerSimulation.tsx PlannerWithdrawResults.tsx'),
       F+'portfolio/PortfolioPage.tsx', C+'SymbolButton.tsx'],
 # Names and nothing else (or names and a printed text helper).
 'G1': names(C, 'AssistantAnswer.tsx BackfillSection.tsx BackfillSection.test.tsx BacktestPanel.tsx ChartBackdropDialog.tsx CheckListSection.tsx DataQualityPanel.tsx DayEntriesList.tsx EquitySweepPanel.tsx EquitySweepTab.tsx FollowUpsTab.tsx ForecastPanel.tsx IdeaCard.tsx InboxButton.tsx IndicatorPreviewChart.tsx LayoutDialogs.tsx LeaderboardDetail.tsx LeaderboardStatus.tsx NewsPanel.tsx PracticeResults.tsx PrintReport.tsx RecordDecision.tsx RegimePanel.tsx ResearchArea.tsx ResearchView.tsx RiskPanel.tsx SavedResearch.tsx SectorResults.tsx SetupHistoryPanel.tsx StrategyResearch.tsx SweepResults.tsx SymbolNoteDialog.tsx SymbolNoteLine.tsx SymbolSearchDialog.tsx SymbolSearchDialog.test.tsx SyntheticForm.tsx SyntheticSymbolDialog.tsx SyntheticSymbolDialog.test.tsx TookItForm.tsx TopToolbar.tsx VolatilityCone.tsx VolatilityPanel.tsx WatchlistResults.tsx evaluationText.ts runDiff.ts strategyText.ts useDrawings.ts'),
 # The menu itself, the chart's own menu, and the glossary marks.
 'G2': names(C, 'SymbolMenu.tsx SymbolMenu.test.tsx ChartContextMenu.tsx ChartContextMenu.test.tsx ScanPanel.tsx ScanPanel.test.tsx ScreenerResults.tsx ChancesTable.tsx ChancesTable.test.tsx ForecastValidation.tsx JournalPanel.tsx LeaderboardBoard.tsx RiskDetails.tsx SizeAnswer.tsx TradesTable.tsx VerdictCard.tsx VolatilityDetails.tsx'),
 'H': [*names(F+'board/', 'WatchBoard.tsx boardView.ts boardView.test.ts'),
       *names(C, 'AlertDialog.tsx AlertDialog.test.tsx AlertForm.tsx AlertsPanel.tsx ExpressionSchematic.tsx MachineCoverage.tsx MachineFollowed.tsx PhasePlane.tsx PlanePanel.tsx RuleMachine.tsx RuleReads.tsx RuleSchematic.tsx WatcherForm.tsx drawingAlerts.test.tsx')],
 'stitch': [F+'App.tsx', F+'App.test.tsx', 'E2E', *names('frontend/e2e/', 'a11y.spec.ts calendar.spec.ts demo-<phase demo-lk.spec.ts demo-ut.spec.ts demo.ts flip.spec.ts guide-coverage.spec.ts guide-shots.spec.ts guideWalk.ts inbox.spec.ts interface.spec.ts multichart.spec.ts pairs.spec.ts planner.spec.ts polish.spec.ts screener.spec.ts sectors.spec.ts smoke.spec.ts strategy.spec.ts structure.spec.ts synthetic.spec.ts today.spec.ts workspace.spec.ts')],
 'docs': ['.ux-profile.md', 'README.md', 'docs/ARCHITECTURE.md', 'docs/adr/0103-shared-primitives.md', 'docs/adr/0244-*.md', 'docs/adr/README.md', 'docs/guide/chart.md', 'docs/guide/controls.json', 'backend/tests/unit/test_guide.py'],
 # Asked only by an option he did not pick (the Explanations setting).
 'none': [F+'store/settingsStore.ts', F+'store/settingsSync.ts', F+'store/settingsSync.test.ts', F+'store/appearanceStores.test.ts', F+'styles/global.css', C+'AppearanceSettings.tsx',
          'backend/app/models/settings.py', 'backend/tests/api/xy8_settings.py'],
}

def norm(p):
    p = p.split(':')[0].strip().rstrip(',').split(' ')[0]
    if p.startswith(ROOT + '/'): p = p[len(ROOT)+1:]
    if p.startswith('e2e/'): p = 'frontend/' + p
    if not p.startswith(('frontend/','backend/','docs/','scripts/','.','README','E2E')):
        if os.path.exists(f'{ROOT}/{F}{p}'): p = F + p
    return p

owner = {}
for lane, files in LANES.items():
    for f in files:
        if f in owner: sys.exit(f'two owners: {f}: {owner[f]} and {lane}')
        owner[f] = lane

paths = json.load(open(f'{S}/byfile.json'))
lost = [p for p in paths if norm(p) not in owner]
gone = [f for f in owner if f not in {norm(p) for p in paths}]
missing = [f for f in owner if owner[f] not in ('stitch','docs','none') and not os.path.exists(f'{ROOT}/{f}')]
print('paths', len(paths), 'owned', len(owner), '\nno owner:', lost, '\nowned but in no map:', gone, '\nnew files (do not exist yet):', missing)
print({k: len(v) for k, v in LANES.items()})

maps = json.load(open(f'{S}/maps.json'))['maps']
asked = {}
for m in maps:
    for kind, text in (('change_sites', 'what'), ('tests_touched', 'why')):
        for site in m[kind]:
            p = norm(site['file'])
            line = site['file'].split(':', 1)[1] if ':' in site['file'] else ''
            asked.setdefault(p, []).append((m['key'], kind, line, site[text]))
unknown = sorted(p for p in asked if p not in owner)
print('asked with no owner:', unknown)
for lane, files in LANES.items():
    if lane in ('core', 'F1', 'F3'): continue
    out = [f'# Lane {lane}: what the maps ask of each file (full text)\n']
    for f in files:
        out.append(f'\n## {f}{"" if os.path.exists(f"{ROOT}/{f}") else "  (NEW)"}')
        for key, kind, line, text in asked.get(f, []):
            out.append(f'- [{key}{" test" if kind == "tests_touched" else ""}{" :" + line if line else ""}] {text}')
    open(f'{S}/lanes/{lane}-sites.md', 'w').write('\n'.join(out) + '\n')
