import {
  CALCULATIONS_DEFAULTS,
  calcOf,
  isDefaultCalc,
  type Calc,
  type Calculations,
} from '../store/calcSettings.ts';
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

/** The share held out of a new leaderboard run or an Ideas request, and a row's minimum trades. */
export function holdout(): { holdout_pct: number; min_trades: number } {
  const { holdout_pct, min_trades } = calculations();
  return { holdout_pct, min_trades };
}
