import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { post, useMainWindow, type ChartPlace } from '../store/windowLink.ts';
import { windowRole } from '../store/windowRole.ts';
import { symbolName } from './symbolName.ts';

/** `symbol` on this window's chart. */
export function chartHere(symbol: string, { interval, day, bar }: ChartPlace = {}): void {
  const chart = useChartStore.getState();
  chart.setSymbol(symbol);
  if (interval !== undefined) chart.setInterval(interval);
  if (day !== undefined) useChartDataStore.getState().focusDay(day);
  if (bar !== undefined) useChartDataStore.getState().focusBar(bar);
  useUiStore.getState().setView('chart');
}

/** A symbol clicked on a page: on the chart. In a page's own window (DH7), on the main window's
 *  chart while one is open, and the page stays. */
export function showOnChart(symbol: string, place: ChartPlace = {}): void {
  const ui = useUiStore.getState();
  if (windowRole !== 'page' || ui.view === 'chart' || useMainWindow.getState().main === null) {
    chartHere(symbol, place);
    return;
  }
  post({ kind: 'chart', symbol, place });
  ui.showToast(`${symbolName(symbol)} is on the main window’s chart`);
}
