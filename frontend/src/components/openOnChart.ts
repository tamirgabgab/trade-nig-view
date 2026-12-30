import { useChartStore } from '../store/chartStore.ts';
import { useMainWindow } from '../store/windowLink.ts';
import { windowRole } from '../store/windowRole.ts';
import { showOnChart } from './showOnChart.ts';

/** `symbol` on the chart at `day` (Go to date's scroll); null: the chart's own symbol there (from a
 *  page's window, the main window's). */
export function openOnChart(symbol: string | null, day: string): void {
  const main = windowRole === 'page' ? useMainWindow.getState().main : null;
  showOnChart(symbol ?? main?.symbol ?? useChartStore.getState().symbol, { day });
}
