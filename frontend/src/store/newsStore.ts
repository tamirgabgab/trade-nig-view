import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { Bar } from '../api/bars.ts';
import { isRecord } from '../api/client.ts';

/** A bar whose headlines the News tab shows (a click on the chart picked it). */
export interface NewsPick {
  symbol: string;
  interval: string;
  time: Bar['time'];
}

interface NewsState {
  /** The chart's marks under the unusual news bars (E9): off at first, then as the user left them. */
  marks: boolean;
  pick: NewsPick | null;
  setMarks: (marks: boolean) => void;
  setPick: (pick: NewsPick | null) => void;
}

export const useNewsStore = create<NewsState>()(
  persist(
    (set) => ({
      marks: false,
      pick: null,
      setMarks: (marks) => {
        set({ marks });
      },
      setPick: (pick) => {
        set({ pick });
      },
    }),
    {
      name: 'chartlab.news',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ marks: s.marks }),
      merge: (persisted, current) => ({
        ...current,
        marks: isRecord(persisted) && persisted['marks'] === true,
      }),
    },
  ),
);
