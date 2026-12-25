import { useQuery } from '@tanstack/react-query';

import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';
import { passportRun, POLL_MS } from './leaderboard.ts';

/**
 * The trend portfolio's board (BT2, ADR 0261): one account of many assets, each held by the share
 * of its trend times above cash; a background job, read again every second or two while it runs.
 */
export type TrendBoard = Schemas['TrendBoard'];
export type TrendConfig = Schemas['TrendConfig'];
export type TrendRun = Schemas['TrendRun'];
export type TrendRow = Schemas['TrendRow'];
export type TrendPoint = Schemas['TrendPoint'];
export type Rhythm = TrendPoint['rhythm'];

const PATH = '/trend-portfolio';

/** Under the leaderboards' key: what refreshes them (a run's start, a passport) refreshes it. */
export const useTrendPortfolio = (enabled = true) =>
  useQuery({
    queryKey: ['leaderboard', 'portfolio'],
    queryFn: () =>
      apiGet(PATH, (body) => {
        if (!isRecord(body) || !('defaults' in body)) throw new Error('Unexpected board response');
        return body as unknown as TrendBoard;
      }),
    enabled,
    refetchInterval: (query) => (query.state.data?.running ? POLL_MS : false),
    refetchIntervalInBackground: true, // its end is told while the window is hidden (FL1)
  });

export const startTrendPortfolio = (config: TrendConfig) =>
  apiPost(`${PATH}/run`, config, () => null);

export const stopTrendPortfolio = () => apiPost(`${PATH}/stop`, {}, () => null);

/** The robustness tests of one of its rows (BT3). */
export const startTrendPassport = (way: TrendRow['way'], keep_pct: number) =>
  apiPost(`${PATH}/passport`, { way, keep_pct }, passportRun);
