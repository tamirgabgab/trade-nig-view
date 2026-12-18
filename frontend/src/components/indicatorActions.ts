import { defaultParams, type IndicatorInfo, type Params } from '../api/indicators.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { MAX_INSTANCES, useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { askFirst, removeAsk } from './askFirst.ts';
import { mineFor } from './myIndicatorDefaults.ts';

/**
 * Indicator actions shared by the legend, the dialogs, the palette and the context menu. Plain
 * functions over the stores (no React state), so every caller behaves the same.
 */

/**
 * Add with my default (DEF10) over the registry's inputs, these `params` over both, and the "just
 * added" emphasis; says so when the chart is full. An indicator added goes first among the
 * dialog's recently used. `mine` false (a chat proposal, XY10): the registry's inputs and the
 * chart's interval, so it is added as its card says; my default's styles still apply.
 */
export function addIndicator(spec: IndicatorInfo, params: Params = {}, mine = true): boolean {
  const { instances, add } = useIndicatorStore.getState();
  const ui = useUiStore.getState();
  if (instances.length >= MAX_INSTANCES) {
    ui.showToast(
      `The chart has ${String(MAX_INSTANCES)} indicators, the maximum. Remove one first.`,
    );
    return false;
  }
  const own = mineFor(spec);
  const base = mine ? { ...defaultParams(spec), ...own.params } : defaultParams(spec);
  ui.setEmphasis(add(spec.id, { ...base, ...params }, own.styles, mine ? own.interval : undefined));
  useIndicatorPicks.getState().noteAdded(spec.id);
  return true;
}

/** Remove one indicator, closing its panels; the toast can undo it. */
export function removeIndicator(uid: string, label: string): void {
  askFirst(
    removeAsk(label, () => {
      const { remove, restore } = useIndicatorStore.getState();
      const ui = useUiStore.getState();
      ui.forgetIndicator(uid);
      const removed = remove(uid);
      if (removed !== null) {
        ui.showToast(`Removed ${label}`, () => {
          restore(removed);
        });
      }
    }),
  );
}
