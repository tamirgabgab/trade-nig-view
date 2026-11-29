import { keepPreviousData, useQuery } from '@tanstack/react-query';

import type { CostSettings } from './backtest.ts';
import { apiDelete, apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import { records } from './strategies.ts';

/**
 * Practice mode (P4 B6, ADR 0049): the user's orders in a replay, through the backtester's engine
 * (fills at the next open, the tab's capital, costs and size), compared at the end with the
 * strategy and buy-and-hold over the same bars; ended sessions are kept.
 */

/** The backend fills in the settings the tab does not set (`decide_after`, ...). */
export type PracticeQuery = Omit<Schemas['PracticeRequest'], 'settings'> & {
  settings: CostSettings;
};
export type PracticeOrder = Schemas['Order'];
export type PracticeResult = Schemas['PracticeResult'];
export type PracticeSession = Schemas['SessionOut'];

const result = (body: unknown): PracticeResult => {
  if (!isRecord(body) || !('equity' in body)) throw new Error('Unexpected practice response');
  return body as unknown as PracticeResult;
};

/** The practice so far, again at each step of the replay (the previous one shown meanwhile). */
export const usePractice = (query: PracticeQuery | null) =>
  useQuery({
    queryKey: ['practice', query],
    enabled: query !== null,
    placeholderData: keepPreviousData,
    retry: false,
    queryFn: () => apiPost('/practice/run', query, result),
  });

/** End a practice: compared and kept. */
export const savePractice = (query: PracticeQuery) =>
  apiPost('/practice/sessions', query, (body) => {
    if (!isRecord(body) || !isRecord(body['session'])) throw new Error('Unexpected session');
    return body as unknown as PracticeSession;
  });

export const usePracticeSessions = () =>
  useQuery({
    queryKey: ['practice-sessions'],
    queryFn: () =>
      apiGet('/practice/sessions', (body) => records(body) as unknown as PracticeSession[]),
  });

export const deletePracticeSession = (id: string, revision: number) =>
  apiDelete(`/practice/sessions/${encodeURIComponent(id)}`, revision);
