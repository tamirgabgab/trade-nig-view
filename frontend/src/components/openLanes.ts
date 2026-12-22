import type { Interval } from '../api/bars.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** Why a watcher has no Logic analyzer: its rule is a Python file. */
export const NO_LANES = 'A Python strategy has no rows to show as lanes';

/** A watcher's rule in the Logic analyzer (LK9), on the chart at its interval: on `symbol`, or on
 *  the chart's own (null) when the watcher reads several. */
export function openWatcherLanes(alertId: string, interval: Interval, symbol: string | null): void {
  const chart = useChartStore.getState();
  if (symbol !== null) chart.setSymbol(symbol);
  chart.setInterval(interval);
  useLaneStore.getState().open({ kind: 'watcher', alertId });
  useUiStore.getState().setView('chart');
}
