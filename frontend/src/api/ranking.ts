import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { apiGet, checked, type Schemas } from './client.ts';
import { runJob, type JobWatch } from './jobs.ts';

/**
 * The ranking across stocks (QB8, ADR 0155), `/api/ranking`: the stored run (each feature's test,
 * the composite's candidates with DT11's odds, DT4's size and DT5's check, the forward record);
 * Recompute runs it again as a Planner job.
 */

type RankingOut = Schemas['RankingOut'];
export type RankingSummary = Schemas['RankingSummary'];
export type BoardRow = Schemas['BoardRow'];
export type FeatureTest = Schemas['FeatureTest'];

const parseOut = (b: unknown) => checked(b, 'stale', 'ranking') as RankingOut;
const parseSummary = (b: unknown) => checked(b, 'tests', 'ranking run') as RankingSummary;

/** The stored run, its stale flag and the run in progress. */
export function useRanking() {
  return useQuery({
    queryKey: ['ranking'],
    queryFn: ({ signal }) => apiGet('/ranking', parseOut, { signal }),
    networkMode: 'always', // the backend is on this computer: no internet is needed
    placeholderData: keepPreviousData,
  });
}

/** Recompute, or follow the run already going (the nightly one): progress and Cancel. */
export function runRanking(watch: JobWatch): Promise<RankingSummary> {
  return runJob('/ranking/run', {}, '/ranking/jobs', parseSummary, watch);
}
