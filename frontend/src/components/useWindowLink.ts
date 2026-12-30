import { useQueryClient, type QueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { LEDGER_KEY } from '../api/ledger.ts';
import type { SymbolInfo } from '../api/market.ts';
import { useUiStore } from '../store/uiStore.ts';
import { leadWindows, listen, watchMain, type ChartPlace } from '../store/windowLink.ts';
import { windowRole } from '../store/windowRole.ts';
import { chartBusy, whenBusyMayEnd } from './chartBusy.ts';
import { FOLLOWER } from './openFollower.ts';
import { startFollowing } from './followMain.ts';
import { chartHere } from './showOnChart.ts';
import { symbolName } from './symbolName.ts';

/** A symbol added in another window is not in this one's list, and the chart drops a symbol it
 *  does not list: the list is read again first. */
async function listed(client: QueryClient, symbol: string): Promise<void> {
  const symbols = client.getQueryData<SymbolInfo[]>(['symbols']);
  if (symbols === undefined || symbols.some((s) => s.symbol === symbol)) return;
  await client.invalidateQueries({ queryKey: ['symbols'] });
}

/** In no list read: the chart leaves it for the start-up symbol by itself. */
const isGone = (client: QueryClient, symbol: string): boolean =>
  client.getQueryData<SymbolInfo[]>(['symbols'])?.every((s) => s.symbol !== symbol) ?? false;

/** The main window: a symbol clicked in a page's window comes on its chart, the last one of them,
 *  when no replay, drawing or dialog is on. */
function lead(client: QueryClient): () => void {
  let next: { symbol: string; place: ChartPlace } | null = null;
  const take = () => {
    if (next === null || chartBusy()) return;
    const { symbol, place } = next;
    next = null;
    chartHere(symbol, place);
  };
  const stopWaiting = whenBusyMayEnd(take);
  let asked = 0;
  const stopLeading = leadWindows((symbol, place) => {
    const turn = ++asked;
    void listed(client, symbol).then(() => {
      if (turn !== asked) return;
      next = { symbol, place };
      if (chartBusy())
        useUiStore
          .getState()
          .showToast(
            `${symbolName(symbol)} waits: the replay, the drawing or the dialog here ends first`,
          );
      take();
    });
  });
  return () => {
    stopLeading();
    stopWaiting();
  };
}

/** This window's part among the app's windows (DH7): the main one leads, the others watch it. */
export function useWindowLink(): void {
  const client = useQueryClient();
  // The ledger changed in another window: what is on this one's screen is read again (DH9).
  useEffect(
    () =>
      listen((m) => {
        if (m.kind !== 'ledger') return;
        void client.invalidateQueries({ queryKey: LEDGER_KEY });
        void client.invalidateQueries({ queryKey: ['today'] });
      }),
    [client],
  );
  useEffect(() => {
    if (windowRole === 'main') return lead(client);
    const stopWatching: (() => void)[] = [];
    if (windowRole === 'follow') {
      stopWatching.push(
        startFollowing(
          (symbol) => listed(client, symbol),
          (symbol) => isGone(client, symbol),
        ),
      );
      if ('locks' in navigator)
        void navigator.locks.request(
          FOLLOWER,
          () =>
            new Promise<void>((done) => {
              stopWatching.push(done);
            }),
        );
    }
    stopWatching.push(watchMain());
    return () => {
      for (const stop of stopWatching) stop();
    };
  }, [client]);
}
