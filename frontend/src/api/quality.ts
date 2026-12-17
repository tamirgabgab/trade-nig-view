import { useQuery } from '@tanstack/react-query';

import { apiGet, fieldsOf, isRecord, type Schemas } from './client.ts';

/**
 * What ChartLab holds of a symbol and where it came from (ADR 0045): each cached series read from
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
  /** Daily only, NYSE or TASE: the open days from the first bar to the last, and those with no
   * bar (AB4); null elsewhere. */
  openDays: number | null;
  unpricedDays: number | null;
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
      openDays: numOrNull(field('open_days')),
      unpricedDays: numOrNull(field('unpriced_days')),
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

export type ActionStatus = Schemas['ActionRow']['status'];
const STATUSES: readonly ActionStatus[] = ['match', 'date', 'amount', 'only_alpaca', 'only_yahoo'];

export interface ActionRow {
  kind: 'dividend' | 'split';
  alpacaDate: string | null;
  /** A dividend per share of today (after Alpaca's later splits), or a split's new/old ratio. */
  alpaca: number | null;
  yahooDate: string | null;
  yahoo: number | null;
  status: ActionStatus;
}

export interface OtherAction {
  type: string;
  date: string | null;
  detail: string;
}

/** Alpaca's corporate actions against Yahoo's (A4b, ADR 0061). */
export interface ActionsCheck {
  start: string;
  /** Yahoo's last bar: later ex dates are not compared yet. */
  end: string;
  rows: ActionRow[];
  other: OtherAction[];
  disagreements: number;
}

const textOrNull = (v: unknown): string | null => (typeof v === 'string' ? v : null);

/** null for a 204: no Alpaca, or not a US stock or ETF. */
export function parseActions(body: unknown): ActionsCheck | null {
  if (body === null) return null;
  if (!isRecord(body) || !Array.isArray(body['rows']) || !Array.isArray(body['other'])) {
    throw new Error('Unexpected /api/data-quality/actions response');
  }
  const field = fieldsOf<Schemas['ActionsResponse']>(body);
  return {
    start: text(field('start')),
    end: text(field('end')),
    rows: (body['rows'] as unknown[]).filter(isRecord).map((item) => {
      const row = fieldsOf<Schemas['ActionRow']>(item);
      const status = STATUSES.find((s) => s === row('status'));
      if (status === undefined) throw new Error(`Unknown action status ${String(row('status'))}`);
      return {
        kind: row('kind') === 'split' ? 'split' : 'dividend',
        alpacaDate: textOrNull(row('alpaca_date')),
        alpaca: numOrNull(row('alpaca')),
        yahooDate: textOrNull(row('yahoo_date')),
        yahoo: numOrNull(row('yahoo')),
        status,
      };
    }),
    other: (body['other'] as unknown[]).filter(isRecord).map((item) => {
      const other = fieldsOf<Schemas['OtherAction']>(item);
      return {
        type: text(other('type')),
        date: textOrNull(other('date')),
        detail: text(other('detail')),
      };
    }),
    disagreements: num(field('disagreements')),
  };
}

/** The corporate-actions check of `symbol`: asked when its chart opens, kept for an hour (the
 *  backend checks once a day). */
export function useCorporateActions(symbol: string) {
  return useQuery({
    queryKey: ['corporate-actions', symbol],
    queryFn: ({ signal }) =>
      apiGet(`/data-quality/actions?${new URLSearchParams({ symbol }).toString()}`, parseActions, {
        signal,
      }),
    enabled: symbol !== '',
    staleTime: 60 * 60_000,
    retry: false,
  });
}

/** The stored check of one US stock or ETF (E1): the backfill queue checks each once a day. */
export interface ActionsSummaryRow {
  symbol: string;
  display: string;
  /** The day of its stored check; null: not yet. */
  checked: string | null;
  dividends: number;
  splits: number;
  disagreements: number;
  error: string | null;
}

export interface ActionsSummary {
  /** False without both Alpaca and Yahoo: nothing is checked. */
  enabled: boolean;
  rows: ActionsSummaryRow[];
}

export function parseActionsSummary(body: unknown): ActionsSummary {
  if (!isRecord(body) || !Array.isArray(body['rows'])) {
    throw new Error('Unexpected /api/data-quality/actions/all response');
  }
  return {
    enabled: fieldsOf<Schemas['ActionsSummaryResponse']>(body)('enabled') === true,
    rows: (body['rows'] as unknown[]).filter(isRecord).map((item) => {
      const row = fieldsOf<Schemas['ActionsSummaryRow']>(item);
      return {
        symbol: text(row('symbol')),
        display: text(row('display')),
        checked: textOrNull(row('checked')),
        dividends: num(row('dividends')),
        splits: num(row('splits')),
        disagreements: num(row('disagreements')),
        error: textOrNull(row('error')),
      };
    }),
  };
}

/** The corporate-actions check of every US symbol, read from what the queue stored. */
export function useActionsSummary() {
  return useQuery({
    queryKey: ['corporate-actions-all'],
    queryFn: ({ signal }) => apiGet('/data-quality/actions/all', parseActionsSummary, { signal }),
    refetchInterval: 60_000,
  });
}
