import { useMemo } from 'react';
import { useShallow } from 'zustand/react/shallow';

import { useLiveFeed } from '../api/live.ts';
import { useSymbols } from '../api/market.ts';
import { activeWatchlist, useShownWatchlists } from '../api/watchlists.ts';
import { useChartStore } from '../store/chartStore.ts';
import { onPhone } from '../store/onPhone.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { shownCharts, useWorkspaceStore } from '../store/workspaceStore.ts';

/** The backend's cap on one stream's symbols. */
const MAX_SYMBOLS = 100;
const NONE: string[] = [];

/**
 * The page's live prices (A3): the active chart's symbol first, then the other charts' (G9), the
 * shown watchlist from its top, then the rest of the universe. The first 30 come trade by trade,
 * the others every 5 s. Only symbols Alpaca serves (US stocks and ETFs, and the coins, E5, with
 * Alpaca on) are asked for; none means no stream.
 */
export function useLivePrices(): void {
  const chartSymbol = useChartStore((s) => s.symbol);
  // The other shown charts' symbols.
  const others = useWorkspaceStore(
    useShallow((s) =>
      s.charts
        .slice(0, shownCharts(s))
        .flatMap((c, i) => (i === s.active || c === null ? [] : [c.chart.symbol])),
    ),
  );
  const universe = useSymbols().data;
  const lists = useShownWatchlists();
  const activeName = useWatchlistStore((s) => s.active);
  const symbols = useMemo(() => {
    const served = new Set((universe ?? []).filter((s) => s.hasSeconds).map((s) => s.symbol));
    const listed = activeWatchlist(lists ?? [], activeName)?.sections.flatMap((s) => s.symbols);
    const ordered = new Set([chartSymbol, ...others, ...(listed ?? []), ...served]);
    return [...ordered].filter((s) => served.has(s)).slice(0, MAX_SYMBOLS);
  }, [chartSymbol, others, universe, lists, activeName]);
  // A phone's battery: only while its chart is on the screen (PH2).
  const watched = useUiStore((s) => s.view === 'chart' || !onPhone());
  useLiveFeed(watched ? symbols : NONE);
}
