import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { apiGet, isRecord, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';

/**
 * The ranking across stocks (QB8, ADR 0154), `/api/ranking`: the stored run (each feature's test,
 * the composite's candidates with DT11's odds, DT4's size and DT5's check, the forward record);
 * Recompute runs it again as a Planner job.
 */

type RankingOut = Schemas['RankingOut'];
export type RankingSummary = Schemas['RankingSummary'];
export type BoardRow = Schemas['BoardRow'];
export type FeatureTest = Schemas['FeatureTest'];

function checked(body: unknown, field: string, what: string): Record<string, unknown> {
  if (!isRecord(body) || !(field in body)) throw new Error(`Unexpected ${what}`);
  return body;
}

const parseOut = (b: unknown) => checked(b, 'stale', 'ranking') as RankingOut;
const parseSummary = (b: unknown) => checked(b, 'tests', 'ranking run') as RankingSummary;

/** The stored run, its stale flag and the run in progress. */
export function useRanking() {
  return useQuery({
    queryKey: ['ranking'],
    queryFn: ({ signal }) => apiGet('/ranking', parseOut, { signal }),
    placeholderData: keepPreviousData,
  });
}

/** Recompute, or follow the run already going (the nightly one): progress and Cancel. */
export function runRanking(watch: JobWatch): Promise<RankingSummary> {
  return runJob('/ranking/run', {}, '/ranking/jobs', parseSummary, watch);
}
