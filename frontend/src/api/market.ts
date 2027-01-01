import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

import { setSymbolNames } from '../components/symbolName.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';
import { useLiveStore, withLivePrice } from './live.ts';
import { activeWatchlist, useShownWatchlists } from './watchlists.ts';

/** One symbol of the curated universe (GET /api/symbols). */
export interface SymbolInfo {
  symbol: string;
  display: string;
  name: string;
  type: string;
  group: string;
  exchange: string;
  hasVolume: boolean;
  decimals: number;
  currency: string;
  /** Exchange time zone (IANA), e.g. 'America/New_York'. */
  timezone: string;
  /** Local 'HH:MM' start of a session spanning midnight (futures, forex), else null. */
  sessionStart: string | null;
  /** Local 'HH:MM-HH:MM' weekday session when not the US 09:30-16:00 (TASE), else null. */
  cashHours: string | null;
  /** Local 'HH:MM-HH:MM' Friday session when it differs, else null. */
  fridayHours: string | null;
  /** Bars to the second exist (Alpaca's trades: a US stock or ETF with Alpaca on). */
  hasSeconds: boolean;
  /** Extended-hours bars exist (a US stock or ETF, 1m to 30m). */
  hasExtendedHours: boolean;
  /** GICS sector of a stock, or the sector a sector ETF holds (E0). */
  sector: string | null;
  /** Industry of a stock, e.g. 'Semiconductors'. */
  industry: string | null;
  /** One line on what the symbol is. */
  about: string | null;
  /** A pair symbol's two market symbols (LP7); null or absent for any other symbol. */
  legs?: string[] | null;
  /** A pair's sessions: its first leg's calendar (LP11); absent for any other symbol. */
  calendar?: Schemas['SymbolInfo']['calendar'];
}

/** "Semiconductors · Information Technology: GPUs and AI accelerators…", or null. */
export function symbolLine(info: SymbolInfo): string | null {
  const where = [info.industry, info.sector].filter(Boolean).join(' · ');
  return [where, info.about].filter(Boolean).join(': ') || null;
}

/** Last close vs previous close (GET /api/quotes). */
export interface Quote {
  symbol: string;
  time: string | null;
  last: number | null;
  /** The close `change` is from, its day, and whose bars both are (WV8). */
  previous: number | null;
  previousTime: string | null;
  source: string | null;
  /** When `last` is a live trade: its time (UTC seconds). */
  liveAt: number | null;
  change: number | null;
  changePct: number | null;
  stale: boolean;
  error: string | null;
  /** Nothing cached yet: the backfill queue is downloading its history (E1). */
  pending: boolean;
  /** The last 20 daily closes, oldest first. */
  spark: number[];
  dayLow: number | null;
  dayHigh: number | null;
  low52w: number | null;
  high52w: number | null;
}

function str(value: unknown, field: string): string {
  if (typeof value !== 'string') throw new Error(`Expected string for ${field}`);
  return value;
}

function numOrNull(value: unknown, field: string): number | null {
  if (value === null) return null;
  if (typeof value !== 'number') throw new Error(`Expected number or null for ${field}`);
  return value;
}

function strOrNull(value: unknown, field: string): string | null {
  return value === null ? null : str(value, field);
}

/** A number, or null when missing or null (fields added later than the first API version). */
function optionalNum(value: unknown): number | null {
  return typeof value === 'number' ? value : null;
}

function optionalStr(value: unknown): string | null {
  return typeof value === 'string' ? value : null;
}

function list(body: unknown, what: string): unknown[] {
  if (!Array.isArray(body)) throw new Error(`Unexpected ${what} response`);
  return body as unknown[];
}

export function parseSymbols(body: unknown): SymbolInfo[] {
  return list(body, '/api/symbols').map((item) => {
    if (!isRecord(item)) throw new Error('Unexpected symbol entry');
    const field = fieldsOf<Schemas['SymbolInfo']>(item);
    const decimals = field('decimals');
    return {
      symbol: str(field('symbol'), 'symbol'),
      display: str(field('display'), 'display'),
      name: str(field('name'), 'name'),
      type: str(field('type'), 'type'),
      group: str(field('group'), 'group'),
      exchange: str(field('exchange'), 'exchange'),
      hasVolume: field('has_volume') === true,
      decimals: typeof decimals === 'number' ? decimals : 2,
      currency: typeof field('currency') === 'string' ? str(field('currency'), 'currency') : 'USD',
      timezone:
        typeof field('timezone') === 'string'
          ? str(field('timezone'), 'timezone')
          : 'America/New_York',
      sessionStart:
        typeof field('session_start') === 'string'
          ? str(field('session_start'), 'session_start')
          : null,
      cashHours:
        typeof field('cash_hours') === 'string' ? str(field('cash_hours'), 'cash_hours') : null,
      fridayHours:
        typeof field('friday_hours') === 'string'
          ? str(field('friday_hours'), 'friday_hours')
          : null,
      hasSeconds: field('has_seconds') === true,
      hasExtendedHours: field('has_extended_hours') === true,
      sector: typeof field('sector') === 'string' ? str(field('sector'), 'sector') : null,
      industry: typeof field('industry') === 'string' ? str(field('industry'), 'industry') : null,
      about: typeof field('about') === 'string' ? str(field('about'), 'about') : null,
      legs: Array.isArray(field('legs')) ? (field('legs') as string[]) : null,
      calendar: (field('calendar') as Schemas['SymbolInfo']['calendar']) ?? null,
    };
  });
}

export function parseQuotes(body: unknown): Quote[] {
  return list(body, '/api/quotes').map((item) => {
    if (!isRecord(item)) throw new Error('Unexpected quote entry');
    const field = fieldsOf<Schemas['QuoteOut']>(item);
    return {
      symbol: str(field('symbol'), 'symbol'),
      time: strOrNull(field('time'), 'time'),
      last: numOrNull(field('last'), 'last'),
      previous: optionalNum(field('previous')),
      previousTime: optionalStr(field('previous_time')),
      source: optionalStr(field('source')),
      liveAt: null,
      change: numOrNull(field('change'), 'change'),
      changePct: numOrNull(field('change_pct'), 'change_pct'),
      stale: field('stale') === true,
      error: strOrNull(field('error'), 'error'),
      pending: field('pending') === true,
      spark: Array.isArray(field('spark'))
        ? (field('spark') as unknown[]).filter((v): v is number => typeof v === 'number')
        : [],
      dayLow: optionalNum(field('day_low')),
      dayHigh: optionalNum(field('day_high')),
      low52w: optionalNum(field('low_52w')),
      high52w: optionalNum(field('high_52w')),
    };
  });
}

/** While a shown symbol's history is still downloading: its row fills within seconds. */
const PENDING_POLL_MS = 3000;

/** The names are of the data, wherever it came from (the phone's own keeping, PH4). */
const named = (symbols: SymbolInfo[]) => {
  setSymbolNames(symbols);
  return symbols;
};

export function useSymbols() {
  return useQuery({
    queryKey: ['symbols'],
    queryFn: ({ signal }) => apiGet('/symbols', parseSymbols, { signal }),
    select: named,
    staleTime: Infinity,
  });
}

/** Quotes for `symbols`, read from the cache, every Settings › Market data › Watchlist prices
 *  every (a minute by default, DEF5): a symbol with no history yet is `pending` while the
 *  backfill queue downloads it (E1), and the poll is quicker until none is. Keyed by the set, not
 *  its order: another symbol charted from the same list asks nothing again (FL1). `background`
 *  keeps it going while the window is hidden. */
export function useQuotes(symbols: readonly string[], background = false) {
  const every = useSettingsStore((s) => s.marketData.quotes_s) * 1000;
  return useQuery({
    queryKey: ['quotes', [...symbols].sort()],
    queryFn: ({ signal }) =>
      apiGet(`/quotes?symbols=${encodeURIComponent(symbols.join(','))}`, parseQuotes, { signal }),
    enabled: symbols.length > 0,
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.some((q) => q.pending) === true ? PENDING_POLL_MS : every,
    refetchIntervalInBackground: background,
    staleTime: 30_000,
  });
}

/** One symbol's quote with its live price (null asks nothing): the window's title, also while the
 *  window is hidden, and an alert on a symbol that is not on the chart (FL1). */
export function useSymbolQuote(symbol: string | null, background = false) {
  const query = useQuotes(symbol === null ? [] : [symbol], background);
  const tick = useLiveStore((s) => (symbol === null ? undefined : s.prices[symbol]));
  // By symbol: while the next one loads, the answer held is still the last one's.
  const quote = query.data?.find((q) => q.symbol === symbol);
  return { ...query, data: quote && withLivePrice(quote, tick, query.dataUpdatedAt / 1000) };
}

/**
 * Quotes of the charted symbol and the shown watchlist (one shared query for the watchlist, the
 * card and the tape), each with its live price where one is streaming (A3). Not the whole
 * universe: a symbol's quote puts it at the head of the backfill queue (E0, E1).
 */
export function useShownQuotes() {
  const chartSymbol = useChartStore((s) => s.symbol);
  const lists = useShownWatchlists();
  const activeName = useWatchlistStore((s) => s.active);
  const symbols = useMemo(() => {
    if (lists === undefined) return []; // one request once the lists are in, not two
    const listed = activeWatchlist(lists, activeName)?.sections.flatMap((s) => s.symbols);
    return [...new Set([chartSymbol, ...(listed ?? [])])];
  }, [chartSymbol, lists, activeName]);
  return useLiveQuotes(symbols);
}

/** Quotes of `symbols`, each with its live price where one is streaming. */
export function useLiveQuotes(symbols: readonly string[]) {
  const query = useQuotes(symbols);
  const prices = useLiveStore((s) => s.prices);
  // A live price holds against the poll it is compared with: by the poll's own time.
  const { data: polled, dataUpdatedAt } = query;
  const data = useMemo(
    () => polled?.map((q) => withLivePrice(q, prices[q.symbol], dataUpdatedAt / 1000)),
    [polled, prices, dataUpdatedAt],
  );
  return { ...query, data };
}

/** Group symbols into watchlist sections, keeping universe order. */
export function groupSymbols(symbols: readonly SymbolInfo[]): [string, SymbolInfo[]][] {
  const groups = new Map<string, SymbolInfo[]>();
  for (const info of symbols) {
    const members = groups.get(info.group) ?? [];
    members.push(info);
    groups.set(info.group, members);
  }
  return [...groups.entries()];
}
