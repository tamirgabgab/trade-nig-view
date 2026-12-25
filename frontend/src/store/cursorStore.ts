import { create } from 'zustand';

import type { Bar } from '../api/bars.ts';

export type CursorName = 'A' | 'B';

interface CursorState {
  A: Bar['time'] | null;
  B: Bar['time'] | null;
  place: (name: CursorName, time: Bar['time'] | null) => void;
  clear: () => void;
}

/** The cursors A and B (WV2): one pair for every chart, each on a day or an instant, so another
 *  symbol or interval shows them at the same time. Not remembered after a reload. */
export const useCursorStore = create<CursorState>()((set) => ({
  A: null,
  B: null,
  place: (name, time) => {
    set({ [name]: time });
  },
  clear: () => {
    set({ A: null, B: null });
  },
}));
