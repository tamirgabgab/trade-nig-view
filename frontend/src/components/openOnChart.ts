import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** `symbol` on the chart at `day` (Go to date's scroll); null: the chart's own symbol there. */
export function openOnChart(symbol: string | null, day: string): void {
  const chart = useChartStore.getState();
  if (symbol !== null && chart.symbol !== symbol) chart.setSymbol(symbol);
  useChartDataStore.getState().focusDay(day);
  useUiStore.getState().setView('chart');
}
