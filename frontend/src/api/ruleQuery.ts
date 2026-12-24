import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { ApiError, apiPost, checked } from './client.ts';

const WHAT = {
  '/plane': 'phase plane',
  '/schematic': 'schematic',
  '/machine': 'state machine',
} as const;

/** A closed bar brings its values without a new bar on the chart. */
const REFRESH_MS = 60_000;

interface OfRule {
  symbol?: string | null;
  of: unknown;
}

/** Ask once more, but not after a refusal (a rule that is not whole, a number): it is the answer. */
export const onceMore = (times: number, error: Error) =>
  times < 1 && !(error instanceof ApiError && error.status < 500);

/** Another part of the same symbol's bars. */
export const sameRule = (a: OfRule, b: OfRule) =>
  a.symbol === b.symbol && JSON.stringify(a.of) === JSON.stringify(b.of);

/**
 * What the backend reads of a rule on the chart's bars (the phase plane, the schematic); `body`
 * null: nothing asked; `live` false (a replay, a draft): not read again. Until the answer is in, the
 * one before stays where `keeps` says so. A replay plays faster than a rule is read on a long
 * history, so a body that is only a `step` from the one in flight waits for its answer.
 */
export function useRuleQuery<Body, Answer>(
  path: keyof typeof WHAT,
  body: Body | null,
  {
    live,
    has,
    keeps,
    step,
  }: {
    live: boolean;
    /** A field of every answer. */
    has: string;
    keeps: (before: Body, now: Body) => boolean;
    step: (before: Body, now: Body) => boolean;
  },
) {
  const [asked, setAsked] = useState(body);
  const query = useQuery({
    queryKey: [path, asked],
    queryFn: ({ signal }) =>
      apiPost(path, asked, (got) => checked(got, has, WHAT[path]) as Answer, { signal }),
    enabled: asked !== null,
    placeholderData: (previous, before) => {
      const old = before?.queryKey[1] as Body | null | undefined;
      return old != null && asked !== null && keeps(old, asked) ? previous : undefined;
    },
    staleTime: REFRESH_MS,
    refetchInterval: live ? REFRESH_MS : false,
    retry: onceMore,
  });
  const waits = query.isFetching && asked !== null && body !== null && step(asked, body);
  if (JSON.stringify(asked) !== JSON.stringify(body) && !waits) setAsked(body);
  return query;
}
