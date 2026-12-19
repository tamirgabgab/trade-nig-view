import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

/** How many recently added indicators the dialog keeps (ADR 0076). */
export const RECENT = 6;
/** How many recently opened symbols symbol search keeps (SA1), and the most Settings may ask
 *  (Settings › Indicators & drawings, DEF12). */
export const RECENT_SYMBOLS = 10;
export const RECENT_SYMBOLS_MAX = 20;

export interface Picks {
  favourites: string[];
  /** Most recent first. */
  recent: string[];
  /** The symbols last opened on the chart, most recent first (SA1). */
  recentSymbols: string[];
  /** How many it keeps and shows; 0: none, nothing recorded. */
  recentSymbolsKept: number;
}

/** Only lists of ids survive from storage, without repeats; at most RECENT recent ones. */
export function sanitizePicks(persisted: unknown): Picks {
  const r = isRecord(persisted) ? persisted : {};
  const n = r['recentSymbolsKept'];
  const kept =
    typeof n === 'number' && Number.isInteger(n) && n >= 0 && n <= RECENT_SYMBOLS_MAX
      ? n
      : RECENT_SYMBOLS;
  const ids = (v: unknown) =>
    Array.isArray(v) ? [...new Set(v.filter((x): x is string => typeof x === 'string'))] : [];
  return {
    favourites: ids(r['favourites']),
    recent: ids(r['recent']).slice(0, RECENT),
    recentSymbols: ids(r['recentSymbols']).slice(0, kept),
    recentSymbolsKept: kept,
  };
}

/** The indicators dialog's favourites and the last indicators added, and symbol search's recent
 *  symbols, kept between visits: their home is the settings document (Settings › Indicators &
 *  drawings, DEF10), this a local copy. */
export const useIndicatorPicks = create<
  Picks & {
    toggleFavourite: (id: string) => void;
    noteAdded: (id: string) => void;
    noteOpened: (symbol: string) => void;
    clearRecentSymbols: () => void;
    setRecentSymbolsKept: (kept: number) => void;
  }
>()(
  persist(
    (set) => ({
      favourites: [],
      recent: [],
      recentSymbols: [],
      recentSymbolsKept: RECENT_SYMBOLS,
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
      noteOpened: (symbol) => {
        set((s) => ({
          recentSymbols: [symbol, ...s.recentSymbols.filter((r) => r !== symbol)].slice(
            0,
            s.recentSymbolsKept,
          ),
        }));
      },
      clearRecentSymbols: () => {
        set({ recentSymbols: [] });
      },
      setRecentSymbolsKept: (kept) => {
        set((s) => ({ recentSymbolsKept: kept, recentSymbols: s.recentSymbols.slice(0, kept) }));
      },
    }),
    {
      // A new key (DEF10): `chartlab.indicatorPicks`, the copy kept before, moves into the
      // document once (`moveOldTools`).
      name: 'chartlab.tools.picks',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({
        favourites: s.favourites,
        recent: s.recent,
        recentSymbols: s.recentSymbols,
        recentSymbolsKept: s.recentSymbolsKept,
      }),
      merge: (persisted, current) => ({ ...current, ...sanitizePicks(persisted) }),
    },
  ),
);
