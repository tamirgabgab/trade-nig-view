import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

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

/** Two bodies ask the same of the same rule, a replay's step apart. */
const stepApart = (a: PlaneBody | null, b: PlaneBody | null) =>
  a !== null &&
  b !== null &&
  JSON.stringify({ ...a, at: null }) === JSON.stringify({ ...b, at: null });

/**
 * The plane of `body` (null: nothing asked); `live` false (a replay): not read again. A replay
 * plays faster than a plane is read on a long history, so its next step waits for the answer of the
 * one before.
 */
export function usePlane(body: PlaneBody | null, live: boolean) {
  const [asked, setAsked] = useState(body);
  const query = useQuery({
    queryKey: ['plane', asked],
    queryFn: ({ signal }) =>
      apiPost('/plane', asked, (got) => checked(got, 'x', 'phase plane') as Plane, { signal }),
    enabled: asked !== null,
    // Other axes, a new bar or a replay's step keep the plane on screen until the new one is in.
    placeholderData: (previous, before) => {
      const old = before?.queryKey[1] as PlaneBody | null | undefined;
      return old != null &&
        asked !== null &&
        old.symbol === asked.symbol &&
        JSON.stringify(old.of) === JSON.stringify(asked.of)
        ? previous
        : undefined;
    },
    staleTime: REFRESH_MS,
    refetchInterval: live ? REFRESH_MS : false,
    retry: 1,
  });
  if (
    JSON.stringify(asked) !== JSON.stringify(body) &&
    !(query.isFetching && stepApart(asked, body))
  ) {
    setAsked(body);
  }
  return query;
}
