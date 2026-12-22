import { create } from 'zustand';

/** What the Logic analyzer shows (LK9): a watcher's rule, or an Expression indicator on the chart. */
export type LaneTarget = { kind: 'watcher'; alertId: string } | { kind: 'expression'; uid: string };

interface LaneState {
  target: LaneTarget | null;
  /** The lanes folded or opened by hand (their ids in the rule's tree). */
  toggled: readonly number[];
  /** The open lanes passed over after the rule's: past 12 they are shown in turns. */
  skip: number;
  open: (target: LaneTarget | null) => void;
  toggle: (id: number) => void;
  setSkip: (skip: number) => void;
  /** The buses changed (LK9b): they are numbered anew, all folded, on the first lanes. */
  regroup: () => void;
}

/** One rule at a time, on the active chart; not remembered after a reload. */
export const useLaneStore = create<LaneState>()((set) => ({
  target: null,
  toggled: [],
  skip: 0,
  open: (target) => {
    set({ target, toggled: [], skip: 0 });
  },
  toggle: (id) => {
    set((s) => ({
      toggled: s.toggled.includes(id) ? s.toggled.filter((x) => x !== id) : [...s.toggled, id],
    }));
  },
  setSkip: (skip) => {
    set({ skip });
  },
  regroup: () => {
    set((s) => ({ toggled: s.toggled.filter((id) => id >= 0), skip: 0 }));
  },
}));
