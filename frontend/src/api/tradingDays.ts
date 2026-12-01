import { useQuery } from '@tanstack/react-query';

import { barsPath, parseBars } from './bars.ts';
import { apiGet } from './client.ts';

/** The backend's largest page: every daily bar of a symbol's history in one request. */
const ALL_DAILY = 50_000;

/**
 * The days a symbol has a daily bar ('YYYY-MM-DD', ascending): what a date field over its data
 * offers on its calendar (ADR 0079). Fetched again after an hour, so a session left open gets the
 * new days; undefined while loading or with no symbol.
 */
export function useTradingDays(symbol: string | null): readonly string[] | undefined {
  return useQuery({
    queryKey: ['trading-days', symbol],
    enabled: symbol !== null && symbol !== '',
    staleTime: 60 * 60_000,
    queryFn: ({ signal }) =>
      apiGet(
        barsPath(
          { symbol: symbol ?? '', interval: '1D', adjusted: true, transform: 'none' },
          { limit: ALL_DAILY },
        ),
        parseBars,
        { signal },
      ),
    select: (data) => data.bars.map((bar) => String(bar.time)),
  }).data;
}
