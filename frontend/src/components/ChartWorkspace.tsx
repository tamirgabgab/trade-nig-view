import { lazy, Suspense, type CSSProperties } from 'react';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { useGridSplit } from '../store/panelWidthStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { activateChart, GRID_CHARTS, useWorkspaceStore } from '../store/workspaceStore.ts';
import { ChartArea } from './ChartArea.tsx';
import { FindBar } from './FindBar.tsx';
import { GridSplitter } from './GridSplitter.tsx';
import styles from './ChartWorkspace.module.css';
import { altKey } from './keyTarget.ts';
import { LazyBoundary } from './LazyBoundary.tsx';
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
  /** The charts are mounted: visited once, or something on a page needs their bars (DH2). */
  loaded: boolean;
}

/** The drawings edited are the active chart's symbol's. */
function DrawingsSync() {
  useDrawingsSync(useChartStore((s) => s.symbol));
  return null;
}

/** The chart region (G9, ADR 0085): one to four charts in a grid, the active one framed. */
export function ChartWorkspace({ className, loaded }: ChartWorkspaceProps) {
  const grid = useWorkspaceStore((s) => s.grid);
  const columns = useGridSplit('columns');
  const rows = useGridSplit('rows');
  // The active chart's: its indicators are the ones learnt.
  const views = useChartDataStore((s) => s.data?.views ?? NO_VIEWS);
  const learn = usePresence(useUiStore((s) => s.learnFor));
  const covered = useUiStore((s) => s.view !== 'chart');
  const finding = useFindStore((s) => s.open);
  useGlobalHotkey(
    (event) => chartKey(event) >= 0,
    (event) => {
      activateChart(chartKey(event));
    },
  );

  return (
    <main id="chart-main" className={[styles.workspace, className].join(' ')} aria-label="Chart">
      {finding && !covered && <FindBar />}
      {/* Under the planner: out of the Tab order (the learn drawer opens over the planner). */}
      <div
        className={styles.grid}
        data-grid={grid}
        inert={covered}
        style={
          {
            '--split-x': `${String(columns / 10)}%`,
            '--split-y': `${String(rows / 10)}%`,
          } as CSSProperties
        }
      >
        {loaded && <DrawingsSync />}
        {loaded &&
          Array.from({ length: GRID_CHARTS[grid] }, (_, slot) => (
            <ChartArea key={slot} slot={slot} />
          ))}
        {(grid === '1x2' || grid === '2x2') && <GridSplitter split="columns" />}
        {(grid === '2x1' || grid === '2x2') && <GridSplitter split="rows" />}
      </div>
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
