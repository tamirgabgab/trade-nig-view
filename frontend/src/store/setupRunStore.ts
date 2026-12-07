import { create } from 'zustand';

import type { Schemas } from '../api/client.ts';
import type { SetupSpec } from '../api/setupHistory.ts';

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
  /** The History form's setup now (DT11's setup input); null: not opened yet. */
  setup: SetupSpec | null;
  setMinutes: (minutes: number) => void;
  setSetup: (setup: SetupSpec) => void;
  setRun: (id: string, run: SetupRun) => void;
}

/** What the Plan tab's exit rules (DT3, ADR 0124), the Size & check tab (DT4, ADR 0126) and the
 *  Odds tab (DT11, ADR 0130) read from the History tab; not stored. */
export const useSetupRun = create<SetupRunState>()((set) => ({
  minutes: null,
  runs: {},
  setup: null,
  setMinutes: (minutes) => {
    set({ minutes });
  },
  setSetup: (setup) => {
    set({ setup });
  },
  setRun: (id, run) => {
    set((s) => ({ runs: { ...s.runs, [id]: run } }));
  },
}));
