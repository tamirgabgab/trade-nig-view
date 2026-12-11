import type { Schemas } from './client.ts';
import {
  CALCULATIONS_DEFAULTS,
  calcOf,
  isDefaultCalc,
  type Calc,
  type Calculations,
} from '../store/calcSettings.ts';
import { QUANT_DEFAULTS, type QuantSettings } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

/**
 * Settings › Calculations in a run asked from the screen (DEF6, ADR 0131). Read when Run is
 * clicked and put in the request itself, so it is in the run's query key: a run on screen keeps
 * the values it was asked with, and a run asked after a change is a new one. Each value is sent
 * only when it is not the default, so a request (and the key of a run kept) reads as before DEF6.
 */
const calculations = (): Calculations => useSettingsStore.getState().calculations;

/** A run's costs with the metrics' `calc` (only when it is not today's). */
export function withCalc<T extends object>(settings: T): T | (T & { calc: Calc }) {
  const calc = calcOf(calculations());
  return isDefaultCalc(calc) ? settings : { ...settings, calc };
}

/** The luck check's resamples and their seed (only those that are not the default). */
export function resamples(): { draws?: number; seed?: number } {
  const { draws, seed } = calculations();
  const D = CALCULATIONS_DEFAULTS;
  return { ...(draws === D.draws ? {} : { draws }), ...(seed === D.seed ? {} : { seed }) };
}

export type FamilyParams = Schemas['FamilyParams'];

/**
 * The tests on a family (QB3, ADR 0146): Settings › Quant's FDR level and method, SPA's and
 * StepM's level and the mean block, with Settings › Calculations' draws and seed, in the
 * backend's order (a leaderboard run's config is compared as JSON).
 */
export const familyFrom = (q: Pick<QuantSettings, Quantish>, c: Calculations): FamilyParams => ({
  q: q.fdr_q,
  method: q.fdr_method,
  alpha: q.family_alpha,
  block_days: q.family_block_days,
  draws: c.draws,
  seed: c.seed,
});
type Quantish = 'fdr_q' | 'fdr_method' | 'family_alpha' | 'family_block_days';

/** Settings' `familyFrom` fields that are not the default; none when every one is (`resamples`). */
export function familyParams(): { family?: Partial<FamilyParams> } {
  const D = familyFrom(QUANT_DEFAULTS, CALCULATIONS_DEFAULTS);
  const now = familyFrom(useSettingsStore.getState().quant, calculations());
  const changed = Object.entries(now).filter(([k, v]) => D[k as keyof FamilyParams] !== v);
  return changed.length === 0 ? {} : { family: Object.fromEntries(changed) };
}
