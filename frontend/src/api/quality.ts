import { useQuery } from '@tanstack/react-query';

import { apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';

/**
 * What ChartLab holds of a symbol and where it came from (ADR 0044): each cached series read from
 * the cache only, and on request a comparison of an Alpaca series with Yahoo's bars.
 */

export interface SeriesQuality {
  /** Base interval of the series; `+ext` with the extended hours. */
  series: string;
  source: string;
  bars: number;
  /** UTC seconds of the oldest and newest bar. */
  first: number | null;
  last: number | null;
  coveredFrom: string;
  coveredTo: string;
  /** UTC seconds of the last refresh. */
  fetchedAt: number;
  stale: boolean;
  windowDays: number | null;
  moreOnScroll: boolean;
}

export interface Scoreboard {
  common: number;
  onlyAlpaca: number;
  onlyYahoo: number;
  closeBpMedian: number | null;
  closeBpP99: number | null;
  closeBpMax: number | null;
  volumeRatioMedian: number | null;
}

export type ScoreboardInterval = '1m' | '5m' | '1h';

const num = (v: unknown): number => (typeof v === 'number' ? v : Number.NaN);
const numOrNull = (v: unknown): number | null => (typeof v === 'number' ? v : null);
const text = (v: unknown): string => (typeof v === 'string' ? v : '');

export function parseQuality(body: unknown): SeriesQuality[] {
  if (!isRecord(body) || !Array.isArray(body['series'])) {
    throw new Error('Unexpected /api/data-quality response');
  }
  return (body['series'] as unknown[]).filter(isRecord).map((item) => {
    const field = fieldsOf<Schemas['SeriesQuality']>(item);
    return {
      series: text(field('series')),
      source: text(field('source')),
      bars: num(field('bars')),
      first: numOrNull(field('first')),
      last: numOrNull(field('last')),
      coveredFrom: text(field('covered_from')),
      coveredTo: text(field('covered_to')),
      fetchedAt: num(field('fetched_at')),
      stale: field('stale') === true,
      windowDays: numOrNull(field('window_days')),
      moreOnScroll: field('more_on_scroll') === true,
    };
  });
}

export function parseScoreboard(body: unknown): Scoreboard {
  if (!isRecord(body)) throw new Error('Unexpected /api/data-quality/scoreboard response');
  const field = fieldsOf<Schemas['ScoreboardResponse']>(body);
  return {
    common: num(field('common')),
    onlyAlpaca: num(field('only_alpaca')),
    onlyYahoo: num(field('only_yahoo')),
    closeBpMedian: numOrNull(field('close_bp_median')),
    closeBpP99: numOrNull(field('close_bp_p99')),
    closeBpMax: numOrNull(field('close_bp_max')),
    volumeRatioMedian: numOrNull(field('volume_ratio_median')),
  };
}

/** The cached series of `symbol` (refreshed with the chart: every minute). */
export function useDataQuality(symbol: string) {
  return useQuery({
    queryKey: ['data-quality', symbol],
    queryFn: ({ signal }) =>
      apiGet(`/data-quality?${new URLSearchParams({ symbol }).toString()}`, parseQuality, {
        signal,
      }),
    enabled: symbol !== '',
    refetchInterval: 60_000,
  });
}

/** Alpaca against Yahoo for `symbol` and `interval`; only once `asked` (it downloads Yahoo's). */
export function useScoreboard(symbol: string, interval: ScoreboardInterval, asked: boolean) {
  return useQuery({
    queryKey: ['scoreboard', symbol, interval],
    queryFn: ({ signal }) =>
      apiGet(
        `/data-quality/scoreboard?${new URLSearchParams({ symbol, interval }).toString()}`,
        parseScoreboard,
        { signal },
      ),
    enabled: asked && symbol !== '',
    staleTime: 5 * 60_000,
    retry: false,
  });
}
