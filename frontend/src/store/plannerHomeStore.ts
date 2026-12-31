import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { BettermentSpec, HomeRequest, TaxBracket, TaxPresets } from '../api/planner.ts';
import {
  collect,
  inflationRequest,
  isRecord,
  readSlot,
  spread,
  usePlannerStore,
  type PlannerForm,
  type Slot,
} from './plannerStore.ts';

type TrackRequest = NonNullable<HomeRequest['tracks']>[number];
type Repayment = NonNullable<TrackRequest['repayment']>;

/** The track types a bank offers: the rate's kind, with or without CPI linkage. */
export type TrackType = 'fixed' | 'fixed_linked' | 'prime' | 'variable' | 'variable_linked';

export const TRACK_TYPES = [
  ['fixed', 'Fixed rate, unlinked'],
  ['fixed_linked', 'Fixed rate, CPI-linked'],
  ['prime', 'Prime'],
  ['variable', 'Variable rate, unlinked'],
  ['variable_linked', 'Variable rate, CPI-linked'],
] as const satisfies readonly (readonly [TrackType, string])[];

/** A mortgage track's terms, but for its size and length. */
export interface TrackTerms {
  type: TrackType;
  /** Yearly %: the rate (fixed), the first period's (variable), the spread on prime. */
  rate: number;
  repayment: Repayment;
  graceMonths: number;
  /** In the grace (or until the balloon) the interest accrues instead of being paid. */
  graceFull: boolean;
  resetYears: number;
}

export interface HomeTrack extends TrackTerms {
  /** Relative share of the loan. */
  share: number;
  years: number;
}

/**
 * A tax table: a built-in one by its id, a saved one as `saved:<name>`, or `none`. `edited`
 * holds the user's changes to it until they are saved under a name.
 */
export interface TaxChoice<T> {
  preset: string;
  edited: T | null;
}

/** The CBS dwelling price indices of /api/macro, with the region each one covers. */
export const DWELLING_SERIES = [
  ['dwelling', 'All of Israel'],
  ['dwelling_telaviv', 'Tel Aviv'],
  ['dwelling_center', 'Center'],
  ['dwelling_jerusalem', 'Jerusalem'],
  ['dwelling_haifa', 'Haifa'],
  ['dwelling_north', 'North'],
  ['dwelling_south', 'South'],
] as const;
export type DwellingSeries = (typeof DWELLING_SERIES)[number][0];

/** The apartment side's inputs (percentages in %, money in shekels). */
export interface HomeForm {
  start: string;
  end: string;
  price: number;
  equity: number;
  tracks: HomeTrack[];
  rates: { mode: 'assumed' | 'historical'; base: number; shock: number; shockAfterMonths: number };
  value: {
    mode: 'assumed' | 'historical';
    series: DwellingSeries;
    mean: number;
    sd: number;
    random: boolean;
    /** Yearly %: this apartment's own volatility on top of a historical index. */
    ownSd: number;
  };
  rent: {
    mode: 'none' | 'live' | 'rent_out';
    monthly: number;
    growth: 'cpi' | 'value' | 'fixed';
    growthPct: number;
    vacancy: number;
    tax: number;
  };
  costs: {
    lawyer: number;
    broker: number;
    renovation: number;
    maintenance: number;
    insurance: number;
    selling: number;
    earlyRepayment: number;
  };
  purchaseTax: TaxChoice<TaxBracket[]>;
  betterment: TaxChoice<BettermentSpec>;
}

/** The rate a track starts with when its type is chosen (a spread for prime). */
export const TRACK_RATE: Record<TrackType, number> = {
  fixed: 4.6,
  fixed_linked: 3.3,
  prime: -0.5,
  variable: 4.4,
  variable_linked: 3.2,
};

export const newTerms = (type: TrackType): TrackTerms => ({
  type,
  rate: TRACK_RATE[type],
  repayment: 'spitzer',
  graceMonths: 0,
  graceFull: false,
  resetYears: 5,
});

export const newTrack = (type: TrackType, share: number): HomeTrack => ({
  share,
  years: 25,
  ...newTerms(type),
});

export const DEFAULT_HOME: HomeForm = {
  start: '2015-01-15',
  end: '2025-01-15',
  price: 2_000_000,
  equity: 600_000,
  tracks: [newTrack('fixed', 34), newTrack('prime', 33), newTrack('variable_linked', 33)],
  rates: { mode: 'assumed', base: 4, shock: 0, shockAfterMonths: 24 },
  value: { mode: 'assumed', series: 'dwelling', mean: 3, sd: 0, random: false, ownSd: 0 },
  rent: { mode: 'live', monthly: 5500, growth: 'cpi', growthPct: 3, vacancy: 4, tax: 10 },
  costs: {
    lawyer: 0.6,
    broker: 2.4,
    renovation: 0,
    maintenance: 0.5,
    insurance: 1500,
    selling: 2.4,
    earlyRepayment: 0,
  },
  purchaseTax: { preset: 'single_home_2026', edited: null },
  betterment: { preset: 'single_home', edited: null },
};

export const NO_TAX = 'none';
const SAVED = 'saved:';
export const savedKey = (name: string) => `${SAVED}${name}`;
/** The name of a saved table's key, or null for a built-in one. */
export const savedName = (preset: string) =>
  preset.startsWith(SAVED) ? preset.slice(SAVED.length) : null;

/** Tax tables the user saved under a name (in the API's shape, as the presets come). */
export interface SavedTaxes {
  purchase: Record<string, TaxBracket[]>;
  betterment: Record<string, BettermentSpec>;
}

/**
 * The two tax tables a form stands for, or null until the built-in ones are loaded. A table the
 * form names but is not there (a saved one that was lost, an id of an older version) reads as
 * the first built-in one, as its select shows it: never as "no tax".
 */
export function resolveTaxes(
  home: HomeForm,
  saved: SavedTaxes,
  presets: TaxPresets | undefined,
): { purchase: TaxBracket[]; betterment: BettermentSpec } | null {
  if (presets === undefined) return null;
  const pick = <T>(choice: TaxChoice<T>, own: Record<string, T>, builtIn: T | undefined) => {
    const name = savedName(choice.preset);
    return choice.edited ?? (name === null ? builtIn : own[name]);
  };
  const purchase =
    pick(
      home.purchaseTax,
      saved.purchase,
      home.purchaseTax.preset === NO_TAX
        ? []
        : presets.purchase.find((p) => p.id === home.purchaseTax.preset)?.brackets,
    ) ?? presets.purchase[0]?.brackets;
  const betterment =
    pick(
      home.betterment,
      saved.betterment,
      presets.betterment.find((p) => p.id === home.betterment.preset)?.spec,
    ) ?? presets.betterment[0]?.spec;
  return purchase === undefined || betterment === undefined ? null : { purchase, betterment };
}

/** The seed of "draw a path" of the value: not the inflation's (1), or the two would move
 *  together draw for draw. */
const VALUE_SEED = 2;

/** A track's terms as the requests write them. */
export const termsRequest = (t: TrackTerms) =>
  ({
    kind: t.type === 'prime' ? 'prime' : t.type.startsWith('fixed') ? 'fixed' : 'variable',
    rate_pct: t.rate,
    linked: t.type.endsWith('_linked'),
    reset_years: Math.round(t.resetYears),
    repayment: t.repayment,
    grace_months: t.repayment === 'grace' ? Math.round(t.graceMonths) : 0,
    grace_full: t.graceFull,
  }) as const;

/** The API request of a form, its two tax tables and the planner's shared inflation. */
export function toHomeRequest(
  home: HomeForm,
  inflation: PlannerForm['inflation'],
  taxes: { purchase: TaxBracket[]; betterment: BettermentSpec },
): HomeRequest {
  return {
    start: home.start,
    end: home.end,
    price: home.price,
    equity: home.equity,
    tracks: home.tracks.map((t) => ({
      share: t.share,
      months: Math.round(t.years * 12),
      ...termsRequest(t),
    })),
    rates: {
      mode: home.rates.mode,
      base_pct: home.rates.base,
      shock_pct: home.rates.shock,
      shock_after_months: Math.round(home.rates.shockAfterMonths),
    },
    purchase: {
      tax_brackets: taxes.purchase,
      lawyer_pct: home.costs.lawyer,
      broker_pct: home.costs.broker,
      renovation: home.costs.renovation,
    },
    owner: { maintenance_pct: home.costs.maintenance, insurance: home.costs.insurance },
    rent: {
      mode: home.rent.mode,
      monthly: home.rent.monthly,
      growth: home.rent.growth,
      growth_pct: home.rent.growthPct,
      vacancy_pct: home.rent.vacancy,
      tax_pct: home.rent.tax,
    },
    value: {
      mode: home.value.mode,
      series: home.value.series,
      mean_pct: home.value.mean,
      sd_pct: home.value.sd,
      own_sd_pct: home.value.ownSd,
      seed: home.value.random ? VALUE_SEED : null,
    },
    sale: {
      costs_pct: home.costs.selling,
      early_repayment_pct: home.costs.earlyRepayment,
      betterment: taxes.betterment,
    },
    inflation: inflationRequest(inflation),
  };
}

interface HomeData {
  /** The option the Apartment tab shows (the Market tab's, see `swap`). */
  slot: Slot;
  /** The apartment of the option on screen. */
  home: HomeForm;
  /** The apartment of the option beside it (`partnerOf`). */
  other: HomeForm;
  /** The apartments of the two other options, in the order A to D (`collect`, TY7). */
  parked: [HomeForm, HomeForm];
  /** One list of saved tables for every option. */
  saved: SavedTaxes;
}

interface HomeState extends HomeData {
  /** Replace part of the form on screen. */
  update: (changes: Partial<HomeForm>) => void;
  /** Show another option's apartment. */
  swap: (slot: Slot) => void;
  /** Overwrite an option's apartment with option A's. */
  copyFromA: (slot: Slot) => void;
  /** The defaults, for the apartment on screen only. */
  reset: () => void;
  /** Keep the form's current purchase-tax table under a name and select it. */
  savePurchaseTax: (name: string, table: TaxBracket[]) => void;
  saveBetterment: (name: string, spec: BettermentSpec) => void;
  /** Forget a saved table; a form that used it falls back to the default one. */
  deleteSaved: (kind: keyof SavedTaxes, name: string) => void;
}

export const homesOf = (s: Pick<HomeData, 'slot' | 'home' | 'other' | 'parked'>) =>
  collect(s.slot, s.home, s.other, s.parked);
/** `homesOf`'s inverse: the registers that show `slot`. */
export function placedHomes(all: Record<Slot, HomeForm>, slot: Slot) {
  const { shown, other, parked } = spread(all, slot);
  return { slot, home: shown, other, parked };
}

const NO_SAVED: SavedTaxes = { purchase: {}, betterment: {} };

/**
 * An apartment form as it was stored, with the fields a later version added to its value, or
 * null for one of an older version or a damaged one.
 */
export function readHome(home: unknown): HomeForm | null {
  const ok =
    isRecord(home) &&
    Array.isArray(home['tracks']) &&
    isRecord(home['value']) &&
    (Object.keys(DEFAULT_HOME) as (keyof HomeForm)[]).every((key) => key in home);
  if (!ok) return null;
  const form = home as unknown as HomeForm;
  return { ...form, value: { ...DEFAULT_HOME.value, ...form.value } };
}

/**
 * A stored state, each damaged part replaced by its default. One of before there were two
 * options (version 1: one apartment) becomes option A, and option B starts as a copy of it;
 * options C and D (TY7) start as option A's.
 */
export function sanitizeHome(persisted: unknown): HomeData {
  const from = isRecord(persisted) ? persisted : {};
  const saved = from['saved'];
  const slot = readSlot(from['slot']);
  const home = readHome(from['home']) ?? DEFAULT_HOME;
  const other = 'other' in from ? (readHome(from['other']) ?? DEFAULT_HOME) : home;
  const a = slot === 'a' ? home : other;
  const parked = Array.isArray(from['parked']) ? (from['parked'] as unknown[]) : [];
  const savedOk = isRecord(saved) && isRecord(saved['purchase']) && isRecord(saved['betterment']);
  return {
    slot,
    home,
    other,
    parked: [readHome(parked[0]) ?? a, readHome(parked[1]) ?? a],
    saved: savedOk ? (saved as unknown as SavedTaxes) : NO_SAVED,
  };
}

export const usePlannerHomeStore = create<HomeState>()(
  persist(
    (set) => ({
      ...sanitizeHome(null),
      update: (changes) => {
        set((s) => ({ home: { ...s.home, ...changes } }));
      },
      swap: (slot) => {
        set((s) => (s.slot === slot ? s : placedHomes(homesOf(s), slot)));
      },
      copyFromA: (slot) => {
        set((s) => {
          const all = homesOf(s);
          return placedHomes({ ...all, [slot]: all.a }, s.slot);
        });
      },
      reset: () => {
        set({ home: DEFAULT_HOME });
      },
      savePurchaseTax: (name, table) => {
        set((s) => ({
          saved: { ...s.saved, purchase: { ...s.saved.purchase, [name]: table } },
          home: { ...s.home, purchaseTax: { preset: savedKey(name), edited: null } },
        }));
      },
      saveBetterment: (name, spec) => {
        set((s) => ({
          saved: { ...s.saved, betterment: { ...s.saved.betterment, [name]: spec } },
          home: { ...s.home, betterment: { preset: savedKey(name), edited: null } },
        }));
      },
      deleteSaved: (kind, name) => {
        set((s) => {
          const rest = Object.fromEntries(
            Object.entries(s.saved[kind]).filter(([key]) => key !== name),
          );
          const field = kind === 'purchase' ? 'purchaseTax' : 'betterment';
          const without = (home: HomeForm) =>
            home[field].preset === savedKey(name)
              ? { ...home, [field]: DEFAULT_HOME[field] }
              : home;
          return {
            saved: { ...s.saved, [kind]: rest },
            home: without(s.home),
            other: without(s.other),
            parked: s.parked.map(without) as [HomeForm, HomeForm],
          };
        });
      },
    }),
    {
      name: 'chartlab.planner.home',
      // 3 (TY7): options C and D.
      version: 3,
      storage: createJSONStorage(() => localStorage),
      partialize: ({ slot, home, other, parked, saved }) => ({ slot, home, other, parked, saved }),
      migrate: (persisted) => sanitizeHome(persisted),
      merge: (persisted, current) => {
        const state = sanitizeHome(persisted);
        // The two tabs show one option: the Market tab's store says which, whatever was kept here.
        const { slot } = usePlannerStore.getState();
        return { ...current, ...state, ...placedHomes(homesOf(state), slot) };
      },
    },
  ),
);
