import { useChartStore } from '../store/chartStore.ts';
import { chartHere, showOnChart } from './showOnChart.ts';

/** `symbol` on the chart at `day` (Go to date's scroll); null: the chart's own symbol there. */
export function openOnChart(symbol: string | null, day: string): void {
  if (symbol === null) chartHere(useChartStore.getState().symbol, { day });
  else showOnChart(symbol, { day });
}
