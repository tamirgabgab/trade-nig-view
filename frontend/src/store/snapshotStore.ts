import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';

/** Whether a snapshot (the camera menu, Alt+S, the chart's menu) has the chart's background under
 *  it (ER5): off at first, then as last set, in this browser (a habit, not a setting). */
export const useSnapshotStore = create<{ withBackdrop: boolean; toggle: () => void }>()(
  persist(
    (set) => ({
      withBackdrop: false,
      toggle: () => {
        set((s) => ({ withBackdrop: !s.withBackdrop }));
      },
    }),
    {
      name: 'chartlab.snapshot',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ withBackdrop: s.withBackdrop }),
      merge: (persisted, current) => ({
        ...current,
        withBackdrop: isRecord(persisted) && persisted.withBackdrop === true,
      }),
    },
  ),
);
