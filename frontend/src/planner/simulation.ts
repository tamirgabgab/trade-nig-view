import type { SimulateRequest } from '../api/planner.ts';
import { PLANNER_DEFAULTS } from '../store/plannerSettings.ts';
import {
  DEFAULT_WORLDS,
  isHistory,
  toWorlds,
  type WorldMethod,
  type WorldsChoice,
} from './worlds.ts';

/** The settings of a simulation (percentages in %, money in shekels). */
export interface SimulationSettings extends WorldsChoice {
  method: WorldMethod;
  runs: number;
  /** Draws the worlds (DEF8): the same seed, the same worlds. */
  seed: number;
  blockMonths: number;
  /** Take the modelled market's mean and volatility from the mix's history (K2's family: each
   *  asset's; unticked, one market at the typed ones replaces the mix). */
  estimate: boolean;
  mean: number;
  sd: number;
  correlation: number;
  /** Monthly net income on the first day; 0: the payment stress is not checked. */
  income: number;
  stressShare: number;
}

export const DEFAULT_SIMULATION: SimulationSettings = {
  ...DEFAULT_WORLDS,
  method: 'bootstrap',
  runs: PLANNER_DEFAULTS.worlds,
  seed: PLANNER_DEFAULTS.seed,
  blockMonths: PLANNER_DEFAULTS.block_months,
  estimate: true,
  mean: 7,
  sd: 16,
  correlation: 0,
  income: 0,
  stressShare: 40,
};

/** The part of a simulation's request these settings stand for. */
export function toSimulation(settings: SimulationSettings, followRates: boolean) {
  const { method } = settings;
  const typed = (method === 'monte_carlo' || method === 'families') && !settings.estimate;
  return {
    ...toWorlds(method, settings),
    method,
    runs: Math.round(settings.runs),
    seed: Math.round(settings.seed),
    block_months: Math.round(settings.blockMonths),
    market_mean_pct: typed ? settings.mean : null,
    market_sd_pct: typed ? settings.sd : null,
    correlation: isHistory(method) ? 0 : settings.correlation,
    follow_rates: followRates,
    income: settings.income > 0 ? settings.income : null,
    stress_share_pct: settings.stressShare,
    risk_aversion: 2,
  } satisfies Partial<SimulateRequest>;
}
