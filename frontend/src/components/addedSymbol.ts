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
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { addSymbol, removeSymbol } from './watchlistEdit.ts';

/** Put `symbol` into, or take it out of, the watchlist `name`, on its cached revision. */
async function changeList(client: QueryClient, name: string, symbol: string, add: boolean) {
  // Read again if no screen holds the lists now (an Undo minutes later).
  const list = (await client.query({ ...watchlistsQuery, retry: false })).find(
    (l) => l.name === name,
  );
  if (list === undefined) return;
  const sections = (add ? addSymbol : removeSymbol)(list.sections, symbol);
  const saved = await saveWatchlist(name, list.revision, sections, list.view);
  client.setQueryData<Watchlist[]>(WATCHLISTS_KEY, (old = []) =>
    old.map((l) => (l.name === name ? saved : l)),
  );
}

/** The universe changed: its symbols now, and what the search's results say of them when they
 *  are next asked for (a search on screen is not sent to Yahoo again). */
const symbolsChanged = (client: QueryClient) =>
  Promise.all([
    client.invalidateQueries({ queryKey: ['symbols'] }),
    client.invalidateQueries({ queryKey: ['tase-search'], refetchType: 'none' }),
    client.invalidateQueries({ queryKey: ['tase-preview'], refetchType: 'none' }),
  ]);

/** True (with a toast saying so) while `info` is compared, or shown unless `back` is given:
 *  then the chart goes back to that symbol. */
function heldByChart(info: SymbolInfo, back?: string): boolean {
  const chart = useChartStore.getState();
  if (chart.compare.includes(info.symbol) || (back === undefined && chart.symbol === info.symbol)) {
    useUiStore
      .getState()
      .showToast(`${info.display} is open on the chart: open another symbol first`);
    return true;
  }
  if (back !== undefined && chart.symbol === info.symbol) chart.setSymbol(back);
  return false;
}

/** Take `symbol` out of `list` (unless null) and the universe; a refusal throws its reason and
 *  puts the list back. */
async function remove(client: QueryClient, symbol: string, list: string | null) {
  if (list !== null) await changeList(client, list, symbol, false);
  try {
    await removeAdded(symbol);
  } catch (e: unknown) {
    if (list !== null) await changeList(client, list, symbol, true);
    throw e;
  }
  await symbolsChanged(client);
}

/**
 * Add a Tel Aviv security (XY11b), and to the watchlist `list` unless null; a toast offers
 * Undo, which takes it out of that list and the universe again, the chart back on the symbol it
 * showed before.
 */
export async function addToUniverse(
  client: QueryClient,
  symbol: string,
  list: string | null,
): Promise<SymbolInfo> {
  const before = useChartStore.getState().symbol;
  const info = await addTase(symbol);
  await symbolsChanged(client);
  let joined = list;
  let message = `Added ${info.display} to the universe`;
  if (list !== null) {
    try {
      await changeList(client, list, info.symbol, true);
      message += ` and “${list}”`;
    } catch (e: unknown) {
      // Added all the same: the message says so, and Undo still takes it out.
      joined = null;
      message += `; “${list}” was not changed: ${errorText(e)}`;
    }
  }
  useUiStore.getState().showToast(message, () => {
    if (heldByChart(info, before)) return;
    remove(client, info.symbol, joined).catch((e: unknown) => {
      useUiStore.getState().showToast(errorText(e));
    });
  });
  return info;
}

/** Remove an added symbol; refused (the toast says why) while it is on the chart or anything
 *  uses it. Undo adds it again (read from Yahoo once more). */
export async function removeFromUniverse(client: QueryClient, info: SymbolInfo): Promise<void> {
  if (heldByChart(info)) return;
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
