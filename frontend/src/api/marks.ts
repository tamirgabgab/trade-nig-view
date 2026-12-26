import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { create } from 'zustand';

import { apiGet, apiPatch, ServerDownError, type Schemas } from './client.ts';

/** What the user marked as checked (DC1, ADR 0276), `/api/marks`: a demo step, passed or failed
 *  with a note, or one of the year's bank checks. */
export type Mark = Schemas['Mark'];
/** What changes in a mark; the rest of it stays. */
export type MarkChange = Partial<Pick<Mark, 'result' | 'note'>>;

const KEY = ['marks'];

/** The changes the server failed to save, by mark, and the last failure. */
export const useUnsaved = create<{ changes: ReadonlyMap<string, MarkChange>; error: Error | null }>(
  () => ({ changes: new Map(), error: null }),
);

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
    queryFn: ({ signal }) =>
      apiGet(
        '/marks',
        (b) => {
          if (!Array.isArray(b)) throw new Error('Unexpected marks');
          return [...useUnsaved.getState().changes].reduce<ReadonlyMap<string, Mark>>(
            (marks, [id, change]) => changed(marks, id, change),
            new Map((b as Mark[]).map((m) => [m.id, m])),
          );
        },
        { signal },
      ),
  });

/** Change a mark (neither a result nor a note: it is no mark), shown at once. Only what changed is
 *  sent, one change after another, and the server keeps the rest: a note is saved as its field is
 *  left, by the very click that picks the result. A server that does not answer is waited for;
 *  after any other failure what was typed stays on the screen, beside the error, and goes out again
 *  with the next change of its mark. */
export function useSaveMark() {
  const client = useQueryClient();
  const error = useUnsaved((s) => s.error);
  const save = useMutation({
    mutationKey: KEY,
    scope: { id: 'marks' },
    mutationFn: ({ id, change }: { id: string; change: MarkChange }) =>
      apiPatch(
        '/marks',
        { id, ...useUnsaved.getState().changes.get(id), ...change },
        () => undefined,
      ),
    retry: (_times, e) => e instanceof ServerDownError,
    retryDelay: 2000,
    onError: (error, { id, change }) => {
      useUnsaved.setState(({ changes }) => ({
        changes: new Map(changes).set(id, { ...changes.get(id), ...change }),
        error,
      }));
    },
    onSuccess: (_saved, { id }) => {
      useUnsaved.setState((was) => {
        const changes = new Map(was.changes);
        changes.delete(id);
        return { changes, error: changes.size === 0 ? null : was.error };
      });
      if (client.isMutating({ mutationKey: KEY }) === 1) {
        void client.invalidateQueries({ queryKey: KEY });
      }
    },
  });
  return {
    error,
    save: (id: string, change: MarkChange) => {
      // Not read yet: the answer will have it.
      client.setQueryData<ReadonlyMap<string, Mark>>(KEY, (was) => was && changed(was, id, change));
      save.mutate({ id, change });
    },
  };
}
