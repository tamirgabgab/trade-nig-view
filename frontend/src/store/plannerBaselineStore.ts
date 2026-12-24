import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { SLOTS, type Slot } from './plannerStore.ts';

/** The Planner tabs whose headline is set against another run, and how many numbers it has. */
const TABS = ['market', 'home'] as const;
export type BaselineTab = (typeof TABS)[number];
const NUMBERS = 4;

/** A run's headline numbers, in the headline's order, amounts in shekels; null: one it could not
 *  work out. */
export interface Headline {
  values: (number | null)[];
  /** ₪ per $ on the run's last day, for its amounts in dollars; null: no dollar in it. */
  rate: number | null;
}

/** The run later ones are set against (UI1): the day it was kept and its headline numbers. */
export interface Baseline extends Headline {
  day: string;
}
type BaselineId = `${BaselineTab}:${Slot}`;
type Kept = Partial<Record<BaselineId, Baseline>>;

/** Only whole baselines survive from storage. */
export function sanitizeBaselines(persisted: unknown): Kept {
  const kept = isRecord(persisted) && isRecord(persisted['kept']) ? persisted['kept'] : {};
  const good = (b: unknown): b is Baseline =>
    isRecord(b) &&
    typeof b['day'] === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(b['day']) &&
    Array.isArray(b['values']) &&
    b['values'].length === NUMBERS &&
    b['values'].every((v) => v === null || Number.isFinite(v)) &&
    (b['rate'] === null || (typeof b['rate'] === 'number' && b['rate'] > 0));
  const ids = TABS.flatMap((tab) => SLOTS.map((slot): BaselineId => `${tab}:${slot}`));
  return Object.fromEntries(ids.flatMap((id) => (good(kept[id]) ? [[id, kept[id]]] : [])));
}

/** The kept run of each tab and option, in this browser until it is replaced or cleared. */
export const usePlannerBaselineStore = create<{
  kept: Kept;
  /** `baseline` null: cleared. */
  set: (id: BaselineId, baseline: Baseline | null) => void;
}>()(
  persist(
    (set) => ({
      kept: {},
      set: (id, baseline) => {
        // Another window may have kept one since this one read them: never write over it.
        void usePlannerBaselineStore.persist.rehydrate();
        set((s) => ({ kept: { ...s.kept, [id]: baseline ?? undefined } }));
      },
    }),
    {
      name: 'chartlab.planner-baseline',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ kept: s.kept }),
      merge: (persisted, current) => ({ ...current, kept: sanitizeBaselines(persisted) }),
    },
  ),
);
