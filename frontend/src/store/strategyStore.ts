import { create } from 'zustand';

import { DEFAULT_COSTS, type BacktestQuery, type CostSettings } from '../api/backtest.ts';
import type { SweepQuery, WalkQuery } from '../api/evaluate.ts';
import type { ScreenQuery, WatchlistQuery } from '../api/watchlistRuns.ts';
import type { ProfileId, Strategy } from '../api/strategies.ts';
import type { BacktestTrade } from '../api/backtest.ts';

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

export interface AgentTrades {
  symbol: string;
  interval: string;
  trades: readonly BacktestTrade[];
}

/** The capital and the costs of the tab's backtests and ideas. */
export type RunSettings = CostSettings;

/** The results panel's tabs: the backtest's (B2), then the Evaluate section's (B4). */
export type ResultsTab =
  'overview' | 'performance' | 'trades' | 'monthly' | Evaluation | 'practice';
export type Evaluation =
  'sweep' | 'walk' | 'luck' | 'symbols' | 'portfolio' | 'sectors' | 'screener';

interface StrategyState {
  profile: ProfileId;
  current: CurrentStrategy | null;
  /** Draw the current strategy's signals on the chart. */
  show: boolean;
  settings: RunSettings;
  /** The commission was typed: it no longer follows the chart symbol's default (E5). */
  costTyped: boolean;
  /** The last backtest run: the tab, the results panel and the chart share it. */
  run: Run | null;
  /** The results panel under the chart is open. */
  resultsOpen: boolean;
  /** Draw the run's trades on the chart. */
  showTrades: boolean;
  /** A paper agent's trades on one symbol (AG1b): drawn instead of the run's while they match
   *  the chart; a backtest run clears them. */
  agentTrades: AgentTrades | null;
  resultsTab: ResultsTab;
  /** The Evaluate section's last sweep, walk-forward and luck check (B4). */
  sweep: SweepQuery | null;
  walk: WalkQuery | null;
  luck: BacktestQuery | null;
  /** The Watchlist section's last run and screen (B5). */
  watchlistRun: WatchlistQuery | null;
  screen: ScreenQuery | null;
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
  setAgentTrades: (trades: AgentTrades | null) => void;
  setResultsTab: (tab: ResultsTab) => void;
  /** Run this evaluation and open its tab of the results panel. */
  showSweep: (query: SweepQuery) => void;
  showWalk: (query: WalkQuery) => void;
  showLuck: (query: BacktestQuery) => void;
  showWatchlistRun: (query: WatchlistQuery) => void;
  showScreen: (query: ScreenQuery) => void;
}

const EVALUATIONS: readonly ResultsTab[] = [
  'sweep',
  'walk',
  'luck',
  'symbols',
  'portfolio',
  'sectors',
  'screener',
];

/** The Strategy tab (P4 B0). Not saved: strategies themselves are saved on the backend. */
export const useStrategyStore = create<StrategyState>()((set) => ({
  profile: 'position',
  current: null,
  show: false,
  settings: DEFAULT_COSTS,
  costTyped: false,
  run: null,
  resultsOpen: false,
  showTrades: true,
  agentTrades: null,
  resultsTab: 'overview',
  sweep: null,
  walk: null,
  luck: null,
  watchlistRun: null,
  screen: null,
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
    set((s) => ({
      run,
      agentTrades: null,
      resultsOpen: true,
      resultsTab: EVALUATIONS.includes(s.resultsTab) ? 'overview' : s.resultsTab,
    }));
  },
  setResultsOpen: (resultsOpen) => {
    set({ resultsOpen });
  },
  setShowTrades: (showTrades) => {
    set({ showTrades });
  },
  setAgentTrades: (agentTrades) => {
    set({ agentTrades, showTrades: true });
  },
  setResultsTab: (resultsTab) => {
    set({ resultsTab });
  },
  showSweep: (sweep) => {
    set({ sweep, resultsOpen: true, resultsTab: 'sweep' });
  },
  showWalk: (walk) => {
    set({ walk, resultsOpen: true, resultsTab: 'walk' });
  },
  showLuck: (luck) => {
    set({ luck, resultsOpen: true, resultsTab: 'luck' });
  },
  showWatchlistRun: (watchlistRun) => {
    set({ watchlistRun, resultsOpen: true, resultsTab: 'symbols' });
  },
  showScreen: (screen) => {
    set({ screen, resultsOpen: true, resultsTab: 'screener' });
  },
}));
