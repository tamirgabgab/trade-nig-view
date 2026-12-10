import { useMutation, useMutationState, useQueryClient } from '@tanstack/react-query';

/**
 * A Run whose last result every mounted panel of its kind shows (DT14, ADR 0135): the Trade
 * plan's tab and the Desk's step are two panels of one Run. Only the newest Run of a kind is kept,
 * as a panel's own mutation kept only its newest, and it outlives the panel that started it.
 */
export function useSharedRun<Request, Result>(
  kind: string,
  run: (request: Request) => Promise<Result>,
  onSuccess: (result: Result, request: Request) => void,
) {
  const client = useQueryClient();
  const mutationKey = ['run', kind];
  const { mutate } = useMutation({ mutationKey, mutationFn: run, onSuccess, gcTime: Infinity });
  const last = useMutationState({ filters: { mutationKey }, select: (m) => m.state }).at(-1);
  return {
    mutate: (request: Request) => {
      const cache = client.getMutationCache();
      for (const earlier of cache.findAll({ mutationKey })) cache.remove(earlier);
      mutate(request);
    },
    // The cache is untyped by key: this kind's mutations are only this hook's.
    variables: last?.variables as Request | undefined,
    data: last?.data as Result | undefined,
    error: last?.error ?? null,
    isPending: last?.status === 'pending',
    isError: last?.status === 'error',
  };
}
