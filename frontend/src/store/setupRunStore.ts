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
  /** The chart's last bar when it ran: the Desk says how many bars ago (DT14). */
  bar?: string | number | undefined;
}

/** The Odds tab's last Run of a drawing (DT11): what the journal freezes with a decision (DT13),
 *  only while the drawing and the chart's last bar are the ones it ran on. */
export interface OddsRun {
  symbol: string;
  interval: string;
  entry: number;
  stop: number;
  target: number;
  h: number;
  /** The chart's last bar when it ran. */
  bar: string | number | undefined;
  /** When its origin bar closes and the bar after it (null: none yet), UTC s: the journal's rule,
   * the origin the last closed bar from the first until the second. */
  closesAt: number;
  nextClosesAt: number | null;
  odds: Schemas['OddsIn'];
}

interface SetupRunState {
  /** The History tab's opening range (minutes) as its form has it now; null: not opened yet. */
  minutes: number | null;
  /** The last Run of each Trade plan drawing (by id). */
  runs: Record<string, SetupRun>;
  /** The History form's setup now (DT11's setup input); null: not opened yet. */
  setup: SetupSpec | null;
  /** The Odds tab's last Run of each drawing (by id). */
  odds: Record<string, OddsRun>;
  setMinutes: (minutes: number) => void;
  setSetup: (setup: SetupSpec) => void;
  setRun: (id: string, run: SetupRun) => void;
  setOdds: (id: string, run: OddsRun) => void;
}

/** What the Plan tab's exit rules (DT3, ADR 0124), the Size & check tab (DT4, ADR 0126) and the
 *  Odds tab (DT11, ADR 0130) read from the History tab, and what the journal (DT13, ADR 0133)
 *  reads from the Odds tab; not stored. */
export const useSetupRun = create<SetupRunState>()((set) => ({
  minutes: null,
  runs: {},
  setup: null,
  odds: {},
  setMinutes: (minutes) => {
    set({ minutes });
  },
  setSetup: (setup) => {
    set({ setup });
  },
  setRun: (id, run) => {
    set((s) => ({ runs: { ...s.runs, [id]: run } }));
  },
  setOdds: (id, run) => {
    set((s) => ({ odds: { ...s.odds, [id]: run } }));
  },
}));
