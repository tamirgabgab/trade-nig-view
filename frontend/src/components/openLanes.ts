import type { Interval } from '../api/bars.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** Why a watcher has no Logic analyzer: its rule is a Python file. */
export const NO_LANES = 'A Python strategy has no rows to show as lanes';

/** The chart at `interval`; a bar replay, which locks the interval, ends first. */
export function showInterval(interval: Interval): void {
  const chart = useChartStore.getState();
  if (chart.interval === interval) return;
  useReplayStore.getState().exit();
  chart.setInterval(interval);
}

/** A watcher's rule in the Logic analyzer (LK9), on the chart at its interval: on `symbol`, or on
 *  the chart's own (null) when the watcher reads several. */
export function openWatcherLanes(alertId: string, interval: Interval, symbol: string | null): void {
  if (symbol !== null) useChartStore.getState().setSymbol(symbol);
  showInterval(interval);
  useLaneStore.getState().open({ kind: 'watcher', alertId });
  useUiStore.getState().setView('chart');
}
