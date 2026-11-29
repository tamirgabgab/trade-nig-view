import { useQuery, useQueryClient } from '@tanstack/react-query';

import type { BacktestQuery } from './backtest.ts';
import { apiPost, isRecord, type Schemas } from './client.ts';
import type { Strategy } from './strategies.ts';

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

/** One evaluation (null: not asked yet); a sweep or a walk-forward saves an idea. */
function useEvaluation<T>(path: string, key: string, query: BacktestQuery | null) {
  const client = useQueryClient();
  return useQuery({
    queryKey: ['evaluate', path, query],
    enabled: query !== null,
    staleTime: Infinity,
    gcTime: Infinity, // run once: running again would save the idea again
    retry: false,
    queryFn: () =>
      apiPost(`/evaluate/${path}`, query, (body) => {
        // The body, when it has `key` (the rest is the backend's).
        if (!isRecord(body) || !(key in body)) throw new Error('Unexpected evaluation response');
        return body as unknown as T;
      }).then((r) => {
        if (path !== 'luck') void client.invalidateQueries({ queryKey: ['ideas'] });
        return r;
      }),
  });
}

/** Seconds: every point on the run's bars. */
export const useSweep = (query: SweepQuery | null) =>
  useEvaluation<SweepResult>('sweep', 'cells', query);

/** Seconds to a minute: every point in every window. */
export const useWalkForward = (query: WalkQuery | null) =>
  useEvaluation<WalkResult>('walk-forward', 'windows', query);

/** A second or two: 1,000 draws of each kind. */
export const useLuck = (query: BacktestQuery | null) =>
  useEvaluation<LuckResult>('luck', 'by_bar', query);

/** The number of values from `min` by `step` to `max` (as the backend counts them). */
export const axisCount = (a: Axis) => Math.floor((a.max - a.min) / a.step + 1e-9) + 1;
