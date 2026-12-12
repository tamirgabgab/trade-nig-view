import { useEffect, type RefObject } from 'react';

import type { Bar } from '../api/bars.ts';
import { useIndicatorList } from '../api/indicators.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { addIndicator } from './indicatorActions.ts';

/** The Anchored VWAP's id in the registry and its anchor param (QB6, ADR 0150). */
export const AVWAP_ID = 'avwap';
const ANCHOR = 'anchor';

/** Start the pick for a new AVWAP (`uid` null) or the one being edited, saying how it works. */
export function startAnchorPick(uid: string | null): void {
  const ui = useUiStore.getState();
  ui.setAnchorPick({ uid });
  ui.showToast('Click a bar to anchor the VWAP there (Esc cancels)');
}

/**
 * The Anchored VWAP pick on the active chart: the next left click on a bar anchors a new AVWAP
 * there (the toolbar's tool) or moves the one being edited (its "Pick on chart"); Esc cancels.
 * The anchor is the bar's time in UTC seconds (a daily bar's day at 00:00 UTC).
 */
export function useAnchorPick(
  active: boolean,
  bars: readonly Bar[],
  engineRef: RefObject<ChartEngine | null>,
): void {
  const pick = useUiStore((s) => s.anchorPick);
  const spec = useIndicatorList().data?.find((s) => s.id === AVWAP_ID);
  const picking = pick !== null && active;
  useEffect(() => {
    const engine = engineRef.current;
    if (!picking || engine === null) return;
    const element = engine.element();
    const done = () => {
      useUiStore.getState().setAnchorPick(null);
    };
    const onPick = (event: PointerEvent) => {
      const index = engine.barIndexAtClientX(event.clientX);
      const bar = index === null ? undefined : bars[index];
      const uid = useUiStore.getState().anchorPick?.uid ?? null;
      const store = useIndicatorStore.getState();
      const instance = store.instances.find((i) => i.uid === uid);
      // A new one waits for the registry (its defaults) to arrive.
      if (event.button !== 0 || bar === undefined || (instance ?? spec) === undefined) return;
      event.stopPropagation();
      const anchor = barSeconds(bar.time);
      if (instance !== undefined) {
        store.setParams(instance.uid, { ...instance.params, [ANCHOR]: anchor });
      } else if (spec !== undefined) {
        addIndicator(spec, { [ANCHOR]: anchor });
      }
      done();
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') done();
    };
    element.addEventListener('pointerdown', onPick, true);
    window.addEventListener('keydown', onKey);
    return () => {
      element.removeEventListener('pointerdown', onPick, true);
      window.removeEventListener('keydown', onKey);
    };
  }, [picking, engineRef, bars, spec]);
}
