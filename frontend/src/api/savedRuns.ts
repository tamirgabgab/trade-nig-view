import { useQuery, type QueryClient } from '@tanstack/react-query';

import { apiDelete, apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import { list } from './strategies.ts';
import {
  parseBacktest,
  SAVED_RUNS_KEY,
  useBacktest,
  type BacktestQuery,
  type BacktestResult,
} from './backtest.ts';
import type { Run } from '../store/strategyStore.ts';

/**
 * Saved backtest runs (XY2, ADR 0173): every finished run is kept on the backend (the newest 50,
 * or for good under a name), reopened exactly as it was, never run again.
 */

export type SavedRunRow = Schemas['SavedRunRow'];

export interface SavedRun {
  row: SavedRunRow;
  /** The run's own query, to show it again (its request as sent: `request`). */
  query: BacktestQuery;
  request: Record<string, unknown>;
  result: BacktestResult;
}

const path = (id: number) => `/backtest/runs/${String(id)}`;

const parseRow = (body: unknown) => {
  if (!isRecord(body) || !isRecord(body['summary'])) throw new Error('Unexpected saved run');
  // The backend built it from its own model; its shape is checked there.
  return body as unknown as SavedRunRow;
};

export function parseSavedRun(body: unknown): SavedRun {
  if (!isRecord(body) || !isRecord(body['request'])) throw new Error('Unexpected saved run');
  const r = body['request'];
  const query: BacktestQuery = {
    symbol: String(r['symbol']),
    interval: typeof r['interval'] === 'string' ? r['interval'] : null,
    strategy: r['strategy'] as BacktestQuery['strategy'],
    settings: r['settings'] as BacktestQuery['settings'],
    start: typeof r['start'] === 'string' ? r['start'] : null,
    until: typeof r['until'] === 'string' ? r['until'] : null,
  };
  return { row: parseRow(body), query, request: r, result: parseBacktest(body['response']) };
}

export function useSavedRuns() {
  return useQuery({
    queryKey: SAVED_RUNS_KEY,
    queryFn: () => apiGet('/backtest/runs', (body) => list(body).map(parseRow)),
  });
}

/** One saved run (null: none asked); it never changes, so it is fetched once. */
const savedRun = (id: number | null) => ({
  queryKey: ['backtest-run', id],
  enabled: id !== null,
  staleTime: Infinity,
  retry: false,
  queryFn: () => apiGet(path(id ?? 0), parseSavedRun),
});

export const useSavedRun = (id: number | null) => useQuery(savedRun(id));

export const fetchSavedRun = (client: QueryClient, id: number) => client.query(savedRun(id));

/** The result of the run shown: a saved one as it was saved, else the backtest of its query. */
export function useRunResult(run: Run | null) {
  const saved = run?.saved ?? null;
  const asked = useBacktest(run !== null && saved === null ? run.query : null);
  const opened = useQuery({ ...savedRun(saved), select: (s: SavedRun) => s.result });
  return saved === null ? asked : opened;
}

export const refreshRuns = (client: QueryClient) =>
  client.invalidateQueries({ queryKey: SAVED_RUNS_KEY });

/** Keep a run under `name` (outside the cap), or let it go back to Recent (`kept` false). */
export const keepRun = (id: number, name: string | null, kept: boolean) =>
  apiGet(path(id), parseRow, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, kept }),
  });

export const deleteRun = (id: number) => apiDelete(path(id));

export const restoreRun = (id: number) => apiPost(`${path(id)}/restore`, {}, parseRow);
