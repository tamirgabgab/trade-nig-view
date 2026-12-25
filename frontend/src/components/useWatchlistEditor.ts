import { useQueryClient, type QueryClient } from '@tanstack/react-query';

import { ApiError } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import {
  activeWatchlist,
  DEFAULT_VIEW,
  deleteWatchlist,
  saveWatchlist,
  useHoldingsWatchlists,
  useShownWatchlists,
  useWatchlists,
  WATCHLISTS_KEY,
  type Watchlist,
  type WatchlistSection,
  type WatchlistView,
} from '../api/watchlists.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { pickedNames } from './pickedNames.ts';
import { addSymbol, removeSymbol } from './watchlistEdit.ts';

/** Saves run one after another, each on the revision the previous one returned. */
let queue: Promise<unknown> = Promise.resolve();

function cached(client: QueryClient): Watchlist[] {
  return client.getQueryData<Watchlist[]>(WATCHLISTS_KEY) ?? [];
}

function put(client: QueryClient, list: Watchlist): void {
  client.setQueryData<Watchlist[]>(WATCHLISTS_KEY, (old = []) =>
    old.some((l) => l.name === list.name)
      ? old.map((l) => (l.name === list.name ? list : l))
      : [...old, list],
  );
}

function failed(client: QueryClient, error: unknown): void {
  const reason =
    error instanceof ApiError && error.status === 409
      ? 'it was changed in another window; showing that version'
      : error instanceof Error
        ? error.message
        : String(error);
  useUiStore.getState().showError(`Could not save the watchlist: ${reason}`);
  void client.invalidateQueries({ queryKey: WATCHLISTS_KEY });
}

/**
 * The watchlists and the edits of the shown one: shown at once, saved in the background (in
 * order); a failed save says why and reloads the lists.
 */
export function useWatchlistEditor() {
  const client = useQueryClient();
  const query = useWatchlists();
  const symbols = useSymbols().data;
  const activeName = useWatchlistStore((s) => s.active);
  const setActive = useWatchlistStore((s) => s.setActive);
  const holdings = useHoldingsWatchlists().data ?? [];
  const lists = useShownWatchlists() ?? [];
  const active = activeWatchlist(lists, activeName);
  /** An account's holdings (XY16): kept in step with the ledger, never edited here. */
  const readOnly = active !== undefined && holdings.some((h) => h.name === active.name);

  /** The list's current revision once every queued save is done (for a delete). */
  const settledRevision = async (name: string): Promise<number> => {
    await queue;
    return cached(client).find((l) => l.name === name)?.revision ?? 0;
  };

  /** Change a list (the shown one): shown at once, saved after the saves queued before it. Symbols
   *  gone from the universe would make every save fail: they leave the list. */
  const change = (next: (list: Watchlist) => Watchlist, name = active?.name) => {
    if (active === undefined || name === undefined) return;
    if (holdings.some((h) => h.name === name)) {
      useUiStore
        .getState()
        .showError(`“${name}” is kept in step with the ledger: copy it to a list of your own`);
      return;
    }
    // As it is now: an Undo in a toast comes after other changes.
    const now = cached(client).find((l) => l.name === name);
    if (now === undefined) return;
    const known = symbols === undefined ? null : new Set(symbols.map((s) => s.symbol));
    const changed = next(now);
    put(client, {
      ...changed,
      sections: changed.sections.map((s) =>
        known === null ? s : { ...s, symbols: s.symbols.filter((x) => known.has(x)) },
      ),
    });
    queue = queue.then(async () => {
      const latest = cached(client).find((l) => l.name === name);
      if (latest === undefined) return;
      try {
        const saved = await saveWatchlist(name, latest.revision, latest.sections, latest.view);
        // Only the revision: the list may already hold a newer edit, saved next.
        client.setQueryData<Watchlist[]>(WATCHLISTS_KEY, (old = []) =>
          old.map((l) => (l.name === name ? { ...l, revision: saved.revision } : l)),
        );
      } catch (error) {
        failed(client, error);
      }
    });
  };

  const edit = (edited: (sections: readonly WatchlistSection[]) => WatchlistSection[]) => {
    change((list) => ({ ...list, sections: edited(list.sections) }));
  };

  /** Save the shown list's sections under `name` (a new list); an error to show, or null. */
  const saveAsNew = async (
    name: string,
    sections: WatchlistSection[],
    view: WatchlistView,
  ): Promise<string | null> => {
    try {
      put(client, await saveWatchlist(name, 0, sections, view));
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        return `A watchlist named “${name}” already exists.`;
      }
      throw error;
    }
    setActive(name);
    return null;
  };

  return {
    query,
    lists,
    active,
    readOnly,
    edit,
    /** The shown list's columns and sort (XY4), saved with it. */
    setView: (view: WatchlistView) => {
      change((list) => ({ ...list, view }));
    },
    /** The user's own lists (not an account's holdings). */
    own: query.data ?? [],
    /** Add `picked` to the end of the list `name` (WV3), with Undo in the toast. */
    add: (name: string, picked: readonly string[]) => {
      const held = new Set(
        cached(client)
          .find((l) => l.name === name)
          ?.sections.flatMap((s) => s.symbols),
      );
      const added = picked.filter((s) => !held.has(s));
      const each = (list: Watchlist, step: typeof addSymbol) => ({
        ...list,
        sections: added.reduce<WatchlistSection[]>(step, list.sections),
      });
      change((list) => each(list, addSymbol), name);
      useUiStore.getState().showToast(`Added ${pickedNames(added)} to ${name}`, () => {
        change((list) => each(list, removeSymbol), name);
      });
    },
    select: setActive,
    create: (name: string, picked: string[] = []) =>
      saveAsNew(
        name,
        picked.length === 0 ? [] : [{ title: 'Symbols', symbols: picked }],
        DEFAULT_VIEW,
      ),
    /** The shown list's symbols into a new list of the user's own (an account's holdings). */
    copy: (name: string) =>
      active === undefined ? Promise.resolve(null) : saveAsNew(name, active.sections, active.view),
    rename: async (name: string) => {
      if (active === undefined || name === active.name || readOnly) return null;
      const old = active.name;
      await queue;
      const latest = cached(client).find((l) => l.name === old) ?? active;
      const problem = await saveAsNew(name, latest.sections, latest.view);
      if (problem !== null) return problem;
      const revision = await settledRevision(old);
      if (revision > 0) await deleteWatchlist(old, revision);
      client.setQueryData<Watchlist[]>(WATCHLISTS_KEY, (all = []) =>
        all.filter((l) => l.name !== old),
      );
      return null;
    },
    remove: async () => {
      if (active === undefined || readOnly) return;
      const { name } = active;
      try {
        const revision = await settledRevision(name);
        if (revision > 0) await deleteWatchlist(name, revision);
      } catch (error) {
        failed(client, error);
        return;
      }
      const rest = cached(client).filter((l) => l.name !== name);
      setActive(rest[0]?.name ?? 'Default');
      // The last one gone: the backend offers its built-in Default again.
      if (rest.length === 0) void client.invalidateQueries({ queryKey: WATCHLISTS_KEY });
      else client.setQueryData(WATCHLISTS_KEY, rest);
      useUiStore.getState().showToast(`Deleted the watchlist “${name}”`);
    },
  };
}
