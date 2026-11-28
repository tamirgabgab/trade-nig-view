import { create } from 'zustand';

import type { BacktestQuery } from '../api/backtest.ts';
import type { ProfileId, Strategy } from '../api/strategies.ts';

export type StrategySource = 'saved' | 'example' | 'python' | 'new' | 'claude';

/** The strategy the Strategy tab works on: where it came from, and its (edited) content. */
export interface CurrentStrategy {
  source: StrategySource;
  /** The saved name, the example's name or the Python file's stem. */
  name: string;
  /** The saved revision (0 for an example or a file not saved yet). */
  revision: number;
  strategy: Strategy;
  /** The backtest's first and last dates ('YYYY-MM-DD'; absent or null: the whole history). */
  range?: Range;
}

export interface Range {
  start: string | null;
  until: string | null;
}

/** The backtest shown (B2): its query and, for an idea, the first out-of-sample day. */
export interface Run {
  query: BacktestQuery;
  split: string | null;
}

/** The capital and the cost a fill (%) of the tab's backtests and ideas. */
export interface RunSettings {
  capital: number;
  cost_pct: number;
}

interface StrategyState {
  profile: ProfileId;
  current: CurrentStrategy | null;
  /** Draw the current strategy's signals on the chart. */
  show: boolean;
  settings: RunSettings;
  /** The last backtest run: the tab, the results panel and the chart share it. */
  run: Run | null;
  /** The results panel under the chart is open. */
  resultsOpen: boolean;
  /** Draw the run's trades on the chart. */
  showTrades: boolean;
  setProfile: (profile: ProfileId) => void;
  choose: (current: CurrentStrategy | null) => void;
  edit: (strategy: Strategy) => void;
  setShow: (show: boolean) => void;
  setRange: (range: Range) => void;
  setSettings: (settings: RunSettings) => void;
  /** Run this backtest and open the results panel. */
  showRun: (run: Run) => void;
  setResultsOpen: (open: boolean) => void;
  setShowTrades: (show: boolean) => void;
}

/** The Strategy tab (P4 B0). Not saved: strategies themselves are saved on the backend. */
export const useStrategyStore = create<StrategyState>()((set) => ({
  profile: 'position',
  current: null,
  show: false,
  settings: { capital: 100_000, cost_pct: 0.05 },
  run: null,
  resultsOpen: false,
  showTrades: true,
  setProfile: (profile) => {
    set((s) => (s.profile === profile ? s : { profile, current: null, show: false }));
  },
  choose: (current) => {
    set({ current });
  },
  edit: (strategy) => {
    set((s) => (s.current === null ? s : { current: { ...s.current, strategy } }));
  },
  setShow: (show) => {
    set({ show });
  },
  setRange: (range) => {
    set((s) => (s.current === null ? s : { current: { ...s.current, range } }));
  },
  setSettings: (settings) => {
    set({ settings });
  },
  showRun: (run) => {
    set({ run, resultsOpen: true });
  },
  setResultsOpen: (resultsOpen) => {
    set({ resultsOpen });
  },
  setShowTrades: (showTrades) => {
    set({ showTrades });
  },
}));
