import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

/** What each holding's row says beside its value (the user's choice, 2027-01-01: a switch). */
export const SHOWS = [
  { value: 'day', label: 'Last session' },
  { value: 'gain', label: 'Since bought' },
] as const;
export type Shows = (typeof SHOWS)[number]['value'];

/** Kept by the phone. */
export const useHoldingsShow = create<{ shows: Shows }>()(
  persist((): { shows: Shows } => ({ shows: 'day' }), {
    name: 'chartlab.phoneHoldings',
    storage: createJSONStorage(() => localStorage),
    merge: (kept, now) => {
      const shows = (kept as { shows?: unknown } | undefined)?.shows;
      return { ...now, shows: shows === 'gain' ? 'gain' : 'day' };
    },
  }),
);
