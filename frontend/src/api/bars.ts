import {
  keepPreviousData,
  useInfiniteQuery,
  useQueries,
  useQuery,
  useQueryClient,
  type InfiniteData,
} from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef } from 'react';

import type { BarTransform } from '../chart/chartTypes.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { addDays } from '../components/calendar.ts';

import { apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';

/** Bar intervals the chart offers, shortest first. */
export const INTERVALS = [
  '1s',
  '5s',
  '10s',
  '15s',
  '30s',
  '1m',
  '2m',
  '5m',
  '10m',
  '15m',
  '30m',
  '90m',
  '1h',
  '4h',
  '1D',
  '1W',
  '1M',
] as const satisfies readonly Schemas['Interval'][];
export type Interval = (typeof INTERVALS)[number];

export function isInterval(value: unknown): value is Interval {
  return typeof value === 'string' && (INTERVALS as readonly string[]).includes(value);
}

/** The minute intervals: their history is short (the provider keeps weeks), and they refresh. */
const isMinuteInterval = (interval: Interval) => interval.endsWith('m');
/** Bars to the second (built from Alpaca's trades): US stocks and ETFs only; they refresh too. */
export const isSecondInterval = (interval: Interval) => interval.endsWith('s');
/** Bars shorter than a day (seconds, minutes and hours): their history is limited. */
export const isIntraday = (interval: Interval) =>
  isSecondInterval(interval) || isMinuteInterval(interval) || interval.endsWith('h');

/**
 * The unit of a symbol's volume where it is not shares, named beside it (E5): a coin's daily and
 * longer bars are Yahoo's, in dollars over every exchange; its intraday bars are Alpaca's, in coins.
 */
/** The year a symbol's intraday history on Alpaca starts: 2016, a coin's 2021 (E5). */
export const historyStart = (type: string | undefined) => (type === 'crypto' ? '2021' : '2016');

/** Where a series came from, named: Alpaca's SIP for a stock, its crypto feed for a coin. */
export const sourceLabel = (source: string, type?: string) =>
  source === 'alpaca'
    ? type === 'crypto'
      ? 'Alpaca crypto'
      : 'Alpaca SIP'
    : source === 'yahoo'
      ? 'Yahoo'
      : source;

export const volumeUnit = (
  info: { type: string; display: string } | undefined,
  interval: Interval,
) => (info?.type !== 'crypto' ? '' : isIntraday(interval) ? info.display : 'USD');

/**
 * One OHLCV bar. Daily and longer bars carry the session date as 'YYYY-MM-DD'; intraday bars
 * (1m … 4h) carry UTC epoch seconds of the bar start.
 */
export type Bar = Schemas['Bar'];

/** GET /api/bars response (camelCase on the client side). */
export interface BarsData {
  symbol: string;
  interval: Interval;
  adjusted: boolean;
  /** Exchange time zone (IANA), e.g. 'America/New_York'. */
  timezone: string;
  source: string;
  stale: boolean;
  hasMoreBefore: boolean;
  warnings: string[];
  /** UTC seconds of the oldest bar of this interval that exists (before paging), or null. */
  historyStart: number | null;
  /** Intraday: days of this interval the provider keeps (older bars only where collected). */
  providerWindowDays: number | null;
  /**
   * UTC seconds of the first provisional bar: from it on the bars are Yahoo's (an Alpaca series
   * during the session, its SIP data 15 minutes behind) and drawn faded; null when all are final.
   */
  provisionalFrom: number | null;
  /** With the extended hours: [open, close] (UTC seconds) of each session's regular hours. */
  regularHours: [number, number][] | null;
  bars: Bar[];
}

/** Bars requested for the first screen: about 20 years of daily bars. */
const BARS_LIMIT = 5000;

function num(value: unknown, field: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error(`Expected a finite number for ${field}`);
  }
  return value;
}

function parseBar(item: unknown): Bar {
  if (!isRecord(item)) throw new Error('Unexpected bar entry');
  const field = fieldsOf<Schemas['Bar']>(item);
  const time = field('time');
  if (typeof time !== 'string' && !(typeof time === 'number' && Number.isInteger(time))) {
    throw new Error('Unexpected bar time');
  }
  return {
    time,
    open: num(field('open'), 'open'),
    high: num(field('high'), 'high'),
    low: num(field('low'), 'low'),
    close: num(field('close'), 'close'),
    volume: num(field('volume'), 'volume'),
  };
}

export function parseBars(body: unknown): BarsData {
  if (!isRecord(body)) throw new Error('Unexpected /api/bars response');
  const field = fieldsOf<Schemas['BarsResponse']>(body);
  const bars = field('bars');
  if (!Array.isArray(bars)) throw new Error('Unexpected /api/bars response');
  const interval = field('interval');
  if (!isInterval(interval)) throw new Error('Unexpected interval in /api/bars response');
  const warnings = field('warnings');
  const symbol = field('symbol');
  const source = field('source');
  const timezone = field('timezone');
  const historyStart = field('history_start');
  const windowDays = field('provider_window_days');
  const provisionalFrom = field('provisional_from');
  const regularHours = field('regular_hours');
  return {
    symbol: typeof symbol === 'string' ? symbol : '',
    interval,
    adjusted: field('adjusted') === true,
    timezone: typeof timezone === 'string' ? timezone : '',
    source: typeof source === 'string' ? source : '',
    stale: field('stale') === true,
    hasMoreBefore: field('has_more_before') === true,
    warnings: Array.isArray(warnings)
      ? (warnings as unknown[]).filter((w): w is string => typeof w === 'string')
      : [],
    historyStart: typeof historyStart === 'number' ? historyStart : null,
    providerWindowDays: typeof windowDays === 'number' ? windowDays : null,
    provisionalFrom: typeof provisionalFrom === 'number' ? provisionalFrom : null,
    regularHours: Array.isArray(regularHours)
      ? (regularHours as unknown[]).filter(
          (r): r is [number, number] =>
            Array.isArray(r) && r.length === 2 && r.every((x) => typeof x === 'number'),
        )
      : null,
    bars: (bars as unknown[]).map(parseBar),
  };
}

/** How often minute charts re-fetch their newest bars (the backend refreshes them after 60 s). */
const MINUTE_REFRESH_MS = 60_000;
/** Extra bars asked for on a refresh: more than a minute can add, so nothing is skipped. */
const REFRESH_EXTRA = 100;

type BarPages = InfiniteData<BarsData, number | undefined>;

/**
 * The newest page after a refresh: `latest` (the newest bars, from at least the old page's first
 * bar) cut to start at that first bar, so it meets the older pages without a gap or an overlap.
 */
export function withLatest(old: BarPages, latest: BarsData): BarPages {
  const first = old.pages[0]?.bars[0];
  if (first === undefined) return old;
  const from = barSeconds(first.time);
  const page = { ...latest, bars: latest.bars.filter((bar) => barSeconds(bar.time) >= from) };
  return { ...old, pages: [page, ...old.pages.slice(1)] };
}

/** Bars requested per older page when the user scrolls left. */
const OLDER_PAGE_LIMIT = 5000;

export interface BarsQuery {
  symbol: string;
  interval: Interval;
  adjusted: boolean;
  transform: BarTransform;
  /** With the extended hours (only where they exist: see `extendedHoursOn`). */
  extended?: boolean;
}

/** Intervals with extended trading hours (the backend's EXTENDED_INTERVALS). */
const EXTENDED_INTERVALS: readonly Interval[] = ['1m', '2m', '5m', '10m', '15m', '30m'];

/** ETH applies: switched on, an interval that has it, a symbol that trades outside the session. */
export const extendedHoursOn = (on: boolean, interval: Interval, symbolHasThem: boolean) =>
  on && symbolHasThem && EXTENDED_INTERVALS.includes(interval);

export function barsPath(
  { symbol, interval, adjusted, transform, extended = false }: BarsQuery,
  { limit = BARS_LIMIT, before }: { limit?: number; before?: number | undefined } = {},
): string {
  const query = new URLSearchParams({ symbol, interval, limit: String(limit) });
  if (!adjusted) query.set('adjusted', 'false');
  if (extended) query.set('extended', 'true');
  if (transform !== 'none') query.set('transform', transform);
  if (before !== undefined) query.set('before', String(before));
  return `/bars?${query.toString()}`;
}

/** Older bars first; pages arrive newest first (page 0 is the latest history). */
export function mergePages(pages: readonly BarsData[]): Bar[] {
  if (pages.length === 1) return pages[0]?.bars ?? [];
  return [...pages].reverse().flatMap((page) => page.bars);
}

/** The regular sessions of all pages, by open and without repeats (a session can span two). */
export function mergeSessions(pages: readonly BarsData[] | undefined): [number, number][] | null {
  if (pages?.[0]?.regularHours == null) return null;
  const byOpen = new Map<number, [number, number]>();
  for (const page of pages) for (const s of page.regularHours ?? []) byOpen.set(s[0], s);
  return [...byOpen.values()].sort((a, b) => a[0] - b[0]);
}

/** The `before=` cursor for the page older than `page`, or undefined when there is none. */
export function olderCursor(page: BarsData): number | undefined {
  const first = page.bars[0];
  return page.hasMoreBefore && first !== undefined ? barSeconds(first.time) : undefined;
}

export interface BarHistory {
  /** Newest page's metadata (symbol, interval, stale…); undefined before the first response. */
  data: BarsData | undefined;
  /** Every loaded bar, oldest first. */
  bars: Bar[];
  /** With the extended hours: the regular sessions of every loaded page (null without them). */
  regularHours: [number, number][] | null;
  hasOlder: boolean;
  loadOlder: () => void;
  isLoadingOlder: boolean;
  /** The last older page asked for failed (`loadOlder` tries it again). */
  olderFailed: boolean;
  /** Loading a new data set (first load or another symbol/interval/setting). */
  isLoading: boolean;
  isError: boolean;
  error: Error | null;
  refetch: () => void;
  /** Reload only the newest page (a live trade past the last bar: a new bar has begun). */
  refreshNewest: () => void;
}

/**
 * Bars of one symbol and interval, newest page first; `loadOlder` fetches the page before the
 * oldest loaded bar. The previous chart stays on screen while the next one loads
 * (`keepPreviousData`), so switching symbols does not flash an empty chart. With `live`, minute
 * charts refresh their newest page every minute (the forming bar moves).
 */
export function useBarHistory(query: BarsQuery, live = false): BarHistory {
  const extended = query.extended === true;
  const queryKey = [
    'bars',
    query.symbol,
    query.interval,
    query.adjusted,
    query.transform,
    extended,
  ];
  const result = useInfiniteQuery({
    queryKey,
    queryFn: ({ signal, pageParam }) =>
      apiGet(
        barsPath(query, {
          before: pageParam,
          limit: pageParam === undefined ? BARS_LIMIT : OLDER_PAGE_LIMIT,
        }),
        parseBars,
        { signal },
      ),
    initialPageParam: undefined as number | undefined,
    getNextPageParam: olderCursor,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  });
  // A minute chart refreshes only its newest page (a refetch would reload every older page).
  const client = useQueryClient();
  const { symbol, interval, adjusted, transform } = query;
  // An older page is added to the pages from before it loaded: a refresh that landed meanwhile is
  // lost, and runs again once the page is in.
  const refreshes = useRef(0);
  const refreshNewest = useCallback(() => {
    const key = ['bars', symbol, interval, adjusted, transform, extended];
    const newest = client.getQueryData<BarPages>(key)?.pages[0];
    if (newest === undefined) return;
    const path = barsPath(
      { symbol, interval, adjusted, transform, extended },
      { limit: newest.bars.length + REFRESH_EXTRA },
    );
    apiGet(path, parseBars).then(
      (latest) => {
        refreshes.current += 1;
        client.setQueryData<BarPages>(key, (old) => old && withLatest(old, latest));
      },
      () => undefined, // the next refresh tries again; the chart keeps its bars
    );
  }, [client, symbol, interval, adjusted, transform, extended]);
  useEffect(() => {
    if (!live || !(isMinuteInterval(interval) || isSecondInterval(interval))) return;
    const timer = setInterval(refreshNewest, MINUTE_REFRESH_MS);
    return () => {
      clearInterval(timer);
    };
  }, [live, interval, refreshNewest]);
  const pages = (result.data as BarPages | undefined)?.pages;
  const bars = useMemo(() => (pages === undefined ? [] : mergePages(pages)), [pages]);
  const regularHours = useMemo(() => mergeSessions(pages), [pages]);
  const { fetchNextPage, refetch } = result;
  return {
    data: pages?.[0],
    bars,
    regularHours,
    hasOlder: result.hasNextPage,
    loadOlder: () => {
      const before = refreshes.current;
      const older = () => fetchNextPage({ cancelRefetch: false });
      // While the loaded pages are read again it answers with them alone: asked for after them.
      const reading = result.isRefetching && !result.isPlaceholderData;
      void (reading ? older().then(older) : older()).then(() => {
        if (refreshes.current !== before) refreshNewest();
      });
    },
    isLoadingOlder: result.isFetchingNextPage,
    olderFailed: result.isFetchNextPageError,
    isLoading:
      (result.isFetching || result.isPaused) && // a phone's computer does not answer: still not here
      !result.isFetchingNextPage &&
      (result.isPlaceholderData || pages === undefined),
    // A failed older page only stops paging; the chart keeps what it has.
    isError: result.isError && !result.isFetchNextPageError,
    error: result.error,
    refetch: () => {
      void refetch();
    },
    refreshNewest,
  };
}

/** The weekly bars of a symbol's whole history (the ghost history backdrop); off when disabled. */
export function useWeeklyHistory(symbol: string, adjusted: boolean, enabled: boolean) {
  const query: BarsQuery = { symbol, interval: '1W', adjusted, transform: 'none' };
  return useQuery({
    queryKey: ['bars-weekly', symbol, adjusted],
    queryFn: ({ signal }) =>
      apiGet(barsPath(query, { limit: OLDER_PAGE_LIMIT }), parseBars, { signal }),
    enabled,
    staleTime: 3_600_000,
  });
}

/** A symbol's daily closes of its last `days` calendar days, oldest first (the quick look, QW6). */
export function useDailyCloses(symbol: string, days: number) {
  const query: BarsQuery = { symbol, interval: '1D', adjusted: true, transform: 'none' };
  return useQuery({
    queryKey: ['bars-closes', symbol, days],
    // A bar a day at most (crypto trades on all of them): no more bars than days are needed.
    queryFn: ({ signal }) => apiGet(barsPath(query, { limit: days }), parseBars, { signal }),
    select: ({ bars }) => {
      const from = addDays(String(bars.at(-1)?.time ?? '1970-01-01'), -days);
      return bars.filter((b) => String(b.time) >= from).map((b) => b.close);
    },
    staleTime: 5 * 60_000,
  });
}

const dataOf = (results: readonly { data?: BarsData | undefined }[]) => results.map((r) => r.data);

/** The bars of each compared symbol (same interval and adjustment, the plain closes), in order;
 *  undefined while one loads. The array keeps its identity while the data does. */
export function useCompareBars(symbols: readonly string[], interval: Interval, adjusted: boolean) {
  return useQueries({
    combine: dataOf,
    queries: symbols.map((symbol) => {
      const query: BarsQuery = { symbol, interval, adjusted, transform: 'none' };
      return {
        queryKey: ['bars-compare', symbol, interval, adjusted],
        queryFn: ({ signal }: { signal: AbortSignal }) =>
          apiGet(barsPath(query), parseBars, { signal }),
        staleTime: 60_000,
      };
    }),
  });
}
