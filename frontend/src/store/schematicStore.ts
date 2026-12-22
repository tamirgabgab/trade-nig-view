import { create } from 'zustand';

import type { LaneTarget } from './laneStore.ts';

interface SchematicState {
  /** The rule drawn (LK12); null: none was picked, the first there is. */
  target: LaneTarget | null;
  show: (target: LaneTarget) => void;
}

/** Not remembered after a reload. */
export const useSchematicStore = create<SchematicState>()((set) => ({
  target: null,
  show: (target) => {
    set({ target });
  },
}));
