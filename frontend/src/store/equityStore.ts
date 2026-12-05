import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord, type Schemas } from '../api/client.ts';

export type EquityKind = 'espp' | 'rsu';

type EsppIn = Schemas['EsppPlanIn'];
export type EsppLeftover = EsppIn['leftover'];
export type EsppTrack = EsppIn['track'];
export type EsppPeriodStart = EsppIn['period_start'];
export type EquitySale = EsppIn['sale'];
type RsuIn = Schemas['RsuPlanIn'];
export type RsuGrantIn = RsuIn['grant_in'];
export type RsuVestEvery = RsuIn['vest_every'];

export const LEFTOVERS: readonly EsppLeftover[] = ['carry', 'fraction', 'refund'];
export const TRACKS: readonly EsppTrack[] = ['102', '3i'];
export const PERIOD_STARTS: readonly EsppPeriodStart[] = ['purchase', 'offering'];
export const SALES: readonly EquitySale[] = ['quick', 'capital', 'hold', 'keep'];
export const GRANTS_IN: readonly RsuGrantIn[] = ['value', 'shares'];
export const VEST_EVERY: readonly RsuVestEvery[] = [1, 3, 12];
/** The sale rules' names, the default first. */
export const SALE_NAMES: readonly (readonly [EquitySale, string])[] = [
  ['capital', 'At the end of the 24 months'],
  ['quick', 'On the purchase day'],
  ['hold', 'After a number of years'],
  ['keep', 'Kept (valued today)'],
];

/** The ESPP's terms and how its lots are sold (ES3, ADR 0113). */
export interface EsppSettings {
  /** The first offering's start: its year and month (the 1st). */
  startYear: number;
  startMonth: number;
  /** % of the gross salary put aside each month. */
  contributionPct: number;
  discountPct: number;
  /** An offering's length; offerings run back to back. */
  offeringMonths: number;
  /** The $25,000 a year of section 423 (dollar stocks). */
  limit: boolean;
  leftover: EsppLeftover;
  track: EsppTrack;
  /** Where a lot's 24 months start. */
  periodStart: EsppPeriodStart;
  sale: EquitySale;
  /** The years a lot is held under the "hold" rule. */
  holdYears: number;
}

/** The RSU's terms and how its lots are sold (ES4, ADR 0114). */
export interface RsuSettings {
  /** The first grant: its year and month (the 1st); the same grant every year after it. */
  startYear: number;
  startMonth: number;
  /** Shares, or a value in the stock's currency turned into shares at the grant's value. */
  grant: number;
  grantIn: RsuGrantIn;
  /** How many grants, a year apart. */
  grants: number;
  vestYears: number;
  /** The tranches before the cliff vest on it. */
  cliffMonths: number;
  /** Months between tranches. */
  vestEvery: RsuVestEvery;
  sale: EquitySale;
  holdYears: number;
}

export interface EquityData {
  /** The employer's ESPP and RSU stocks (a symbol id), or null: one each, maybe the same. */
  espp: string | null;
  rsu: string | null;
  /** The gross monthly salary, taken as the taxable income (no pension, ES1), ₪. */
  salary: number;
  /** Its yearly growth, %. */
  growthPct: number;
  /** Credit points. */
  points: number;
  esppPlan: EsppSettings;
  rsuPlan: RsuSettings;
  /** National Insurance and health on the work-income part. */
  insurance: boolean;
  /** The index the same shekels are compared with. */
  indexSymbol: string;
}

interface EquityState extends EquityData {
  setStock: (kind: EquityKind, symbol: string | null) => void;
  update: (
    changes: Partial<Pick<EquityData, 'salary' | 'growthPct' | 'points' | 'insurance'>>,
  ) => void;
  updateEspp: (changes: Partial<EsppSettings>) => void;
  updateRsu: (changes: Partial<RsuSettings>) => void;
  setIndex: (symbol: string) => void;
}

/** The fields' bounds: a month's salary ₪, its growth %, credit points. */
export const SALARY_MAX = 10_000_000;
export const GROWTH_MIN = -50;
export const GROWTH_MAX = 100;
export const POINTS_MAX = 20;
/** The ESPP fields' bounds (the endpoint's). */
export const START_YEAR_MIN = 2000;
export const CONTRIBUTION_MAX = 50;
export const DISCOUNT_MAX = 50;
export const OFFERING_MAX = 27;
export const HOLD_MAX = 20;
/** The RSU fields' bounds (the endpoint's). */
export const GRANT_MAX = 1e9;
export const GRANTS_MAX = 20;
export const VEST_YEARS_MAX = 10;
export const CLIFF_MAX = 24;

export const ESPP_DEFAULTS: EsppSettings = {
  // 1 January five years ago (the user's answer, 2026-12-05).
  startYear: new Date().getFullYear() - 5,
  startMonth: 1,
  contributionPct: 15,
  discountPct: 15,
  offeringMonths: 6,
  limit: true,
  leftover: 'carry',
  track: '102',
  periodStart: 'purchase',
  sale: 'capital',
  holdYears: 3,
};

export const RSU_DEFAULTS: RsuSettings = {
  startYear: new Date().getFullYear() - 5,
  startMonth: 1,
  grant: 10_000,
  grantIn: 'value',
  grants: 5,
  // Four years, a 12-month cliff, then quarterly (the user's answer, 2026-12-05).
  vestYears: 4,
  cliffMonths: 12,
  vestEvery: 3,
  sale: 'capital',
  holdYears: 3,
};

export const EQUITY_DEFAULTS: EquityData = {
  espp: null,
  rsu: null,
  salary: 0,
  growthPct: 0,
  points: 2.25,
  esppPlan: ESPP_DEFAULTS,
  rsuPlan: RSU_DEFAULTS,
  insurance: true,
  indexSymbol: 'SPY',
};

/** What a stored value holds where it is of the right kind, the defaults elsewhere. */
export function readEquity(persisted: unknown): EquityData {
  const from = isRecord(persisted) ? persisted : {};
  const plan = isRecord(from['esppPlan']) ? from['esppPlan'] : {};
  const rsu = isRecord(from['rsuPlan']) ? from['rsuPlan'] : {};
  const stock = (value: unknown) => (typeof value === 'string' && value !== '' ? value : null);
  // The fields' own bounds (PlannerEquity), so a stored value never asks what a field refuses.
  const number = (value: unknown, fallback: number, min: number, max: number) =>
    typeof value === 'number' && value >= min && value <= max ? value : fallback;
  const whole = (value: unknown, fallback: number, min: number, max: number) =>
    Number.isInteger(value) ? number(value, fallback, min, max) : fallback;
  const flag = (value: unknown, fallback: boolean) =>
    typeof value === 'boolean' ? value : fallback;
  const one = <T extends string | number>(value: unknown, options: readonly T[], fallback: T): T =>
    options.find((option) => option === value) ?? fallback;
  const d = ESPP_DEFAULTS;
  const r = RSU_DEFAULTS;
  return {
    espp: stock(from['espp']),
    rsu: stock(from['rsu']),
    salary: number(from['salary'], EQUITY_DEFAULTS.salary, 0, SALARY_MAX),
    growthPct: number(from['growthPct'], EQUITY_DEFAULTS.growthPct, GROWTH_MIN, GROWTH_MAX),
    points: number(from['points'], EQUITY_DEFAULTS.points, 0, POINTS_MAX),
    esppPlan: {
      startYear: whole(plan['startYear'], d.startYear, START_YEAR_MIN, 2100),
      startMonth: whole(plan['startMonth'], d.startMonth, 1, 12),
      contributionPct: number(plan['contributionPct'], d.contributionPct, 0, CONTRIBUTION_MAX),
      discountPct: number(plan['discountPct'], d.discountPct, 0, DISCOUNT_MAX),
      offeringMonths: whole(plan['offeringMonths'], d.offeringMonths, 1, OFFERING_MAX),
      limit: flag(plan['limit'], d.limit),
      leftover: one(plan['leftover'], LEFTOVERS, d.leftover),
      track: one(plan['track'], TRACKS, d.track),
      periodStart: one(plan['periodStart'], PERIOD_STARTS, d.periodStart),
      sale: one(plan['sale'], SALES, d.sale),
      holdYears: whole(plan['holdYears'], d.holdYears, 1, HOLD_MAX),
    },
    rsuPlan: {
      startYear: whole(rsu['startYear'], r.startYear, START_YEAR_MIN, 2100),
      startMonth: whole(rsu['startMonth'], r.startMonth, 1, 12),
      grant: number(rsu['grant'], r.grant, Number.MIN_VALUE, GRANT_MAX),
      grantIn: one(rsu['grantIn'], GRANTS_IN, r.grantIn),
      grants: whole(rsu['grants'], r.grants, 1, GRANTS_MAX),
      vestYears: whole(rsu['vestYears'], r.vestYears, 1, VEST_YEARS_MAX),
      cliffMonths: whole(rsu['cliffMonths'], r.cliffMonths, 0, CLIFF_MAX),
      vestEvery: one(rsu['vestEvery'], VEST_EVERY, r.vestEvery),
      sale: one(rsu['sale'], SALES, r.sale),
      holdYears: whole(rsu['holdYears'], r.holdYears, 1, HOLD_MAX),
    },
    insurance: flag(from['insurance'], EQUITY_DEFAULTS.insurance),
    indexSymbol: stock(from['indexSymbol']) ?? EQUITY_DEFAULTS.indexSymbol,
  };
}

/**
 * The employer's stocks and the salary (ES2, ADR 0107): the Planner's Equity tab sets them, the
 * chart and the watchlist mark the stocks. Kept in the browser until Phase DEF moves it to app.db.
 */
export const useEquityStore = create<EquityState>()(
  persist(
    (set) => ({
      ...EQUITY_DEFAULTS,
      setStock: (kind, symbol) => {
        set(kind === 'espp' ? { espp: symbol } : { rsu: symbol });
      },
      update: (changes) => {
        set(changes);
      },
      updateEspp: (changes) => {
        set((state) => ({ esppPlan: { ...state.esppPlan, ...changes } }));
      },
      updateRsu: (changes) => {
        set((state) => ({ rsuPlan: { ...state.rsuPlan, ...changes } }));
      },
      setIndex: (symbol) => {
        set({ indexSymbol: symbol });
      },
    }),
    {
      name: 'chartlab.equity',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      merge: (persisted, current) => ({ ...current, ...readEquity(persisted) }),
    },
  ),
);

/** The badge of `symbol`: "ESPP", "RSU", "ESPP·RSU", or null when it is neither. */
export function equityLabel(symbol: string, { espp, rsu }: Pick<EquityData, 'espp' | 'rsu'>) {
  const kinds = [espp === symbol && 'ESPP', rsu === symbol && 'RSU'].filter(Boolean);
  return kinds.length === 0 ? null : kinds.join('·');
}

/** The year's taxable salary: the monthly one grown from `from` (this year) to `year`. */
export const yearSalary = (data: EquityData, year: number, from: number) =>
  data.salary * 12 * (1 + data.growthPct / 100) ** (year - from);
