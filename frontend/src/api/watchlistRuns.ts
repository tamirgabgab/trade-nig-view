import type { BacktestQuery } from './backtest.ts';
import type { Schemas } from './client.ts';
import { usePosted } from './evaluate.ts';

/**
 * The Watchlist section (P4 B5, ADR 0048): the strategy on every symbol of the watchlist open in
 * the app and its portfolio on one capital, the same runs by sector (E4, ADR 0069), and the
 * screener on each symbol's last closed bar.
 */

export type WatchlistRun = Schemas['WatchlistRunResponse'];
export type SymbolRun = Schemas['SymbolRun'];
export type Portfolio = Schemas['PortfolioOut'];
export type SectorRun = Schemas['SectorOut'];
export type ScreenResult = Schemas['ScreenResponse'];
export type ScreenRow = Schemas['ScreenRow'];

export type WatchlistQuery = Omit<BacktestQuery, 'symbol'> & {
  symbols: string[];
  target_volatility_pct: number;
};
export type ScreenQuery = Pick<BacktestQuery, 'strategy' | 'interval'> & {
  symbols: string[];
  forecast: boolean;
};

/** Seconds: one run a symbol (downloads only what is stale). */
export const useWatchlistRun = (query: WatchlistQuery | null) =>
  usePosted<WatchlistRun>('/watchlist/run', 'portfolios', query);

/** A second, or seconds a symbol with the forecast's P(up). */
export const useScreen = (query: ScreenQuery | null) =>
  usePosted<ScreenResult>('/watchlist/screen', 'rows', query);
