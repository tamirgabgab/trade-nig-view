import {
  isChartType,
  isLineSource,
  isScaleMode,
  type ChartType,
  type LineSource,
  type ScaleMode,
} from '../chart/chartTypes.ts';
import {
  withInterval,
  sanitizePersisted as sanitizeIndicators,
  stylesDoc,
  stylesOf,
  type IndicatorInstance,
} from '../store/indicatorStore.ts';
import { backdropOf, sanitizeCompare, sanitizePeriods } from '../store/chartStore.ts';
import type { Period } from '../chart/barsByTime.ts';
import type { SavedRange } from '../chart/visibleRange.ts';
import type { Backdrop } from '../store/settingsStore.ts';
import {
  GRID_CHARTS,
  isGrid,
  MAX_CHARTS,
  sanitizeSync,
  type Grid,
  type SyncSettings,
} from '../store/workspaceStore.ts';
import { isInterval, type Interval } from './bars.ts';
import { apiDelete, apiGet, apiPut, ApiError, isRecord } from './client.ts';
import { sanitizeEquityCompare, type EquityCompare } from './equityCompare.ts';

/** One chart of a layout: everything that makes it look the way it does (ARCHITECTURE §5.3). */
export interface ChartLayout {
  symbol: string;
  interval: Interval;
  chartType: ChartType;
  lineSource: LineSource;
  scaleMode: ScaleMode;
  autoScale: boolean;
  adjusted: boolean;
  indicators: IndicatorInstance[];
  /** Height factor of each own-pane indicator's pane, by instance uid. */
  stretches: Record<string, number>;
  /** The visible bars, and the room right of the newest one. */
  visibleRange: SavedRange | null;
  /** Symbols drawn as % lines over the chart. */
  compare: string[];
  /** Earlier periods of the symbol over the chart (WV2). */
  periods: Period[];
  /** The Equity compare panel (ES3a); null: not used. */
  equityCompare: EquityCompare | null;
  /** This chart's own background (ER5); null: Settings' background. */
  backdrop: Backdrop | null;
}

/** A layout (schema v2, G9): its charts (the hidden ones too), how they are shown, which is
 *  active and what they share. */
export interface LayoutState {
  grid: Grid;
  active: number;
  sync: SyncSettings;
  charts: ChartLayout[];
}

export interface SavedLayout extends LayoutState {
  name: string;
  revision: number;
}

export interface LayoutSummary {
  name: string;
  revision: number;
  updatedAt: string;
  /** The active chart's. */
  symbol: string;
  interval: string;
  grid: Grid;
}

const path = (name: string) => `/layouts/${encodeURIComponent(name)}`;
const text = (v: unknown) => (typeof v === 'string' ? v : '');
const time = (v: unknown) => (typeof v === 'string' || typeof v === 'number' ? v : null);

/** The PUT body (snake_case, the backend's LayoutUpdate). */
function layoutBody(revision: number, state: LayoutState): Record<string, unknown> {
  return {
    revision,
    grid: state.grid,
    active: state.active,
    sync: state.sync,
    charts: state.charts.map(chartBody),
  };
}

function chartBody(state: ChartLayout): Record<string, unknown> {
  return {
    symbol: state.symbol,
    interval: state.interval,
    chart_type: state.chartType,
    line_source: state.lineSource,
    scale_mode: state.scaleMode,
    auto_scale: state.autoScale,
    adjusted: state.adjusted,
    compare: state.compare,
    periods: state.periods,
    equity_compare: state.equityCompare,
    backdrop: state.backdrop,
    indicators: state.indicators.map((i) => ({
      uid: i.uid,
      id: i.id,
      params: i.params,
      styles: stylesDoc(i.styles),
      visible: i.visible,
      pane_stretch: state.stretches[i.uid] ?? null,
      ...withInterval(i.interval),
    })),
    visible_range: state.visibleRange,
  };
}

/** A stored layout; malformed parts fall back to defaults instead of failing the load. */
function parseLayout(body: unknown): SavedLayout {
  const raw = isRecord(body) && Array.isArray(body['charts']) ? (body['charts'] as unknown[]) : [];
  const charts = raw
    .slice(0, MAX_CHARTS)
    .flatMap((c) => (isRecord(c) && typeof c['symbol'] === 'string' ? [parseChart(c)] : []));
  if (!isRecord(body) || typeof body['name'] !== 'string' || charts.length === 0) {
    throw new Error('Unexpected layout response');
  }
  const grid =
    isGrid(body['grid']) && GRID_CHARTS[body['grid']] <= charts.length ? body['grid'] : '1x1';
  const active = Number(body['active']);
  return {
    name: body['name'],
    revision: typeof body['revision'] === 'number' ? body['revision'] : 0,
    grid,
    active: Number.isInteger(active) && active >= 0 && active < GRID_CHARTS[grid] ? active : 0,
    sync: sanitizeSync(body['sync']),
    charts,
  };
}

function parseChart(body: Record<string, unknown>): ChartLayout {
  const raw = Array.isArray(body['indicators']) ? (body['indicators'] as unknown[]) : [];
  const stretches: Record<string, number> = {};
  const instances = raw.flatMap((item) => {
    if (!isRecord(item)) return [];
    const styles = isRecord(item['styles']) ? item['styles'] : {};
    const stretch = item['pane_stretch'];
    if (typeof item['uid'] === 'string' && typeof stretch === 'number') {
      stretches[item['uid']] = stretch;
    }
    return [
      {
        ...item,
        styles: stylesOf(styles),
      },
    ];
  });
  const range = body['visible_range'];
  const from = isRecord(range) ? time(range['from']) : null;
  const to = isRecord(range) ? time(range['to']) : null;
  const ahead = isRecord(range) && typeof range['ahead'] === 'number' ? range['ahead'] : null;
  const { interval, chart_type: chartType, scale_mode: scaleMode } = body;
  return {
    symbol: text(body['symbol']),
    interval: isInterval(interval) ? interval : '1D',
    chartType: isChartType(chartType) ? chartType : 'candles',
    lineSource: isLineSource(body['line_source']) ? body['line_source'] : 'close',
    scaleMode: isScaleMode(scaleMode) ? scaleMode : 'normal',
    autoScale: body['auto_scale'] !== false,
    adjusted: body['adjusted'] !== false,
    indicators: sanitizeIndicators({ instances }).instances,
    stretches,
    visibleRange: from === null || to === null ? null : { from, to, ahead },
    compare: sanitizeCompare(body['compare']),
    periods: sanitizePeriods(body['periods']),
    equityCompare: sanitizeEquityCompare(body['equity_compare']),
    backdrop: backdropOf(body['backdrop']),
  };
}

function parseSummaries(body: unknown): LayoutSummary[] {
  if (!isRecord(body) || !Array.isArray(body['layouts'])) throw new Error('Unexpected layouts');
  return (body['layouts'] as unknown[]).flatMap((l) =>
    isRecord(l) && typeof l['name'] === 'string'
      ? [
          {
            name: l['name'],
            revision: Number(l['revision']),
            updatedAt: text(l['updated_at']),
            symbol: text(l['symbol']),
            interval: text(l['interval']),
            grid: isGrid(l['grid']) ? l['grid'] : '1x1',
          },
        ]
      : [],
  );
}

export function fetchLayouts(signal?: AbortSignal): Promise<LayoutSummary[]> {
  return apiGet('/layouts', parseSummaries, signal ? { signal } : {});
}

/** The layout, or null when there is none of that name. */
export async function fetchLayout(name: string): Promise<SavedLayout | null> {
  try {
    return await apiGet(path(name), parseLayout);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

/** Save on top of `revision` (0 = a new layout); `keepalive` survives the page closing. */
export function saveLayout(
  name: string,
  revision: number,
  state: LayoutState,
  keepalive = false,
): Promise<SavedLayout> {
  return apiPut(
    path(name),
    layoutBody(revision, state),
    parseLayout,
    keepalive ? { keepalive } : {},
  );
}

export function deleteLayout(name: string, revision: number): Promise<void> {
  return apiDelete(path(name), revision);
}
