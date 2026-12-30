import type { Interval } from '../api/bars.ts';
import { useChartStore, type ChartSettings } from '../store/chartStore.ts';
import { setFollowing, useFollowStore } from '../store/followStore.ts';
import { forgetDrawingSteps, withoutRecording } from '../store/historyStore.ts';
import { useLayoutStore } from '../store/layoutStore.ts';
import { listen, useMainWindow } from '../store/windowLink.ts';
import {
  chartAt,
  chartIsLoading,
  updateChart,
  useWorkspaceStore,
} from '../store/workspaceStore.ts';
import { chartBusy, whenBusyMayEnd } from './chartBusy.ts';
import { followHover } from './chartSync.ts';

/** Of symbols passed quickly in the main window, only the last is loaded here. */
export const SETTLE_MS = 150;

/** The chart that follows, of a grid: the first (with the symbol shared, any stands for all). */
const followingSlot = () => {
  const { active, sync } = useWorkspaceStore.getState();
  return sync.symbol ? active : 0;
};

/**
 * The window that follows (DH7): takes the main window's symbol, its interval when that is asked
 * and the main one's changes, and marks the bar at its crosshair's time. A symbol picked here stops
 * it. `ready` runs before a symbol is charted (one just added is not in this window's list yet),
 * and `gone` says that a symbol is in no list: the chart left it by itself.
 */
export function startFollowing(
  ready: (symbol: string) => Promise<void>,
  gone: (symbol: string) => boolean,
): () => void {
  let next: { symbol?: string; interval?: Interval } = {};
  let ours = false;
  let timer: number | undefined;
  /** Counts the symbols taken: one whose list came late is not put over a later one. */
  let taken = 0;

  const put = (patch: Partial<ChartSettings>) => {
    const slot = followingSlot();
    const shown = chartAt(slot)?.chart;
    if (patch.symbol !== undefined) forgetDrawingSteps(); // the symbol before's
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
    const waiting = waits && chartBusy() ? symbol : null;
    if (useFollowStore.getState().waiting !== waiting) useFollowStore.setState({ waiting });
    if (chartBusy()) return;
    next = {};
    const patch = interval === undefined ? {} : { interval };
    const turn = ++taken;
    if (!waits) {
      put(patch);
      return;
    }
    void ready(symbol).then(() => {
      if (turn === taken && useFollowStore.getState().on) put({ ...patch, symbol });
      else if (interval !== undefined && next.interval === undefined) put(patch);
    });
  };
  const soon = () => {
    window.clearTimeout(timer);
    timer = window.setTimeout(take, SETTLE_MS);
  };

  const stops = [
    useMainWindow.subscribe(({ main }, { main: was }) => {
      if (main === null) {
        followHover(null); // it closed with the pointer on its chart
        return;
      }
      const { on, interval, heard } = useFollowStore.getState();
      if (on && main.symbol !== was?.symbol) next.symbol = main.symbol;
      if (on && interval && main.interval !== heard) next.interval = main.interval;
      if (main.interval !== heard) useFollowStore.setState({ heard: main.interval });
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
      if (followingSlot() !== useWorkspaceStore.getState().active) return;
      const { main } = useMainWindow.getState();
      if (!gone(was.symbol)) setFollowing(false);
      else if (main !== null && useFollowStore.getState().on) {
        next.symbol = main.symbol;
        soon();
      }
    }),
    // A layout opened here: its look, on the symbol that is followed.
    useLayoutStore.subscribe((s, was) => {
      const { main } = useMainWindow.getState();
      if (s.name === was.name && (s.status === was.status || was.status !== 'loading')) return;
      if (useFollowStore.getState().on && main !== null) next.symbol = main.symbol;
      soon();
    }),
    whenBusyMayEnd(take),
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
