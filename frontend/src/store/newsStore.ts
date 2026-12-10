import { create } from 'zustand';

import type { Bar } from '../api/bars.ts';
import { isRecord } from '../api/client.ts';

/** A bar whose headlines the News tab shows (a click on the chart picked it). */
export interface NewsPick {
  symbol: string;
  interval: string;
  time: Bar['time'];
}

interface NewsState {
  pick: NewsPick | null;
  setPick: (pick: NewsPick | null) => void;
}

/** The picked bar (never remembered). The chart's news marks are Settings › Day trading › News
 *  (DEF8): `takeOldMarks` moves the switch this store kept before. */
export const useNewsStore = create<NewsState>()((set) => ({
  pick: null,
  setPick: (pick) => {
    set({ pick });
  },
}));

/** The marks switch kept in this browser before DEF8 (`chartlab.news`): true when it was on.
 *  Read once: the key is removed. */
export function takeOldMarks(): boolean {
  const KEY = 'chartlab.news';
  try {
    const raw = localStorage.getItem(KEY);
    if (raw === null) return false;
    localStorage.removeItem(KEY);
    const parsed: unknown = JSON.parse(raw);
    return isRecord(parsed) && isRecord(parsed['state']) && parsed['state']['marks'] === true;
  } catch {
    return false; // no storage, or not JSON
  }
}
