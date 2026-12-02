import { useQueries, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import type { Interval } from './bars.ts';

/**
 * The spread pane (A2b, ADR 0055): the time-weighted quoted spread of each bar to the second, from
 * the SIP quotes. The backend downloads a five-minute chunk the first time it is asked, so the
 * chart asks one chunk at a time, the newest first, and the bars' own requests never wait behind
 * a queue of them.
 */

export interface SpreadBar {
  /** UTC seconds of the bar start, as the chart's bars. */
  time: number;
  cents: number;
  bps: number;
}

export const SPREAD_COLOR = '#26A69A';
/** Seconds of a chunk: the backend's CHUNK_S. */
export const CHUNK_S = 300;
const REFRESH_MS = 60_000;
/** The clock's tick while a chunk is recent: a refresh is due REFRESH_MS to REFRESH_MS + TICK_MS
 *  after a load. */
const TICK_MS = 15_000;
/** The backend stores a chunk whole once it ends 16 minutes (the SIP cut) before now. A load just
 *  before that is still partial, so its refresh (up to REFRESH_MS + TICK_MS later, and a minute
 *  for the download and the clocks) must still find the chunk recent. */
const RECENT_S = CHUNK_S + 16 * 60 + (REFRESH_MS + TICK_MS) / 1000 + 60;

export function parseSpread(body: unknown): SpreadBar[] {
  if (!isRecord(body) || !Array.isArray(body['bars'])) {
    throw new Error('Unexpected /api/spread response');
  }
  return (body['bars'] as unknown[]).filter(isRecord).map((item) => {
    const field = fieldsOf<Schemas['SpreadBar']>(item);
    return {
      time: Number(field('time')),
      cents: Number(field('cents')),
      bps: Number(field('bps')),
    };
  });
}

/** The chunks (start seconds) holding `times`, newest first. */
export function chunksOf(times: readonly number[]): number[] {
  const starts = new Set(times.map((t) => Math.floor(t / CHUNK_S) * CHUNK_S));
  return [...starts].sort((a, b) => b - a);
}

const key = (symbol: string, interval: Interval, chunk: number) =>
  ['spread', symbol, interval, chunk] as const;

/** Spread by bar start, and when each chunk was loaded (0: not yet). Keeps its identity while
 *  the data does. */
function combine(results: readonly { data?: SpreadBar[] | undefined; dataUpdatedAt: number }[]) {
  const byTime = new Map<number, SpreadBar>();
  for (const r of results) for (const bar of r.data ?? []) byTime.set(bar.time, bar);
  return { byTime, loadedAt: results.map((r) => (r.data === undefined ? 0 : r.dataUpdatedAt)) };
}

export interface Spread {
  byTime: ReadonlyMap<number, SpreadBar>;
  loaded: number;
  total: number;
  error: Error | null;
}

/** The spread of `chunks` (newest first), loaded one at a time while `enabled`. */
export function useSpread(
  symbol: string,
  interval: Interval,
  chunks: readonly number[],
  enabled: boolean,
): Spread {
  const { byTime, loadedAt } = useQueries({
    combine,
    // Readers only: they hold the chunks the loader below brings.
    queries: chunks.map((chunk) => ({
      queryKey: key(symbol, interval, chunk),
      queryFn: () => [] as SpreadBar[],
      enabled: false,
    })),
  });
  // The clock of the last tick (TICK_MS at most behind while a chunk is recent): a chunk that is
  // recent by it may be asked again.
  const [now, setNow] = useState(Date.now);
  const isRecent = (chunk: number) => chunk * 1000 > now - RECENT_S * 1000;
  const recent = enabled && isRecent(chunks[0] ?? 0);
  useEffect(() => {
    if (!recent) return;
    const timer = window.setInterval(() => {
      setNow(Date.now());
    }, TICK_MS);
    return () => {
      window.clearInterval(timer);
    };
  }, [recent]);
  const due = (chunk: number, i: number) => {
    const at = loadedAt[i] ?? 0;
    return at === 0 || (isRecent(chunk) && at < now - REFRESH_MS);
  };
  const next = enabled ? chunks.find(due) : undefined;
  const loader = useQuery({
    queryKey: key(symbol, interval, next ?? -1),
    queryFn: ({ signal }) => {
      const start = next ?? 0;
      const params = new URLSearchParams({
        symbol,
        interval,
        start: String(start),
        end: String(start + CHUNK_S - 1),
      });
      return apiGet(`/spread?${params.toString()}`, parseSpread, { signal });
    },
    enabled: next !== undefined,
    retry: false, // the backend already retries Alpaca with a backoff
  });
  return {
    byTime,
    loaded: loadedAt.filter((at) => at > 0).length,
    total: chunks.length,
    error: loader.error,
  };
}

/** Medians of the samples with a value (cents at the day's own prices). */
export interface SpreadCell {
  n: number;
  quotedCents: number | null;
  quotedBps: number | null;
  paidCents: number | null;
  paidBps: number | null;
}

/** The spread by time of day (ADR 0055): samples of past sessions, filled in the background. */
export interface SpreadProfile {
  spanS: number;
  recentDays: number;
  done: number;
  planned: number;
  running: boolean;
  queued: boolean;
  error: string | null;
  /** A coin's (E5): its marks are the UTC hours of every day, its samples from 2021. */
  utc: boolean;
  /** By mark: seconds from 09:30 New York of a full day (a coin: from midnight UTC); medians
   * over the recent sessions. */
  bySlot: (SpreadCell & { slot: number })[];
  byYear: (SpreadCell & { year: number })[];
}

const numOrNull = (v: unknown): number | null => (typeof v === 'number' ? v : null);

function cellOf(item: Record<string, unknown>): SpreadCell {
  const field = fieldsOf<Schemas['SpreadSlot']>(item);
  return {
    n: Number(field('n')),
    quotedCents: numOrNull(field('quoted_cents')),
    quotedBps: numOrNull(field('quoted_bps')),
    paidCents: numOrNull(field('paid_cents')),
    paidBps: numOrNull(field('paid_bps')),
  };
}

function parseSpreadProfile(body: unknown): SpreadProfile {
  if (!isRecord(body) || !Array.isArray(body['by_slot']) || !Array.isArray(body['by_year'])) {
    throw new Error('Unexpected /api/spread/profile response');
  }
  const field = fieldsOf<Schemas['SpreadProfileResponse']>(body);
  const error = field('error');
  return {
    spanS: Number(field('span_s')),
    recentDays: Number(field('recent_days')),
    done: Number(field('done')),
    planned: Number(field('planned')),
    running: field('running') === true,
    queued: field('queued') === true,
    error: typeof error === 'string' ? error : null,
    utc: field('utc') === true,
    bySlot: (body['by_slot'] as unknown[])
      .filter(isRecord)
      .map((item) => ({ ...cellOf(item), slot: Number(item['slot']) })),
    byYear: (body['by_year'] as unknown[])
      .filter(isRecord)
      .map((item) => ({ ...cellOf(item), year: Number(item['year']) })),
  };
}

const profilePath = (symbol: string) =>
  `/spread/profile?${new URLSearchParams({ symbol }).toString()}`;

const profileKey = (symbol: string) => ['spread-profile', symbol] as const;

/** The table of `symbol`, read again every few seconds while it fills. */
export function useSpreadProfile(symbol: string) {
  return useQuery({
    queryKey: profileKey(symbol),
    queryFn: ({ signal }) => apiGet(profilePath(symbol), parseSpreadProfile, { signal }),
    enabled: symbol !== '',
    retry: false,
    refetchInterval: (query) =>
      query.state.data?.running === true || query.state.data?.queued === true ? 5_000 : false,
  });
}

/** While `enabled`, start (or go on with) the table of `symbol`, before any symbol asked earlier;
 *  the answer feeds `useSpreadProfile`, so an open Data quality tab starts following the run. */
export function useRequestSpreadProfile(symbol: string, enabled: boolean): void {
  const client = useQueryClient();
  useEffect(() => {
    if (!enabled) return;
    apiPost(profilePath(symbol), null, parseSpreadProfile)
      .then((profile) => {
        client.setQueryData(profileKey(symbol), profile);
      })
      .catch(() => undefined);
  }, [client, symbol, enabled]);
}
