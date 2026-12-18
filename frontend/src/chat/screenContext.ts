import type { ScreenContext } from '../api/chat.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/**
 * What is on the screen, for a question asked while "this screen" is on (XY9, the user's answer
 * 5): the view, and on the chart its symbol, interval, indicators with their parameters and the
 * selected drawing; elsewhere the view's open tab. A description: no bars, no prices but a
 * drawing's anchors.
 */
export function screenContext(): ScreenContext {
  const { view, pageTabs } = useUiStore.getState();
  const tab = pageTabs[view] ?? null;
  if (view !== 'chart') return { view, tab };
  const { symbol, interval } = useChartStore.getState();
  const indicators = useIndicatorStore.getState().instances.map((i) => ({
    id: i.id,
    params: Object.fromEntries(
      Object.entries(i.params).filter(
        (e): e is [string, string | number | boolean] =>
          typeof e[1] === 'string' || typeof e[1] === 'number' || typeof e[1] === 'boolean',
      ),
    ),
  }));
  const { drawings, selectedId } = useDrawingStore.getState();
  const selected = drawings.find((d) => d.id === selectedId);
  return {
    view,
    symbol,
    interval,
    indicators,
    tab,
    drawing:
      selected === undefined
        ? null
        : {
            kind: selected.type,
            points: selected.points.map((p) => ({ time: p.time, price: p.price })),
          },
  };
}
