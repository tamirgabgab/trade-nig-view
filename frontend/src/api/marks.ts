import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, apiPatch, ServerDownError, type Schemas } from './client.ts';

/** What the user marked as checked (DC1, ADR 0276), `/api/marks`: a demo step, passed or failed
 *  with a note, or one of the year's bank checks. */
export type Mark = Schemas['Mark'];
/** What changes in a mark; the rest of it stays. */
export type MarkChange = Partial<Pick<Mark, 'result' | 'note'>>;

const KEY = ['marks'];

/** The marks by id. */
export const useMarks = (enabled = true) =>
  useQuery({
    queryKey: KEY,
    enabled,
    queryFn: ({ signal }) =>
      apiGet(
        '/marks',
        (b) => {
          if (!Array.isArray(b)) throw new Error('Unexpected marks');
          return new Map((b as Mark[]).map((m) => [m.id, m]));
        },
        { signal },
      ),
  });

/** Change a mark (neither a result nor a note: it is no mark), shown at once. Only what changed is
 *  sent, one change after another, and the server keeps the rest: a note is saved as its field is
 *  left, by the very click that picks the result. A server that does not answer is waited for, and
 *  after any other failure what was typed stays on the screen, beside the error. */
export function useSaveMark() {
  const client = useQueryClient();
  const save = useMutation({
    mutationKey: KEY,
    scope: { id: 'marks' },
    mutationFn: (change: MarkChange & { id: string }) =>
      apiPatch('/marks', change, () => undefined),
    retry: (_times, e) => e instanceof ServerDownError,
    retryDelay: 2000,
    onSuccess: () => {
      if (client.isMutating({ mutationKey: KEY }) === 1) {
        void client.invalidateQueries({ queryKey: KEY });
      }
    },
  });
  return {
    error: save.error,
    save: (id: string, change: MarkChange) => {
      client.setQueryData<Map<string, Mark>>(KEY, (was) => {
        if (was === undefined) return undefined; // not read yet: the answer will have it
        const next = new Map(was);
        const { result = null, note = '' } = { ...was.get(id), ...change };
        if (result === null && note === '') next.delete(id);
        else next.set(id, { id, result, note, at: Date.now() / 1000 });
        return next;
      });
      save.mutate({ id, ...change });
    },
  };
}
