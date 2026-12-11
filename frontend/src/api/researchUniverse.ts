import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, apiPost, isRecord, type Schemas } from './client.ts';

export type ResearchUniverse = Schemas['ResearchUniverseOut'];

const KEY = ['research-universe'];

function parse(body: unknown): ResearchUniverse {
  if (!isRecord(body) || !('members' in body)) throw new Error('Unexpected research universe');
  return body as ResearchUniverse;
}

/** The research universe's load (QB4): read from the cache; asked again while some are queued. */
export function useResearchUniverse() {
  return useQuery({
    queryKey: KEY,
    queryFn: ({ signal }) => apiGet('/research-universe', parse, { signal }),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => {
      const data = query.state.data;
      return data?.loading === true && data.queued > 0 ? 5_000 : false;
    },
  });
}

/** Load: the research universe's daily bars join the backfill queue, now and on every run. */
export function useLoadResearchUniverse() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => apiPost('/research-universe/load', {}, () => null),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  });
}
