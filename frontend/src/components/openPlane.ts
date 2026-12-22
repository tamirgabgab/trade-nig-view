import { useChartStore } from '../store/chartStore.ts';
import type { LaneTarget } from '../store/laneStore.ts';
import { usePlaneStore, type PlaneTarget } from '../store/planeStore.ts';
import { useSchematicStore } from '../store/schematicStore.ts';
import { useUiStore, type SidebarTab } from '../store/uiStore.ts';

/** Why a watcher has no Phase plane, and no schematic: its rule is a Python file. */
export const NO_PLANE = 'A Python strategy has no rows to put on a plane';
export const NO_SCHEMATIC = 'A Python strategy has no rows to draw';

/** A side panel's tab beside the chart, on `symbol` or on the chart's own (null). */
function openBeside(tab: SidebarTab, symbol: string | null): void {
  if (symbol !== null) useChartStore.getState().setSymbol(symbol);
  const ui = useUiStore.getState();
  ui.setView('chart');
  ui.openSidebar(tab);
}

/** A rule in the Phase plane beside the chart (LK10). */
export function openPlane(target: PlaneTarget, symbol: string | null): void {
  usePlaneStore.getState().show(target);
  openBeside('plane', symbol);
}

/** A rule's gate schematic beside the chart (LK12). */
export function openSchematic(target: LaneTarget, symbol: string | null): void {
  useSchematicStore.getState().show(target);
  openBeside('schematic', symbol);
}
