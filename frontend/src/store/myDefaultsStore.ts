import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord } from '../api/client.ts';
import { isHigherInterval, type HigherInterval, type Params } from '../api/indicators.ts';
import type { RiskDefaults } from '../api/settings.ts';
import type { SetupDefaults } from '../api/setupHistory.ts';
import { sanitizeSetupDefaults } from '../components/setupHistoryView.ts';
import { sanitizeExitDefaults, type ExitDefaults } from '../components/exitRulesView.ts';
import { VAR_LEVEL_CHOICES } from './calcSettings.ts';
import {
  COLOR,
  isParamValue,
  OUTPUT_LINE_STYLES,
  stylesOf,
  type OutputStyle,
} from './indicatorStore.ts';
import { POINT_COUNT, type DrawingType, type LineStyle } from '../drawings/types.ts';

/** The user's own defaults, one entry a form (DEF0, ADR 0119); null = the app's default. */
export interface MyDefaults {
  risk: RiskDefaults | null;
  /** The Trade plan's History tab (DT1): its setup and costs. */
  setup_history: SetupDefaults | null;
  /** The Trade plan's exit form (DT3): its stop rule and numbers. */
  exits: ExitDefaults | null;
  /** The Trade plan's Account and Risk % (DEF6). */
  trade_plan: TradePlanDefaults | null;
  /** By indicator id (DEF10, ADR 0139): the params and styles that differ from the registry. */
  indicators: Record<string, IndicatorDefault>;
  /** By drawing tool (DEF10): its style, the rectangle's fill and the text's size. */
  drawings: Partial<Record<DrawingType, DrawingDefault>>;
}

/** The forms' entries (one value each; the indicators and drawings are maps of their own). */
export type MyForm = Exclude<keyof MyDefaults, 'indicators' | 'drawings'>;

/** An indicator's my default: copied into an indicator when it is added. */
export interface IndicatorDefault {
  params: Params;
  styles: Record<string, OutputStyle>;
  /** Its own interval (LP8); unset: the chart's. */
  interval?: HigherInterval;
}

/** A drawing tool's my default: copied into a drawing when it is drawn. */
export interface DrawingDefault {
  line_color: string;
  line_width: number;
  line_style: LineStyle;
  /** Rectangle only. */
  fill?: boolean;
  /** Text only. */
  font_size?: number;
}

export interface TradePlanDefaults {
  account: number;
  risk_pct: number;
}

/** The app's Account and Risk % of a new Trade plan. */
export const TRADE_PLAN_DEFAULTS: TradePlanDefaults = { account: 10_000, risk_pct: 1 };

export const NO_DEFAULTS: MyDefaults = {
  risk: null,
  setup_history: null,
  exits: null,
  trade_plan: null,
  indicators: {},
  drawings: {},
};

function sanitizeRisk(v: unknown): RiskDefaults | null {
  if (!isRecord(v)) return null;
  const { position, side, level } = v;
  if (typeof position !== 'number' || !(position > 0) || position > 1e12) return null;
  if (side !== 'long' && side !== 'short') return null;
  if (typeof level !== 'number' || !VAR_LEVEL_CHOICES.some((c) => c === level)) return null;
  return { position, side, level };
}

/** Only well-formed entries survive (from storage, the server or an imported file). */
export function sanitizeMyDefaults(v: unknown): MyDefaults {
  const r = isRecord(v) ? v : {};
  return {
    risk: sanitizeRisk(r['risk']),
    setup_history: sanitizeSetupDefaults(r['setup_history']),
    exits: sanitizeExitDefaults(r['exits']),
    trade_plan: sanitizeTradePlan(r['trade_plan']),
    indicators: sanitizeIndicators(r['indicators']),
    drawings: sanitizeDrawings(r['drawings']),
  };
}

function sanitizeIndicators(v: unknown): Record<string, IndicatorDefault> {
  if (!isRecord(v)) return {};
  return Object.fromEntries(
    Object.entries(v).flatMap(([id, d]) => {
      if (!isRecord(d)) return [];
      const params = isRecord(d['params'])
        ? Object.fromEntries(Object.entries(d['params']).filter(([, x]) => isParamValue(x)))
        : {};
      const interval = d['interval'];
      return [
        [
          id,
          {
            params: params as Params,
            styles: stylesOf(d['styles']),
            ...(isHigherInterval(interval) ? { interval } : {}),
          },
        ],
      ];
    }),
  );
}

/** One tool's default, or null when malformed. */
export function sanitizeDrawingDefault(d: unknown): DrawingDefault | null {
  if (!isRecord(d)) return null;
  const { line_color, line_width, line_style, fill, font_size } = d;
  if (typeof line_color !== 'string' || !COLOR.test(line_color)) return null;
  if (typeof line_width !== 'number' || !Number.isInteger(line_width)) return null;
  if (line_width < 1 || line_width > 4) return null;
  const style = OUTPUT_LINE_STYLES.find((l) => l === line_style);
  if (style === undefined) return null;
  const size =
    typeof font_size === 'number' && Number.isInteger(font_size) && font_size >= 8
      ? Math.min(font_size, 48)
      : undefined;
  return {
    line_color,
    line_width,
    line_style: style,
    ...(typeof fill === 'boolean' ? { fill } : {}),
    ...(size === undefined ? {} : { font_size: size }),
  };
}

function sanitizeDrawings(v: unknown): Partial<Record<DrawingType, DrawingDefault>> {
  if (!isRecord(v)) return {};
  const out: Partial<Record<DrawingType, DrawingDefault>> = {};
  for (const [type, d] of Object.entries(v)) {
    const tool = (Object.keys(POINT_COUNT) as DrawingType[]).find((t) => t === type);
    const clean = sanitizeDrawingDefault(d);
    if (tool === undefined || clean === null) continue;
    // The fill is the rectangle's and the size the text's: the document refuses them elsewhere.
    const { fill, font_size, ...style } = clean;
    out[tool] = {
      ...style,
      ...(tool === 'rectangle' && fill !== undefined ? { fill } : {}),
      ...(tool === 'text' && font_size !== undefined ? { font_size } : {}),
    };
  }
  return out;
}

function sanitizeTradePlan(v: unknown): TradePlanDefaults | null {
  if (!isRecord(v)) return null;
  const { account, risk_pct } = v;
  if (typeof account !== 'number' || !(account > 0) || account > 1e12) return null;
  if (typeof risk_pct !== 'number' || !(risk_pct > 0) || risk_pct > 100) return null;
  return { account, risk_pct };
}

interface MyDefaultsState extends MyDefaults {
  /** Save one form's values as my default, or forget them (null). */
  save: <K extends MyForm>(form: K, values: MyDefaults[K]) => void;
  /** Save an indicator's my default, or forget it (null) (DEF10). */
  saveIndicator: (id: string, mine: IndicatorDefault | null) => void;
  /** Save a drawing tool's my default, or forget it (null) (DEF10). */
  saveDrawing: (type: DrawingType, mine: DrawingDefault | null) => void;
}

const without = <T>(map: Record<string, T>, key: string): Record<string, T> =>
  Object.fromEntries(Object.entries(map).filter(([k]) => k !== key));

/** The local copy of my defaults; the settings document in `app.db` is their home
 *  (`settingsSync`). */
export const useMyDefaults = create<MyDefaultsState>()(
  persist(
    (set) => ({
      ...NO_DEFAULTS,
      save: (form, values) => {
        set({ [form]: values });
      },
      saveIndicator: (id, mine) => {
        set((s) => ({
          indicators: mine === null ? without(s.indicators, id) : { ...s.indicators, [id]: mine },
        }));
      },
      saveDrawing: (type, mine) => {
        set((s) => ({
          drawings: mine === null ? without(s.drawings, type) : { ...s.drawings, [type]: mine },
        }));
      },
    }),
    {
      name: 'chartlab.myDefaults',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s): MyDefaults => sanitizeMyDefaults(s),
      merge: (persisted, current) => ({ ...current, ...sanitizeMyDefaults(persisted) }),
    },
  ),
);
