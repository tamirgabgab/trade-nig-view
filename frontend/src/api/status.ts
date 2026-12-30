import { useQuery } from '@tanstack/react-query';

import { apiGet, checked, type Schemas } from './client.ts';

/** The background services now (DH8, ADR 0298), read again while the Status page is on screen. */
export type StatusReport = Schemas['ServicesOut'];
export type ServiceRow = Schemas['ServiceOut'];

const POLL_MS = 10_000;

export const useStatus = (shown: boolean) =>
  useQuery({
    queryKey: ['status'],
    queryFn: ({ signal }) =>
      apiGet('/status', (b) => checked(b, 'services', 'status') as StatusReport, { signal }),
    enabled: shown,
    refetchInterval: POLL_MS,
    staleTime: 0,
  });
