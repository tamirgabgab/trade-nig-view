import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isRecord, type Schemas } from '../api/client.ts';
import { PLAN_FIELDS, PLAN_PATHS, equityAtDefault, withEquity } from './equityFollow.ts';
import {
  EQUITY_CHOICES,
  EQUITY_RANGES,
  EQUITY_SETTINGS_DEFAULTS,
  type EquitySettings,
} from './equitySettings.ts';
import { fxNow, readFxChoice, type FxChoice } from './fxChoice.ts';
import { readFollowing, stillFollowing } from './plannerFollow.ts';
import { useSettingsStore } from './settingsStore.ts';
import { takeNewest } from './newestPlan.ts';

export type EquityKind = 'espp' | 'rsu';

type EsppIn = Schemas['EsppPlanIn'];
export type EsppLeftover = EsppIn['leftover'];
export type EsppTrack = EsppIn['track'];
export type EsppPeriodStart = EsppIn['period_start'];
export type EquitySale = EsppIn['sale'];
export type EquityLinkage = Schemas['EquityPlanRequest']['linkage'];
type RsuIn = Schemas['RsuPlanIn'];
type WorldsIn = Schemas['EquityWorldsRequest'];
export type WorldsMode = NonNullable<WorldsIn['mode']>;
export type WorldsMethod = NonNullable<WorldsIn['method']>;
export type RsuGrantIn = RsuIn['grant_in'];
type RsuVestEvery = RsuIn['vest_every'];

// Settings › Equity's options are the one copy (DEF9).
const LINKAGES = EQUITY_CHOICES['linkage'] as readonly EquityLinkage[];
const LEFTOVERS = EQUITY_CHOICES['espp.leftover'] as readonly EsppLeftover[];
export const TRACKS = EQUITY_CHOICES['espp.track'] as readonly EsppTrack[];
const PERIOD_STARTS = EQUITY_CHOICES['espp.period_start'] as readonly EsppPeriodStart[];
const SALES = EQUITY_CHOICES['espp.sale'] as readonly EquitySale[];
const GRANTS_IN = EQUITY_CHOICES['rsu.grant_in'] as readonly RsuGrantIn[];
export const VEST_EVERY = EQUITY_CHOICES['rsu.vest_every'] as readonly RsuVestEvery[];
/** The sale rules' names, the default first. */
export const SALE_NAMES: readonly (readonly [EquitySale, string])[] = [
  ['capital', 'At the end of the 24 months'],
  ['quick', 'On the purchase day'],
  ['hold', 'After a number of years'],
  ['keep', 'Kept (valued today)'],
];

/** The ESPP's terms and how its lots are sold (ES3, ADR 0113). */
interface EsppSettings {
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
interface RsuSettings {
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

/** The Worlds view's settings (ES5, ADR 0116). */
interface WorldsSettings {
  /** Every start of history, or simulated worlds. */
  mode: WorldsMode;
  method: WorldsMethod;
  runs: number;
  seed: number;
  blockMonths: number;
  /** The years from the plans' start. */
  years: number;
  /** The model's stock: its own volatility and the index's mean, or the two typed below. */
  estimate: boolean;
  meanPct: number;
  sdPct: number;
  /** Other savings today, ₪: they grow with the index. */
  savings: number;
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
  /** What a lot's cost is linked to until its sale (ES7). */
  linkage: EquityLinkage;
  /** The index the same shekels are compared with. */
  indexSymbol: string;
  worlds: WorldsSettings;
  /** The dollar rate's source (DEF5): see `FxChoice`. */
  fxSource: FxChoice;
}

interface EquityState extends EquityData {
  /** The fields that still follow Settings › Equity (DEF9, `equityFollow.ts`). */
  follows: string[];
  setStock: (kind: EquityKind, symbol: string | null) => void;
  update: (
    changes: Partial<Pick<EquityData, 'salary' | 'growthPct' | 'points' | 'insurance' | 'linkage'>>,
  ) => void;
  updateEspp: (changes: Partial<EsppSettings>) => void;
  updateRsu: (changes: Partial<RsuSettings>) => void;
  setIndex: (symbol: string) => void;
  updateWorlds: (changes: Partial<WorldsSettings>) => void;
  /** Reset inputs: every field back on Settings' values; the stocks stay (DEF9). */
  reset: () => void;
  /** A group of fields follows Settings again (the default buttons). */
  refollow: (paths: readonly string[]) => void;
}

const max = (path: string) => EQUITY_RANGES[path]?.[1] ?? 0;
const min = (path: string) => EQUITY_RANGES[path]?.[0] ?? 0;
/** The fields' bounds: a month's salary ₪ (the endpoint's, DEF9), its growth %, credit points. */
export const SALARY_MAX = 1_000_000;
export const GROWTH_MIN = min('growth_pct');
export const GROWTH_MAX = max('growth_pct');
export const POINTS_MAX = max('points');
/** The ESPP fields' bounds (the endpoint's). */
export const START_YEAR_MIN = 2000;
export const CONTRIBUTION_MAX = max('espp.contribution_pct');
export const DISCOUNT_MAX = max('espp.discount_pct');
export const OFFERING_MAX = max('espp.offering_months');
export const HOLD_MAX = max('espp.hold_years');
/** The RSU fields' bounds (the endpoint's). */
export const GRANT_MAX = max('rsu.grant');
export const GRANTS_MAX = max('rsu.grants');
export const VEST_YEARS_MAX = max('rsu.vest_years');
export const CLIFF_MAX = max('rsu.cliff_months');
/** The Worlds fields' bounds (the endpoint's). */
export const RUNS_MIN = min('worlds.runs');
export const RUNS_MAX = max('worlds.runs');
export const BLOCK_MAX = max('worlds.block_months');
export const YEARS_MAX = max('worlds.years');
export const MEAN_MIN = min('worlds.mean_pct');
export const MEAN_MAX = max('worlds.mean_pct');
export const SD_MAX = max('worlds.sd_pct');
export const SAVINGS_MAX = 1e10;
const MODES = EQUITY_CHOICES['worlds.mode'] as readonly WorldsMode[];
const METHODS = EQUITY_CHOICES['worlds.method'] as readonly WorldsMethod[];

const thisYear = () => new Date().getFullYear();
const START: readonly string[] = ['start_years_back', 'start_month'];

/** A new plan: Settings › Equity's values (the app's: `EQUITY_SETTINGS_DEFAULTS`), in the
 *  form's units; no stocks, no salary, no savings. */
export function newPlan(s: EquitySettings, year = thisYear()): EquityData {
  return withEquity(BLANK, PLAN_PATHS, PLAN_FIELDS, s, year);
}

const BLANK: EquityData = {
  espp: null,
  rsu: null,
  salary: 0,
  growthPct: 0,
  points: 0,
  esppPlan: {
    startYear: 0,
    startMonth: 1,
    contributionPct: 0,
    discountPct: 0,
    offeringMonths: 1,
    limit: true,
    leftover: 'carry',
    track: '102',
    periodStart: 'purchase',
    sale: 'capital',
    holdYears: 1,
  },
  rsuPlan: {
    startYear: 0,
    startMonth: 1,
    grant: 1,
    grantIn: 'value',
    grants: 1,
    vestYears: 1,
    cliffMonths: 0,
    vestEvery: 3,
    sale: 'capital',
    holdYears: 1,
  },
  insurance: true,
  linkage: 'currency',
  indexSymbol: 'SPY',
  worlds: {
    mode: 'simulate',
    method: 'bootstrap',
    runs: 10,
    seed: 0,
    blockMonths: 1,
    years: 1,
    estimate: true,
    meanPct: 0,
    sdPct: 0,
    savings: 0,
  },
  fxSource: 'settings',
};

/** The app's new plan (before DEF9's settings). */
export const EQUITY_DEFAULTS: EquityData = newPlan(EQUITY_SETTINGS_DEFAULTS);
export const ESPP_DEFAULTS = EQUITY_DEFAULTS.esppPlan;
export const RSU_DEFAULTS = EQUITY_DEFAULTS.rsuPlan;
const WORLDS_DEFAULTS = EQUITY_DEFAULTS.worlds;

/** What a stored value holds where it is of the right kind, the defaults elsewhere. */
export function readEquity(persisted: unknown): EquityData {
  const from = isRecord(persisted) ? persisted : {};
  const plan = isRecord(from['esppPlan']) ? from['esppPlan'] : {};
  const rsu = isRecord(from['rsuPlan']) ? from['rsuPlan'] : {};
  const worlds = isRecord(from['worlds']) ? from['worlds'] : {};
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
  const w = WORLDS_DEFAULTS;
  return {
    espp: stock(from['espp']),
    rsu: stock(from['rsu']),
    // Above the maximum (it was 10,000,000 before DEF9): kept at the maximum.
    salary:
      typeof from['salary'] === 'number' && from['salary'] > SALARY_MAX
        ? SALARY_MAX
        : number(from['salary'], EQUITY_DEFAULTS.salary, 0, SALARY_MAX),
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
    linkage: one(from['linkage'], LINKAGES, EQUITY_DEFAULTS.linkage),
    indexSymbol: stock(from['indexSymbol']) ?? EQUITY_DEFAULTS.indexSymbol,
    worlds: {
      mode: one(worlds['mode'], MODES, w.mode),
      method: one(worlds['method'], METHODS, w.method),
      runs: whole(worlds['runs'], w.runs, RUNS_MIN, RUNS_MAX),
      seed: whole(worlds['seed'], w.seed, 0, Number.MAX_SAFE_INTEGER),
      blockMonths: whole(worlds['blockMonths'], w.blockMonths, 1, BLOCK_MAX),
      years: whole(worlds['years'], w.years, 1, YEARS_MAX),
      estimate: flag(worlds['estimate'], w.estimate),
      meanPct: number(worlds['meanPct'], w.meanPct, MEAN_MIN, MEAN_MAX),
      sdPct: number(worlds['sdPct'], w.sdPct, 0, SD_MAX),
      savings: number(worlds['savings'], w.savings, 0, SAVINGS_MAX),
    },
    // Nothing stored: a fresh plan, following Settings; stored without one: from before DEF5.
    fxSource: isRecord(persisted) ? readFxChoice(from['fxSource']) : EQUITY_DEFAULTS.fxSource,
  };
}

const settingsNow = () => useSettingsStore.getState().equity;

/** `s` with the fields that follow Settings at `e`'s values (the same object when equal). */
export function followed<S extends EquityData & Pick<EquityState, 'follows'>>(
  s: S,
  e: EquitySettings,
): S {
  return withEquity(s, s.follows, PLAN_FIELDS, e, thisYear());
}

/** An edit's changes, the fields it changed no longer following; a plan's first edit takes
 *  Settings' dollar source as its own (DEF5). */
function edited(s: EquityState, changes: Partial<EquityData>): Partial<EquityState> {
  return {
    ...changes,
    fxSource: fxNow(s.fxSource),
    follows: stillFollowing(s, { ...s, ...changes }, s.follows),
  };
}

/** A stored plan: its values, and the fields that follow Settings (stored before DEF9, those at
 *  the app's default). Its start is its own from then on: Settings keeps years back from this
 *  year, so a start that followed would move a year every January. */
export function readEquityState(persisted: unknown): EquityData & Pick<EquityState, 'follows'> {
  const data = readEquity(persisted);
  if (!isRecord(persisted)) return { ...data, follows: PLAN_PATHS };
  const fallback = equityAtDefault(data, PLAN_FIELDS, thisYear());
  const follows = readFollowing(persisted['follows'], PLAN_FIELDS, fallback);
  return { ...data, follows: follows.filter((path) => !START.includes(PLAN_FIELDS[path] ?? '')) };
}

/**
 * The employer's stocks and the salary (ES2, ADR 0107): the Planner's Equity tab sets them, the
 * chart and the watchlist mark the stocks. Kept in the browser until Phase DEF moves it to app.db.
 * A new plan follows Settings › Equity until a value is typed (DEF9, ADR 0137).
 */
export const useEquityStore = create<EquityState>()(
  persist(
    (set) => ({
      ...EQUITY_DEFAULTS,
      follows: PLAN_PATHS,
      setStock: (kind, symbol) => {
        set((state) => ({
          ...(kind === 'espp' ? { espp: symbol } : { rsu: symbol }),
          fxSource: fxNow(state.fxSource),
        }));
      },
      update: (changes) => {
        set((state) => edited(state, changes));
      },
      updateEspp: (changes) => {
        set((state) => edited(state, { esppPlan: { ...state.esppPlan, ...changes } }));
      },
      updateRsu: (changes) => {
        set((state) => edited(state, { rsuPlan: { ...state.rsuPlan, ...changes } }));
      },
      setIndex: (symbol) => {
        set((state) => edited(state, { indexSymbol: symbol }));
      },
      updateWorlds: (changes) => {
        set((state) => edited(state, { worlds: { ...state.worlds, ...changes } }));
      },
      reset: () => {
        set((state) => ({
          ...newPlan(settingsNow()),
          espp: state.espp,
          rsu: state.rsu,
          follows: PLAN_PATHS,
        }));
      },
      refollow: (paths) => {
        set((state) =>
          followed(
            { ...state, follows: [...new Set([...state.follows, ...paths])] },
            settingsNow(),
          ),
        );
      },
    }),
    {
      name: 'chartlab.equity',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      merge: (persisted, current) =>
        followed({ ...current, ...readEquityState(persisted) }, settingsNow()),
    },
  ),
);

/** The Equity tab's inputs as they are, and how to put them back (Undo after Reset inputs);
 *  what follows Settings takes its value now. */
export function equitySnapshot(): () => void {
  const before = useEquityStore.getState();
  return () => {
    useEquityStore.setState(followed(before, settingsNow()));
  };
}

// Settings › Equity moves the fields that follow it, from the first render on (not through the
// actions: a followed value is not an edit, and leaves the dollar source as it is).
useEquityStore.setState((s) => followed(s, settingsNow()));
useSettingsStore.subscribe((now, before) => {
  if (JSON.stringify(now.equity) === JSON.stringify(before.equity)) return;
  // Another window may have typed a plan since: this one's older copy is not written over it.
  takeNewest(useEquityStore);
  useEquityStore.setState((s) => followed(s, now.equity));
});

/** The badge of `symbol`: "ESPP", "RSU", "ESPP·RSU", or null when it is neither. */
export function equityLabel(symbol: string, { espp, rsu }: Pick<EquityData, 'espp' | 'rsu'>) {
  const kinds = [espp === symbol && 'ESPP', rsu === symbol && 'RSU'].filter(Boolean);
  return kinds.length === 0 ? null : kinds.join('·');
}

/** The year's taxable salary: the monthly one grown from `from` (this year) to `year`. */
export const yearSalary = (data: EquityData, year: number, from: number) =>
  data.salary * 12 * (1 + data.growthPct / 100) ** (year - from);
