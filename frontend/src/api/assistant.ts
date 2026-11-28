import { useQuery } from '@tanstack/react-query';

import { apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import { parseStrategy, type RulesStrategy } from './strategies.ts';

/**
 * Claude in the Strategy tab (P4 C1, ADR 0039). The text goes to the backend, which holds the key
 * and asks Claude; nothing here ever sees the key.
 */

export type TranslateRequest = Schemas['TranslateRequest'];
export type ModelId = TranslateRequest['model'];
export type Effort = TranslateRequest['effort'];
export type Turn = Schemas['Turn'];
export type DraftPython = Schemas['DraftPython'];
export type DraftRun = Schemas['DraftRun'];
export type Usage = Schemas['Usage'];

export interface AssistantInfo {
  enabled: boolean;
  models: { id: ModelId; label: string }[];
}

export interface Translation {
  understood: string;
  assumptions: string[];
  questions: string[];
  name: string;
  strategy: RulesStrategy | null;
  python: DraftPython | null;
  run: DraftRun;
}

export interface TranslateResult {
  translation: Translation;
  /** The conversation so far: sent back with a correction. */
  history: Turn[];
  usage: Usage;
}

const MODEL_IDS: readonly ModelId[] = ['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5'];
const list = (v: unknown): unknown[] => (Array.isArray(v) ? (v as unknown[]) : []);

export function parseInfo(body: unknown): AssistantInfo {
  if (!isRecord(body)) throw new Error('Unexpected /api/assistant response');
  const f = fieldsOf<Schemas['AssistantInfo']>(body);
  return {
    enabled: f('enabled') === true,
    models: list(f('models'))
      .filter(isRecord)
      .flatMap((m) => {
        const id = MODEL_IDS.find((x) => x === m['id']);
        return id === undefined ? [] : [{ id, label: String(m['label']) }];
      }),
  };
}

export function parseTranslate(body: unknown): TranslateResult {
  if (!isRecord(body)) throw new Error('Unexpected translate response');
  const f = fieldsOf<Schemas['TranslateResponse']>(body);
  const t = f('translation');
  if (!isRecord(t)) throw new Error('Unexpected translate response');
  const g = fieldsOf<Schemas['Translation']>(t);
  const strategy = g('strategy') === null ? null : parseStrategy(g('strategy'));
  if (strategy !== null && strategy.kind !== 'rules') throw new Error('Unexpected strategy');
  // The backend checked the answer (the strategy model, the run); these are its own types.
  return {
    translation: {
      understood: String(g('understood')),
      assumptions: list(g('assumptions')).map(String),
      questions: list(g('questions')).map(String),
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
