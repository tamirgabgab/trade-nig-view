import { useQuery } from '@tanstack/react-query';

import { apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import { list, parseStrategy, strings } from './strategies.ts';

/**
 * Claude in the Strategy tab (P4 C1, ADR 0039). The text goes to the backend, which holds the key
 * and asks Claude; nothing here ever sees the key.
 */

export type TranslateRequest = Schemas['TranslateRequest'];
export type ModelId = NonNullable<TranslateRequest['model']>;
export type Effort = NonNullable<TranslateRequest['effort']>;
export type Turn = Schemas['Turn'];
export type DraftPython = Schemas['DraftPython'];
export type DraftRun = Schemas['DraftRun'];
export type Usage = Schemas['Usage'];

/** Every effort, lowest first; a model lists the ones it takes (`AssistantInfo.models`). */
export const EFFORTS = [
  'low',
  'medium',
  'high',
  'xhigh',
  'max',
] as const satisfies readonly Effort[];

export type AssistantInfo = Schemas['AssistantInfo'];
export type Translation = Schemas['Translation'];
export type TranslateResult = Schemas['TranslateResponse'];

function parseInfo(body: unknown): AssistantInfo {
  if (!isRecord(body)) throw new Error('Unexpected /api/assistant response');
  const f = fieldsOf<AssistantInfo>(body);
  return { enabled: f('enabled') === true, models: list(f('models')) as AssistantInfo['models'] };
}

function parseTranslate(body: unknown): TranslateResult {
  if (!isRecord(body)) throw new Error('Unexpected translate response');
  const f = fieldsOf<TranslateResult>(body);
  const t = f('translation');
  if (!isRecord(t)) throw new Error('Unexpected translate response');
  const g = fieldsOf<Translation>(t);
  const strategy = g('strategy') === null ? null : parseStrategy(g('strategy'));
  if (strategy !== null && strategy.kind !== 'rules') throw new Error('Unexpected strategy');
  // The backend checked the answer (the strategy model, the run); these are its own types.
  return {
    translation: {
      understood: String(g('understood')),
      assumptions: strings(g('assumptions')),
      questions: strings(g('questions')),
      name: String(g('name')),
      strategy,
      python: g('python') as DraftPython | null,
      run: g('run') as DraftRun,
    },
    history: list(f('history')) as Turn[],
    usage: f('usage') as Usage,
  };
}

export const useAssistantInfo = () =>
  useQuery({
    queryKey: ['assistant'],
    queryFn: () => apiGet('/assistant', parseInfo),
    staleTime: Infinity,
  });

export const translate = (body: TranslateRequest) =>
  apiPost('/assistant/translate', body, parseTranslate);

/** Save a proposed file as `strategies/<module>.py` once the user has read it (never replaces one). */
export const savePython = (module: string, code: string) =>
  apiPost('/strategies/python', { module, code, confirmed: true }, () => undefined);

export type ClaudeMonth = Schemas['ClaudeMonth'];

/**
 * The month's answers and their estimated cost (DEF7, ADR 0134), read again after each answer.
 * `budget` is Settings' (the store's), so a change shows at once, before its save reaches the
 * backend.
 */
export function useClaudeMonth(budget: number | null) {
  return useQuery({
    queryKey: ['assistant', 'usage'],
    queryFn: () =>
      apiGet('/assistant/usage', (b) => {
        if (!isRecord(b) || !('cost_usd' in b)) throw new Error('Unexpected usage response');
        return b as ClaudeMonth;
      }),
    select: (m): ClaudeMonth => ({
      ...m,
      budget_usd: budget,
      blocked: budget !== null && m.cost_usd >= budget,
    }),
  });
}
