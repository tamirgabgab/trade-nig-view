import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { DEFAULT_COSTS, type BacktestQuery, type CostSettings } from '../api/backtest.ts';
import type { LuckQuery, SweepQuery, WalkQuery } from '../api/evaluate.ts';
import type { ScreenQuery, WatchlistQuery } from '../api/watchlistRuns.ts';
import type { ProfileId, Strategy } from '../api/strategies.ts';
import type { BacktestTrade } from '../api/backtest.ts';
import { isRecord } from '../api/client.ts';
import { PROFILE_IDS } from '../api/strategies.ts';
import { fromStrategy, toStrategy } from '../components/ruleDraft.ts';
import { START_PROFILE, storedStartProfile } from './calcSettings.ts';
import { useUiStore } from './uiStore.ts';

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
  /** The strategy as saved, or as its example or file has it (set by `choose`); null: saved
   *  nowhere (new rules, Claude's). */
  pristine?: Strategy | null;
}

/** A strategy as text that does not depend on how it was built: rules as the editor writes them
 *  (indicators renumbered, `ago` filled in), every object's keys sorted. */
function canonical(s: Strategy): string {
  let rebuilt: Strategy = s;
  if (s.kind === 'rules') {
    const d = fromStrategy(s);
    rebuilt = toStrategy(s, d.long, d.short, d.filters);
  }
  return JSON.stringify(rebuilt, (_key, v: unknown) =>
    isRecord(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1))) : v,
  );
}

/** The current strategy differs from its saved version, or has none (UX8). */
export const unsaved = (c: CurrentStrategy): boolean =>
  c.pristine == null || canonical(c.strategy) !== canonical(c.pristine);

/** The Strategy tab's sections (UX8), in the anchor menu's order. */
export const SECTIONS = ['build', 'backtest', 'evaluate', 'leaderboard', 'ideas'] as const;
export type SectionId = (typeof SECTIONS)[number];
export const SECTION_TITLES: Record<SectionId, string> = {
  build: 'Build',
  backtest: 'Backtest',
  evaluate: 'Evaluate',
  leaderboard: 'Leaderboard',
  ideas: 'Ideas',
};
/** The id of a section's heading: the anchor menu scrolls to it. */
export const sectionHeadingId = (id: SectionId) => `strategy-section-${id}`;
type Open = Record<SectionId, boolean>;
const OPEN: Open = {
  build: true,
  backtest: true,
  evaluate: false,
  leaderboard: false,
  ideas: false,
};

export interface Range {
  start: string | null;
  until: string | null;
}

/** The backtest shown (B2): its query and, for an idea, the first out-of-sample day. */
export interface Run {
  query: BacktestQuery;
  split: string | null;
  /** A saved run (XY2): shown as it was saved, never run again. */
  saved?: number;
  /** Started from the Backtest form: an edit of the form after it marks it (UI1). */
  form?: true;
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
  'overview' | 'performance' | 'trades' | 'monthly' | 'risk' | Evaluation | 'practice' | 'compare';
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
  /** A cost was typed: the form no longer follows Settings › Backtests (DEF6). A draft kept from
   *  before DEF6 counts as typed, so its costs stay as they were. */
  settingsTyped: boolean;
  /** The commission is a coin's (true) or a stock's (false); null: not known yet. */
  costCoin: boolean | null;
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
  luck: LuckQuery | null;
  /** The Watchlist section's last run and screen (B5). */
  watchlistRun: WatchlistQuery | null;
  screen: ScreenQuery | null;
  /** Two saved runs side by side (XY2), by id. */
  compare: readonly [number, number] | null;
  /** Which sections of the tab are unfolded (UX8). */
  open: Open;
  setOpen: (id: SectionId, open: boolean) => void;
  /** The section another screen asked for (BT4): it unfolds, comes into view and clears this. */
  go: SectionId | null;
  goTo: (id: SectionId | null) => void;
  setProfile: (profile: ProfileId) => void;
  choose: (current: CurrentStrategy | null) => void;
  edit: (strategy: Strategy) => void;
  setShow: (show: boolean) => void;
  setRange: (range: Range) => void;
  /** The form's costs as typed (they stop following Settings › Backtests). */
  setSettings: (settings: RunSettings) => void;
  /** Reset: the form follows Settings › Backtests again, from these costs (`formCosts`). */
  followSettings: (costs: Partial<RunSettings>) => void;
  /** Run this backtest and open the results panel. */
  showRun: (run: Run) => void;
  /** Compare two saved runs in the results panel. */
  showCompare: (pair: readonly [number, number]) => void;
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

/** What a reload keeps (UX8): the strategy with its unsaved changes, the costs, the last
 *  backtest's query (its results are computed again: the same configuration adds no trial), the
 *  results panel's tab and the sections' folds. Evaluations and agent trades are not kept. */
const KEPT = [
  'profile',
  'current',
  'show',
  'settings',
  'costTyped',
  'settingsTyped',
  'costCoin',
  'run',
  'resultsOpen',
  'showTrades',
  'resultsTab',
  'open',
] as const;
type Kept = Pick<StrategyState, (typeof KEPT)[number]>;

const isStrategy = (v: unknown): v is Strategy =>
  isRecord(v) && (v['kind'] === 'rules' || v['kind'] === 'python');
const SOURCES: readonly unknown[] = ['saved', 'example', 'python', 'new', 'claude'];
const SPREADS: readonly unknown[] = ['off', 'quoted', 'paid'];
const RUN_TABS: readonly ResultsTab[] = ['overview', 'performance', 'trades', 'monthly', 'risk'];
const isDay = (v: unknown) => v === null || typeof v === 'string';

function isCurrent(c: unknown): c is CurrentStrategy {
  if (!isRecord(c)) return false;
  const range = c['range'];
  return (
    SOURCES.includes(c['source']) &&
    typeof c['name'] === 'string' &&
    typeof c['revision'] === 'number' &&
    isStrategy(c['strategy']) &&
    (c['pristine'] == null || isStrategy(c['pristine'])) &&
    (range === undefined || (isRecord(range) && isDay(range['start']) && isDay(range['until'])))
  );
}

/** Each cost of the right type (a finite number, a known spread), else the current one. */
function settingsOf(v: unknown, current: RunSettings): RunSettings {
  if (!isRecord(v)) return current;
  const ok = (key: string, d: unknown) => {
    const x = v[key];
    if (key === 'spread') return SPREADS.includes(x);
    return typeof d === 'number'
      ? typeof x === 'number' && Number.isFinite(x)
      : typeof x === typeof d;
  };
  return Object.fromEntries(
    Object.entries(current).map(([key, d]) => [key, ok(key, d) ? v[key] : d]),
  ) as unknown as RunSettings;
}

/** What survives from storage: each field of the right shape, else its default. A run whose
 *  strategy is the current one shares its object, as `showRun` left it (the tab compares them). */
export function sanitizeStrategyState(persisted: unknown, current: StrategyState): StrategyState {
  const p = isRecord(persisted) ? persisted : {};
  const c = p['current'];
  const kept = isCurrent(c) ? c : null;
  // Settings › Backtests' start-up profile (DEF6), unless a strategy is open (its draft wins).
  const start = storedStartProfile();
  const profile =
    start !== 'last' && kept === null
      ? start
      : (PROFILE_IDS.find((id) => id === p['profile']) ?? current.profile);
  const r = p['run'];
  let run =
    isRecord(r) && isRecord(r['query']) && isStrategy(r['query']['strategy'])
      ? (r as unknown as Run)
      : null;
  if (run !== null && run.query.cursor !== undefined) run = null; // a replay's cut is not a run
  if (run !== null && kept !== null) {
    if (JSON.stringify(run.query.strategy) === JSON.stringify(kept.strategy)) {
      run = { ...run, query: { ...run.query, strategy: kept.strategy } };
    }
  }
  const o = isRecord(p['open']) ? p['open'] : {};
  const bool = (v: unknown, d: boolean) => (typeof v === 'boolean' ? v : d);
  const tab = p['resultsTab'];
  const settings = settingsOf(p['settings'], current.settings);
  const costTyped = bool(p['costTyped'], current.costTyped);
  // A draft from before DEF6 follows Settings unless a cost differs from the app's (the
  // commission only when typed: it followed the symbol).
  const edited =
    isRecord(p['settings']) &&
    (costTyped ||
      (Object.keys(DEFAULT_COSTS) as (keyof CostSettings)[]).some(
        (k) => k !== 'cost_pct' && settings[k] !== DEFAULT_COSTS[k],
      ));
  return {
    ...current,
    profile,
    current: kept?.strategy.profile === profile ? kept : null,
    show: bool(p['show'], current.show),
    settings,
    costTyped,
    settingsTyped: bool(p['settingsTyped'], edited),
    costCoin: typeof p['costCoin'] === 'boolean' ? p['costCoin'] : null,
    run,
    resultsOpen: run !== null && bool(p['resultsOpen'], false),
    showTrades: bool(p['showTrades'], current.showTrades),
    resultsTab:
      typeof tab === 'string' && RUN_TABS.includes(tab as ResultsTab)
        ? (tab as ResultsTab)
        : 'overview',
    open: Object.fromEntries(SECTIONS.map((id) => [id, bool(o[id], OPEN[id])])) as Open,
  };
}

/** After a reload with an unsaved draft: say so once, with Discard (UX8). */
function restored(state: StrategyState | undefined): void {
  const c = state?.current;
  if (c == null || !unsaved(c)) return;
  useUiStore.getState().showAction('Draft restored', 'Discard', () => {
    const s = useStrategyStore.getState();
    if (s.current?.name !== c.name || s.current.source !== c.source) return; // another strategy
    if (c.pristine == null) s.choose(null);
    else s.edit(c.pristine);
  });
}

/** The Strategy tab (P4 B0). Strategies themselves are saved on the backend; the tab's own state
 *  is kept across a reload (UX8). */
export const useStrategyStore = create<StrategyState>()(
  persist(
    (set) => ({
      profile: START_PROFILE,
      current: null,
      show: false,
      settings: DEFAULT_COSTS,
      costTyped: false,
      settingsTyped: false,
      costCoin: null,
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
      compare: null,
      open: OPEN,
      setOpen: (id, open) => {
        set((s) => ({ open: { ...s.open, [id]: open } }));
      },
      go: null,
      goTo: (id) => {
        set((s) => (id === null ? { go: null } : { go: id, open: { ...s.open, [id]: true } }));
      },
      setProfile: (profile) => {
        set((s) => (s.profile === profile ? s : { profile, current: null, show: false }));
      },
      choose: (current) => {
        const pristine =
          current === null || current.source === 'new' || current.source === 'claude'
            ? null
            : current.strategy;
        set({ current: current === null ? null : { ...current, pristine } });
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
        set({ settings, settingsTyped: true });
      },
      followSettings: (costs) => {
        set((s) => ({
          settings: { ...s.settings, ...costs },
          settingsTyped: false,
          costTyped: false,
        }));
      },
      showRun: (run) => {
        set((s) => ({
          // A saved run of the strategy on screen shares its object, as a reload leaves it (the
          // tab and the chart's trade boxes compare by identity).
          run:
            s.current !== null &&
            JSON.stringify(run.query.strategy) === JSON.stringify(s.current.strategy)
              ? { ...run, query: { ...run.query, strategy: s.current.strategy } }
              : run,
          agentTrades: null,
          resultsOpen: true,
          resultsTab:
            EVALUATIONS.includes(s.resultsTab) || s.resultsTab === 'compare'
              ? 'overview'
              : s.resultsTab,
        }));
      },
      showCompare: (compare) => {
        set({ compare, resultsOpen: true, resultsTab: 'compare' });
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
    }),
    {
      name: 'chartlab.strategy',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s): Kept => Object.fromEntries(KEPT.map((k) => [k, s[k]])) as unknown as Kept,
      merge: (persisted, current) => sanitizeStrategyState(persisted, current),
      onRehydrateStorage: () => restored,
    },
  ),
);
