import {
  deleteLayout,
  fetchLayout,
  saveLayout,
  type ChartLayout,
  type LayoutState,
  type SavedLayout,
} from '../api/layouts.ts';
import { ApiError } from '../api/client.ts';
import { useChartStore, type ChartSettings } from './chartStore.ts';
import { useHistoryStore } from './historyStore.ts';
import { useIndicatorStore } from './indicatorStore.ts';
import { pendingRange, useLayoutStore } from './layoutStore.ts';
import { onPhone } from './onPhone.ts';
import { useReplayStore } from './replayStore.ts';
import { useUiStore } from './uiStore.ts';
import {
  chartAt,
  loadChart,
  MAX_CHARTS,
  useWorkspaceStore,
  type ChartSlot,
} from './workspaceStore.ts';

/**
 * Layout persistence (R6): the open layout is saved to the backend a moment after every change
 * (and when the page closes); opening, renaming and copying layouts. A layout holds every chart of
 * the workspace (G9). Plain functions over the stores, like `indicatorActions`.
 */

export const SAVE_DELAY_MS = 1000;

type View = Pick<ChartLayout, 'stretches' | 'visibleRange'>;
type ViewCapture = () => View;
const NO_VIEW: View = { stretches: {}, visibleRange: null };
const captures = new Map<number, ViewCapture>();

/** Each shown chart registers how to read its pane sizes and visible range (null on unmount). */
export function registerViewCapture(slot: number, capture: ViewCapture | null): void {
  if (capture === null) captures.delete(slot);
  else captures.set(slot, capture);
}

const stretchers = new Map<number, (stretches: Record<string, number>) => void>();

/** Each shown chart registers how to size its indicators' panes (null on unmount). */
export function registerStretcher(
  slot: number,
  stretch: ((stretches: Record<string, number>) => void) | null,
): void {
  if (stretch === null) stretchers.delete(slot);
  else stretchers.set(slot, stretch);
}

/** The active chart's pane heights, by indicator uid (a template saves them, LP6). */
export const activeStretches = () =>
  view(useWorkspaceStore.getState().active, useChartStore.getState()).stretches;

/** Size these panes of the active chart, now or when they are created (a template applied). */
export function setActiveStretches(stretches: Record<string, number>): void {
  if (Object.keys(stretches).length > 0) {
    stretchers.get(useWorkspaceStore.getState().active)?.(stretches);
  }
}

/** A chart's view to save: one just opened (or hidden) keeps its own until its bars are in. */
function view(slot: number, chart: Pick<ChartSettings, 'symbol' | 'interval'>): View {
  const pending = useLayoutStore.getState().pending[slot];
  if (pending !== undefined) {
    return { stretches: pending.stretches, visibleRange: pendingRange(pending, chart) };
  }
  return captures.get(slot)?.() ?? NO_VIEW;
}

/** The charts opened in the workspace, in grid order (the active one from its stores). */
function openCharts(): ChartSlot[] {
  const charts: ChartSlot[] = [];
  for (let slot = 0; slot < MAX_CHARTS; slot++) {
    const chart = chartAt(slot);
    if (chart === null) break;
    charts.push(chart);
  }
  return charts;
}

/** The fields of a chart's settings a layout keeps (ETH and SPR stay with the browser). */
function saved(
  c: Omit<ChartSettings, 'extended' | 'spread'>,
): Omit<ChartLayout, 'indicators' | 'stretches' | 'visibleRange'> {
  return {
    symbol: c.symbol,
    interval: c.interval,
    chartType: c.chartType,
    lineSource: c.lineSource,
    scaleMode: c.scaleMode,
    autoScale: c.autoScale,
    adjusted: c.adjusted,
    compare: c.compare,
    periods: c.periods,
    equityCompare: c.equityCompare,
    backdrop: c.backdrop,
  };
}

/** The workspace as it is now, as a layout. */
export function currentLayout(): LayoutState {
  const { grid, active, sync } = useWorkspaceStore.getState();
  return {
    grid,
    active,
    sync,
    // A chart just opened shows its own view once its bars are in; until then that is the view.
    charts: openCharts().map((c, slot) => ({
      ...saved(c.chart),
      indicators: c.instances,
      ...view(slot, c.chart),
    })),
  };
}

/** What the user changes in a layout, as one string (the view moves by itself as bars load). */
function choices({ charts, ...workspace }: LayoutState): string {
  return JSON.stringify([
    workspace,
    charts.map((c) => ({ ...c, stretches: undefined, visibleRange: undefined })),
  ]);
}

/** `now`'s fields that differ from `was`, on top of `other`. */
function over<T extends object>(was: Partial<T> | undefined, now: Partial<T>, other: T): T {
  const changed = Object.entries(now).filter(
    ([key, value]) => JSON.stringify(value) !== JSON.stringify(was?.[key as keyof T]),
  );
  return { ...other, ...Object.fromEntries(changed) };
}

/** The layout another window saved (`theirs`), with what was chosen in this one since `was` on
 *  top, field by field. */
function merged(was: LayoutState, now: LayoutState, theirs: SavedLayout): SavedLayout {
  const { grid, active, sync } = now;
  const charts = theirs.charts.map((other, slot) => {
    const mine = now.charts[slot];
    if (mine === undefined) return other;
    const { stretches, visibleRange } = other;
    const chart = { ...over(was.charts[slot], mine, other), stretches };
    const shown = chart.symbol === other.symbol && chart.interval === other.interval;
    return { ...chart, visibleRange: shown ? visibleRange : null };
  });
  return {
    ...over<SavedLayout>(was, { grid, active, sync }, theirs),
    charts: [...charts, ...now.charts.slice(charts.length)],
  };
}

/** Show a saved layout: charts and indicators now, each chart's view once its bars are in. */
export function applyLayout(layout: SavedLayout): void {
  // Other charts: a replay of these ends.
  useReplayStore.getState().exit();
  const charts = Array.from({ length: MAX_CHARTS }, (_, slot): ChartSlot | null => {
    const chart = layout.charts[slot];
    if (chart === undefined) return null;
    // ETH and SPR are not in the file: a chart keeps this browser's.
    const kept = chartAt(slot)?.chart;
    return {
      chart: { ...saved(chart), extended: kept?.extended ?? false, spread: kept?.spread ?? false },
      instances: chart.indicators,
    };
  });
  const { grid, active, sync } = layout;
  useWorkspaceStore.setState({ grid, active, sync, charts });
  const shown = charts[active];
  if (shown) loadChart(shown);
  useLayoutStore.setState({
    name: layout.name,
    revision: layout.revision,
    status: 'saved',
    pending: Object.fromEntries(
      layout.charts.map((c, slot) => [
        slot,
        {
          symbol: c.symbol,
          interval: c.interval,
          visibleRange: c.visibleRange,
          stretches: c.stretches,
        },
      ]),
    ),
  });
  // Other charts: their history is not these ones'.
  useHistoryStore.getState().clear();
}

let inFlight: Promise<void> | null = null;
let again = false;
/** A save asked for while the page closes: every save until then survives the unload. */
let keepaliveWanted = false;
let timer: number | undefined;
/** The open layout was read from the backend: saving it cannot overwrite what is stored. */
let loaded = false;
/** This window opened on a page (a second screen's), not on its chart. */
let paged = false;
/** This window's chart wins over one saved meanwhile. Not in a `paged` one while its chart is not
 *  shown: another window goes on changing it, so only what was chosen here is saved, on top of the
 *  stored layout (FL1, ADR 0245). */
let own = false;
/** The layout as this window last read or saved it: what differs from it was chosen here. */
let asRead: LayoutState = currentLayout();

/** What is open now is as read, not chosen here (the start-up settings' chart). */
export function markRead(): void {
  asRead = currentLayout();
}

async function saveOnce(keepalive: boolean): Promise<void> {
  const { name, revision } = useLayoutStore.getState();
  useLayoutStore.setState({ status: 'saving' });
  try {
    let saved: SavedLayout;
    let layout = currentLayout();
    try {
      saved = await saveLayout(name, revision, layout, keepalive);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 409)) throw error;
      // Saved meanwhile in another window: this window's chart wins, on top of that revision, or
      // takes that layout, under what was chosen here.
      const latest = await fetchLayout(name);
      if (!own && latest !== null) applyLayout(merged(asRead, currentLayout(), latest));
      layout = currentLayout();
      saved = await saveLayout(name, latest?.revision ?? 0, layout, keepalive);
    }
    asRead = layout;
    own = !paged || useUiStore.getState().view === 'chart';
    if (useLayoutStore.getState().name === name) {
      useLayoutStore.setState({ revision: saved.revision, status: 'saved' });
    }
  } catch {
    useLayoutStore.setState({ status: 'error' });
  }
}

/** Save the open layout now (one save at a time; a change meanwhile saves again after it). */
export function saveNow(keepalive = false): Promise<void> {
  if (onPhone()) return Promise.resolve(); // the computer's layouts stay as it left them (PH1)
  window.clearTimeout(timer);
  keepaliveWanted ||= keepalive;
  const shown = own || useUiStore.getState().view === 'chart';
  if (!loaded || (!shown && choices(currentLayout()) === choices(asRead))) return Promise.resolve();
  if (inFlight !== null) {
    again = true;
    return inFlight;
  }
  // A function, so the type checker does not keep `false` from the reset across the await.
  const changedMeanwhile = () => again;
  inFlight = (async () => {
    let more = true;
    while (more) {
      again = false;
      await saveOnce(keepaliveWanted);
      more = changedMeanwhile();
    }
    inFlight = null;
    keepaliveWanted = false;
  })();
  return inFlight;
}

/** Save the open layout now and say so (Ctrl+S, the menu). */
export function saveLayoutNow(): void {
  if (onPhone()) {
    useUiStore.getState().showToast('Layouts are saved on the computer');
    return;
  }
  if (!loaded) {
    useUiStore.getState().showToast('The layout is not loaded yet; it saves once it is');
    return;
  }
  void saveNow().then(() => {
    const { status, name } = useLayoutStore.getState();
    const ui = useUiStore.getState();
    if (status === 'error') ui.showError('Could not save the layout');
    else ui.showToast(`Saved “${name}”`);
  });
}

/** Save a moment after the last change. */
export function scheduleSave(): void {
  if (!loaded) return;
  window.clearTimeout(timer);
  timer = window.setTimeout(() => {
    void saveNow();
  }, SAVE_DELAY_MS);
}

/** Open a saved layout (the current one is saved first). */
export async function openLayout(name: string): Promise<void> {
  await saveNow();
  const layout = await fetchLayout(name);
  if (layout === null) {
    useUiStore.getState().showToast(`The layout “${name}” no longer exists`);
    return;
  }
  applyLayout(layout);
  markRead();
}

/** Save the chart under a new name and make it the open layout; false if the name is taken. */
export async function saveAs(name: string, { replace }: { replace: boolean }): Promise<boolean> {
  // Pending saves of the old layout first, so its revision below is the last one.
  await saveNow();
  const old = useLayoutStore.getState();
  try {
    const saved = await saveLayout(name, 0, currentLayout());
    useLayoutStore.setState({ name, revision: saved.revision, status: 'saved' });
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) return false;
    throw error;
  }
  if (replace && old.revision > 0) await deleteLayout(old.name, old.revision);
  return true;
}

/** Load the open layout from the backend, then keep saving it; returns the stop function. */
export function startLayoutSync(retryMs = [2000, 5000, 10_000, 30_000]): () => void {
  const { name } = useLayoutStore.getState();
  useLayoutStore.setState({ status: 'loading' });
  loaded = false;
  let stopped = false;
  let retry: number | undefined;
  // Until the stored layout is read, nothing is saved (the backend may still be starting).
  // The chart starts from this browser's copy; a change made on it before the stored layout
  // arrives (a compared symbol removed right after a reload, say) wins over the stored one and is
  // saved on top of its revision, as after a save in another window.
  asRead = currentLayout();
  const load = (attempt: number) => {
    fetchLayout(name)
      .then((layout) => {
        if (stopped) return;
        const kept = layout !== null && choices(currentLayout()) !== choices(asRead);
        if (layout === null) useLayoutStore.setState({ revision: 0, status: 'saved' });
        else if (kept) useLayoutStore.setState({ revision: layout.revision, status: 'saved' });
        else applyLayout(layout);
        if (!kept) markRead();
        own = useUiStore.getState().view === 'chart';
        paged = !own;
        loaded = true;
        if (kept) scheduleSave();
      })
      .catch(() => {
        if (stopped) return;
        useLayoutStore.setState({ status: 'error' });
        retry = window.setTimeout(
          () => {
            load(attempt + 1);
          },
          retryMs[Math.min(attempt, retryMs.length - 1)],
        );
      });
  };
  load(0);
  const offChart = useChartStore.subscribe(scheduleSave);
  const offIndicators = useIndicatorStore.subscribe((s, prev) => {
    if (s.instances !== prev.instances) scheduleSave();
  });
  const offWorkspace = useWorkspaceStore.subscribe(scheduleSave);
  // A paged window's chart shown: what other windows saved meanwhile comes in.
  const offView = useUiStore.subscribe((s, prev) => {
    if (!paged || s.view === prev.view) return;
    if (s.view === 'chart') void saveNow();
    else own = false;
  });
  const onPageHide = () => {
    void saveNow(true);
  };
  window.addEventListener('pagehide', onPageHide);
  return () => {
    stopped = true;
    loaded = false;
    window.clearTimeout(retry);
    offChart();
    offIndicators();
    offWorkspace();
    offView();
    window.removeEventListener('pagehide', onPageHide);
    window.clearTimeout(timer);
  };
}
