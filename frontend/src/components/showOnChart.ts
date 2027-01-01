import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { post, useMainWindow, type ChartPlace } from '../store/windowLink.ts';
import { windowRole } from '../store/windowRole.ts';
import { symbolName } from './symbolName.ts';

/** `symbol` on this window's chart. */
export function chartHere(
  symbol: string,
  { interval, day, bar, tab, indicators = [] }: ChartPlace = {},
): void {
  const chart = useChartStore.getState();
  chart.setSymbol(symbol);
  if (interval !== undefined) chart.setInterval(interval);
  if (day !== undefined) useChartDataStore.getState().focusDay(day);
  if (bar !== undefined) useChartDataStore.getState().focusBar(bar);
  const store = useIndicatorStore.getState();
  for (const { id, params, interval: own } of indicators) {
    const on = store.instances.some(
      (i) =>
        i.id === id && i.interval === own && JSON.stringify(i.params) === JSON.stringify(params),
    );
    if (!on) store.add(id, params, {}, own);
  }
  const ui = useUiStore.getState();
  ui.setView('chart');
  // The phone's alerts are a page of their own (PH3): there the chart is what was asked for.
  if (tab !== undefined && !(tab === 'alerts' && onPhone())) ui.openSidebar(tab);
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
  ui.showToast(`${symbolName(symbol)} sent to the main window’s chart`);
}
