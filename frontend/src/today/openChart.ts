import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';

export function openChart(symbol: string): void {
  useChartStore.getState().setSymbol(symbol);
  useUiStore.getState().setView('chart');
}
