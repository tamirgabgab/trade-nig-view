import { create } from 'zustand';

import { chime, notifyHidden } from './notify.ts';
import { useUiStore } from './uiStore.ts';

/** A long run the top bar shows (UX6): a leaderboard, a Planner run or the backfill. */
export interface Run {
  /** One run a kind: 'leaderboard', 'backfill', 'planner:compare', 'planner:withdraw'. */
  id: string;
  /** The chip's name ("Leaderboard"); its "done" toast says it too. */
  label: string;
  /** Share done, 0 to 100; null until it first reports. */
  pct: number | null;
  /** Seconds left, once the run can tell. */
  left: number | null;
  /** Goes to the run's screen: the chip's click and its toast's Show. */
  show: () => void;
  /** The run's screen is the one looked at: its "done" needs no toast there. */
  here: () => boolean;
}

interface JobState {
  runs: Run[];
  /** Start or update a run (keyed by `id`). */
  track: (run: Run) => void;
  /** It ended: gone from the top bar, and `done` toasted with Show when looked at elsewhere. */
  end: (id: string, done: string | null) => void;
}

export const useJobStore = create<JobState>()((set, get) => ({
  runs: [],
  track: (run) => {
    const was = get().runs.find((r) => r.id === run.id);
    // The same numbers: nothing to draw again (its watcher calls this after every render).
    if (was && was.pct === run.pct && was.left === run.left && was.label === run.label) return;
    set((s) => ({ runs: was ? s.runs.map((r) => (r.id === run.id ? run : r)) : [...s.runs, run] }));
  },
  end: (id, done) => {
    const run = get().runs.find((r) => r.id === id);
    if (run === undefined) return;
    set((s) => ({ runs: s.runs.filter((r) => r.id !== id) }));
    if (done === null) return;
    chime('run');
    void notifyHidden('runs', `ChartLab: ${run.label}`, done, `chartlab-run-${id}`);
    if (!run.here()) useUiStore.getState().showAction(done, 'Show', run.show);
  },
}));
