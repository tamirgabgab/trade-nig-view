import { create } from 'zustand';

import type { Schemas } from '../api/client.ts';

/** A History tab Run's exit levels (DT3), with the drawing it ran on: its R is that drawing's. */
export interface SetupRun {
  symbol: string;
  interval: string;
  entry: number;
  stop: number;
  target: number;
  levels: Schemas['ExitLevels'];
}

interface SetupRunState {
  /** The History tab's opening range (minutes) as its form has it now; null: not opened yet. */
  minutes: number | null;
  /** The last Run of each Trade plan drawing (by id). */
  runs: Record<string, SetupRun>;
  setMinutes: (minutes: number) => void;
  setRun: (id: string, run: SetupRun) => void;
}

/** What the Plan tab's exit rules read from the History tab (DT3, ADR 0124); not stored. */
export const useSetupRun = create<SetupRunState>()((set) => ({
  minutes: null,
  runs: {},
  setMinutes: (minutes) => {
    set({ minutes });
  },
  setRun: (id, run) => {
    set((s) => ({ runs: { ...s.runs, [id]: run } }));
  },
}));
