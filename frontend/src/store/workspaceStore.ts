import { create } from 'zustand';
import { persist } from 'zustand/middleware';

import {
  chartSettings,
  sanitizePersisted as sanitizeChart,
  useChartStore,
  type ChartSettings,
} from './chartStore.ts';
import { switchHistory, withoutRecording } from './historyStore.ts';
import {
  sanitizePersisted as sanitizeIndicators,
  uidSeq,
  useIndicatorStore,
  type IndicatorInstance,
} from './indicatorStore.ts';
import { newChart } from './chartDefaults.ts';
import { useReplayStore } from './replayStore.ts';
import { useSettingsStore, type Backdrop } from './settingsStore.ts';
import { useUiStore } from './uiStore.ts';
import { chartStorage } from './windowRole.ts';

/**
 * Several charts at once (G9, ADR 0085): up to four, each with its own symbol, interval, display
 * settings and indicators. The chart and indicator stores hold the active chart's, so everything
 * that acts on "the chart" (toolbar, panels, hotkeys, undo, replay) acts on it; the others' are
 * kept here, and a click in another chart swaps it in. Plain functions over the stores, like
 * `layoutSync`.
 */

/** How the charts are shown: rows x columns. */
export const GRIDS = ['1x1', '1x2', '2x1', '2x2'] as const;
export type Grid = (typeof GRIDS)[number];
/** Charts each grid shows. */
export const GRID_CHARTS: Record<Grid, number> = { '1x1': 1, '1x2': 2, '2x1': 2, '2x2': 4 };
export const MAX_CHARTS = 4;

export const SYNC_KEYS = ['symbol', 'interval', 'crosshair', 'time'] as const;
export type SyncKey = (typeof SYNC_KEYS)[number];
export type SyncSettings = Record<SyncKey, boolean>;
export const DEFAULT_SYNC: SyncSettings = {
  symbol: false,
  interval: false,
  crosshair: true,
  time: true,
};

/** One chart's own settings and indicators. */
export interface ChartSlot {
  chart: ChartSettings;
  instances: IndicatorInstance[];
}

export interface WorkspaceState {
  grid: Grid;
  /** The chart the toolbar, panels, hotkeys and replay act on (its place in the grid). */
  active: number;
  sync: SyncSettings;
  /** Every chart opened, by its place in the grid (null: never opened); hidden ones are kept.
   *  The active one's are copied from the chart and indicator stores as they change. */
  charts: (ChartSlot | null)[];
}

const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

export const isGrid = (v: unknown): v is Grid =>
  typeof v === 'string' && (GRIDS as readonly string[]).includes(v);

/** Saved sync settings, each missing one at its default. */
export function sanitizeSync(value: unknown): SyncSettings {
  const sync = isRecord(value) ? value : {};
  return Object.fromEntries(
    SYNC_KEYS.map((key) => [key, typeof sync[key] === 'boolean' ? sync[key] : DEFAULT_SYNC[key]]),
  ) as SyncSettings;
}

/** A saved chart's settings and indicators, well-formed. */
export function sanitizeSlot(chart: unknown, instances: unknown): ChartSlot {
  return { chart: sanitizeChart(chart), instances: sanitizeIndicators({ instances }).instances };
}

/** Keep only well-formed saved values; a grid whose charts are missing falls back to one chart. */
export function sanitizeWorkspace(persisted: unknown): WorkspaceState {
  const record = isRecord(persisted) ? persisted : {};
  const raw = Array.isArray(record['charts']) ? (record['charts'] as unknown[]) : [];
  const charts = Array.from({ length: MAX_CHARTS }, (_, i) => {
    const slot = raw[i];
    return isRecord(slot) ? sanitizeSlot(slot['chart'], slot['instances']) : null;
  });
  let grid = isGrid(record['grid']) ? record['grid'] : '1x1';
  const saved = record['active'];
  let active =
    typeof saved === 'number' && Number.isInteger(saved) && saved >= 0
      ? Math.min(saved, GRID_CHARTS[grid] - 1)
      : 0;
  // Every shown chart but the active one (the chart store's) must have been saved.
  if (charts.slice(0, GRID_CHARTS[grid]).some((chart, i) => chart === null && i !== active)) {
    grid = '1x1';
    active = 0;
  }
  return { grid, active, sync: sanitizeSync(record['sync']), charts };
}

export const useWorkspaceStore = create<WorkspaceState>()(
  persist((): WorkspaceState => sanitizeWorkspace(null), {
    name: 'chartlab.workspace',
    version: 1,
    storage: chartStorage({ first: false }),
    merge: (persisted, current) => ({ ...current, ...sanitizeWorkspace(persisted) }),
  }),
);

/** How many charts the grid shows. */
export const shownCharts = (state: Pick<WorkspaceState, 'grid'>): number => GRID_CHARTS[state.grid];

/** The chart at `slot` as it is now (the active one from the chart and indicator stores). */
export function chartAt(slot: number): ChartSlot | null {
  const { active, charts } = useWorkspaceStore.getState();
  return slot === active
    ? {
        chart: chartSettings(useChartStore.getState()),
        instances: useIndicatorStore.getState().instances,
      }
    : (charts[slot] ?? null);
}

/** A setting of the chart at `slot` (the chart store's for the active chart). A null of another
 *  chart is its own (no background of its own, ER5), not the active chart's. */
export function useChartSetting<K extends keyof ChartSettings>(
  slot: number,
  key: K,
): ChartSettings[K] {
  const own = useWorkspaceStore((s) =>
    s.active === slot ? undefined : s.charts[slot]?.chart[key],
  );
  const current = useChartStore((s): ChartSettings[K] => s[key]);
  return own === undefined ? current : own;
}

/** The indicators of the chart at `slot` (the indicator store's for the active chart). */
export function useChartInstances(slot: number): IndicatorInstance[] {
  const own = useWorkspaceStore((s) => (s.active === slot ? undefined : s.charts[slot]?.instances));
  const current = useIndicatorStore((s) => s.instances);
  return own ?? current;
}

/** Set while another chart's settings are put in the stores: nothing to copy or sync then. */
let loading = false;
/** Another chart or a stored layout is being put in the stores: no symbol was picked. */
export const chartIsLoading = (): boolean => loading;

/** Put a chart's settings and indicators in the chart and indicator stores (not an undo step). */
export function loadChart(slot: ChartSlot): void {
  loading = true;
  try {
    withoutRecording(() => {
      useUiStore.getState().forgetIndicator();
      useChartStore.setState({ ...slot.chart, range: null, rangeRequest: null });
      // Past every chart's uids: a new indicator's uid is unique across the charts.
      const uids = useWorkspaceStore
        .getState()
        .charts.flatMap((chart) => chart?.instances ?? [])
        .concat(slot.instances)
        .map((i) => uidSeq(i.uid));
      useIndicatorStore.setState((s) => ({
        instances: slot.instances,
        seq: Math.max(s.seq, ...uids),
      }));
    });
  } finally {
    loading = false;
  }
}

/** A bar replay runs on the active chart over all of them: the grid and the active chart wait. */
const replaying = () => useReplayStore.getState().mode !== 'off';

/** Make the chart at `slot` the active one (a click or focus in it, Alt+1 to Alt+4). */
export function activateChart(slot: number): void {
  const state = useWorkspaceStore.getState();
  const target = state.charts[slot];
  if (slot === state.active || slot >= shownCharts(state) || !target || replaying()) return;
  const charts = [...state.charts];
  charts[state.active] = chartAt(state.active);
  useWorkspaceStore.setState({ active: slot, charts });
  loadChart(target);
  switchHistory(state.active, slot);
}

/** Show another grid. A chart shown for the first time opens as a new chart (Settings › Chart,
 *  DEF4): the active chart's symbol, the rest from the default chart (without one, the active
 *  chart's interval, type and source, no indicators); hidden charts are kept as they are. */
export function setGrid(grid: Grid): void {
  const state = useWorkspaceStore.getState();
  if (grid === state.grid || replaying()) return;
  const active = useChartStore.getState();
  const defaults = useSettingsStore.getState().chart;
  const shown = GRID_CHARTS[grid];
  const charts = [...state.charts];
  for (let i = 0; i < shown; i++) {
    if (charts[i] !== null) continue;
    const taken = charts
      .flatMap((c) => c?.instances ?? [])
      .concat(useIndicatorStore.getState().instances);
    charts[i] = newChart(defaults, active, state.sync.interval, taken);
  }
  // The active chart's next indicator gets a uid past the new charts' (unique across the charts).
  const uids = charts.flatMap((c) => c?.instances ?? []).map((i) => uidSeq(i.uid));
  withoutRecording(() => {
    useIndicatorStore.setState((s) => ({ seq: Math.max(s.seq, ...uids) }));
  });
  useWorkspaceStore.setState({ grid, charts });
  if (state.active >= shown) activateChart(0);
}

/** Patch a chart that is not the active one (the active one changes through the chart store). */
export function updateChart(slot: number, patch: Partial<ChartSettings>): void {
  useWorkspaceStore.setState((s) => {
    const current = s.charts[slot];
    if (!current || slot === s.active) return s;
    const charts = [...s.charts];
    charts[slot] = { ...current, chart: { ...current.chart, ...patch } };
    return { charts };
  });
}

/** The chart at `slot` gets its own background, or Settings' again with null (ER5). */
export function setChartBackdrop(slot: number, backdrop: Backdrop | null): void {
  if (useWorkspaceStore.getState().active === slot) useChartStore.setState({ backdrop });
  else updateChart(slot, { backdrop });
}

/** The other shown charts take the active one's symbol or interval. */
function spread(key: 'symbol' | 'interval'): void {
  const state = useWorkspaceStore.getState();
  const chart = useChartStore.getState();
  for (let i = 0; i < shownCharts(state); i++) {
    const other = state.charts[i];
    if (i === state.active || !other) continue;
    updateChart(
      i,
      key === 'symbol'
        ? { symbol: chart.symbol, compare: other.chart.compare.filter((c) => c !== chart.symbol) }
        : { interval: chart.interval },
    );
  }
}

/** Turn a sync on or off; symbol and interval are shared at once when turned on. */
export function setSync(key: SyncKey, on: boolean): void {
  useWorkspaceStore.setState((s) => ({ sync: { ...s.sync, [key]: on } }));
  if (on && (key === 'symbol' || key === 'interval')) spread(key);
}

/** Copy the active chart's settings into the workspace as they change, and share its symbol and
 *  interval while those syncs are on; returns the stop function. */
export function startWorkspaceSync(): () => void {
  const copy = () => {
    useWorkspaceStore.setState((s) => {
      const charts = [...s.charts];
      charts[s.active] = chartAt(s.active);
      return { charts };
    });
  };
  copy();
  const offChart = useChartStore.subscribe((s, prev) => {
    copy();
    if (loading) return;
    const { sync } = useWorkspaceStore.getState();
    if (sync.symbol && s.symbol !== prev.symbol) spread('symbol');
    if (sync.interval && s.interval !== prev.interval) spread('interval');
  });
  const offIndicators = useIndicatorStore.subscribe((s, prev) => {
    if (s.instances !== prev.instances) copy();
  });
  return () => {
    offChart();
    offIndicators();
  };
}
