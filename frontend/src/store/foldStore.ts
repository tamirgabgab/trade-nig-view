import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

/** The analysis panels whose details fold under their verdict card (G2). */
export const FOLDS = [
  'regime',
  'forecast',
  'risk',
  'volatility',
  'trade_plan',
  'setup_history',
  'news',
] as const;
export type FoldId = (typeof FOLDS)[number];

type Open = Record<FoldId, boolean>;

const CLOSED: Open = {
  regime: false,
  forecast: false,
  risk: false,
  volatility: false,
  trade_plan: false,
  setup_history: false,
  news: false,
};

/** Only booleans survive from storage; anything else is closed. */
export function sanitizeFolds(persisted: unknown): Open {
  const r = isRecord(persisted) && isRecord(persisted.open) ? persisted.open : {};
  return Object.fromEntries(FOLDS.map((id) => [id, r[id] === true])) as Open;
}

/** Whether each panel's details are open: closed at first, then as the user left them. */
export const useFoldStore = create<{ open: Open; setOpen: (id: FoldId, open: boolean) => void }>()(
  persist(
    (set) => ({
      open: CLOSED,
      setOpen: (id, open) => {
        set((s) => ({ open: { ...s.open, [id]: open } }));
      },
    }),
    {
      name: 'chartlab.folds',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ open: s.open }),
      merge: (persisted, current) => ({ ...current, open: sanitizeFolds(persisted) }),
    },
  ),
);
