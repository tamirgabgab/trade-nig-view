import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

/** How many recently added indicators the dialog keeps (ADR 0076). */
export const RECENT = 6;

interface Picks {
  favourites: string[];
  /** Most recent first. */
  recent: string[];
}

/** Only lists of ids survive from storage, without repeats; at most RECENT recent ones. */
export function sanitizePicks(persisted: unknown): Picks {
  const r = isRecord(persisted) ? persisted : {};
  const ids = (v: unknown) =>
    Array.isArray(v) ? [...new Set(v.filter((x): x is string => typeof x === 'string'))] : [];
  return { favourites: ids(r['favourites']), recent: ids(r['recent']).slice(0, RECENT) };
}

/** The indicators dialog's favourites and the last indicators added, kept between visits: their
 *  home is the settings document (Settings › Indicators & drawings, DEF10), this a local copy. */
export const useIndicatorPicks = create<
  Picks & { toggleFavourite: (id: string) => void; noteAdded: (id: string) => void }
>()(
  persist(
    (set) => ({
      favourites: [],
      recent: [],
      toggleFavourite: (id) => {
        set((s) => ({
          favourites: s.favourites.includes(id)
            ? s.favourites.filter((f) => f !== id)
            : [...s.favourites, id],
        }));
      },
      noteAdded: (id) => {
        set((s) => ({ recent: [id, ...s.recent.filter((r) => r !== id)].slice(0, RECENT) }));
      },
    }),
    {
      // A new key (DEF10): `chartlab.indicatorPicks`, the copy kept before, moves into the
      // document once (`moveOldTools`).
      name: 'chartlab.tools.picks',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ favourites: s.favourites, recent: s.recent }),
      merge: (persisted, current) => ({ ...current, ...sanitizePicks(persisted) }),
    },
  ),
);
