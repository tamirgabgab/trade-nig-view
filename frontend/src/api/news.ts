import { useMutation, useQueryClient, useQuery } from '@tanstack/react-query';

import { useSettingsStore } from '../store/settingsStore.ts';
import type { Interval } from './bars.ts';
import { apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import { keepsPrevious } from './replayPlaceholder.ts';
import { settled } from './settled.ts';

/**
 * News (E9, ADR 0080): `GET /api/news`, the chart symbol's headlines by bar and its unusual bars
 * for the chart's marks; `GET /api/news/study`, the excess return over SPY around the unusual
 * days. Counts only: a headline carries no sentiment.
 *
 * DT8 (ADR 0128) adds each headline's tags by keyword and trading day, each day's move from
 * yesterday's close, and the newest headline the News tab showed (`POST /api/news/seen`).
 */

export type NewsTag = NonNullable<Schemas['NewsHeadlineOut']['tags']>[number];
export type NewsMove = Schemas['NewsMoveOut'];

export interface NewsHeadline {
  id: number;
  /** When it was written, UTC epoch seconds. */
  time: number;
  headline: string;
  source: string;
  /** '' unless http(s): an outside source's link is never a script. */
  url: string;
  tags: NewsTag[];
  /** The NYSE trading day it belongs to ('YYYY-MM-DD'): the next session after a close. */
  day: string | null;
}

export interface NewsBar {
  /** The bar's chart time; null for the headlines since the last bar's close. */
  time: string | number | null;
  /** Null where its headlines were not all downloaded. */
  count: number | null;
  ratio: number | null;
  unusual: boolean;
  /** The newest first. */
  headlines: NewsHeadline[];
}

export interface NewsMark {
  time: string | number;
  count: number;
}

export interface News {
  symbol: string;
  /** A US stock or ETF with a provider of its news. */
  offered: boolean;
  /** The first day downloaded ('YYYY-MM-DD'); null while none is. */
  since: string | null;
  bars: NewsBar[];
  unusual: NewsMark[];
  /** Each headline's day's move from yesterday's close, by day. */
  moves: Record<string, NewsMove>;
  /** The newest headline the News tab showed (UTC s); null: never looked. */
  seen: number | null;
}

/** Whether a symbol can have news: a US stock or ETF, as the backend's Alpaca rule. */
export const hasNews = (info: { type: string; timezone: string }): boolean =>
  (info.type === 'stock' || info.type === 'etf') && info.timezone === 'America/New_York';

const num = (v: unknown): number | null => (typeof v === 'number' ? v : null);
const time = (v: unknown): string | number | null =>
  typeof v === 'number' || typeof v === 'string' ? v : null;
const records = (v: unknown): Record<string, unknown>[] =>
  Array.isArray(v) ? (v as unknown[]).filter(isRecord) : [];
const web = (v: unknown): string => (typeof v === 'string' && /^https?:\/\//i.test(v) ? v : '');

function parseBar(item: Record<string, unknown>): NewsBar {
  const f = fieldsOf<Schemas['NewsBarOut']>(item);
  return {
    time: time(f('time')),
    count: num(f('count')),
    ratio: num(f('ratio')),
    unusual: f('unusual') === true,
    headlines: records(f('headlines')).map((h) => {
      const g = fieldsOf<Schemas['NewsHeadlineOut']>(h);
      return {
        id: num(g('id')) ?? 0,
        time: num(g('time')) ?? 0,
        headline: String(g('headline')),
        source: String(g('source')),
        url: web(g('url')),
        tags: Array.isArray(g('tags')) ? (g('tags') as NewsTag[]) : [],
        day: typeof g('day') === 'string' ? (g('day') as string) : null,
      };
    }),
  };
}

const STATES: readonly NewsMove['state'][] = ['closed', 'live', 'not_open', 'no_price'];

function parseMove(item: Record<string, unknown>): [string, NewsMove] {
  const g = fieldsOf<NewsMove>(item);
  const day = String(g('day'));
  const state = STATES.find((x) => x === g('state')) ?? 'no_price';
  return [day, { day, move: num(g('move')), state, age_s: num(g('age_s')) }];
}

export function parseNews(body: unknown): News {
  if (!isRecord(body)) throw new Error('Unexpected /api/news response');
  const f = fieldsOf<Schemas['NewsResponse']>(body);
  const since = f('since');
  return {
    symbol: String(f('symbol')),
    offered: f('offered') === true,
    since: typeof since === 'string' ? since : null,
    bars: records(f('bars')).map(parseBar),
    unusual: records(f('unusual')).flatMap((m) => {
      const g = fieldsOf<Schemas['NewsMark']>(m);
      const [t, count] = [time(g('time')), num(g('count'))];
      return t === null || count === null ? [] : [{ time: t, count }];
    }),
    moves: Object.fromEntries(records(f('moves')).map(parseMove)),
    seen: num(f('seen')),
  };
}

/** Record that the News tab showed `symbol`'s headlines up to `time` (the newest is kept). */
export function useMarkSeen() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { symbol: string; time: number }) => apiPost('/news/seen', body, (b) => b),
    onSettled: settled(() => client.invalidateQueries({ queryKey: ['news'] })),
  });
}

export interface NewsQuery {
  symbol: string;
  interval: Interval;
  /** The replay cursor's bar (its open, UTC epoch seconds); null = the last bar. */
  origin: number | null;
  /** Only this bar (its open, UTC epoch seconds); null = the newest bars with headlines. */
  at: number | null;
  /** On the extended-hours bars, as the chart. */
  extended: boolean;
}

/** The chart's news; out of replay it follows the backend's poll (Settings › Market data ›
 *  Headlines every, five minutes by default, DEF5). */
export function useNews(query: NewsQuery | null) {
  const every = useSettingsStore((s) => s.marketData.news_min) * 60_000;
  // Settings › Day trading › News › Bars with headlines listed (DEF8).
  const limit = useSettingsStore((s) => s.news.bars_listed);
  return useQuery({
    queryKey: ['news', query, limit],
    enabled: query !== null,
    staleTime: 60_000,
    refetchInterval: query?.origin === null ? every : false,
    placeholderData: (previous: News | undefined, previousQuery) =>
      query !== null &&
      keepsPrevious((previousQuery?.queryKey[1] ?? null) as NewsQuery | null, query)
        ? previous
        : undefined,
    queryFn: ({ signal }) => {
      if (query === null) throw new Error('no news query');
      const params = new URLSearchParams({
        symbol: query.symbol,
        interval: query.interval,
        limit: String(limit),
      });
      if (query.origin !== null) params.set('origin', String(query.origin));
      if (query.at !== null) params.set('at', String(query.at));
      if (query.extended) params.set('extended', 'true');
      return apiGet(`/news?${params.toString()}`, parseNews, { signal });
    },
  });
}

export interface NewsBand {
  mean: (number | null)[];
  lo: (number | null)[];
  hi: (number | null)[];
}

export interface NewsStudy {
  symbol: string;
  /** SPY, whose return is taken away; null for SPY itself. */
  benchmark: string | null;
  /** Days from the unusual day, -5 to 10. */
  offsets: number[];
  unusualDays: number;
  /** The days counted ('YYYY-MM-DD'). */
  events: string[];
  /** Mean excess log return: the direction. */
  signed: NewsBand;
  /** Mean absolute excess log return: the size. */
  absolute: NewsBand;
  otherSigned: number | null;
  otherAbsolute: number | null;
}

const list = (v: unknown): unknown[] => (Array.isArray(v) ? (v as unknown[]) : []);

function band(v: unknown): NewsBand {
  const g = fieldsOf<Schemas['NewsBand']>(isRecord(v) ? v : {});
  return { mean: list(g('mean')).map(num), lo: list(g('lo')).map(num), hi: list(g('hi')).map(num) };
}

export function parseNewsStudy(body: unknown): NewsStudy {
  if (!isRecord(body)) throw new Error('Unexpected /api/news/study response');
  const f = fieldsOf<Schemas['NewsStudyResponse']>(body);
  const benchmark = f('benchmark');
  return {
    symbol: String(f('symbol')),
    benchmark: typeof benchmark === 'string' ? benchmark : null,
    offsets: list(f('offsets')).map((x) => num(x) ?? 0),
    unusualDays: num(f('unusual_days')) ?? 0,
    events: list(f('events')).map(String),
    signed: band(f('signed')),
    absolute: band(f('absolute')),
    otherSigned: num(f('other_signed')),
    otherAbsolute: num(f('other_absolute')),
  };
}

/** The event study of the chart's symbol on its daily bars, up to the replay cursor. */
export function useNewsStudy(query: { symbol: string; origin: number | null } | null) {
  return useQuery({
    queryKey: ['news-study', query],
    enabled: query !== null,
    staleTime: 5 * 60_000,
    queryFn: ({ signal }) => {
      if (query === null) throw new Error('no news study query');
      const params = new URLSearchParams({ symbol: query.symbol });
      if (query.origin !== null) params.set('origin', String(query.origin));
      return apiGet(`/news/study?${params.toString()}`, parseNewsStudy, { signal });
    },
  });
}
