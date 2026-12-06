import { create } from 'zustand';

import type { Schemas } from '../api/client.ts';

/** A History tab Run's exit levels (DT3) and its numbers for Kelly and the evidence ladder (DT4),
 *  with the drawing it ran on: its R is that drawing's. */
export interface SetupRun {
  symbol: string;
  interval: string;
  entry: number;
  stop: number;
  target: number;
  levels: Schemas['ExitLevels'];
  /** Undefined: a Run before DT4 kept none (tests). */
  edge?: Schemas['EdgeIn'];
}

interface SetupRunState {
  /** The History tab's opening range (minutes) as its form has it now; null: not opened yet. */
  minutes: number | null;
  /** The last Run of each Trade plan drawing (by id). */
  runs: Record<string, SetupRun>;
  setMinutes: (minutes: number) => void;
  setRun: (id: string, run: SetupRun) => void;
}

/** What the Plan tab's exit rules (DT3, ADR 0124) and the Size & check tab (DT4, ADR 0126) read
 *  from the History tab; not stored. */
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
