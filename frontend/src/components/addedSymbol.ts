import type { QueryClient } from '@tanstack/react-query';

import { addTase, removeAdded } from '../api/addedSymbols.ts';
import { errorText } from '../api/client.ts';
import type { SymbolInfo } from '../api/market.ts';
import {
  saveWatchlist,
  WATCHLISTS_KEY,
  watchlistsQuery,
  type Watchlist,
} from '../api/watchlists.ts';
import { useUiStore } from '../store/uiStore.ts';
import { addSymbol, removeSymbol } from './watchlistEdit.ts';

/** Put `symbol` into, or take it out of, the watchlist `name`, on its cached revision. */
async function changeList(client: QueryClient, name: string, symbol: string, add: boolean) {
  // Read again if no screen holds the lists now (an Undo minutes later).
  const list = (await client.query(watchlistsQuery)).find((l) => l.name === name);
  if (list === undefined) return;
  const sections = (add ? addSymbol : removeSymbol)(list.sections, symbol);
  const saved = await saveWatchlist(name, list.revision, sections, list.view);
  client.setQueryData<Watchlist[]>(WATCHLISTS_KEY, (old = []) =>
    old.map((l) => (l.name === name ? saved : l)),
  );
}

const symbolsChanged = (client: QueryClient) => client.invalidateQueries({ queryKey: ['symbols'] });

/** Take `symbol` out of `list` (unless null) and the universe; a refusal throws its reason. */
async function remove(client: QueryClient, symbol: string, list: string | null) {
  if (list !== null) await changeList(client, list, symbol, false);
  await removeAdded(symbol);
  await symbolsChanged(client);
}

/**
 * Add a Tel Aviv security (XY11b), and to the watchlist `list` unless null; a toast offers
 * Undo, which takes it out of that list and the universe again.
 */
export async function addToUniverse(
  client: QueryClient,
  symbol: string,
  list: string | null,
): Promise<SymbolInfo> {
  const info = await addTase(symbol);
  await symbolsChanged(client);
  if (list !== null) await changeList(client, list, info.symbol, true);
  const where = list === null ? 'the universe' : `the universe and “${list}”`;
  useUiStore.getState().showToast(`Added ${info.display} to ${where}`, () => {
    remove(client, info.symbol, list).catch((e: unknown) => {
      useUiStore.getState().showToast(errorText(e));
    });
  });
  return info;
}

/** Remove an added symbol; refused (the toast says where it is used) while anything uses it.
 *  Undo adds it again (read from Yahoo once more). */
export async function removeFromUniverse(client: QueryClient, info: SymbolInfo): Promise<void> {
  try {
    await remove(client, info.symbol, null);
  } catch (e: unknown) {
    useUiStore.getState().showToast(errorText(e));
    return;
  }
  useUiStore.getState().showToast(`Removed ${info.display} from the universe`, () => {
    addTase(info.symbol)
      .then(() => symbolsChanged(client))
      .catch((e: unknown) => {
        useUiStore.getState().showToast(errorText(e));
      });
  });
}
