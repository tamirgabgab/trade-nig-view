import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { apiGet, checked, type Schemas } from './client.ts';

/**
 * A symbol's seasonality (SA1, `GET /api/seasonality`): its daily returns by month, weekday and
 * turn of the month, each cell against the rest with Holm over every cell; on the daily bars
 * whatever the chart's interval, up to the replay cursor.
 */
export type Seasonality = Schemas['SeasonalityResponse'];
export type SeasonCell = Schemas['SeasonCell'];

export interface SeasonalityQuery {
  symbol: string;
  returns: 'log' | 'simple';
  adjusted: boolean;
  /** The replay cursor (UTC epoch seconds); null = the last bar. */
  origin: number | null;
  /** Settings › Quant's fewest days a cell, turn days and Holm level (DEF13). */
  minN: number;
  turnDays: number;
  alpha: number;
}

export const useSeasonality = (query: SeasonalityQuery) =>
  useQuery({
    queryKey: ['seasonality', query],
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData, // a replay step keeps the last tables while it loads
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({
        symbol: query.symbol,
        returns: query.returns,
        adjusted: String(query.adjusted),
        min_n: String(query.minN),
        turn_days: String(query.turnDays),
        alpha: String(query.alpha),
      });
      if (query.origin !== null) params.set('origin', String(query.origin));
      return apiGet(
        `/seasonality?${params.toString()}`,
        (b) => checked(b, 'months', 'seasonality') as Seasonality,
        { signal },
      );
    },
  });
