import { useQueryClient, type QueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import type { SymbolInfo } from '../api/market.ts';
import { leadWindows, watchMain } from '../store/windowLink.ts';
import { windowRole } from '../store/windowRole.ts';
import { FOLLOWER } from './openFollower.ts';
import { startFollowing } from './followMain.ts';
import { chartHere } from './showOnChart.ts';

/** A symbol added in another window is not in this one's list, and the chart drops a symbol it
 *  does not list: the list is read again first. */
async function listed(client: QueryClient, symbol: string): Promise<void> {
  const symbols = client.getQueryData<SymbolInfo[]>(['symbols']);
  if (symbols === undefined || symbols.some((s) => s.symbol === symbol)) return;
  await client.invalidateQueries({ queryKey: ['symbols'] });
}

/** This window's part among the app's windows (DH7): the main one leads, the others watch it. */
export function useWindowLink(): void {
  const client = useQueryClient();
  useEffect(() => {
    if (windowRole === 'main') {
      return leadWindows((symbol, place) => {
        void listed(client, symbol).then(() => {
          chartHere(symbol, place);
        });
      });
    }
    const stopFollowing =
      windowRole === 'follow' ? startFollowing((symbol) => listed(client, symbol)) : null;
    const stopWatching = watchMain();
    let release = (): void => undefined;
    if (windowRole === 'follow' && 'locks' in navigator)
      void navigator.locks.request(FOLLOWER, () => new Promise<void>((done) => (release = done)));
    return () => {
      release();
      stopWatching();
      stopFollowing?.();
    };
  }, [client]);
}
