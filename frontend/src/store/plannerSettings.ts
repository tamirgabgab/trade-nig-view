import { isRecord, type Schemas } from '../api/client.ts';
import { oneOf } from '../components/formatNumber.ts';
import {
  OBJECTIVE_DEFAULTS,
  sanitizeObjective,
  type ObjectiveDefaults,
} from '../planner/objective.ts';
import { LOSS_DEFAULTS, sanitizeLosses, type LossRules } from './taxSettings.ts';

/**
 * Settings › Planner (DEF8, ADR 0138), in the settings document's own names: what a new plan's
 * forms open with and follow until a value is typed. Every default is the Planner's before DEF8;
 * this is the one copy on this side (the forms' defaults are derived from it), checked against
 * the backend's model (`plannerFollow.test.ts`). The sanitizer keeps exactly what the backend
 * accepts, so a save is never refused for a value of this section.
 */

export type FundTerms = Required<Schemas['FundTerms']>;
export type PlannerSettings = Omit<
  Required<Schemas['Planner']>,
  'study_fund' | 'provident_fund' | 'objective' | 'losses'
> & {
  study_fund: FundTerms;
  provident_fund: FundTerms;
  objective: ObjectiveDefaults;
  losses: LossRules;
};

export const INFLATION_MODES = ['assumed', 'historical'] as const;
export const PROVIDENTS = ['lump_sum', 'annuity'] as const;

export const PLANNER_DEFAULTS: PlannerSettings = {
  worlds: 1_000,
  retire_worlds: 500,
  seed: 1,
  block_months: 12,
  background_from_worlds: 0,
  inflation_mode: 'assumed',
  inflation_mean_pct: 2.5,
  inflation_sd_pct: 0,
  inflation_persistence: 0,
  gains_tax_pct: 25,
  dividend_tax_pct: 25,
  losses: LOSS_DEFAULTS,
  // The backend's 2026 presets (`app.planner.vehicles.PRESETS`).
  study_fund: { ceiling: 18_854, management_pct: 0.55, deposit_pct: 0 },
  provident_fund: { ceiling: 81_711, management_pct: 0.64, deposit_pct: 0 },
  study_nominal: false,
  retirement_age: 67,
  provident: 'lump_sum',
  early_study_tax_pct: 47,
  objective: OBJECTIVE_DEFAULTS,
};

/** [min, max] of each number, as the backend's model says ("below" a max it never reaches). */
export const PLANNER_RANGES = {
  worlds: [10, 5_000],
  retire_worlds: [10, 5_000],
  seed: [0, 2_147_483_647],
  block_months: [1, 120],
  background_from_worlds: [0, 10_000],
  inflation_mean_pct: [-20, 100],
  inflation_sd_pct: [0, 100],
  inflation_persistence: [0, 1],
  gains_tax_pct: [0, 100],
  dividend_tax_pct: [0, 100],
  retirement_age: [60, 75],
  early_study_tax_pct: [0, 100],
} as const;
export const FUND_RANGES = {
  ceiling: [0, 10_000_000],
  management_pct: [0, 100],
  deposit_pct: [0, 100],
} as const;

export type PlannerRanged = keyof typeof PLANNER_RANGES;
/** Whole numbers (the fields round what is typed before it is saved). */
export const WHOLE: readonly string[] = [
  'worlds',
  'retire_worlds',
  'seed',
  'block_months',
  'background_from_worlds',
  'retirement_age',
];
/** Below the maximum, not at it. */
const BELOW: readonly string[] = ['inflation_persistence', 'early_study_tax_pct'];

function inRange(key: string, [lo, hi]: readonly [number, number], v: unknown) {
  if (typeof v !== 'number' || !Number.isFinite(v) || v < lo) return undefined;
  if (BELOW.includes(key) ? v >= hi : v > hi) return undefined;
  return WHOLE.includes(key) && !Number.isInteger(v) ? undefined : v;
}

function fund(raw: unknown, d: FundTerms): FundTerms {
  const r = isRecord(raw) ? raw : {};
  const pick = (k: keyof FundTerms) => inRange(k, FUND_RANGES[k], r[k]) ?? d[k];
  return {
    ceiling: pick('ceiling'),
    management_pct: pick('management_pct'),
    deposit_pct: pick('deposit_pct'),
  };
}

export function sanitizePlanner(raw: unknown): PlannerSettings {
  const r = isRecord(raw) ? raw : {};
  const D = PLANNER_DEFAULTS;
  const n = (k: PlannerRanged) => inRange(k, PLANNER_RANGES[k], r[k]) ?? D[k];
  return {
    worlds: n('worlds'),
    retire_worlds: n('retire_worlds'),
    seed: n('seed'),
    block_months: n('block_months'),
    background_from_worlds: n('background_from_worlds'),
    inflation_mode: oneOf(INFLATION_MODES, r['inflation_mode'], D.inflation_mode),
    inflation_mean_pct: n('inflation_mean_pct'),
    inflation_sd_pct: n('inflation_sd_pct'),
    inflation_persistence: n('inflation_persistence'),
    gains_tax_pct: n('gains_tax_pct'),
    dividend_tax_pct: n('dividend_tax_pct'),
    losses: sanitizeLosses(r['losses']),
    study_fund: fund(r['study_fund'], D.study_fund),
    provident_fund: fund(r['provident_fund'], D.provident_fund),
    study_nominal: r['study_nominal'] === true,
    retirement_age: n('retirement_age'),
    provident: oneOf(PROVIDENTS, r['provident'], D.provident),
    early_study_tax_pct: n('early_study_tax_pct'),
    objective: sanitizeObjective(r['objective'], D.objective),
  };
}

/** A run of `worlds` goes to the background (with progress and Cancel) from Settings' threshold;
 *  0 (the default): always, as before DEF8. */
export const inBackground = (worlds: number, threshold: number): boolean => worlds >= threshold;
