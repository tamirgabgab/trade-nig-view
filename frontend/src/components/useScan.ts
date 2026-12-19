import { useMemo } from 'react';

import { useOrbScan } from '../api/scan.ts';
import { activeWatchlist, useShownWatchlists } from '../api/watchlists.ts';
import { useDeskStore } from '../store/deskStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';

/**
 * The ORB scan (DT6, ADR 0127) as the Scan tab and the Desk's first steps both ask for it: the
 * open watchlist (or the universe), Settings' side and universe until changed in the tab.
 */
export function useScan() {
  const knobs = useSettingsStore((s) => s.scan);
  const check = useSettingsStore((s) => s.check);
  const lists = useShownWatchlists();
  const activeName = useWatchlistStore((s) => s.active);
  const side = useDeskStore((s) => s.scanSide) ?? knobs.side;
  const universe = useDeskStore((s) => s.scanUniverse) ?? knobs.universe;
  const symbols = useMemo(
    () =>
      lists === undefined
        ? []
        : [
            ...new Set(
              activeWatchlist(lists, activeName)?.sections.flatMap((s) => s.symbols) ?? [],
            ),
          ].slice(0, 200),
    [lists, activeName],
  );
  const scan = useOrbScan(
    { symbols, scan: { ...knobs, side, universe }, check },
    universe || symbols.length > 0,
  );
  return { scan, side, universe, symbols, listsLoaded: lists !== undefined };
}
