import { lazy, Suspense } from 'react';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { activateChart, GRID_CHARTS, useWorkspaceStore } from '../store/workspaceStore.ts';
import { ChartArea } from './ChartArea.tsx';
import styles from './ChartWorkspace.module.css';
import { altKey } from './keyTarget.ts';
import { LazyBoundary } from './LazyBoundary.tsx';
import { Toast } from './Toast.tsx';
import type { IndicatorView } from './useChartIndicators.ts';
import { useDrawingsSync } from './useDrawings.ts';
import { useGlobalHotkey } from './useGlobalHotkey.ts';
import { usePresence } from './usePresence.ts';

// Markdown + KaTeX load with the first learn page, not with the chart.
const LearnDrawer = lazy(() =>
  import('./LearnDrawer.tsx').then((m) => ({ default: m.LearnDrawer })),
);

const NO_VIEWS: readonly IndicatorView[] = [];
/** Alt+1 to Alt+4: the chart at that place of the grid. */
const CHART_KEYS = ['Digit1', 'Digit2', 'Digit3', 'Digit4'].map((code) => altKey(code));
const chartKey = (event: KeyboardEvent) => CHART_KEYS.findIndex((match) => match(event));

interface ChartWorkspaceProps {
  className?: string | undefined;
}

/** The chart region (G9, ADR 0085): one to four charts in a grid, the active one framed. */
export function ChartWorkspace({ className }: ChartWorkspaceProps) {
  const grid = useWorkspaceStore((s) => s.grid);
  // The active chart's: its drawings are the ones edited, its indicators the ones learnt.
  const symbol = useChartStore((s) => s.symbol);
  const views = useChartDataStore((s) => s.data?.views ?? NO_VIEWS);
  const learn = usePresence(useUiStore((s) => s.learnFor));
  const covered = useUiStore((s) => s.view !== 'chart');
  useDrawingsSync(symbol);
  useGlobalHotkey(
    (event) => chartKey(event) >= 0,
    (event) => {
      activateChart(chartKey(event));
    },
  );

  return (
    <main className={[styles.workspace, className].join(' ')} aria-label="Chart">
      {/* Under the planner: out of the Tab order (the learn drawer opens over the planner). */}
      <div className={styles.grid} data-grid={grid} inert={covered}>
        {Array.from({ length: GRID_CHARTS[grid] }, (_, slot) => (
          <ChartArea key={slot} slot={slot} />
        ))}
      </div>
      <Toast />
      {learn.shown !== null && (
        <LazyBoundary className={styles.drawerFailed}>
          <Suspense fallback={null}>
            <LearnDrawer key={learn.key} views={views} learnFor={learn.shown} attrs={learn.attrs} />
          </Suspense>
        </LazyBoundary>
      )}
    </main>
  );
}
