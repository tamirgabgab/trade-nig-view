import { lazy, Suspense, useEffect, useLayoutEffect, type CSSProperties } from 'react';

import styles from './App.module.css';
import { useAccountNotes } from './api/accounts.ts';
import { useBackupWarning } from './api/backups.ts';
import { useAlertFirings } from './api/alerts.ts';
import { AlertDialog } from './components/AlertDialog.tsx';
import { BacktestPanel } from './components/BacktestPanel.tsx';
import { BottomBar } from './components/BottomBar.tsx';
import { ChartWorkspace } from './components/ChartWorkspace.tsx';
import { CommandPalette } from './components/CommandPalette.tsx';
import { DrawingToolbar } from './components/DrawingToolbar.tsx';
import { IndicatorsDialog } from './components/IndicatorsDialog.tsx';
import { LayoutDialogs } from './components/LayoutDialogs.tsx';
import { LazyBoundary } from './components/LazyBoundary.tsx';
import { LearnIndexDialog } from './components/LearnIndexDialog.tsx';
import { RightSidebar } from './components/RightSidebar.tsx';
import { SettingsDialog } from './components/SettingsDialog.tsx';
import { ShortcutsDialog } from './components/ShortcutsDialog.tsx';
import { SymbolSearchDialog } from './components/SymbolSearchDialog.tsx';
import { SyntheticSymbolDialog } from './components/SyntheticSymbolDialog.tsx';
import { Toast } from './components/Toast.tsx';
import { TopToolbar } from './components/TopToolbar.tsx';
import { useAppHotkeys } from './components/useAppHotkeys.ts';
import { NARROW_QUERY, useMediaQuery } from './components/useMediaQuery.ts';
import { usePresence } from './components/usePresence.ts';
import { useLivePrices } from './components/useLivePrices.ts';
import { recordHistory } from './store/historyStore.ts';
import { PANEL_WIDTHS, usePanelWidthStore } from './store/panelWidthStore.ts';
import { startLayoutSync } from './store/layoutSync.ts';
import { useSettingsStore } from './store/settingsStore.ts';
import { usePracticeStore } from './store/practiceStore.ts';
import { useStrategyStore } from './store/strategyStore.ts';
import { useThemeStore } from './store/themeStore.ts';
import { useUiStore } from './store/uiStore.ts';
import { startWorkspaceSync } from './store/workspaceStore.ts';

// The planner and the research pages load with their first visit, not with the chart.
const PlannerPage = lazy(() =>
  import('./planner/PlannerPage.tsx').then((m) => ({ default: m.PlannerPage })),
);
const MarketsPage = lazy(() =>
  import('./markets/MarketsPage.tsx').then((m) => ({ default: m.MarketsPage })),
);
const ResearchPage = lazy(() =>
  import('./research/ResearchPage.tsx').then((m) => ({ default: m.ResearchPage })),
);
const AgentsPage = lazy(() =>
  import('./agents/AgentsPage.tsx').then((m) => ({ default: m.AgentsPage })),
);

/** Application shell: five regions laid out like a desktop charting terminal, and the backtest
 * results under the chart when they are open (B2). */
export function App() {
  const theme = useThemeStore((s) => s.theme);
  const accent = useSettingsStore((s) => s.accent);
  const textScale = useSettingsStore((s) => s.textScale);
  const view = useUiStore((s) => s.view);
  const open = useStrategyStore((s) => s.resultsOpen);
  const asked = useStrategyStore((s) =>
    [s.run, s.sweep, s.walk, s.luck, s.watchlistRun, s.screen].some((x) => x !== null),
  );
  const practice = usePracticeStore((s) => s.session !== null || s.shown !== null);
  const results = open && (asked || practice);
  // A learn page on the chart of a wide window takes a column at the right edge (F8): the chart
  // narrows instead of being covered, price scale included. Elsewhere it lies over the page.
  const learnWidth = usePanelWidthStore((s) => s.learn);
  const sidePanel = usePanelWidthStore((s) => s.sidebar);
  const docked = useUiStore((s) => s.watchlist.docked);
  // Through the drawer's exit too (the same presence as ChartArea's), so it never jumps over the chart.
  const learnOnChart = usePresence(useUiStore((s) => (s.view === 'chart' ? s.learnFor : null)));
  const narrow = useMediaQuery(NARROW_QUERY);
  const learnColumn = learnOnChart.shown !== null && !narrow;
  // The chart keeps 400px beside the left toolbar and the rail (100px) and a docked side panel;
  // the drawer gives way down to its own minimum.
  const chrome = 500 + (docked ? sidePanel : 0);
  // Before paint, so the chart (a child) reads the new tokens when it repaints.
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset['theme'] = theme;
    root.dataset['accent'] = accent;
    root.style.setProperty('--text-scale', String(textScale));
  }, [theme, accent, textScale]);
  useAppHotkeys();
  useAlertFirings();
  useAccountNotes();
  useBackupWarning();
  useLivePrices();
  // Undo/redo records every chart change from here on.
  useEffect(() => recordHistory(), []);
  useEffect(() => startWorkspaceSync(), []);
  // The open layout is loaded from the backend, then saved after every change.
  useEffect(() => startLayoutSync(), []);
  return (
    <div
      className={[styles.shell, results && styles.withResults, learnColumn && styles.withLearn]
        .filter(Boolean)
        .join(' ')}
      // The drawer reads the same width (it is fixed over this column).
      style={
        learnColumn
          ? ({
              '--learn-column': `clamp(${String(PANEL_WIDTHS.learn.min)}px, calc(100vw - ${String(chrome)}px), ${String(learnWidth)}px)`,
            } as CSSProperties)
          : undefined
      }
    >
      <TopToolbar className={styles.top} />
      {/* Under a page: out of the Tab order and the accessibility tree while it is open. */}
      <div className={styles.contents} inert={view !== 'chart'}>
        <DrawingToolbar className={styles.left} />
      </div>
      <ChartWorkspace className={styles.chart} />
      <div className={styles.contents} inert={view !== 'chart'}>
        <BacktestPanel className={styles.results} />
        <RightSidebar className={styles.right} />
        <BottomBar className={styles.bottom} />
      </div>
      {/* Over the chart, which stays mounted (its state and data survive the visit). */}
      {view === 'planner' && (
        <LazyBoundary className={`${styles.planner} ${styles.loading}`}>
          <Suspense
            fallback={
              <p className={`${styles.planner} ${styles.loading}`} role="status" data-late="">
                Loading the planner…
              </p>
            }
          >
            <PlannerPage className={styles.planner} />
          </Suspense>
        </LazyBoundary>
      )}
      {view === 'markets' && (
        <LazyBoundary className={`${styles.planner} ${styles.loading}`}>
          <Suspense
            fallback={
              <p className={`${styles.planner} ${styles.loading}`} role="status" data-late="">
                Loading the markets…
              </p>
            }
          >
            <MarketsPage className={styles.planner} />
          </Suspense>
        </LazyBoundary>
      )}
      {view === 'research' && (
        <LazyBoundary className={`${styles.planner} ${styles.loading}`}>
          <Suspense
            fallback={
              <p className={`${styles.planner} ${styles.loading}`} role="status" data-late="">
                Loading the research pages…
              </p>
            }
          >
            <ResearchPage className={styles.planner} />
          </Suspense>
        </LazyBoundary>
      )}
      {view === 'agents' && (
        <LazyBoundary className={`${styles.planner} ${styles.loading}`}>
          <Suspense
            fallback={
              <p className={`${styles.planner} ${styles.loading}`} role="status" data-late="">
                Loading the agents…
              </p>
            }
          >
            <AgentsPage className={styles.planner} />
          </Suspense>
        </LazyBoundary>
      )}
      {/* Over every view: a note (an account's fill, a saved layout) shows wherever one is. */}
      <Toast />
      <SymbolSearchDialog />
      <SyntheticSymbolDialog />
      <IndicatorsDialog />
      <ShortcutsDialog />
      <CommandPalette />
      <SettingsDialog />
      <LayoutDialogs />
      <LearnIndexDialog />
      <AlertDialog />
    </div>
  );
}
