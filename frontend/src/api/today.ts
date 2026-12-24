import { useQuery } from '@tanstack/react-query';

import { apiGet, checked, type Schemas } from './client.ts';

/**
 * Today (UT5, ADR 0192), `/api/today`: what changed in the user's own things since `since`
 * (Settings' `general.todaySeen`; null: a day back), read from the other pages' stores.
 */
export type Today = Schemas['TodayResponse'];

export const POLL_MS = 60_000;

export const useToday = (since: number | null) =>
  useQuery({
    queryKey: ['today', since],
    queryFn: ({ signal }) =>
      apiGet(
        since === null ? '/today' : `/today?since=${String(since)}`,
        (b) => checked(b, 'fired', 'today') as Today,
        { signal },
      ),
    refetchInterval: POLL_MS,
    refetchOnWindowFocus: true,
  });
