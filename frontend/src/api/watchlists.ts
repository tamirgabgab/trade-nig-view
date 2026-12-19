import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';

import { apiDelete, apiGet, apiPut, isRecord, type Schemas } from './client.ts';

export interface WatchlistSection {
  title: string;
  symbols: string[];
}

/** A watchlist column (XY4): the quotes' and the screener's fields but price and change. */
export type WatchColumn = Schemas['WatchSort']['column'];
export type WatchSort = Schemas['WatchSort'];
/** Its columns in order and its sort within each section (null: the list's own order). */
export interface WatchlistView {
  columns: Exclude<WatchColumn, 'symbol'>[];
  sort: WatchSort | null;
}
/** The columns a list shows until its own are picked (the quotes', as before XY4). */
export const DEFAULT_VIEW: WatchlistView = {
  columns: ['spark', 'last', 'chg', 'chg_pct'],
  sort: null,
};

export interface Watchlist {
  name: string;
  /** 0 = the built-in default, not saved yet. */
  revision: number;
  sections: WatchlistSection[];
  view: WatchlistView;
}

const path = (name: string) => `/watchlists/${encodeURIComponent(name)}`;

function parseWatchlist(body: unknown): Watchlist {
  if (!isRecord(body) || typeof body['name'] !== 'string') {
    throw new Error('Unexpected watchlist response');
  }
  const raw = Array.isArray(body['sections']) ? (body['sections'] as unknown[]) : [];
  return {
    name: body['name'],
    revision: typeof body['revision'] === 'number' ? body['revision'] : 0,
    sections: raw.flatMap((s) =>
      isRecord(s) && typeof s['title'] === 'string' && Array.isArray(s['symbols'])
        ? [
            {
              title: s['title'],
              symbols: (s['symbols'] as unknown[]).filter(
                (x): x is string => typeof x === 'string',
              ),
            },
          ]
        : [],
    ),
    // The backend checks the view on every save; a list saved before XY4 reads the default.
    view: isRecord(body['view']) ? (body['view'] as unknown as WatchlistView) : DEFAULT_VIEW,
  };
}

function parseWatchlists(body: unknown): Watchlist[] {
  if (!isRecord(body) || !Array.isArray(body['watchlists'])) {
    throw new Error('Unexpected watchlists response');
  }
  return (body['watchlists'] as unknown[]).map(parseWatchlist);
}

export const WATCHLISTS_KEY = ['watchlists'] as const;

/** The watchlist shown: the one named, or the first when it no longer exists. */
export const activeWatchlist = (lists: readonly Watchlist[], name: string) =>
  lists.find((l) => l.name === name) ?? lists[0];

/** Every watchlist (a built-in Default from the universe until one is saved). */
export const watchlistsQuery = {
  queryKey: WATCHLISTS_KEY,
  queryFn: ({ signal }: { signal: AbortSignal }) =>
    apiGet('/watchlists', parseWatchlists, { signal }),
  staleTime: Infinity,
};

export function useWatchlists() {
  return useQuery(watchlistsQuery);
}

/** Each account's holdings as a read-only list (XY16), under the ledger's key so a change to
 *  the ledger reads them again. */
export function useHoldingsWatchlists() {
  return useQuery({
    queryKey: ['ledger', 'watchlists'],
    queryFn: ({ signal }) => apiGet('/watchlists/holdings', parseWatchlists, { signal }),
  });
}

/** The lists the panel shows: the saved ones, then the accounts' holdings (XY16); undefined
 *  until the saved ones are in. What reads the active list's symbols reads it from here. */
export function useShownWatchlists(): Watchlist[] | undefined {
  const saved = useWatchlists().data;
  const holdings = useHoldingsWatchlists().data;
  return useMemo(
    () => (saved === undefined ? undefined : [...saved, ...(holdings ?? [])]),
    [saved, holdings],
  );
}

export function saveWatchlist(
  name: string,
  revision: number,
  sections: readonly WatchlistSection[],
  view: WatchlistView,
): Promise<Watchlist> {
  return apiPut(path(name), { revision, sections, view }, parseWatchlist);
}

export function deleteWatchlist(name: string, revision: number): Promise<void> {
  return apiDelete(path(name), revision);
}
