import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

export interface WatchlistStoreState {
  /** The watchlist shown (falls back to the first one when it no longer exists). */
  active: string;
  setActive: (name: string) => void;
  /** The section the section dialogs act on (not saved). */
  editingSection: number;
  /** The row the flip keys have reached and the chart has not yet (not saved; FL1, ADR 0245). */
  ahead: string | null;
}

/** Which watchlist is shown, remembered between visits. */
export const useWatchlistStore = create<WatchlistStoreState>()(
  persist(
    (set) => ({
      active: 'Default',
      editingSection: 0,
      ahead: null,
      setActive: (active) => {
        set({ active });
      },
    }),
    {
      name: 'chartlab.watchlist',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ active: s.active }),
      merge: (persisted, current) => {
        const active = (persisted as { active?: unknown } | null)?.active;
        return { ...current, ...(typeof active === 'string' && active !== '' ? { active } : {}) };
      },
    },
  ),
);
