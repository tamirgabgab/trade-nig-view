import { create } from 'zustand';

import type { Interval } from '../api/bars.ts';
import type { Drawing } from '../drawings/types.ts';
import { useChartStore } from './chartStore.ts';
import { useDrawingStore } from './drawingStore.ts';
import { useIndicatorStore, type IndicatorInstance } from './indicatorStore.ts';
import { useUiStore } from './uiStore.ts';
import { useWatchlistStore } from './watchlistStore.ts';

/**
 * The active chart's undo/redo history (R6; each chart keeps its own, G9): symbol and interval
 * switches, indicator changes and drawing changes, in the order they happened. Each step keeps
 * the state before and after (snapshots, not commands), so undo and redo just put one of them
 * back. Changes in quick succession of the same kind (a drag, typing a length) merge into one
 * step; so does a run of flips through the watchlist, however long each symbol is looked at (FL1,
 * ADR 0245). A chat proposal's Apply (XY10) is one step of its own (`pushStep`): never merged with
 * the change before or after it; an `action` step undoes what the stores above do not hold (an
 * alert, the screener's rows, the strategy), and `hooks` tell its card it was undone or redone.
 */

/** Called after a step is undone or redone (a proposal's card follows it). */
export interface StepHooks {
  undone: () => void;
  redone: () => void;
}

export type HistoryEntry = (
  | { kind: 'chart'; before: ChartSnap; after: ChartSnap; flip?: true }
  | { kind: 'indicators'; before: IndicatorInstance[]; after: IndicatorInstance[] }
  | { kind: 'drawings'; symbol: string; before: Drawing[]; after: Drawing[] }
  | { kind: 'action'; undo: () => void; redo: () => void }
) & { hooks?: StepHooks };

interface ChartSnap {
  symbol: string;
  interval: Interval;
}

const MAX_STEPS = 100;
/** Changes of one kind closer together than this are one step. */
export const MERGE_MS = 600;

export interface HistoryState {
  past: HistoryEntry[];
  future: HistoryEntry[];
  undo: () => void;
  redo: () => void;
  /** Forget everything, every chart's (a layout was loaded). */
  clear: () => void;
}

/** True while a step is being put back: the store changes it makes are not new steps. */
let applying = false;
let lastAt = 0;
/** The histories of the charts not active (G9), by their place in the grid. */
const kept = new Map<number, Pick<HistoryState, 'past' | 'future'>>();

/** Change the stores without recording a step (another chart, or a layout, is loaded). */
export function withoutRecording(change: () => void): void {
  applying = true;
  try {
    change();
  } finally {
    applying = false;
  }
}

/** The chart at `to` becomes the active one: its history comes back, `from`'s is kept. */
export function switchHistory(from: number, to: number): void {
  const { past, future } = useHistoryStore.getState();
  kept.set(from, { past, future });
  useHistoryStore.setState(kept.get(to) ?? { past: [], future: [] });
  kept.delete(to);
  lastAt = 0;
}

/** The drawings with one step's own change put back, and what another window changed meanwhile kept
 *  (DH7): from `from` to `to`, on what is there now. */
function withChange(now: Drawing[], from: Drawing[], to: Drawing[]): Drawing[] {
  if (now === from) return to;
  const was = new Map(from.map((d) => [d.id, d]));
  const will = new Map(to.map((d) => [d.id, d]));
  const next = now
    .filter((d) => will.has(d.id) || !was.has(d.id))
    .map((d) => {
      const back = will.get(d.id);
      return back === undefined || back === was.get(d.id) ? d : back;
    });
  const there = new Set(next.map((d) => d.id));
  to.forEach((d, at) => {
    if (!was.has(d.id) && !there.has(d.id)) next.splice(at, 0, d);
  });
  return next;
}

/** Forget the steps of drawings: another symbol came with no step of its own (DH7), and theirs
 *  would stand before every step under them. */
export function forgetDrawingSteps(): void {
  const rest = ({ past, future }: Pick<HistoryState, 'past' | 'future'>) => ({
    past: past.filter((e) => e.kind !== 'drawings'),
    future: future.filter((e) => e.kind !== 'drawings'),
  });
  for (const [slot, steps] of kept) kept.set(slot, rest(steps));
  useHistoryStore.setState(rest);
}

function apply(entry: HistoryEntry, side: 'before' | 'after'): boolean {
  applying = true;
  try {
    if (entry.kind === 'action') {
      if (side === 'before') entry.undo();
      else entry.redo();
      return true;
    }
    if (entry.kind === 'chart') {
      const { symbol, interval } = entry[side];
      const chart = useChartStore.getState();
      // A step of the interval alone leaves the symbol, which may have come since (DH7).
      if (entry.before.symbol !== entry.after.symbol) chart.setSymbol(symbol);
      if (chart.interval !== interval) chart.setInterval(interval);
      return true;
    }
    if (entry.kind === 'indicators') {
      const instances = entry[side];
      const keep = new Set(instances.map((i) => i.uid));
      for (const i of useIndicatorStore.getState().instances) {
        if (!keep.has(i.uid)) useUiStore.getState().forgetIndicator(i.uid);
      }
      useIndicatorStore.setState({ instances });
      return true;
    }
    const drawings = useDrawingStore.getState();
    // The drawings of a symbol switched back to are still loading: try again in a moment.
    if (drawings.symbol !== entry.symbol) return false;
    const from = side === 'before' ? entry.after : entry.before;
    drawings.replaceAll(withChange(drawings.drawings, from, entry[side]));
    return true;
  } finally {
    applying = false;
  }
}

export const useHistoryStore = create<HistoryState>()((set, get) => ({
  past: [],
  future: [],
  undo: () => {
    const entry = get().past.at(-1);
    if (entry === undefined || !apply(entry, 'before')) return;
    set((s) => ({ past: s.past.slice(0, -1), future: [...s.future, entry] }));
    lastAt = 0;
    entry.hooks?.undone();
  },
  redo: () => {
    const entry = get().future.at(-1);
    if (entry === undefined || !apply(entry, 'after')) return;
    set((s) => ({ future: s.future.slice(0, -1), past: [...s.past, entry] }));
    lastAt = 0;
    entry.hooks?.redone();
  },
  clear: () => {
    kept.clear();
    set({ past: [], future: [] });
  },
}));

/** Add `entry` as one step of its own: nothing merges into it, before or after (the change it
 *  records was made under `withoutRecording`). */
export function pushStep(entry: HistoryEntry): void {
  useHistoryStore.setState((s) => ({ past: [...s.past, entry].slice(-MAX_STEPS), future: [] }));
  lastAt = 0;
}

/** Add a step, or merge it into the last one when it continues it. */
function record(entry: Exclude<HistoryEntry, { kind: 'action' }>, now: number): void {
  if (applying) return;
  useHistoryStore.setState((s) => {
    const last = s.past.at(-1);
    const continues =
      last !== undefined &&
      last.kind === entry.kind &&
      last.hooks === undefined &&
      (entry.kind === 'chart'
        ? entry.flip === true && last.kind === 'chart' && last.flip === true
        : now - lastAt < MERGE_MS &&
          (entry.kind !== 'drawings' ||
            (last.kind === 'drawings' && last.symbol === entry.symbol)));
    lastAt = now;
    const merged = continues ? ({ ...last, after: entry.after } as HistoryEntry) : entry;
    const past = continues ? [...s.past.slice(0, -1), merged] : [...s.past, merged];
    return { past: past.slice(-MAX_STEPS), future: [] };
  });
}

/** Start recording the stores' changes; returns the stop function. */
export function recordHistory(now: () => number = Date.now): () => void {
  const offChart = useChartStore.subscribe((s, prev) => {
    if (s.symbol === prev.symbol && s.interval === prev.interval) return;
    record(
      {
        kind: 'chart',
        before: { symbol: prev.symbol, interval: prev.interval },
        after: { symbol: s.symbol, interval: s.interval },
        ...(useWatchlistStore.getState().ahead === s.symbol ? { flip: true } : {}),
      },
      now(),
    );
  });
  const offIndicators = useIndicatorStore.subscribe((s, prev) => {
    if (s.instances === prev.instances) return;
    record({ kind: 'indicators', before: prev.instances, after: s.instances }, now());
  });
  const offDrawings = useDrawingStore.subscribe((s, prev) => {
    // An edit of the loaded drawings (loads reset `edits`, a switch changes the symbol).
    if (s.symbol === null || s.symbol !== prev.symbol || s.edits <= prev.edits) return;
    if (s.drawings === prev.drawings) return;
    record({ kind: 'drawings', symbol: s.symbol, before: prev.drawings, after: s.drawings }, now());
  });
  return () => {
    offChart();
    offIndicators();
    offDrawings();
  };
}
