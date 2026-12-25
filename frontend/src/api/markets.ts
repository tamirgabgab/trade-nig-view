import { useQuery } from '@tanstack/react-query';
import { useMemo } from 'react';

import { apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';
import { liveTick, useLiveStore, type LiveTick } from './live.ts';

/**
 * The market overview (G5, ADR 0084): the index tiles, every sector's stocks with the day's
 * change and their returns, each market's breadth and the last session's headlines, read from the
 * cache every minute; the US stocks and ETFs priced live where the stream has them (A3). The macro
 * values are a query of their own: they may be refreshed from the network.
 */

export interface MarketQuote {
  symbol: string;
  display: string;
  name: string;
  /** Its last daily bar, 'YYYY-MM-DD': its returns and its volume are of it. */
  time: string | null;
  /** The session its last price and its change are of: its last bar's, or a live trade's. */
  session: string | null;
  last: number | null;
  previous: number | null;
  /** last / previous - 1, as a fraction. */
  change: number | null;
  /** Its last price is a live trade. */
  live: boolean;
}

export interface IndexTile extends MarketQuote {
  /** The last 20 daily closes, oldest first. */
  spark: number[];
  /** The ETF that tracks it, priced live. */
  proxy: MarketQuote | null;
}

export interface Returns extends MarketQuote {
  /** By period, as a fraction; null where its history does not reach the period's start. */
  returns: Record<string, number | null>;
}

export interface StockRow extends Returns {
  sector: string;
  /** Its last bar's volume over the mean of the 20 sessions before it. */
  volumeRatio: number | null;
  /** The last 20 daily closes, oldest first. */
  spark: number[];
}

export interface MarketGroup {
  name: string;
  /** 'US' or 'Tel Aviv'. */
  market: string;
  benchmark: Returns | null;
  members: StockRow[];
}

export interface MarketBreadth {
  name: string;
  /** Its stocks' newest session. */
  day: string | null;
  /** Percent of its stocks above their 50- and 200-day averages. */
  above50: number | null;
  above200: number | null;
}

export interface NewsRow {
  symbol: string;
  display: string;
  count: number;
  /** The count over its usual (the News indicator). */
  ratio: number | null;
  unusual: boolean;
}

export interface NewsSummary {
  /** Headlines can be downloaded (a news provider is on). */
  offered: boolean;
  day: string | null;
  /** Stocks whose headlines of that session are downloaded. */
  covered: number;
  headlines: number;
  top: NewsRow[];
}

export interface MarketsOverview {
  periods: string[];
  indexes: IndexTile[];
  groups: MarketGroup[];
  markets: MarketBreadth[];
  news: NewsSummary;
  /** Symbols whose daily bars are still downloading. */
  missing: string[];
  /** Symbols with no bars and none coming (the download failed). */
  failed: string[];
}

export interface MacroValue {
  id: string;
  name: string;
  unit: string;
  time: string | null;
  value: number | null;
  previousTime: string | null;
  previous: number | null;
  /** A refresh failed: the cached copy is shown. */
  stale: boolean;
  /** Why there is no value. */
  error: string | null;
}

const text = (v: unknown): string => (typeof v === 'string' ? v : '');
const textOrNull = (v: unknown): string | null => (typeof v === 'string' ? v : null);
const numOrNull = (v: unknown): number | null => (typeof v === 'number' ? v : null);
const strings = (v: unknown): string[] => (Array.isArray(v) ? v.map(text) : []);
const numbers = (v: unknown): number[] =>
  Array.isArray(v) ? v.filter((x) => typeof x === 'number') : [];
const records = (v: unknown): Record<string, unknown>[] =>
  Array.isArray(v) ? v.filter(isRecord) : [];

function parseQuote(value: Record<string, unknown>): MarketQuote {
  const field = fieldsOf<Schemas['MarketQuote']>(value);
  return {
    symbol: text(field('symbol')),
    display: text(field('display')),
    name: text(field('name')),
    time: textOrNull(field('time')),
    session: textOrNull(field('time')),
    last: numOrNull(field('last')),
    previous: numOrNull(field('previous')),
    change: numOrNull(field('change')),
    live: false,
  };
}

function parseReturns(value: Record<string, unknown>): Returns {
  const returns = value['returns'];
  return {
    ...parseQuote(value),
    returns: isRecord(returns)
      ? Object.fromEntries(Object.entries(returns).map(([k, v]) => [k, numOrNull(v)]))
      : {},
  };
}

export function parseOverview(body: unknown): MarketsOverview {
  if (!isRecord(body) || !Array.isArray(body['groups']) || !isRecord(body['news'])) {
    throw new Error('Unexpected /api/markets/overview response');
  }
  const field = fieldsOf<Schemas['MarketsOverview']>(body);
  const news = fieldsOf<Schemas['NewsSummary']>(body['news']);
  return {
    periods: strings(field('periods')),
    indexes: records(field('indexes')).map((tile) => {
      const proxy = tile['proxy'];
      return {
        ...parseQuote(tile),
        spark: numbers(tile['spark']),
        proxy: isRecord(proxy) ? parseQuote(proxy) : null,
      };
    }),
    groups: records(field('groups')).map((item) => {
      const group = fieldsOf<Schemas['MarketGroup']>(item);
      const bench = group('benchmark');
      return {
        name: text(group('name')),
        market: text(group('market')),
        benchmark: isRecord(bench) ? parseReturns(bench) : null,
        members: records(group('members')).map((row) => ({
          ...parseReturns(row),
          sector: text(row['sector']),
          volumeRatio: numOrNull(row['volume_ratio']),
          spark: numbers(row['spark']),
        })),
      };
    }),
    markets: records(field('markets')).map((item) => {
      const market = fieldsOf<Schemas['MarketBreadth']>(item);
      return {
        name: text(market('name')),
        day: textOrNull(market('day')),
        above50: numOrNull(market('above50')),
        above200: numOrNull(market('above200')),
      };
    }),
    news: {
      offered: news('offered') === true,
      day: textOrNull(news('day')),
      covered: numOrNull(news('covered')) ?? 0,
      headlines: numOrNull(news('headlines')) ?? 0,
      top: records(news('top')).map((item) => {
        const row = fieldsOf<Schemas['NewsRow']>(item);
        return {
          symbol: text(row('symbol')),
          display: text(row('display')),
          count: numOrNull(row('count')) ?? 0,
          ratio: numOrNull(row('ratio')),
          unusual: row('unusual') === true,
        };
      }),
    },
    missing: strings(field('missing')),
    failed: strings(field('failed')),
  };
}

export function parseMacro(body: unknown): MacroValue[] {
  if (!Array.isArray(body)) throw new Error('Unexpected /api/markets/macro response');
  return records(body).map((item) => {
    const field = fieldsOf<Schemas['MacroValue']>(item);
    return {
      id: text(field('id')),
      name: text(field('name')),
      unit: text(field('unit')),
      time: textOrNull(field('time')),
      value: numOrNull(field('value')),
      previousTime: textOrNull(field('previous_time')),
      previous: numOrNull(field('previous')),
      stale: field('stale') === true,
      error: textOrNull(field('error')),
    };
  });
}

/** The day's change ('1D': the price, live where streamed) or a period's return. */
export const valueOf = (q: Returns, period: string): number | null =>
  period === '1D' ? q.change : (q.returns[period] ?? null);

/** The cache is read again every minute; every few seconds while a symbol is downloading. */
const REFRESH_MS = 60_000;

/**
 * `quote` with a live `tick` as its last price where it holds (`liveTick`, the watchlist's rule):
 * the change is against the previous close when the trade is of the quote's session, else against
 * its last (the trade's session has no daily bar yet).
 */
export function withLiveQuote<T extends MarketQuote>(
  quote: T,
  tick: LiveTick | undefined,
  polledSeconds: number,
): T {
  const live = liveTick(quote.time, tick, polledSeconds);
  if (live === null || quote.last === null) return quote;
  const previous = quote.time === live.day ? quote.previous : quote.last;
  return {
    ...quote,
    session: live.day,
    last: live.price,
    previous,
    change: previous === null || previous === 0 ? null : live.price / previous - 1,
    live: true,
  };
}

/** The overview as read, with no live price. */
export function usePolledOverview(enabled = true) {
  return useQuery({
    queryKey: ['markets', 'overview'],
    queryFn: ({ signal }) => apiGet('/markets/overview', parseOverview, { signal }),
    enabled,
    refetchInterval: (q) => ((q.state.data?.missing.length ?? 0) > 0 ? 3000 : REFRESH_MS),
  });
}

/** The overview, with the live prices of the symbols the stream has. */
export function useMarketsOverview() {
  const query = usePolledOverview();
  const prices = useLiveStore((s) => s.prices);
  const { data: polled, dataUpdatedAt } = query;
  const data = useMemo(() => {
    if (polled === undefined) return undefined;
    // A live price holds against the poll it is compared with: by the poll's own time.
    const at = dataUpdatedAt / 1000;
    const live = <T extends MarketQuote>(q: T): T => withLiveQuote(q, prices[q.symbol], at);
    return {
      ...polled,
      indexes: polled.indexes.map((tile) => ({
        ...live(tile), // a coin's own tile is live (E5); an index is not streamed
        proxy: tile.proxy === null ? null : live(tile.proxy),
      })),
      groups: polled.groups.map((g) => ({
        ...g,
        benchmark: g.benchmark === null ? null : live(g.benchmark),
        members: g.members.map(live),
      })),
    };
  }, [polled, prices, dataUpdatedAt]);
  return { ...query, data };
}

/** One series of Israel's macro history (M2, ADR 0093). */
export interface MacroHistory {
  id: string;
  name: string;
  unit: string;
  /** 'steps' holds each value until the next; 'monthly' is a value of its month (dated the 1st). */
  shape: 'steps' | 'monthly' | 'daily';
  note: string;
  stale: boolean;
  error: string | null;
  points: { date: string; value: number }[];
}

const SHAPES = new Set(['steps', 'monthly', 'daily']);

export function parseMacroHistory(body: unknown): MacroHistory[] {
  if (!Array.isArray(body)) throw new Error('Unexpected /api/markets/macro/history response');
  return records(body).map((item) => {
    const field = fieldsOf<Schemas['MacroHistory']>(item);
    const shape = text(field('shape'));
    const points = field('points');
    return {
      id: text(field('id')),
      name: text(field('name')),
      unit: text(field('unit')),
      shape: SHAPES.has(shape) ? (shape as MacroHistory['shape']) : 'daily',
      note: text(field('note')),
      stale: field('stale') === true,
      error: textOrNull(field('error')),
      points: Array.isArray(points)
        ? records(points).map((p) => ({ date: text(p.date), value: Number(p.value) }))
        : [],
    };
  });
}

/** Israel's rates and inflation over `years` (null: from 1994); the BoI publishes daily. */
export function useMacroHistory(years: number | null) {
  return useQuery({
    queryKey: ['markets', 'macro', 'history', years],
    queryFn: ({ signal }) =>
      apiGet(
        years === null ? '/markets/macro/history' : `/markets/macro/history?years=${String(years)}`,
        parseMacroHistory,
        { signal },
      ),
    staleTime: 60 * 60_000,
  });
}

/** The Bank of Israel's rate, the yearly inflation and the official dollar rate. */
export function useMacroValues() {
  return useQuery({
    queryKey: ['markets', 'macro'],
    queryFn: ({ signal }) => apiGet('/markets/macro', parseMacro, { signal }),
    refetchInterval: REFRESH_MS,
  });
}

/** The newest day at least half of `days` have reached, as `/sectors/breadth`'s calendar: one
 *  stock ahead (a stray bar on a holiday, the first the queue refreshed, the first live trade) does
 *  not make its market's day. */
function majority(days: (string | null)[]): string | null {
  const known = days.filter((d): d is string => d !== null).sort((a, b) => b.localeCompare(a));
  return known[Math.ceil(known.length / 2) - 1] ?? null;
}

/**
 * A market's stocks, and the ones each of its numbers is counted of; a stock behind or ahead of
 * its market's day is left out, so a part day is never set against a full one. `today`: those
 * priced on its `session` (after the live prices), whose change is the day's. `current`: those
 * whose last bar is of its `barDay`, whose returns and volume are of one day. The two differ only
 * while live trades are of a session the cached daily bars have not reached yet.
 */
export function marketDay(groups: readonly MarketGroup[], market: string) {
  const all = groups.filter((g) => g.market === market).flatMap((g) => g.members);
  const session = majority(all.map((r) => r.session));
  const barDay = majority(all.map((r) => r.time));
  return {
    /** Its stocks with a daily bar. */
    held: all.filter((r) => r.time !== null).length,
    session,
    today: all.filter((r) => r.session === session && r.change !== null),
    barDay,
    current: all.filter((r) => r.time === barDay),
  };
}
