import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, checked, type Schemas } from './client.ts';

/**
 * The demo centre (DC1, ADR 0276), `/api/demo`: the pending demo's steps as `HANDOFF.md` has them
 * (Hebrew Markdown), and the demo day, `scripts/demo_day.py`, run by the app.
 */
export type DemoStep = Schemas['DemoStep'];
export type DemoDay = Schemas['DemoDayState'];

const DAY = ['demo', 'day'];
const day = (b: unknown) => checked(b, 'running', 'demo day') as DemoDay;

export const useDemoSteps = () =>
  useQuery({
    queryKey: ['demo', 'steps'],
    queryFn: ({ signal }) =>
      apiGet(
        '/demo/steps',
        (b) => {
          if (!Array.isArray(b)) throw new Error('Unexpected demo steps');
          return b as DemoStep[];
        },
        { signal },
      ),
  });

/** The demo day's report as it grows while a run is on. */
export const useDemoDay = () =>
  useQuery({
    queryKey: DAY,
    queryFn: ({ signal }) => apiGet('/demo/day', day, { signal }),
    refetchInterval: (query) => (query.state.data?.running === true ? 1000 : false),
  });

/** Start the demo day, or stop the one that runs. */
export function useDemoDayRun() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (method: 'POST' | 'DELETE') => apiGet('/demo/day', day, { method }),
    onSuccess: (state) => {
      client.setQueryData(DAY, state);
    },
  });
}
