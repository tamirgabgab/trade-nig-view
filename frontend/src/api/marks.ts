import { useMutation, useMutationState, useQuery, useQueryClient } from '@tanstack/react-query';

import { ApiError, apiGet, apiPatch, ServerDownError, type Schemas } from './client.ts';

/** What the user marked as checked (DC1, ADR 0276), `/api/marks`: a demo step, passed or failed
 *  with a note, or one of the year's bank checks. */
export type Mark = Schemas['Mark'];
/** What changes in a mark; the rest of it stays. */
export type MarkChange = Partial<Pick<Mark, 'result' | 'note'>>;

const KEY = ['marks'];
/** The changes on their way to the server, the oldest first. */
const WAITING = { mutationKey: KEY, status: 'pending' } as const;

/** The marks with one changed; neither a result nor a note is no mark. */
function changed(marks: ReadonlyMap<string, Mark>, id: string, change: MarkChange) {
  const next = new Map(marks);
  const { result = null, note = '' } = { ...marks.get(id), ...change };
  if (result === null && note === '') next.delete(id);
  else next.set(id, { id, result, note, at: Date.now() / 1000 });
  return next;
}

/** The marks by id, with what was not saved yet: a read never takes it off the screen. */
export const useMarks = (enabled = true) =>
  useQuery({
    queryKey: KEY,
    enabled,
    queryFn: async ({ signal, client }) => {
      let marks: ReadonlyMap<string, Mark> = await apiGet(
        '/marks',
        (b) => {
          if (!Array.isArray(b)) throw new Error('Unexpected marks');
          return new Map((b as Mark[]).map((m) => [m.id, m]));
        },
        { signal },
      );
      for (const { state } of client.getMutationCache().findAll(WAITING)) {
        const { id, ...change } = state.variables as MarkChange & { id: string };
        marks = changed(marks, id, change);
      }
      return marks;
    },
  });

/** Change a mark (neither a result nor a note: it is no mark), shown at once. Only what changed is
 *  sent, one change after another, and the server keeps the rest: a note is saved as its field is
 *  left, by the very click that picks the result. A save the server fails, or does not answer, is
 *  tried again until it is saved, the changes after it waiting; what it fails with is the error. */
export function useSaveMark() {
  const client = useQueryClient();
  const save = useMutation({
    mutationKey: KEY,
    scope: { id: 'marks' },
    networkMode: 'always', // the backend is on this computer: a save does not wait for the internet
    mutationFn: (change: MarkChange & { id: string }) =>
      apiPatch('/marks', change, () => undefined),
    retry: (_times, e) => !(e instanceof ApiError) || e.status >= 500,
    retryDelay: 2000,
    onSuccess: () => {
      if (client.isMutating({ mutationKey: KEY }) === 1) {
        void client.invalidateQueries({ queryKey: KEY });
      }
    },
  });
  const failing = useMutationState({ filters: WAITING, select: (m) => m.state.failureReason });
  return {
    // A server that does not answer has its own note over every page.
    error: failing.find((e) => e !== null && !(e instanceof ServerDownError)) ?? save.error,
    save: (id: string, change: MarkChange) => {
      // Not read yet: the answer will have it.
      client.setQueryData<ReadonlyMap<string, Mark>>(KEY, (was) => was && changed(was, id, change));
      save.mutate({ id, ...change });
    },
  };
}
