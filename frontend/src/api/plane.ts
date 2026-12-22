import { useQuery } from '@tanstack/react-query';

import { apiPost, checked, type Schemas } from './client.ts';

/**
 * The phase plane (LK10, ADR 0227), `POST /api/plane`: two numbers a rule compares on its last
 * bars, and the region where the rule is true. The backend evaluates all of it.
 */
export type Plane = Schemas['PlaneResponse'];
export type PlaneAxis = Schemas['PlaneAxis'];
export type PlaneBody = Schemas['PlaneRequest'];

/** A closed bar brings a new point without a new bar on the chart. */
const REFRESH_MS = 60_000;

/** The plane of `body` (null: nothing asked); `live` false (a replay): not read again. */
export function usePlane(body: PlaneBody | null, live: boolean) {
  return useQuery({
    queryKey: ['plane', body],
    queryFn: ({ signal }) =>
      apiPost('/plane', body, (got) => checked(got, 'x', 'phase plane') as Plane, { signal }),
    enabled: body !== null,
    // Other axes, a new bar or a replay's step keep the plane on screen until the new one is in.
    placeholderData: (previous, query) => {
      const asked = query?.queryKey[1] as PlaneBody | null | undefined;
      return asked != null &&
        body !== null &&
        asked.symbol === body.symbol &&
        JSON.stringify(asked.of) === JSON.stringify(body.of)
        ? previous
        : undefined;
    },
    staleTime: REFRESH_MS,
    refetchInterval: live ? REFRESH_MS : false,
    retry: 1,
  });
}
