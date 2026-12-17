import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { apiDelete, apiGet, apiPost, apiPut, isRecord, type Schemas } from './client.ts';
import type { JobWatch } from './jobs.ts';

/** The free screener (LP9, ADR 0161): its filters, saved screens and a run's result. */
export type ScreenFilters = Schemas['ScreenFilters'];
export type ScreenSource = Schemas['ScreenSource'];
export interface ScreenBody {
  filters: ScreenFilters;
  source: ScreenSource;
}
export type ScreenResult = Schemas['ScreenResult'];
export type ScreenColumn = Schemas['Column'];
export type ScreenHit = Schemas['ScreenHit'];
export type ScreenFields = Schemas['ScreenFields'];
export type ScreenFieldInfo = Schemas['FieldInfo'];
export type SavedScreen = Schemas['ScreenDocument'];
/** A screen as the settings file and an Undo carry it. */
export interface NamedScreen extends ScreenBody {
  name: string;
}

export const SCREENS_KEY = ['screens'] as const;
const path = (name: string) => `/screens/${encodeURIComponent(name)}`;

/** The API checks every body; these only make sure the shape is the expected one. */
// eslint-disable-next-line @typescript-eslint/no-unnecessary-type-parameters -- T is the caller's
function shaped<T>(field: string, what: string): (body: unknown) => T {
  return (body) => {
    if (!isRecord(body) || !(field in body)) throw new Error(`Unexpected ${what} response`);
    return body as T;
  };
}
const parseList = (body: unknown) =>
  shaped<{ screens: SavedScreen[] }>('screens', 'screens')(body).screens;
const parseOne = shaped<SavedScreen>('filters', 'screen');
const parseResult = shaped<ScreenResult>('columns', 'screen run');
const parseJob = shaped<{
  id: string;
  state: string;
  done_pct: number;
  left_seconds?: number | null;
}>('state', 'job');

export function useScreenFields() {
  return useQuery({
    queryKey: ['screens', 'fields'],
    queryFn: ({ signal }) =>
      apiGet('/screens/fields', shaped<ScreenFields>('fields', 'fields'), { signal }),
    staleTime: Infinity,
  });
}

export type FieldValues = Schemas['FieldValues'];
/** While a symbol is computed for the first time, and then (each value is up to 5 min old). */
const VALUES_PENDING_MS = 2_000;
const VALUES_EVERY_MS = 60_000;

/**
 * The screener's `fields` of every symbol, in one request for the whole list (XY4's watchlist
 * columns); none while no field is asked. Keyed by the sets, not their order: a drag or a sort
 * asks nothing again. The previous values stay on screen while a refresh runs.
 */
export function useFieldValues(symbols: readonly string[], fields: readonly string[]) {
  const asked = [...new Set(symbols)].sort();
  const wanted = [...new Set(fields)].sort();
  return useQuery({
    queryKey: ['screens', 'values', asked, wanted],
    queryFn: ({ signal }) =>
      apiGet(
        `/screens/values?symbols=${encodeURIComponent(asked.join(','))}${wanted
          .map((f) => `&fields=${f}`)
          .join('')}`,
        (body: unknown) => {
          if (!Array.isArray(body)) throw new Error('Unexpected field values response');
          return body as FieldValues[];
        },
        { signal },
      ),
    enabled: asked.length > 0 && wanted.length > 0,
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.some((v) => v.pending) === true ? VALUES_PENDING_MS : VALUES_EVERY_MS,
    staleTime: 30_000,
  });
}

export const fetchScreens = (signal?: AbortSignal) =>
  apiGet('/screens', parseList, signal === undefined ? undefined : { signal });

/** Every saved screen, by name, each with its last whole run while its filters are the same. */
export function useScreens() {
  return useQuery({
    queryKey: SCREENS_KEY,
    queryFn: ({ signal }) => fetchScreens(signal),
    staleTime: Infinity,
  });
}

const bodyOf = (s: ScreenBody): ScreenBody => ({ filters: s.filters, source: s.source });

export const saveScreen = (name: string, revision: number, body: ScreenBody) =>
  apiPut(path(name), { ...bodyOf(body), revision }, parseOne);

export const renameScreen = (name: string, to: string, revision: number) =>
  apiPost(`${path(name)}/rename`, { name: to, revision }, parseOne);

export const deleteScreen = (name: string, revision: number) => apiDelete(path(name), revision);

/** Put these screens in, merged by name (an import, an Undo); every screen after it. */
export const importScreens = (screens: readonly NamedScreen[]) =>
  apiPost(
    '/screens/import',
    { screens: screens.map((s) => ({ name: s.name, ...bodyOf(s) })) },
    parseList,
  );

/** The screens for an export file: each one's name, filters and source (not its result). */
export const namedScreens = (screens: readonly SavedScreen[]): NamedScreen[] =>
  screens.map((s) => ({ name: s.name, ...bodyOf(s) }));

/** A settings file's screens (LP9): the ones with a name, filters and a source, and how many
 *  others were left out; null for a file without screens (any from before). */
export function fileScreens(file: unknown): { screens: NamedScreen[]; dropped: number } | null {
  const raw = isRecord(file) ? file['screens'] : undefined;
  if (!Array.isArray(raw)) return null;
  const screens = (raw as unknown[]).filter(
    (s): s is NamedScreen =>
      isRecord(s) &&
      typeof s['name'] === 'string' &&
      isRecord(s['filters']) &&
      isRecord(s['source']),
  );
  return { screens, dropped: raw.length - screens.length };
}

const POLL_MS = 400;
const pause = () =>
  new Promise<void>((resolve) => {
    setTimeout(resolve, POLL_MS);
  });

/**
 * Run a screen as a background job: its progress as it moves; aborting `signal` stops it, and
 * the run still resolves, with the symbols it reached (`partial`).
 */
export async function runScreen(
  body: ScreenBody & { name?: string | null },
  { onProgress, signal }: JobWatch = {},
): Promise<ScreenResult> {
  let job = await apiPost('/screens/run', body, parseJob);
  let stopped = false;
  while (job.state === 'running') {
    await pause();
    if (signal?.aborted === true && !stopped) {
      stopped = true;
      await apiDelete(`/planner/jobs/${job.id}`).catch(() => undefined);
    }
    job = await apiGet(`/planner/jobs/${job.id}`, parseJob);
    onProgress?.({ donePct: job.done_pct, leftSeconds: job.left_seconds ?? null });
  }
  return apiGet(`/screens/jobs/${job.id}`, parseResult);
}
