import { useEffect, useState } from 'react';

import type { Schemas } from '../api/client.ts';
import type { SimulateRequest } from '../api/planner.ts';
import { format } from '../components/formatNumber.ts';
import { useDebounced } from '../components/lab/useDebounced.ts';

/** How the worlds are drawn (TY6): history's months, a lognormal market, K2's family, regimes. */
export type WorldMethod = NonNullable<SimulateRequest['method']>;
export type FamilyShape = Schemas['FamilyShape'];
export type Crisis = Schemas['CrisisOut'];

export const WORLD_METHODS: readonly WorldMethod[] = [
  'bootstrap',
  'stationary',
  'iid',
  'monte_carlo',
  'families',
  'regimes',
];

/** Model risk's methods (TY11): every start of history, then the six ways of drawing worlds. */
export type RiskMethod = 'windows' | WorldMethod;
export const RISK_METHODS: readonly RiskMethod[] = ['windows', ...WORLD_METHODS];

/** History's own months, resampled: no market is modelled. */
export const isHistory = (method: string) =>
  method === 'bootstrap' || method === 'stationary' || method === 'iid';

/** A method in a result's heading: `Simulation: 1,000 worlds, <words>`. */
export const METHOD_WORDS: Record<string, string> = {
  bootstrap: 'block bootstrap',
  stationary: 'stationary blocks',
  iid: 'single months',
  monte_carlo: 'Monte Carlo',
  families: 'K2’s family',
  regimes: 'two regimes',
};

/** The same in Withdraw's words. */
export const WITHDRAW_METHOD_WORDS: Record<string, string> = {
  ...METHOD_WORDS,
  bootstrap: 'cut from history',
  monte_carlo: 'a modelled market',
};

/** Model risk's methods by their short names (TY11). */
export const RISK_WORDS: Record<string, string> = {
  ...WITHDRAW_METHOD_WORDS,
  windows: 'every start of history',
};

/** One state of the two-regime market (percentages in %, a yearly mean and volatility). */
export interface Regime {
  mean: number;
  sd: number;
  /** The chance a month stays in this state. */
  stay: number;
}

/** TY6's choices beside the method (percentages in %). */
export interface WorldsChoice {
  /** K2's family (and its layers) for the families method. */
  family: FamilyShape;
  bull: Regime;
  bear: Regime;
  /** History's months moved to a typed yearly mean and volatility. */
  rescale: boolean;
  rescaleMean: number;
  rescaleVol: number;
  /** A crisis first: '' none, a listed crisis's id or `custom`, and its window either way. */
  crisis: string;
  crisisStart: string;
  crisisMonths: number;
}

export const DEFAULT_WORLDS: WorldsChoice = {
  family: {
    distribution: 'normal',
    df: 5,
    skew: -4,
    memory: 0,
    jumps_per_year: 0,
    jump_mean_pct: -5,
    jump_sd_pct: 5,
    garch_alpha: 0,
    garch_beta: 0,
  },
  bull: { mean: 14, sd: 14, stay: 98 },
  bear: { mean: -20, sd: 25, stay: 92 },
  rescale: false,
  rescaleMean: 7,
  rescaleVol: 16,
  crisis: '',
  crisisStart: '2007-10-01',
  crisisMonths: 17,
};

export const regimeIn = ({ mean, sd, stay }: Regime) => ({
  mean_pct: mean,
  sd_pct: sd,
  stay_pct: stay,
});

/** The part of a simulation's request TY6's choices stand for. */
export function toWorlds(method: WorldMethod, choice: WorldsChoice) {
  const rescale = isHistory(method) && choice.rescale;
  // Each method's own fields only: a hidden family the API refuses must not block another method.
  return {
    ...(method === 'families' && { family: choice.family }),
    ...(method === 'regimes' && {
      regimes: { bull: regimeIn(choice.bull), bear: regimeIn(choice.bear) },
    }),
    rescale_mean_pct: rescale ? choice.rescaleMean : null,
    rescale_vol_pct: rescale ? choice.rescaleVol : null,
    stress:
      choice.crisis === ''
        ? null
        : { start: choice.crisisStart, months: Math.round(choice.crisisMonths) },
  } satisfies Partial<SimulateRequest>;
}

/** A crisis in words, from the list when it is in, else by its window. */
export function crisisName(choice: WorldsChoice, list: readonly Crisis[] | null): string {
  const listed = list?.find((c) => c.id === choice.crisis);
  if (listed !== undefined) return `${listed.region} ${listed.name}`;
  return `${choice.crisisStart.slice(0, 7)}, ${format(Math.round(choice.crisisMonths), 'count')} months`;
}

/**
 * The crises a plan's worlds can play first, each with why not (POST …/crises), while `active`:
 * asked again once the plan has stopped changing, the last list kept meanwhile. A plan the
 * backend refuses lists nothing: the run says why.
 */
export function useCrises<R>(
  body: R | null,
  load: (body: R) => Promise<Crisis[]>,
  active: boolean,
): Crisis[] | null {
  const settled = useDebounced(active ? body : null, 500);
  const [list, setList] = useState<Crisis[] | null>(null);
  useEffect(() => {
    if (settled === null) return;
    let live = true;
    load(settled).then(
      (crises) => {
        if (live) setList(crises);
      },
      () => {
        if (live) setList(null);
      },
    );
    return () => {
      live = false;
    };
  }, [settled, load]);
  return list;
}
