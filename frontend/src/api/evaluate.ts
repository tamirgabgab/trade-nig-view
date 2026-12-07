import { useQuery, useQueryClient } from '@tanstack/react-query';

import type { BacktestQuery } from './backtest.ts';
import { apiPost, isRecord, type Schemas } from './client.ts';
import type { Strategy } from './strategies.ts';
import { historyKey, useHistoryBars, withHistory } from './historyLimit.ts';

/**
 * The Evaluate section (P4 B4, ADR 0047): a sweep of one or two numbers, a walk-forward and the
 * luck check, each run once per distinct query. Every point is counted among the trials of the
 * rules on the symbol; a sweep's or a walk-forward's point is saved as an idea. The backend built
 * every answer from its own models: here only the shape is checked.
 */

export type NumberOut = Schemas['NumberOut'];
export type Axis = Schemas['Axis'];
export type Metric = Schemas['SweepRequest']['metric'];
export type SweepResult = Schemas['SweepResponse'];
export type SweepCell = Schemas['Cell'];
export type WalkResult = Schemas['WalkResponse'];
export type WalkWindow = Schemas['Window'];
export type LuckResult = Schemas['LuckResponse'];
export type Resampled = Schemas['Resampled'];

export const METRICS: [Metric, string][] = [
  ['sharpe', 'Sharpe'],
  ['cagr', 'Net annual return'],
  ['calmar', 'Calmar'],
  ['net_profit', 'Net profit'],
];

export const SWEEP_POINTS = 400;
export const WALK_POINTS = 100;

export type SweepQuery = BacktestQuery & { axes: Axis[]; metric: Metric; name: string };
export type WalkQuery = SweepQuery & {
  in_sample_years: number;
  out_of_sample_years: number;
  anchored: boolean;
};

export const useNumbers = (strategy: Strategy) =>
  useQuery({
    queryKey: ['numbers', strategy],
    staleTime: Infinity,
    queryFn: () =>
      apiPost('/evaluate/numbers', { strategy }, (body) => {
        if (!Array.isArray(body)) throw new Error('Unexpected numbers response');
        return body as NumberOut[];
      }),
  });

/** The cache key of a posted run (a Watchlist click drops it to run again: new bars). */
export const postedKey = (path: string, query: object | null, history = false) => [
  'posted',
  path,
  query,
  ...(history ? historyKey() : []),
];

/**
 * One run of the Evaluate or Watchlist sections (null: not asked yet), once per query for the
 * session (running again would save a sweep's or a walk-forward's idea again). `saves`: it saves
 * an idea. The body is checked for `key`; the rest is the backend's.
 */
/** `history`: a strategy run, sent with Settings' history limit (`withHistory`). */
export function usePosted<T>(
  path: string,
  key: string,
  query: object | null,
  saves = false,
  history = false,
) {
  const client = useQueryClient();
  useHistoryBars();
  return useQuery({
    queryKey: postedKey(path, query, history),
    enabled: query !== null,
    staleTime: Infinity,
    gcTime: Infinity,
    retry: false,
    queryFn: () =>
      apiPost(path, history && query !== null ? withHistory(query) : query, (body) => {
        if (!isRecord(body) || !(key in body)) throw new Error('Unexpected response');
        return body as unknown as T;
      }).then((r) => {
        if (saves) void client.invalidateQueries({ queryKey: ['ideas'] });
        return r;
      }),
  });
}

const SWEEP = '/evaluate/sweep';
const WALK = '/evaluate/walk-forward';
const LUCK = '/evaluate/luck';
/** The cache keys of the three evaluations (for `retryFailed`). */
export const sweepKey = (query: SweepQuery) => postedKey(SWEEP, query, true);
export const walkKey = (query: WalkQuery) => postedKey(WALK, query, true);
/** A luck check: a backtest's query, with Settings' resamples and seed (DEF6, `resamples`). */
export type LuckQuery = BacktestQuery & { draws?: number; seed?: number };
export const luckKey = (query: LuckQuery) => postedKey(LUCK, query, true);

/** Seconds: every point on the run's bars. */
export const useSweep = (query: SweepQuery | null) =>
  usePosted<SweepResult>(SWEEP, 'cells', query, true, true);

/** Seconds to a minute: every point in every window. */
export const useWalkForward = (query: WalkQuery | null) =>
  usePosted<WalkResult>(WALK, 'windows', query, true, true);

/** A second or two: 1,000 draws of each kind. */
export const useLuck = (query: LuckQuery | null) =>
  usePosted<LuckResult>(LUCK, 'by_bar', query, false, true);

/** The number of values from `min` by `step` to `max` (as the backend counts them). */
export const axisCount = (a: Axis) => Math.floor((a.max - a.min) / a.step + 1e-9) + 1;
