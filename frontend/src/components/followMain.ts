import type { Interval } from '../api/bars.ts';
import { useChartStore, type ChartSettings } from '../store/chartStore.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { setFollowing, useFollowStore } from '../store/followStore.ts';
import { withoutRecording } from '../store/historyStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { listen, useMainWindow } from '../store/windowLink.ts';
import {
  chartAt,
  chartIsLoading,
  updateChart,
  useWorkspaceStore,
} from '../store/workspaceStore.ts';
import { followHover } from './chartSync.ts';

/** Of symbols passed quickly in the main window, only the last is loaded here. */
export const SETTLE_MS = 150;

/** A replay, a drawing being made or an open dialog is of this symbol: the next one waits. */
function busy(): boolean {
  const { modal, ask } = useUiStore.getState();
  return (
    modal !== null ||
    ask !== null ||
    useReplayStore.getState().mode !== 'off' ||
    useDrawingStore.getState().tool !== null
  );
}

/** The chart that follows, of a grid: the first (with the symbol shared, any stands for all). */
const followingSlot = () => {
  const { active, sync } = useWorkspaceStore.getState();
  return sync.symbol ? active : 0;
};

/**
 * The window that follows (DH7): takes the main window's symbol, its interval when that is asked
 * and the main one's changes, and marks the bar at its crosshair's time. A symbol picked here stops
 * it. `ready` runs before a symbol is charted (one just added is not in this window's list yet).
 */
export function startFollowing(ready: (symbol: string) => Promise<void>): () => void {
  let next: { symbol?: string; interval?: Interval } = {};
  let ours = false;
  let timer: number | undefined;

  const put = (patch: Partial<ChartSettings>) => {
    const slot = followingSlot();
    const shown = chartAt(slot)?.chart;
    ours = true;
    withoutRecording(() => {
      if (slot !== useWorkspaceStore.getState().active) {
        const compare = shown?.compare.filter((c) => c !== patch.symbol) ?? [];
        updateChart(slot, patch.symbol === undefined ? patch : { ...patch, compare });
        return;
      }
      const chart = useChartStore.getState();
      if (patch.symbol !== undefined) chart.setSymbol(patch.symbol);
      if (patch.interval !== undefined) chart.setInterval(patch.interval);
    });
    ours = false;
  };

  const take = () => {
    if (next.symbol === undefined && next.interval === undefined) {
      if (useFollowStore.getState().waiting !== null) useFollowStore.setState({ waiting: null });
      return;
    }
    // The stored look first, or its symbol would come after the main window's.
    if (useLayoutStore.getState().status === 'loading') return;
    const { symbol, interval } = next;
    const waits = symbol !== undefined && symbol !== chartAt(followingSlot())?.chart.symbol;
    const waiting = waits && busy() ? symbol : null;
    if (useFollowStore.getState().waiting !== waiting) useFollowStore.setState({ waiting });
    if (busy()) return;
    next = {};
    const patch = {
      ...(waits && { symbol }),
      ...(interval !== undefined && { interval }),
    };
    if (!waits) {
      put(patch);
      return;
    }
    void ready(symbol).then(() => {
      // Meanwhile another came, or it stopped following.
      if (next.symbol === undefined && useFollowStore.getState().on) put(patch);
    });
  };
  const soon = () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(take, SETTLE_MS);
  };

  const stops = [
    useMainWindow.subscribe(({ main }, { main: was }) => {
      if (main === null || !useFollowStore.getState().on) return;
      if (main.symbol !== was?.symbol) next.symbol = main.symbol;
      if (main.interval !== was?.interval && useFollowStore.getState().interval)
        next.interval = main.interval;
      soon();
    }),
    useFollowStore.subscribe((s, was) => {
      const { main } = useMainWindow.getState();
      if (s.on && !was.on && main !== null) next.symbol = main.symbol;
      if (s.on && s.interval && !(was.on && was.interval) && main !== null)
        next.interval = main.interval;
      if (!s.on || !s.crosshair) followHover(null);
      if (!s.on) next = {};
      if (s.on !== was.on || s.interval !== was.interval) take();
    }),
    useChartStore.subscribe((s, was) => {
      if (s.symbol === was.symbol || ours || chartIsLoading()) return;
      if (followingSlot() === useWorkspaceStore.getState().active) setFollowing(false);
    }),
    // A layout opened here: its look, on the symbol that is followed.
    useLayoutStore.subscribe((s, was) => {
      const { main } = useMainWindow.getState();
      if (s.name === was.name && (s.status === was.status || was.status !== 'loading')) return;
      if (useFollowStore.getState().on && main !== null) next.symbol = main.symbol;
      soon();
    }),
    useUiStore.subscribe(take),
    useReplayStore.subscribe(take),
    useDrawingStore.subscribe(take),
    listen((m) => {
      const { on, crosshair } = useFollowStore.getState();
      if (m.kind === 'hover' && on && crosshair) followHover(m.span);
    }),
  ];
  return () => {
    window.clearTimeout(timer);
    for (const stop of stops) stop();
  };
}
