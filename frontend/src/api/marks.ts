import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiGet, apiPut, type Schemas } from './client.ts';

/** What the user marked as checked (DC1, ADR 0276), `/api/marks`: a demo step, passed or failed
 *  with a note, or one of the year's bank checks. */
export type Mark = Schemas['Mark'];
export type NewMark = Omit<Mark, 'at'>;
/** What changes in a mark; the rest of it stays. */
export type MarkChange = Partial<Omit<NewMark, 'id'>>;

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

/** Change a mark (neither a result nor a note takes it off): shown at once, on what is kept now and
 *  not on what the row last drew, and sent one after another. A note is saved as its field is left,
 *  by the very click that picks the result: both stay. */
export function useSaveMark() {
  const client = useQueryClient();
  const save = useMutation({
    scope: { id: 'marks' },
    mutationFn: (mark: NewMark) => apiPut('/marks', mark, () => undefined),
    onSettled: () => {
      if (client.isMutating({ mutationKey: KEY }) === 1) {
        void client.invalidateQueries({ queryKey: KEY });
      }
    },
    mutationKey: KEY,
  });
  return {
    error: save.error,
    save: (id: string, change: MarkChange) => {
      const kept = client.getQueryData<Map<string, Mark>>(KEY);
      const { result = null, note = '' } = { ...kept?.get(id), ...change };
      client.setQueryData(KEY, new Map(kept).set(id, { id, result, note, at: Date.now() / 1000 }));
      save.mutate({ id, result, note });
    },
  };
}
