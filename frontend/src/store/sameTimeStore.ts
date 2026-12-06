import { create } from 'zustand';

/**
 * The Trade plan's "Same time of day" (DT2): shared by the Plan tab, which sets it, and the
 * earnings check of DT8 (ADR 0128), whose trade then ends at flat-by. Not persisted, as before.
 */
export const useSameTimeStore = create<{ on: boolean; set: (on: boolean) => void }>()((set) => ({
  on: false,
  set: (on) => {
    set({ on });
  },
}));
