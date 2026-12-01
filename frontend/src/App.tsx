import { lazy, Suspense, useEffect, useLayoutEffect } from 'react';

import styles from './App.module.css';
import { BacktestPanel } from './components/BacktestPanel.tsx';
import { BottomBar } from './components/BottomBar.tsx';
import { ChartArea } from './components/ChartArea.tsx';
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
import { TopToolbar } from './components/TopToolbar.tsx';
import { useAppHotkeys } from './components/useAppHotkeys.ts';
import { useLivePrices } from './components/useLivePrices.ts';
import { recordHistory } from './store/historyStore.ts';
import { startLayoutSync } from './store/layoutSync.ts';
import { useSettingsStore } from './store/settingsStore.ts';
import { usePracticeStore } from './store/practiceStore.ts';
import { useStrategyStore } from './store/strategyStore.ts';
import { useThemeStore } from './store/themeStore.ts';
import { useUiStore } from './store/uiStore.ts';

// The planner and the research pages load with their first visit, not with the chart.
const PlannerPage = lazy(() =>
  import('./planner/PlannerPage.tsx').then((m) => ({ default: m.PlannerPage })),
);
const ResearchPage = lazy(() =>
  import('./research/ResearchPage.tsx').then((m) => ({ default: m.ResearchPage })),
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
  // Before paint, so the chart (a child) reads the new tokens when it repaints.
  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset['theme'] = theme;
    root.dataset['accent'] = accent;
    root.style.setProperty('--text-scale', String(textScale));
  }, [theme, accent, textScale]);
  useAppHotkeys();
  useLivePrices();
  // Undo/redo records every chart change from here on.
  useEffect(() => recordHistory(), []);
  // The open layout is loaded from the backend, then saved after every change.
  useEffect(() => startLayoutSync(), []);
  return (
    <div className={results ? `${styles.shell} ${styles.withResults}` : styles.shell}>
      <TopToolbar className={styles.top} />
      {/* Under a page: out of the Tab order and the accessibility tree while it is open. */}
      <div className={styles.contents} inert={view !== 'chart'}>
        <DrawingToolbar className={styles.left} />
      </div>
      <ChartArea className={styles.chart} />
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
      <SymbolSearchDialog />
      <SyntheticSymbolDialog />
      <IndicatorsDialog />
      <ShortcutsDialog />
      <CommandPalette />
      <SettingsDialog />
      <LayoutDialogs />
      <LearnIndexDialog />
    </div>
  );
}
