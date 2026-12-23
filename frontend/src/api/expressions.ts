import { useQuery } from '@tanstack/react-query';
import { useContext } from 'react';

import type { Interval } from './bars.ts';
import { format, plural } from '../components/formatNumber.ts';
import { RememberedNames } from '../components/rememberedNames.ts';
import { apiDelete, apiGet, apiPost, apiPut, checked, type Schemas } from './client.ts';

/**
 * Expressions (NT3, ADR 0166): the live check of a text, and the saved ones a text names as
 * `$name`. The backend parses and checks every text; nothing here evaluates one.
 */
export type ExpressionCheck = Schemas['ExpressionCheck'];
export type SavedExpression = Schemas['ExpressionDocument'];
export type ExpressionList = Schemas['ExpressionList'];

export const EXPRESSIONS_KEY = ['expressions'] as const;
/** The longest text the language takes (`MAX_LENGTH`); the backend says so too. */
export const MAX_EXPRESSION = 500;

const path = (name: string) => `/expressions/${encodeURIComponent(name)}`;

const checkExpression = (
  text: string,
  interval: Interval,
  remembered: readonly string[],
  signal?: AbortSignal,
) =>
  apiPost(
    '/expressions/check',
    { text, interval, remembered },
    (body) => checked(body, 'ok', 'expression check') as ExpressionCheck,
    signal === undefined ? {} : { signal },
  );

/** The saved expressions by name, and the language's functions and names (for completion). */
export function useExpressions() {
  return useQuery({
    queryKey: EXPRESSIONS_KEY,
    queryFn: ({ signal }) =>
      apiGet(
        '/expressions',
        (body) => checked(body, 'expressions', 'expressions') as ExpressionList,
        { signal },
      ),
    staleTime: Infinity,
  });
}

export const saveExpression = (name: string, text: string, revision: number) =>
  apiPut(
    path(name),
    { text, revision },
    (body) => checked(body, 'text', 'expression') as SavedExpression,
  );

export const deleteExpression = (name: string, revision: number) => apiDelete(path(name), revision);

/** `text` with its `$name`s written out (what a rule stores), or an error that says where. */
export async function writtenOut(
  text: string,
  interval: Interval,
  /** Check a text with no `$name` too (it is returned as typed). */
  always = false,
  /** What a state machine's text may read as `@name` (LK14). */
  remembered: readonly string[] = [],
): Promise<string> {
  const saved = text.includes('$');
  if (!saved && !always) return text;
  const got = await checkExpression(text, interval, remembered);
  if (!got.ok || got.text == null) {
    const at = got.column == null ? '' : ` (column ${String(got.column)})`;
    throw new Error(`${text}${at}: ${got.message ?? 'not an expression'}`);
  }
  return saved ? got.text : text;
}

/** The backend's check of `text` on `interval`, once it has stopped changing (null: empty). */
export function useExpressionCheck(text: string, interval: Interval) {
  const remembered = useContext(RememberedNames);
  return useQuery({
    queryKey: [...EXPRESSIONS_KEY, 'check', text, interval, remembered],
    queryFn: ({ signal }) => checkExpression(text, interval, remembered, signal),
    enabled: text.trim() !== '',
    staleTime: Infinity,
  });
}

/** What a field shows under an expression: where and what is wrong, or what it is. */
export function checkLine(
  check: ExpressionCheck | undefined,
  want: 'bool' | 'any',
): { wrong: boolean; text: string } | null {
  if (check === undefined) return null;
  if (!check.ok) {
    const at = check.column == null ? '' : `Column ${format(check.column, 'count')}: `;
    return { wrong: true, text: `${at}${check.message ?? 'not an expression'}` };
  }
  if (want === 'bool' && check.kind !== 'bool')
    return { wrong: true, text: 'A number is not true or false: compare it (e.g. > 0)' };
  const what = check.kind === 'bool' ? 'True or false' : check.price ? 'A price' : 'A number';
  return { wrong: false, text: `${what}, from ${plural(check.lookback ?? 1, 'bar')}` };
}
