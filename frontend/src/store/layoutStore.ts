import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { ChartLayout } from '../api/layouts.ts';

/** A chart's saved view, applied once its bars are in (or kept while it is hidden). */
export type PendingView = Pick<ChartLayout, 'visibleRange' | 'stretches' | 'symbol' | 'interval'>;

const DEFAULT_LAYOUT = 'Unnamed';

export type LayoutStatus = 'loading' | 'saved' | 'saving' | 'error';

export interface LayoutStoreState {
  /** The open layout (saved to automatically). */
  name: string;
  /** Its revision on the backend (0 = not saved yet). */
  revision: number;
  status: LayoutStatus;
  /** Visible range and pane sizes of each chart of a layout just opened (or hidden by the grid),
   *  by its place in the grid; applied once its bars are in. */
  pending: Partial<Record<number, PendingView>>;
}

/** The bars a pending view shows, unless the chart moved on to others. */
export const pendingRange = (
  pending: PendingView,
  chart: Pick<PendingView, 'symbol' | 'interval'>,
): PendingView['visibleRange'] =>
  pending.symbol === chart.symbol && pending.interval === chart.interval
    ? pending.visibleRange
    : null;

/** Forget a chart's pending view (applied, or its chart changed). */
export function clearPending(slot: number): void {
  useLayoutStore.setState((s) => ({
    pending: Object.fromEntries(Object.entries(s.pending).filter(([k]) => Number(k) !== slot)),
  }));
}

/** Which layout is open (remembered between visits) and how its saving goes. */
export const useLayoutStore = create<LayoutStoreState>()(
  persist(
    (): LayoutStoreState => ({
      name: DEFAULT_LAYOUT,
      revision: 0,
      status: 'loading',
      pending: {},
    }),
    {
      name: 'chartlab.layout',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ name: s.name }),
      merge: (persisted, current) => {
        const name = (persisted as { name?: unknown } | null)?.name;
        return {
          ...current,
          name: typeof name === 'string' && name !== '' ? name : DEFAULT_LAYOUT,
        };
      },
    },
  ),
);
