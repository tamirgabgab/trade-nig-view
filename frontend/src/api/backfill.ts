import { useQuery } from '@tanstack/react-query';

import { apiGet, apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';

/**
 * The background download of every symbol's history (E1, ADR 0066): each symbol's depth, state
 * and last error, read from the cache; Start and Pause; the symbols marked for 1m bars to 2016.
 */

export interface Depth {
  /** The first date asked of the provider. */
  coveredFrom: string;
  /** The oldest bar there is: later for a symbol listed after it. */
  first: string | null;
  source: string;
  /** Nothing older is left to download. */
  complete: boolean;
}

export type RowState = Schemas['BackfillRow']['state'];
const STATES: readonly RowState[] = ['running', 'error', 'done', 'queued', 'idle'];
/** The intraday series the queue takes back to 2016, longest bars first. */
export const INTRADAY = ['1h', '5m', '1m'] as const;
export type IntradaySeries = (typeof INTRADAY)[number];

export interface BackfillRow {
  symbol: string;
  display: string;
  daily: Depth | null;
  /** Only the series a provider serves back to 2016; null while nothing of one is cached. */
  intraday: Partial<Record<IntradaySeries, Depth | null>>;
  marked: boolean;
  /** Disk the rest of its 1m series would take; null where no provider has it. */
  minuteBytes: number | null;
  /** Its order flow is downloaded (E10): the trades and quotes of its recent sessions. */
  flowMarked: boolean;
  /** Recent sessions of its order flow stored whole; null where no provider has its trades. */
  flowDone: number | null;
  /** Disk the rest of its order flow would take; null with `flowDone`. */
  flowBytes: number | null;
  /**
   * Its official opening and closing auctions (E7), downloaded back to 2016 with the daily bars;
   * null for a symbol without them (not a US stock or ETF) or with nothing asked yet.
   */
  auctions: Depth | null;
  /** Its news headlines (E9), downloaded back to 2015; null as `auctions`. */
  news: Depth | null;
  state: RowState;
  error: string | null;
  errorSeries: string | null;
}

export interface BackfillStatus {
  /** False with OFFLINE=1: fixtures only. */
  enabled: boolean;
  /** A provider serves intraday bars back to 2016 (Alpaca). */
  available: boolean;
  running: boolean;
  /** Another process (scripts/backfill) is downloading. */
  blocked: boolean;
  /** `series` is '1D', '1h', '5m', '1m', 'actions' for a corporate-actions check, 'auctions' or
   *  'news' for a year of them, or 'flow' for a chunk of order flow. */
  current: { symbol: string; series: string } | null;
  doneDays: number;
  totalDays: number;
  freeBytes: number;
  /** The recent sessions a marked symbol's order flow covers. */
  flowSessions: number;
  rows: BackfillRow[];
}

const num = (v: unknown): number => (typeof v === 'number' ? v : Number.NaN);
const text = (v: unknown): string => (typeof v === 'string' ? v : '');
const textOrNull = (v: unknown): string | null => (typeof v === 'string' ? v : null);

function parseDepth(value: unknown): Depth | null {
  if (!isRecord(value)) return null;
  const field = fieldsOf<Schemas['DepthOut']>(value);
  return {
    coveredFrom: text(field('covered_from')),
    first: textOrNull(field('first')),
    source: text(field('source')),
    complete: field('complete') === true,
  };
}

export function parseBackfill(body: unknown): BackfillStatus {
  if (!isRecord(body) || !Array.isArray(body['rows'])) {
    throw new Error('Unexpected /api/backfill response');
  }
  const field = fieldsOf<Schemas['BackfillStatus']>(body);
  const current = field('current');
  return {
    enabled: field('enabled') === true,
    available: field('available') === true,
    running: field('running') === true,
    blocked: field('blocked') === true,
    current: isRecord(current)
      ? { symbol: text(current['symbol']), series: text(current['series']) }
      : null,
    doneDays: num(field('done_days')),
    totalDays: num(field('total_days')),
    freeBytes: num(field('free_bytes')),
    flowSessions: num(field('flow_sessions')),
    rows: (body['rows'] as unknown[]).filter(isRecord).map((item) => {
      const row = fieldsOf<Schemas['BackfillRow']>(item);
      const series = row('intraday');
      const state = STATES.find((s) => s === row('state'));
      if (state === undefined) throw new Error(`Unknown backfill state ${String(row('state'))}`);
      const minuteBytes = row('minute_bytes');
      const [flowDone, flowBytes] = [row('flow_done'), row('flow_bytes')];
      return {
        symbol: text(row('symbol')),
        display: text(row('display')),
        daily: parseDepth(row('daily')),
        intraday: Object.fromEntries(
          INTRADAY.filter((s) => isRecord(series) && s in series).map((s) => [
            s,
            parseDepth((series as Record<string, unknown>)[s]),
          ]),
        ),
        marked: row('marked') === true,
        minuteBytes: typeof minuteBytes === 'number' ? minuteBytes : null,
        flowMarked: row('flow_marked') === true,
        flowDone: typeof flowDone === 'number' ? flowDone : null,
        flowBytes: typeof flowBytes === 'number' ? flowBytes : null,
        auctions: parseDepth(row('auctions')),
        news: parseDepth(row('news')),
        state,
        error: textOrNull(row('error')),
        errorSeries: textOrNull(row('error_series')),
      };
    }),
  };
}

export const BACKFILL_KEY = ['backfill'] as const;

/** The table: every 5 s while something downloads, every 30 s otherwise. */
export const fetchBackfill = ({ signal }: { signal: AbortSignal }) =>
  apiGet('/backfill', parseBackfill, { signal });

export function useBackfill() {
  return useQuery({
    queryKey: BACKFILL_KEY,
    queryFn: fetchBackfill,
    // The shell read it at start, before the chart's bars were in the cache: Data quality reads it anew.
    refetchOnMount: 'always',
    refetchInterval: (query) => {
      const status = query.state.data;
      return status !== undefined && (status.running || status.current !== null) ? 5000 : 30_000;
    },
  });
}

export const startBackfill = () => apiPost('/backfill/start', {}, parseBackfill);
export const pauseBackfill = () => apiPost('/backfill/pause', {}, parseBackfill);
/** Mark or unmark one symbol for 1m bars back to 2016 (one a call: two quick changes both hold). */
export const markMinute = (symbol: string, marked: boolean) =>
  apiPost('/backfill/minute', { symbol, marked }, parseBackfill);
/** Mark or unmark one symbol for its order flow (E10): what is stored stays when unmarked. */
export const markFlow = (symbol: string, marked: boolean) =>
  apiPost('/backfill/flow', { symbol, marked }, parseBackfill);
