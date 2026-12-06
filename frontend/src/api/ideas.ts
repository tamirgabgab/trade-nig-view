import { useQuery } from '@tanstack/react-query';

import type { CostSettings } from './backtest.ts';
import { apiDelete, apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import { records } from './strategies.ts';
import { withHistory } from './historyLimit.ts';

/**
 * The Research area's ideas (P4 C3, ADR 0043): Claude proposes them from in-sample results only;
 * the backend tests each one in and out of sample and saves it. The backend validated every idea;
 * here only the shape is checked.
 */

/** The backend fills in the settings the tab does not set (`decide_after`, ...). */
export type IdeasRequest = Omit<Schemas['IdeasRequest'], 'settings'> & { settings: CostSettings };
export type IdeaOut = Schemas['IdeaOut'];
export type IdeasResult = Schemas['IdeasResponse'];

const ideas = (v: unknown): IdeaOut[] =>
  records(v).filter((r) => isRecord(r['idea'])) as unknown as IdeaOut[];

function parsePropose(body: unknown): IdeasResult {
  if (!isRecord(body) || !isRecord(body['usage'])) throw new Error('Unexpected ideas response');
  return { ideas: ideas(body['ideas']), usage: body['usage'] as unknown as IdeasResult['usage'] };
}

/** Claude's answer and the runs of every idea: tens of seconds. */
export const proposeIdeas = (body: IdeasRequest) =>
  apiPost('/ideas/propose', withHistory(body), parsePropose);

export const useIdeas = () =>
  useQuery({ queryKey: ['ideas'], queryFn: () => apiGet('/ideas', ideas), staleTime: 10_000 });

/** Hidden from the list; it stays counted among the ideas tried. */
export const deleteIdea = (id: string, revision: number) =>
  apiDelete(`/ideas/${encodeURIComponent(id)}`, revision);
