import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { ApiError, apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';

/**
 * Sector research (E2, ADR 0067): returns by sector and period, each symbol against its
 * reference, and one pair's relative strength bar by bar. The groups come from the backend (the
 * universe's sectors): nothing here lists a sector or a symbol.
 */

export type Basis = Schemas['SectorReturns']['basis'];
/** Bars of the relative strength's trend where the page does not let it be chosen. */
export const TREND_WINDOW = 63;
export type Trend = 'up' | 'down' | 'flat';

export interface ReturnRow {
  symbol: string;
  display: string;
  name: string;
  /** Its last daily bar: the returns are as of it. */
  last: string | null;
  /** By period, as a fraction; null where its history does not reach the period's start. */
  returns: Record<string, number | null>;
  /** Its return less its reference's; null without a reference. */
  relative: Record<string, number | null> | null;
  /** The fitted change of its relative strength over the window. */
  trend: number | null;
  direction: Trend | null;
}

export interface SectorGroup {
  name: string;
  benchmark: ReturnRow | null;
  members: ReturnRow[];
  /** The benchmark is an index: members are set against it by price return on both sides. */
  priceOnly: boolean;
}

export interface SectorReturns {
  periods: string[];
  window: number;
  market: ReturnRow | null;
  groups: SectorGroup[];
  /** Symbols whose daily bars are still downloading. */
  missing: string[];
  /** Symbols with no bars and none coming (the download failed). */
  failed: string[];
}

const text = (v: unknown): string => (typeof v === 'string' ? v : '');
const textOrNull = (v: unknown): string | null => (typeof v === 'string' ? v : null);
const numOrNull = (v: unknown): number | null => (typeof v === 'number' ? v : null);
const TRENDS: readonly Trend[] = ['up', 'down', 'flat'];
const trendOrNull = (v: unknown): Trend | null => TRENDS.find((t) => t === v) ?? null;

function numbers(value: unknown): Record<string, number | null> | null {
  if (!isRecord(value)) return null;
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, numOrNull(v)]));
}

function parseRow(value: unknown): ReturnRow | null {
  if (!isRecord(value)) return null;
  const field = fieldsOf<Schemas['ReturnRow']>(value);
  return {
    symbol: text(field('symbol')),
    display: text(field('display')),
    name: text(field('name')),
    last: textOrNull(field('last')),
    returns: numbers(field('returns')) ?? {},
    relative: numbers(field('relative')),
    trend: numOrNull(field('trend')),
    direction: trendOrNull(field('direction')),
  };
}

const rows = (value: unknown): ReturnRow[] =>
  Array.isArray(value) ? value.map(parseRow).filter((r) => r !== null) : [];

export function parseSectorReturns(body: unknown): SectorReturns {
  if (!isRecord(body) || !Array.isArray(body['groups'])) {
    throw new Error('Unexpected /api/sectors/returns response');
  }
  const field = fieldsOf<Schemas['SectorReturns']>(body);
  const periods = field('periods');
  const strings = (v: unknown) => (Array.isArray(v) ? v.map(text) : []);
  return {
    periods: Array.isArray(periods) ? periods.map(text) : [],
    window: numOrNull(field('window')) ?? 0,
    market: parseRow(field('market')),
    groups: (body['groups'] as unknown[]).filter(isRecord).map((item) => {
      const group = fieldsOf<Schemas['SectorGroup']>(item);
      return {
        name: text(group('name')),
        benchmark: parseRow(group('benchmark')),
        members: rows(group('members')),
        priceOnly: group('price_only') === true,
      };
    }),
    missing: strings(field('missing')),
    failed: strings(field('failed')),
  };
}

/** The heatmap's numbers; asked again every few seconds while a symbol is still downloading. */
export function useSectorReturns(basis: Basis, window: number) {
  return useQuery({
    queryKey: ['sectors', 'returns', basis, window],
    queryFn: ({ signal }) =>
      apiGet(
        `/sectors/returns?${new URLSearchParams({ basis, window: String(window) }).toString()}`,
        parseSectorReturns,
        { signal },
      ),
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    refetchInterval: (query) => ((query.state.data?.missing.length ?? 0) > 0 ? 3000 : 5 * 60_000),
  });
}

export interface Strength {
  symbol: string;
  benchmark: string;
  /** 'price' whatever was asked when either side is an index. */
  basis: Basis;
  window: number;
  /** Two currencies: both were taken to US dollars. */
  inDollars: boolean;
  /** The days both have, 'YYYY-MM-DD'. */
  time: string[];
  /** 100 at the first day. */
  rs: (number | null)[];
  trend: (number | null)[];
  direction: Trend | null;
}

export function parseStrength(body: unknown): Strength {
  if (!isRecord(body) || !Array.isArray(body['time']) || !Array.isArray(body['rs'])) {
    throw new Error('Unexpected /api/sectors/strength response');
  }
  const field = fieldsOf<Schemas['StrengthResponse']>(body);
  const trend = field('trend');
  return {
    symbol: text(field('symbol')),
    benchmark: text(field('benchmark')),
    basis: field('basis') === 'price' ? 'price' : 'total',
    window: numOrNull(field('window')) ?? 0,
    inDollars: field('in_dollars') === true,
    time: (body['time'] as unknown[]).map(text),
    rs: (body['rs'] as unknown[]).map(numOrNull),
    trend: Array.isArray(trend) ? trend.map(numOrNull) : [],
    direction: trendOrNull(field('direction')),
  };
}

export interface StrengthQuery {
  symbol: string;
  /** '' for the symbol's own reference (its sector's ETF, or the market). */
  benchmark: string;
  basis: Basis;
  window: number;
  /** Rebase at the first day from it; '' for the whole history. */
  since: string;
}

/** One symbol against a benchmark, bar by bar. */
export function useStrength(query: StrengthQuery) {
  const { symbol, benchmark, basis, window, since } = query;
  return useQuery({
    queryKey: ['sectors', 'strength', symbol, benchmark, basis, window, since],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ symbol, basis, window: String(window) });
      if (benchmark !== '') params.set('benchmark', benchmark);
      if (since !== '') params.set('since', since);
      return apiGet(`/sectors/strength?${params.toString()}`, parseStrength, { signal });
    },
    enabled: symbol !== '',
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    retry: false,
    // 503: a side's bars (or the exchange rate's) are still downloading; ask again by itself.
    refetchInterval: (q) =>
      q.state.error instanceof ApiError && q.state.error.status === 503 ? 3000 : false,
  });
}
