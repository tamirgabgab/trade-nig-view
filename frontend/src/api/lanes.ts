import { useQuery } from '@tanstack/react-query';

import { barSeconds } from '../chart/visibleRange.ts';
import type { Bar } from './bars.ts';
import { apiPost, isRecord, type Schemas } from './client.ts';

/**
 * The Logic analyzer (LK9, ADR 0220), `POST /api/lanes`: a watcher's rule or an Expression
 * indicator's as 0/1 lanes over the chart's bars, with its firings. The backend evaluates it (the
 * watcher's own verdicts, the board's reader); the page only lines the bars up by time.
 */
export type Lanes = Schemas['LanesResponse'];
export type Lane = Schemas['Lane'];
export type LaneMark = Schemas['LaneMark'];
export type LanesBody = Schemas['LanesRequest'];

function parseLanes(body: unknown): Lanes {
  if (isRecord(body) && Array.isArray(body['time']) && Array.isArray(body['lanes']))
    return body as unknown as Lanes; // the server's model, served as typed
  throw new Error('Unexpected /api/lanes response');
}

/** A closed bar brings its mark and its values without a new bar on the chart (a day's bar closes
 *  hours before the next one starts). */
const REFRESH_MS = 60_000;

const sameRule = (a: LanesBody, b: LanesBody) =>
  a.symbol === b.symbol && JSON.stringify(a.of) === JSON.stringify(b.of);

/** The lanes of `body` (null: nothing asked). `fired`: the watcher's newest firing, so a new one
 *  is read at once; `live` false (a replay): not read again. */
export function useLanes(body: LanesBody | null, fired: number, live: boolean) {
  return useQuery({
    queryKey: ['lanes', body, fired],
    queryFn: ({ signal }) => apiPost('/lanes', body, parseLanes, { signal }),
    enabled: body !== null,
    // A fold or a new bar keeps the lanes on screen until the new ones are in.
    placeholderData: (previous, query) => {
      const asked = query?.queryKey[1] as LanesBody | null | undefined;
      return asked != null && body !== null && sameRule(asked, body) ? previous : undefined;
    },
    staleTime: REFRESH_MS,
    refetchInterval: live ? REFRESH_MS : false,
    retry: 1,
  });
}

/** For each of the chart's bars its place in the lanes' (undefined: the rule has no such bar). */
export function placesOf(bars: readonly Bar[], times: Lanes['time']): (number | undefined)[] {
  const place = new Map(times.map((t, i) => [t, i]));
  return bars.map((bar) => place.get(bar.time));
}

/** The first and last bar the lanes are asked for. */
export function spanOf(bars: readonly Bar[]): { start: number; end: number } | null {
  const [first, last] = [bars[0], bars.at(-1)];
  return first === undefined || last === undefined
    ? null
    : { start: barSeconds(first.time), end: barSeconds(last.time) };
}
