import { create } from 'zustand';

import type { Bar } from '../api/bars.ts';

interface FindState {
  open: boolean;
  /** Bumped by every call: the field takes the focus again. */
  calls: number;
  /** The last call the field took the focus for: coming back to the chart is not a call. */
  answered: number;
  /** The condition, as typed. */
  text: string;
  /** Look for the firings of the watcher open in the Logic analyzer instead. */
  watcher: boolean;
  /** A bar replay's Play pauses where it becomes true. */
  pauses: boolean;
  /** The one the chart was brought to, and the question it answers: another one starts over. */
  found: { key: string; time: Bar['time'] } | null;
  /** Open the bar; `watcher` missing: on what it looked for last. */
  show: (watcher?: boolean) => void;
  close: () => void;
  setText: (text: string) => void;
  setWatcher: (watcher: boolean) => void;
  setPauses: (pauses: boolean) => void;
  setFound: (key: string, time: Bar['time']) => void;
}

/** Find on the chart (WV1): one condition, for the find bar and for a replay's pause. Not
 *  remembered after a reload. */
export const useFindStore = create<FindState>()((set) => ({
  open: false,
  calls: 0,
  answered: 0,
  text: '',
  watcher: false,
  pauses: true,
  found: null,
  show: (watcher) => {
    set((s) => ({ open: true, calls: s.calls + 1, watcher: watcher ?? s.watcher }));
  },
  close: () => {
    set({ open: false });
  },
  setText: (text) => {
    set({ text });
  },
  setWatcher: (watcher) => {
    set({ watcher });
  },
  setPauses: (pauses) => {
    set({ pauses });
  },
  setFound: (key, time) => {
    set({ found: { key, time } });
  },
}));
