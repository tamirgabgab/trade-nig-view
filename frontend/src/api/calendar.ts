import { useQuery } from '@tanstack/react-query';

import { apiGet, isRecord, type Schemas } from './client.ts';

/**
 * The calendar (LP1, ADR 0150): the exchanges' days off, the Bank of Israel's decisions, the main US
 * releases (DH3), Israel's half-year tax dates, and the symbols' earnings, dividends and splits, read
 * from what the backend holds. A symbol not read today is `pending`: the backend reads it in the background, and the query asks again.
 */
export type CalendarEvent = Schemas['CalendarEventOut'];
export type CalendarResponse = Schemas['CalendarResponse'];
export type EventKind = CalendarEvent['kind'];

export const EVENT_KINDS: readonly EventKind[] = [
  'earnings',
  'dividend',
  'split',
  'early_close',
  'holiday',
  'boi_rate',
  'us_macro',
  'tax_date',
];

/** How long a pending answer waits before it is asked again. */
const PENDING_MS = 30_000;

function parse(body: unknown): CalendarResponse {
  if (!isRecord(body) || !Array.isArray(body['events'])) {
    throw new Error('Unexpected calendar response');
  }
  return body as unknown as CalendarResponse;
}

export interface CalendarQuery {
  start: string;
  end: string;
  /** Null: every watchlist's symbols. */
  symbols: readonly string[] | null;
  kinds?: readonly EventKind[] | undefined;
}

function calendarPath({ start, end, symbols, kinds }: CalendarQuery, file = ''): string {
  const query = new URLSearchParams({ start, end });
  if (symbols !== null) query.set('symbols', symbols.join(','));
  for (const kind of kinds ?? []) query.append('kinds', kind);
  return `/calendar${file}?${query.toString()}`;
}

/** The same events as an iCalendar file to download (SA1). */
export const calendarIcsUrl = (request: CalendarQuery) => `/api${calendarPath(request, '.ics')}`;

export function useCalendar(request: CalendarQuery, enabled = true) {
  const path = calendarPath(request);
  return useQuery({
    queryKey: ['calendar', path],
    queryFn: ({ signal }) => apiGet(path, parse, { signal }),
    enabled,
    staleTime: 5 * 60_000,
    refetchInterval: (query) => ((query.state.data?.pending.length ?? 0) > 0 ? PENDING_MS : false),
  });
}
