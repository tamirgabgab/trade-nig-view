import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiDelete, apiGet, apiPut, checked, type Schemas } from './client.ts';
import { settled } from './settled.ts';

/**
 * The user's note per symbol (SA1): `GET /api/symbol-notes` (every note, one request: the
 * watchlist marks each noted row) and `PUT`/`DELETE /api/symbol-notes/{symbol}`. Claude does not
 * read them.
 */
export type SymbolNote = Schemas['SymbolNote'];
export const NOTE_CHARS = 500;

const KEY = ['symbol-notes'];
const byName = (list: Schemas['SymbolNoteList']) => new Map(list.notes.map((n) => [n.symbol, n]));

export const useSymbolNotes = () =>
  useQuery({
    queryKey: KEY,
    queryFn: ({ signal }) =>
      apiGet(
        '/symbol-notes',
        (b) => checked(b, 'notes', 'symbol notes') as Schemas['SymbolNoteList'],
        { signal },
      ),
    select: byName, // module-level: the Map is built once per answer, not per caller
  });

export const useSymbolNote = (symbol: string): SymbolNote | undefined =>
  useSymbolNotes().data?.get(symbol);

/** Save a symbol's note (a blank one deletes it), or delete it. */
export function useSymbolNoteActions(symbol: string) {
  const client = useQueryClient();
  const path = `/symbol-notes/${encodeURIComponent(symbol)}`;
  return useMutation({
    mutationFn: async (note: string) => {
      if (note.trim() === '') await apiDelete(path);
      else await apiPut(path, { note }, (b) => checked(b, 'note', 'symbol note'));
    },
    onSettled: settled(() => client.invalidateQueries({ queryKey: KEY })),
  });
}
