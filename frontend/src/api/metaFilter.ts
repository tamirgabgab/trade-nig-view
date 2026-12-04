import { useQuery } from '@tanstack/react-query';

import { apiGet, isRecord, type Schemas } from './client.ts';
import type { ProfileId } from './strategies.ts';

/**
 * The meta-label filter (AG6, ADR 0097): a saved model's trades with and without a second model
 * that passes on the ones it expects not to earn after costs (`/api/recommendations/{profile}/
 * filter`). Shown only: no ticket, board or agent changes with it.
 */

export type MetaFilter = Schemas['MetaFilter'];
export type FilterState = Schemas['FilterState'];
export type FilterRefit = Schemas['FilterRefit'];
export type FilterCurve = Schemas['FilterCurve'];
export type TicketFilter = Schemas['TicketFilter'];

const COMPUTING_MS = 5_000; // walked once in the background

export const useBoardFilter = (profile: ProfileId, model: string | null) =>
  useQuery({
    queryKey: ['board-filter', profile, model],
    queryFn: () => {
      const params = model === null ? '' : `?model=${encodeURIComponent(model)}`;
      return apiGet(`/recommendations/${encodeURIComponent(profile)}/filter${params}`, (b) => {
        if (!isRecord(b) || !('status' in b)) throw new Error('Unexpected filter response');
        return b as FilterState;
      });
    },
    refetchInterval: (q) => (q.state.data?.status === 'computing' ? COMPUTING_MS : false),
    staleTime: 10 * 60_000,
    enabled: model !== null,
  });

/** "Linear", "GAM" or "No filter": the refit's choice. */
export const MODELS: Record<FilterRefit['choice'], string> = {
  none: 'No filter',
  linear: 'Linear',
  gam: 'GAM',
};
