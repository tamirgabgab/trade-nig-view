import { useChartStore } from '../store/chartStore.ts';
import { usePlaneStore, type PlaneTarget } from '../store/planeStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/** Why a watcher has no Phase plane: its rule is a Python file. */
export const NO_PLANE = 'A Python strategy has no rows to put on a plane';

/** The Expression indicators: a true/false one has lanes (LK9) and a plane (LK10). */
export const OWN_EXPRESSIONS: ReadonlySet<string> = new Set(['expr', 'expr_price']);

/** A rule in the Phase plane beside the chart (LK10), on `symbol` or on the chart's own (null). */
export function openPlane(target: PlaneTarget, symbol: string | null): void {
  if (symbol !== null) useChartStore.getState().setSymbol(symbol);
  usePlaneStore.getState().show(target);
  const ui = useUiStore.getState();
  ui.setView('chart');
  ui.openSidebar('plane');
}
