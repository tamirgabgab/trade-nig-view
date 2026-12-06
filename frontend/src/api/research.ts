import { useQuery } from '@tanstack/react-query';

import { apiDelete, apiGet, apiPost, apiPut, fieldsOf, isRecord, type Schemas } from './client.ts';
import type { BacktestQuery } from './backtest.ts';
import { records } from './strategies.ts';
import { withHistory } from './historyLimit.ts';

/**
 * Research in depth on a backtest (P4 C2, ADR 0041): the runs around it, Claude's reading of the
 * numbers, and saved researches. The backend validated every answer; here only its shape is checked.
 */

export type ResearchResult = Schemas['ResearchResult'];
export type Luck = Schemas['Luck'];
export type Explanation = Schemas['Explanation'];
export type ExplainRequest = Schemas['ExplainRequest'];
export type ResearchSummary = Schemas['ResearchSummary'];

/** What the tab sends: the backtest it ran, and the open watchlist's symbols. */
export type ResearchQuery = BacktestQuery & { symbols: string[] };

export interface SavedResearch {
  request: ResearchQuery;
  result: ResearchResult;
  explanation?: string | null;
}

function parseResult(body: unknown): ResearchResult {
  if (!isRecord(body) || typeof fieldsOf<ResearchResult>(body)('summary') !== 'string') {
    throw new Error('Unexpected research response');
  }
  return body as unknown as ResearchResult;
}

function parseExplanation(body: unknown): Explanation {
  if (!isRecord(body) || typeof fieldsOf<Explanation>(body)('text') !== 'string') {
    throw new Error('Unexpected explanation response');
  }
  return body as unknown as Explanation;
}

/** Tens of runs: seconds (about 10 to 30 on a long daily history). */
export const runResearch = (body: ResearchQuery) =>
  apiPost('/research/run', withHistory(body), parseResult);

export const explainResearch = (body: ExplainRequest) =>
  apiPost('/research/explain', body, parseExplanation);

export const useResearchList = () =>
  useQuery({
    queryKey: ['research'],
    queryFn: () => apiGet('/research', (body) => records(body) as unknown as ResearchSummary[]),
    staleTime: 10_000,
  });

const path = (name: string) => `/research/${encodeURIComponent(name)}`;

export const fetchResearch = (name: string) =>
  apiGet(path(name), (body) => {
    if (!isRecord(body) || !isRecord(body['research'])) {
      throw new Error('Unexpected research response');
    }
    return {
      revision: Number(body['revision']),
      research: body['research'] as unknown as SavedResearch,
    };
  });

/** Save on top of `revision` (0 = new); resolves to the new revision. */
export const saveResearch = (name: string, revision: number, research: SavedResearch) =>
  apiPut(path(name), { revision, research }, (body) =>
    isRecord(body) ? Number(body['revision']) : 0,
  );

export const deleteResearch = (name: string, revision: number) => apiDelete(path(name), revision);
