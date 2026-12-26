import { create } from 'zustand';

import type { Bar } from '../api/bars.ts';
import { usePracticeStore } from './practiceStore.ts';

/** Replay speeds in bars per second. */
export const REPLAY_SPEEDS = [0.5, 1, 2, 5, 10] as const;
export type ReplaySpeed = (typeof REPLAY_SPEEDS)[number];

export interface ReplayState {
  /** off; picking the start bar; replaying. */
  mode: 'off' | 'picking' | 'on';
  /** Symbol the replay runs on (another symbol ends it). */
  symbol: string | null;
  /** Time of the last bar shown (the replay cursor); null until a start bar is picked. */
  cursor: Bar['time'] | null;
  /** When the cursor's bar ends (UTC seconds), set by the chart replaying: the other charts show
   *  only their bars closed by then (G9). */
  cutoff: number | null;
  playing: boolean;
  speed: ReplaySpeed;
  /** Bumped by a jump (a new start bar): the chart then scrolls to the cursor. */
  jumps: number;
  /** A start date ('YYYY-MM-DD') still to apply once the symbol's bars are in (an exercise card). */
  startDay: string | null;
  /** The bar the forecast is made at while replaying: the start bar (a new start resets it),
   *  until "Forecast from here" moves it to the cursor. */
  forecastFrom: Bar['time'] | null;
  forecastFromHere: () => void;
  /** Pick the start bar on `symbol`; with `day`, the chart starts at its last bar on or before it. */
  start: (symbol: string, day?: string) => void;
  /** Show the bars up to and including this one; `jump`: a new start, bring it into view. */
  setCursor: (time: Bar['time'], jump?: boolean) => void;
  /** Straight to a later bar and pause there (WV1): not a new start, but it comes into view. */
  runTo: (time: Bar['time']) => void;
  setPlaying: (playing: boolean) => void;
  setSpeed: (speed: ReplaySpeed) => void;
  exit: () => void;
}

/** The symbol whose later bars a replay hides (WV7: its page waits); null: no replay. */
export const replayedSymbol = (s: ReplayState) => (s.mode === 'off' ? null : s.symbol);

/**
 * Bar replay (R7): the chart shows the history only up to the cursor, then steps forward bar by
 * bar. Not saved: a reload is back to the present.
 */
export const useReplayStore = create<ReplayState>()((set) => ({
  mode: 'off',
  symbol: null,
  cursor: null,
  cutoff: null,
  playing: false,
  speed: 1,
  jumps: 0,
  startDay: null,
  forecastFrom: null,
  forecastFromHere: () => {
    set((s) => ({ forecastFrom: s.cursor }));
  },
  start: (symbol, day) => {
    usePracticeStore.getState().cancel(); // a practice ends with its replay
    set({
      mode: 'picking',
      symbol,
      cursor: null,
      cutoff: null,
      playing: false,
      startDay: day ?? null,
    });
  },
  setCursor: (cursor, jump = false) => {
    set((s) => ({
      mode: 'on',
      cursor,
      jumps: jump ? s.jumps + 1 : s.jumps,
      startDay: null,
      // A new start (a jump) is a new forecast origin; a step forward keeps the frozen one.
      forecastFrom: jump || s.forecastFrom === null ? cursor : s.forecastFrom,
    }));
  },
  runTo: (cursor) => {
    set((s) => ({ cursor, playing: false, jumps: s.jumps + 1 }));
  },
  setPlaying: (playing) => {
    set({ playing });
  },
  setSpeed: (speed) => {
    set({ speed });
  },
  exit: () => {
    usePracticeStore.getState().cancel();
    set({
      mode: 'off',
      symbol: null,
      cursor: null,
      cutoff: null,
      playing: false,
      startDay: null,
      forecastFrom: null,
    });
  },
}));
