import { barSeconds } from '../chart/visibleRange.ts';
import { timeToLogical } from '../drawings/anchors.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { useReplayStore } from '../store/replayStore.ts';

const MAX_HORIZON = 250;

/**
 * The selected (or last) Trade plan drawing on the chart: its entry, target and stop points, its
 * holding time in bars (the box's width, 1 to 250) and the replay cursor (UTC s, or null). Shared
 * by the Trade plan's Plan and History tabs.
 */
export function useDrawnPlan() {
  const drawings = useDrawingStore((s) => s.drawings);
  const selectedId = useDrawingStore((s) => s.selectedId);
  const symbol = useChartStore((s) => s.symbol);
  const bars = useChartDataStore((s) => s.data?.bars);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const cursor = useReplayStore((s) => s.cursor);
  const plans = drawings.filter((d) => d.type === 'trade_plan' && !d.hidden);
  const drawn = plans.find((d) => d.id === selectedId) ?? plans.at(-1);
  const [entry, target, stop] = drawn?.points ?? [];
  const times = bars?.map((b) => barSeconds(b.time)) ?? [];
  const h =
    entry === undefined || target === undefined || times.length === 0
      ? 0
      : Math.min(
          MAX_HORIZON,
          // The holding time is the box's width, whichever side of the entry the target is on.
          Math.max(
            1,
            Math.round(
              Math.abs(timeToLogical(times, target.time) - timeToLogical(times, entry.time)),
            ),
          ),
        );
  return {
    drawn,
    entry,
    target,
    stop,
    h,
    cursor: replaying && cursor !== null ? barSeconds(cursor) : null,
  };
}
