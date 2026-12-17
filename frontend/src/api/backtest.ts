import {
  hashKey,
  useQuery,
  useQueryClient,
  type QueryClient,
  type QueryKey,
} from '@tanstack/react-query';

import { apiPost, fieldsOf, isRecord, type Schemas } from './client.ts';
import { list, type Strategy } from './strategies.ts';
import { historyKey, useHistoryBars, withHistory } from './historyLimit.ts';
import { BACKTESTS_DEFAULTS, DEFAULT_CALC, formCosts, type Calc } from '../store/calcSettings.ts';

/** A strategy run on the chart's symbol (P4 B1, ADR 0037; the results panel of B2). */

export type Metrics = Schemas['Metrics'];
export type BacktestTrade = Schemas['TradeOut'];
export type Sides = Schemas['Sides'];
export type MonthRow = Schemas['MonthRow'];
export type DrawdownPeriod = Schemas['DrawdownPeriod'];
export type RollingStats = Schemas['RollingStats'];

export interface BacktestResult {
  symbol: string;
  interval: string;
  bars: number;
  /** Where the bars came from: 'alpaca' (SIP), 'yahoo', ... */
  source: string;
  maxTrades: number;
  /** H: the decision bars each reversal window spans. */
  reversalWindow: number;
  strategy: Metrics;
  buyAndHold: Metrics;
  hindsight: { netProfit: number; cagr: number | null };
  decisions: Schemas['DecisionsOut'];
  /** How its metrics were computed (DEF6). */
  calc: Calc;
  openAtEnd: boolean;
  sides: Sides;
  months: MonthRow[];
  /** Each bar's day as the months count it (days since 1970-01-01): the Calendar's days (G3). */
  days: number[];
  trades: BacktestTrade[];
  /** Each bar traded, as `/api/bars` gives it, with both equities at its close. */
  time: (string | number)[];
  equity: number[];
  buyAndHoldEquity: number[];
  /**
   * The measured spread the fills paid (A4b); null: none (off, daily bars, or the symbol's table
   * is not sampled yet).
   */
  spread: Schemas['SpreadApplied'] | null;
  /**
   * Why the HAR-RV forecast the sizing reads has no value on this symbol (E6): its entries opened
   * nothing. Null when it has one, or when the sizing does not read it.
   */
  volatilityNote: string | null;
  /**
   * With the auction fills (E7): how many fills at a session's open or close took the bar's own
   * price for want of its auction, and why. Null when none did.
   */
  auctionNote: string | null;
  /**
   * With a recorded trading halt (E8): how many fills a halt moved to the first price after it.
   * Null when none did.
   */
  haltNote: string | null;
  /** The deepest drawdown periods, deepest first (XY1). */
  drawdowns: { strategy: DrawdownPeriod[]; buyAndHold: DrawdownPeriod[] };
  /** Rolling Sharpe, volatility and beta on session returns (XY1); null for 1W and 1M. */
  rolling: RollingStats | null;
}

const num = (v: unknown) => (typeof v === 'number' ? v : Number.NaN);
const numOrNull = (v: unknown) => (typeof v === 'number' ? v : null);

function parseMetrics(v: unknown): Metrics {
  if (!isRecord(v)) throw new Error('Unexpected metrics');
  const f = fieldsOf<Metrics>(v);
  return {
    net_profit: num(f('net_profit')),
    total_return: num(f('total_return')),
    cagr: numOrNull(f('cagr')),
    volatility: numOrNull(f('volatility')),
    sharpe: numOrNull(f('sharpe')),
    sortino: numOrNull(f('sortino')),
    max_drawdown: num(f('max_drawdown')),
    max_drawdown_bars: num(f('max_drawdown_bars')),
    calmar: numOrNull(f('calmar')),
    trades: num(f('trades')),
    win_rate: numOrNull(f('win_rate')),
    profit_factor: numOrNull(f('profit_factor')),
    expectancy: numOrNull(f('expectancy')),
    avg_r: numOrNull(f('avg_r')),
    exposure: num(f('exposure')),
  };
}

export function parseBacktest(body: unknown): BacktestResult {
  if (!isRecord(body)) throw new Error('Unexpected backtest response');
  const f = fieldsOf<Schemas['BacktestResponse']>(body);
  const top = f('hindsight');
  const d = f('decisions');
  if (!isRecord(top) || !isRecord(d)) throw new Error('Unexpected backtest response');
  const g = fieldsOf<Schemas['DecisionsOut']>(d);
  const scores = g('scores');
  const sides = f('sides');
  if (!isRecord(sides)) throw new Error('Unexpected backtest response');
  const drawdowns = isRecord(f('drawdowns')) ? (f('drawdowns') as Record<string, unknown>) : null;
  // The backend built these from its own models; their shape is checked there.
  return {
    symbol: String(f('symbol')),
    interval: String(f('interval')),
    bars: num(f('bars')),
    maxTrades: num(f('max_trades')),
    reversalWindow: num(f('reversal_window')),
    strategy: parseMetrics(f('strategy')),
    buyAndHold: parseMetrics(f('buy_and_hold')),
    hindsight: { netProfit: num(top['net_profit']), cagr: numOrNull(top['cagr']) },
    decisions: {
      skipped_by_cap: num(g('skipped_by_cap')),
      unsized: num(g('unsized')),
      expired: num(g('expired')),
      cancelled: num(g('cancelled')),
      conflicts: num(g('conflicts')),
      conflict_long: num(g('conflict_long')),
      conflict_short: num(g('conflict_short')),
      conflict_none: num(g('conflict_none')),
      opposite: num(g('opposite')),
      reversed: num(g('reversed')),
      closed: num(g('closed')),
      held: num(g('held')),
      scores: isRecord(scores)
        ? Object.fromEntries(Object.entries(scores).map(([k, v]) => [k, num(v)]))
        : {},
    },
    calc: { ...DEFAULT_CALC, ...(isRecord(f('calc')) ? (f('calc') as Partial<Calc>) : {}) },
    openAtEnd: f('open_at_end') === true,
    source: typeof f('source') === 'string' ? (f('source') as string) : '',
    sides: sides as unknown as Sides,
    months: list(f('months')) as MonthRow[],
    days: list(f('days')).map(num),
    trades: list(f('trades')) as BacktestTrade[],
    time: list(f('time')) as (string | number)[],
    equity: list(f('equity')).map(num),
    buyAndHoldEquity: list(f('buy_and_hold_equity')).map(num),
    spread: (f('spread') ?? null) as Schemas['SpreadApplied'] | null,
    volatilityNote: typeof f('volatility_note') === 'string' ? String(f('volatility_note')) : null,
    auctionNote: typeof f('auction_note') === 'string' ? String(f('auction_note')) : null,
    haltNote: typeof f('halt_note') === 'string' ? String(f('halt_note')) : null,
    drawdowns: {
      strategy: list(drawdowns?.['strategy']) as DrawdownPeriod[],
      buyAndHold: list(drawdowns?.['buy_and_hold']) as DrawdownPeriod[],
    },
    rolling: (f('rolling') ?? null) as RollingStats | null,
  };
}

/** The capital and the costs of a run (B3): the tab's, sent with every backtest and idea. */
export interface CostSettings {
  capital: number;
  /** Commission, % of each fill's value. */
  cost_pct: number;
  per_unit: number;
  per_fill: number;
  slippage_bps: number;
  /** % of the previous bar's high - low. */
  slippage_range_pct: number;
  /** A short's borrow, % a year. */
  borrow_pct: number;
  /**
   * The measured bid-ask spread (A4b): an intraday fill pays half of the symbol's spread at its
   * time of day, once its table is sampled. quoted: the bid-ask gap; paid: what trades paid.
   */
  spread: 'off' | 'quoted' | 'paid';
  /**
   * E7: a fill at a session's open or close takes its official auction price, with no half
   * spread (US stocks and ETFs, from 2016, once the backfill has the days).
   */
  auction_fills: boolean;
  /** How the run's metrics are computed (DEF6, `withCalc`); none: today's way. */
  calc?: Calc;
}

/** The app's own costs of a form (Settings › Backtests' defaults, DEF6). */
export const DEFAULT_COSTS: CostSettings = {
  ...formCosts(BACKTESTS_DEFAULTS, false),
  slippage_range_pct: 0,
  borrow_pct: 0,
};

export interface BacktestQuery {
  symbol: string;
  /** Null: the profile's default decision interval. */
  interval: string | null;
  strategy: Strategy;
  settings: CostSettings;
  /** The first and last bars traded ('YYYY-MM-DD', inclusive; null: the whole history). */
  start: string | null;
  until: string | null;
  /** A replay's bar (B6): the run as if the data ended there. */
  cursor?: string | number;
}

export const backtestKey = (query: BacktestQuery | null) => ['backtest', query, ...historyKey()];
/** The saved runs' list (XY2): every finished run, but a replay's cut, is added to it. */
export const SAVED_RUNS_KEY = ['backtest-runs'];

/**
 * Before a run is asked for again: a failed one runs again. A failed query with `staleTime:
 * Infinity` is never fetched again on its own, so the same query would only show its old error.
 */
export function retryFailed(client: QueryClient, queryKey: QueryKey): void {
  void client.resetQueries({ queryKey, exact: true, predicate: (q) => q.state.status === 'error' });
}

/**
 * Whether a replay's cut may stay on screen while the next loads: the same run cut at an earlier
 * (or the same) bar, a step forward. A later cut (a step back) would show the future.
 */
export function earlierCut(previous: BacktestQuery | null, next: BacktestQuery): boolean {
  if (previous?.cursor === undefined || next.cursor === undefined) return false;
  const { cursor: a, ...rest } = previous;
  const { cursor: b, ...nextRest } = next;
  // By value: a run asked again holds equal but new strategy and settings objects.
  const same = hashKey([rest]) === hashKey([nextRest]);
  // Both are the run's bar times: dates ('YYYY-MM-DD') for daily bars, else epoch seconds.
  return same && typeof a === typeof b && a <= b;
}

/** Runs once per distinct query (null: not asked yet); `keep`: during a replay, an earlier cut
 * shows while the next loads (`earlierCut`). */
export function useBacktest(query: BacktestQuery | null, keep = false) {
  useHistoryBars();
  const client = useQueryClient();
  return useQuery({
    queryKey: backtestKey(query),
    enabled: query !== null,
    staleTime: Infinity,
    retry: false,
    placeholderData: (previous: BacktestResult | undefined, previousQuery) =>
      keep &&
      query !== null &&
      earlierCut((previousQuery?.queryKey[1] ?? null) as BacktestQuery | null, query)
        ? previous
        : undefined,
    queryFn: async () => {
      const result = await apiPost('/backtest', withHistory(query ?? {}), parseBacktest);
      if (query?.cursor === undefined) void client.invalidateQueries({ queryKey: SAVED_RUNS_KEY });
      return result;
    },
  });
}
