import { useEffect, type RefObject } from 'react';

import type { Bar } from '../api/bars.ts';
import { useIndicatorList } from '../api/indicators.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { addIndicator } from './indicatorActions.ts';

/**
 * A bar's anchor: its time in UTC seconds, a daily bar's day at 00:00 UTC. An intraday bar that
 * opens exactly at 00:00 UTC is stored a second earlier: 00:00 UTC on intraday bars means a whole
 * day (that day's session, ADR 0150), and "the first bar at or after" a second before is this bar.
 * shortcut: on 1s bars the bar at 23:59:59 is taken instead, a second early.
 */
export function anchorOf(time: Bar['time']): number {
  const seconds = barSeconds(time);
  return typeof time === 'number' && seconds % 86_400 === 0 ? seconds - 1 : seconds;
}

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
  const spec = useIndicatorList().data?.find((s) => s.id === 'avwap');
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
      if (event.button !== 0 || bar === undefined || (uid === null && spec === undefined)) return;
      event.stopPropagation();
      const anchor = anchorOf(bar.time);
      if (instance !== undefined) {
        store.setParams(instance.uid, { ...instance.params, anchor });
      } else if (uid === null && spec !== undefined) {
        addIndicator(spec, { anchor });
      }
      // An AVWAP removed while its pick waited is not brought back.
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
