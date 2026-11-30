import type { QueryClient, QueryKey } from '@tanstack/react-query';

/**
 * The newest data cached under `prefix` whose key `fits`: the placeholder of a `useQueries` entry
 * while its next key loads (`keepPreviousData` keeps nothing there: a new key is a new observer).
 */
export function newestData(
  client: QueryClient,
  prefix: QueryKey,
  fits: (key: QueryKey) => boolean = () => true,
): unknown {
  let best: { data: unknown; at: number } | undefined;
  for (const query of client.getQueryCache().findAll({ queryKey: prefix })) {
    const data = query.state.data;
    if (data === undefined || !fits(query.queryKey)) continue;
    if (best === undefined || query.state.dataUpdatedAt > best.at) {
      best = { data, at: query.state.dataUpdatedAt };
    }
  }
  return best?.data;
}
