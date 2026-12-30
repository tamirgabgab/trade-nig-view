import { create } from 'zustand';
import { persist } from 'zustand/middleware';

import { isInterval, type Interval } from '../api/bars.ts';
import {
  EQUITY_COMPARE_DEFAULTS,
  sanitizeEquityCompare,
  type EquityCompare,
} from '../api/equityCompare.ts';
import {
  DEFAULT_CHART_TYPE,
  isChartType,
  isLineSource,
  isScaleMode,
  type ChartType,
  type LineSource,
  type ScaleMode,
} from '../chart/chartTypes.ts';
import { MAX_PERIODS, type Period } from '../chart/barsByTime.ts';
import { RANGE_INTERVAL, type RangeId } from '../chart/visibleRange.ts';
import { replayedSymbol, useReplayStore } from './replayStore.ts';
import { PANEL_FIELDS, PANEL_PATHS, withEquity } from './equityFollow.ts';
import { BACKDROPS, type Backdrop } from './backdrops.ts';
import { useSettingsStore } from './settingsStore.ts';
import { chartStorage } from './windowRole.ts';

export const DEFAULT_SYMBOL = 'AAPL';
export const DEFAULT_INTERVAL: Interval = '1D';
const MAX_SYMBOL_LENGTH = 20;

/** A range button click, applied by the chart once bars of its interval have loaded. */
export interface RangeRequest {
  id: RangeId;
  /** Increments on every click, so clicking the same range again re-applies it. */
  seq: number;
}

export interface ChartState {
  /** Provider symbol, e.g. 'AAPL' or '^GSPC' (the universe's `symbol`, not `display`). */
  symbol: string;
  interval: Interval;
  chartType: ChartType;
  /** The bar field a Line or Area chart and its compared symbols draw. */
  lineSource: LineSource;
  scaleMode: ScaleMode;
  /** Price axis fits the visible bars (off after the user drags the axis). */
  autoScale: boolean;
  /** Dividend-adjusted history (ADJ). */
  adjusted: boolean;
  /** Extended trading hours (ETH) where they exist: US stocks and ETFs, 1m to 30m. */
  extended: boolean;
  /** The bid-ask spread pane (SPR): bars to the second of US stocks and ETFs. */
  spread: boolean;
  /** Symbols drawn as % lines over the chart (Compare), at most MAX_COMPARE. */
  compare: string[];
  addCompare: (symbol: string) => void;
  /** Compare the chart's symbol with these alone (WV3): it and those past MAX_COMPARE are left out. */
  setCompare: (symbols: readonly string[]) => void;
  removeCompare: (symbol: string) => void;
  /** Earlier periods of the symbol drawn over the chart (WV2), at most MAX_PERIODS. */
  periods: Period[];
  addPeriod: (period: Period) => void;
  removePeriod: (index: number) => void;
  /** The Equity compare panel's state (ES3a), saved with the chart; null until it is used. */
  equityCompare: EquityCompare | null;
  /** Change some of its fields (the rest from the defaults the first time); null clears it. */
  setEquityCompare: (changes: Partial<EquityCompare> | null) => void;
  /** This chart's own background, kept in the layout (ER5); null: Settings › Appearance's. */
  backdrop: Backdrop | null;
  /** Highlighted range button; cleared when the user picks another interval or symbol. */
  range: RangeId | null;
  rangeRequest: RangeRequest | null;
  setSymbol: (symbol: string) => void;
  setInterval: (interval: Interval) => void;
  setChartType: (chartType: ChartType) => void;
  setLineSource: (lineSource: LineSource) => void;
  /** Toggle `%` or `log`; they are mutually exclusive, toggling the active one returns to normal. */
  toggleScaleMode: (mode: Exclude<ScaleMode, 'normal'>) => void;
  setAutoScale: (autoScale: boolean) => void;
  setAdjusted: (adjusted: boolean) => void;
  setExtended: (extended: boolean) => void;
  setSpread: (spread: boolean) => void;
  /** Range button: switch to the range's interval and show that span. */
  selectRange: (id: RangeId) => void;
}

/** One chart's own settings, as remembered (each chart of the workspace has its own, G9). */
export type ChartSettings = Pick<
  ChartState,
  | 'symbol'
  | 'interval'
  | 'chartType'
  | 'lineSource'
  | 'scaleMode'
  | 'autoScale'
  | 'adjusted'
  | 'extended'
  | 'spread'
  | 'compare'
  | 'periods'
  | 'equityCompare'
  | 'backdrop'
>;

/** Symbols a chart compares with at most (the backend's MAX_COMPARE). */
export const MAX_COMPARE = 3;

/** At most MAX_COMPARE distinct, well-formed symbols. */
export function sanitizeCompare(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  const symbols = value.filter(
    (v): v is string => typeof v === 'string' && v.length > 0 && v.length <= MAX_SYMBOL_LENGTH,
  );
  return [...new Set(symbols)].slice(0, MAX_COMPARE);
}

const DAY = /^\d{4}-\d{2}-\d{2}$/;

/** At most MAX_PERIODS well-formed periods (the browser's, or a layout's). */
export function sanitizePeriods(value: unknown): Period[] {
  if (!Array.isArray(value)) return [];
  const isDay = (v: unknown): v is string => typeof v === 'string' && DAY.test(v);
  const isTime = (v: unknown): v is string | number => isDay(v) || Number.isInteger(v);
  return value
    .flatMap((v: unknown) => {
      const { start, end, over } = (v ?? {}) as Record<string, unknown>;
      return isTime(start) && isTime(over) && (end === null || isDay(end))
        ? [{ start, end, over }]
        : [];
    })
    .slice(0, MAX_PERIODS);
}

/** A chart's own background, or null (Settings' background) for anything else. */
export const backdropOf = (value: unknown): Backdrop | null =>
  BACKDROPS.find((b) => b === value) ?? null;

/** Keep only well-formed persisted values; anything else falls back to the defaults. */
export function sanitizePersisted(persisted: unknown): ChartSettings {
  const record =
    typeof persisted === 'object' && persisted !== null
      ? (persisted as Record<string, unknown>)
      : {};
  const symbol = record['symbol'];
  const interval = record['interval'];
  const chartType = record['chartType'];
  const scaleMode = record['scaleMode'];
  return {
    symbol:
      typeof symbol === 'string' && symbol.length > 0 && symbol.length <= MAX_SYMBOL_LENGTH
        ? symbol
        : DEFAULT_SYMBOL,
    interval: isInterval(interval) ? interval : DEFAULT_INTERVAL,
    chartType: isChartType(chartType) ? chartType : DEFAULT_CHART_TYPE,
    lineSource: isLineSource(record['lineSource']) ? record['lineSource'] : 'close',
    scaleMode: isScaleMode(scaleMode) ? scaleMode : 'normal',
    autoScale: record['autoScale'] !== false,
    adjusted: record['adjusted'] !== false,
    extended: record['extended'] === true,
    spread: record['spread'] === true,
    compare: sanitizeCompare(record['compare']),
    periods: sanitizePeriods(record['periods']),
    equityCompare: sanitizeEquityCompare(record['equityCompare']),
    backdrop: backdropOf(record['backdrop']),
  };
}

/** The settings of a chart state, without its range buttons' state. */
export function chartSettings(state: ChartSettings): ChartSettings {
  return {
    symbol: state.symbol,
    interval: state.interval,
    chartType: state.chartType,
    lineSource: state.lineSource,
    scaleMode: state.scaleMode,
    autoScale: state.autoScale,
    adjusted: state.adjusted,
    extended: state.extended,
    spread: state.spread,
    compare: state.compare,
    periods: state.periods,
    equityCompare: state.equityCompare,
    backdrop: state.backdrop,
  };
}

/**
 * The active chart's selection and display settings (the other charts' are in the workspace
 * store), remembered in localStorage between visits.
 * If storage is unavailable (private window, blocked site data) the app still works with defaults.
 */
/** A chart's first Equity compare panel: Settings › Equity's Compare and Sweep (DEF9); a chart
 *  that opened one, and a saved layout, keep their own. */
export const firstPanel = () =>
  withEquity(
    EQUITY_COMPARE_DEFAULTS,
    PANEL_PATHS,
    PANEL_FIELDS,
    useSettingsStore.getState().equity,
    new Date().getFullYear(),
  );

/** A bar replay locks its symbol's interval (R7), whoever asks: buttons, palette, undo. One of
 *  another symbol is over: the chart ends it as it comes to `symbol`. */
const replayLocks = (symbol: string) => replayedSymbol(useReplayStore.getState()) === symbol;

export const useChartStore = create<ChartState>()(
  persist(
    (set, get) => ({
      symbol: DEFAULT_SYMBOL,
      interval: DEFAULT_INTERVAL,
      chartType: DEFAULT_CHART_TYPE,
      lineSource: 'close',
      scaleMode: 'normal',
      autoScale: true,
      adjusted: true,
      extended: false,
      spread: false,
      compare: [],
      periods: [],
      equityCompare: null,
      backdrop: null,
      range: null,
      rangeRequest: null,
      addCompare: (symbol) => {
        set((s) =>
          s.compare.includes(symbol) || s.compare.length >= MAX_COMPARE || symbol === s.symbol
            ? s
            : // The lines start together on the % scale, as in TradingView (or at 100, LP7).
              {
                compare: [...s.compare, symbol],
                scaleMode: s.scaleMode === 'indexed' ? 'indexed' : 'percent',
              },
        );
      },
      setCompare: (symbols) => {
        set((s) => ({
          compare: symbols.filter((c) => c !== s.symbol).slice(0, MAX_COMPARE),
          scaleMode: s.scaleMode === 'indexed' ? 'indexed' : 'percent',
        }));
      },
      removeCompare: (symbol) => {
        set((s) => ({ compare: s.compare.filter((c) => c !== symbol) }));
      },
      addPeriod: (period) => {
        set((s) => (s.periods.length >= MAX_PERIODS ? s : { periods: [...s.periods, period] }));
      },
      removePeriod: (index) => {
        set((s) => ({ periods: s.periods.filter((_, i) => i !== index) }));
      },
      setEquityCompare: (changes) => {
        set((s) => ({
          equityCompare:
            changes === null ? null : { ...(s.equityCompare ?? firstPanel()), ...changes },
        }));
      },
      setSymbol: (symbol) => {
        set((s) =>
          s.symbol === symbol
            ? s
            : {
                symbol,
                range: null,
                rangeRequest: null,
                // A compared symbol opened as the chart is no longer compared with itself.
                compare: s.compare.filter((c) => c !== symbol),
              },
        );
      },
      setInterval: (interval) => {
        if (replayLocks(get().symbol)) return;
        set({ interval, range: null, rangeRequest: null });
      },
      setChartType: (chartType) => {
        set({ chartType });
      },
      setLineSource: (lineSource) => {
        set({ lineSource });
      },
      toggleScaleMode: (mode) => {
        set((s) => ({ scaleMode: s.scaleMode === mode ? 'normal' : mode }));
      },
      setAutoScale: (autoScale) => {
        set({ autoScale });
      },
      setAdjusted: (adjusted) => {
        set({ adjusted });
      },
      setExtended: (extended) => {
        set({ extended });
      },
      setSpread: (spread) => {
        set({ spread });
      },
      selectRange: (id) => {
        if (replayLocks(get().symbol)) return;
        set((s) => ({
          interval: RANGE_INTERVAL[id],
          range: id,
          rangeRequest: { id, seq: (s.rangeRequest?.seq ?? 0) + 1 },
        }));
      },
    }),
    {
      name: 'chartlab.chart',
      version: 2,
      storage: chartStorage(),
      partialize: (state): ChartSettings => chartSettings(state),
      // Version 1 stored only symbol + interval; sanitizing fills the new fields with defaults.
      migrate: (persisted) => sanitizePersisted(persisted),
      merge: (persisted, current) => ({ ...current, ...sanitizePersisted(persisted) }),
    },
  ),
);
