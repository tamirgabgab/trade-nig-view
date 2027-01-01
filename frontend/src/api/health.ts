import { useQuery } from '@tanstack/react-query';

import { onPhone } from '../store/onPhone.ts';
import { apiGet, ApiError, fieldsOf, isRecord, type Schemas } from './client.ts';

export type Health = Pick<
  Schemas['HealthResponse'],
  'status' | 'version' | 'offline' | 'attention'
>;

export function parseHealth(body: unknown): Health {
  if (isRecord(body)) {
    const field = fieldsOf<Schemas['HealthResponse']>(body);
    const version = field('version');
    const offline = field('offline');
    if (field('status') === 'ok' && typeof version === 'string' && typeof offline === 'boolean') {
      const attention = field('attention');
      return {
        status: 'ok',
        version,
        offline,
        attention: typeof attention === 'number' ? attention : 0,
      };
    }
  }
  throw new Error('Unexpected /api/health response');
}

const HEALTH_POLL_MS = 10_000;
/** How often the server is tried while it does not answer: the badge and every waiting query. */
export const DOWN_POLL_MS = 3_000;
const SILENT_MS = 4_000;

/** Polls GET /api/health so the status badge and the note over the views (`ServerDown`) react when
 *  the backend stops or starts. `down` holds between two tries (`isError` does not, before the
 *  first answer). */
export function useHealth() {
  const query = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) =>
      apiGet('/health', parseHealth, {
        // A phone's computer that sleeps refuses nothing: it is silent (PH4).
        signal: onPhone() ? AbortSignal.any([signal, AbortSignal.timeout(SILENT_MS)]) : signal,
      }),
    refetchInterval: (q) => (q.state.status === 'error' ? DOWN_POLL_MS : HEALTH_POLL_MS),
    retry: false,
    networkMode: 'always',
    staleTime: 0,
  });
  // An error the server wrote is an answer.
  const down = query.errorUpdatedAt > query.dataUpdatedAt && !(query.error instanceof ApiError);
  return { ...query, down };
}
