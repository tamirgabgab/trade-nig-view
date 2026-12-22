import { create } from 'zustand';

/** What the Logic analyzer shows (LK9): a watcher's rule, or an Expression indicator on the chart. */
export type LaneTarget = { kind: 'watcher'; alertId: string } | { kind: 'expression'; uid: string };

interface LaneState {
  target: LaneTarget | null;
  /** The lanes folded or opened by hand (their ids in the rule's tree). */
  toggled: readonly number[];
  open: (target: LaneTarget | null) => void;
  toggle: (id: number) => void;
}

/** One rule at a time, on the active chart; not remembered after a reload. */
export const useLaneStore = create<LaneState>()((set) => ({
  target: null,
  toggled: [],
  open: (target) => {
    set({ target, toggled: [] });
  },
  toggle: (id) => {
    set((s) => ({
      toggled: s.toggled.includes(id) ? s.toggled.filter((x) => x !== id) : [...s.toggled, id],
    }));
  },
}));
