import { useQuery } from '@tanstack/react-query';

import { apiPost, checked, type Schemas } from './client.ts';
import { onceMore } from './ruleQuery.ts';

/**
 * Find (WV1), `POST /api/occurrences`: the bars an expression became true on, or a watcher fired
 * (or would have), over the symbol's whole history, whatever the chart has loaded.
 */
export type OccurrencesBody = Schemas['OccurrencesRequest'];
type Occurrences = Schemas['OccurrencesResponse'];

/** A closed bar brings its own without a new bar on the chart. */
const REFRESH_MS = 60_000;

/** `body` null: nothing asked; `live` false (a replay): not read again. */
export function useOccurrences(body: OccurrencesBody | null, live: boolean) {
  return useQuery({
    queryKey: ['occurrences', body],
    queryFn: ({ signal }) =>
      apiPost('/occurrences', body, (got) => checked(got, 'time', 'occurrences') as Occurrences, {
        signal,
      }),
    enabled: body !== null,
    staleTime: REFRESH_MS,
    refetchInterval: live ? REFRESH_MS : false,
    retry: onceMore,
  });
}
