import { create } from 'zustand';

import type { Bar, Interval } from '../api/bars.ts';
import type { PracticeOrder, PracticeQuery } from '../api/practice.ts';

/** A practice running: where and from which bar. */
export interface PracticeSessionState {
  symbol: string;
  interval: Interval;
  start: Bar['time'];
}

interface PracticeState {
  session: PracticeSessionState | null;
  orders: PracticeOrder[];
  /** The stop of the next buy or sell, % from its fill (null: none). */
  stopPct: number | null;
  /** The practice shown compared in the Practice tab (an ended or a kept one). */
  shown: PracticeQuery | null;
  begin: (session: PracticeSessionState) => void;
  order: (time: Bar['time'], action: PracticeOrder['action']) => void;
  setStop: (pct: number | null) => void;
  /** The practice is over: show this one compared. */
  show: (query: PracticeQuery | null) => void;
  /** Drop the practice running (its replay ended): the one shown stays. */
  cancel: () => void;
}

/**
 * Practice mode (P4 B6): the user's orders in a replay. Not saved here: an ended practice is kept by
 * the backend (`/practice/sessions`).
 */
export const usePracticeStore = create<PracticeState>()((set) => ({
  session: null,
  orders: [],
  stopPct: null,
  shown: null,
  begin: (session) => {
    set({ session, orders: [], shown: null });
  },
  order: (time, action) => {
    set((s) => ({
      orders: [...s.orders, { time, action, stop_pct: action === 'close' ? null : s.stopPct }],
    }));
  },
  setStop: (stopPct) => {
    set({ stopPct });
  },
  show: (shown) => {
    set({ session: null, orders: [], shown });
  },
  cancel: () => {
    set({ session: null, orders: [] });
  },
}));
